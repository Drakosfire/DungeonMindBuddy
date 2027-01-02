"""Private cues keyed by World, playable source, and stable card identity."""

from contextlib import contextmanager
from uuid import UUID

from psycopg.errors import LockNotAvailable, ObjectNotInPrerequisiteState
from psycopg.rows import dict_row
from pydantic import BaseModel, StrictBool

from application_state.cli import assert_connection_at_head
from application_state.content import repository as content
from application_state.content.playable_admission import read_pinned_playable_revision, resolve_pinned_playable_revision
from application_state.errors import ApplicationStateConflictError, ApplicationStateNotFoundError
from application_state.play import repository as runs
from application_state.play.service import _resolve_world_run_pin, _verified_aggregate
from application_state.unit_of_work import checked_unit_of_work, unit_of_work
from apps.live_control_server.services.play_run_edition_structure import EditionStructureError, parse_playable_structure
from apps.live_control_server.services.play_run_reference_manifest import PlayRunReferenceManifestV2

from .service import _require_world, _thread
from .types import SCENE_PATTERN as SCENE_PATTERN
from .types import LedgerInput, Reason, ShortText, Surface, Title


class PinCommand(LedgerInput):
    thread_id: UUID
    pinned: StrictBool
    cue: ShortText = ""


class ScenePin(BaseModel):
    thread_id: UUID
    title: str
    cue: str


class IdeaCue(LedgerInput):
    cue_id: UUID
    title: Title
    cue: Reason


def prep_source(conn, world_id: str, work_id: UUID, *, lock: bool = False):
    if lock:
        conn.execute("SELECT 1 FROM content.work_object WHERE work_object_id = %s AND world_id = %s FOR SHARE",
                     (work_id, world_id))
    return _prep_source(conn, world_id, work_id, resolve_pinned_playable_revision)


def _prep_source(conn, world_id: str, work_id: UUID, verify_revision):
    obj = content.get_work_object(conn, work_id)
    if obj is None or obj.world_id != world_id or obj.kind != "plan" or obj.status != "active":
        raise ApplicationStateNotFoundError("Saved Adventure not found in this World.")
    revision = content.get_work_revision(conn, obj.current_revision_id) if obj.current_revision_id else None
    if revision is None:
        raise ApplicationStateNotFoundError("Save this Adventure before pinning a cue.")
    source = verify_revision(
        conn, work_id, revision.revision_n, revision.work_revision_id, revision.content_sha256,
        expected_world_id=world_id,
    )
    if source.object_revision != obj.object_revision or source.active_source_title is None:
        raise ApplicationStateConflictError("Saved Adventure changed. Reload it before pinning.")
    return source


def _prep_scenes(markdown: str):
    try:
        return parse_playable_structure(markdown).membership.scenes
    except EditionStructureError as exc:
        raise ApplicationStateConflictError("Saved Adventure card structure is unavailable.") from exc


def _run_scenes(conn, world_id: str, work_id: UUID):
    prior = runs.get_run(conn, work_id)
    if prior is None or prior.world_id != world_id or prior.campaign_id is not None:
        raise ApplicationStateNotFoundError("Session not found in this World.")
    run = runs.lock_run(conn, work_id, allow_trashed=True)
    if run is None or run.world_id != world_id or run.campaign_id is not None:
        raise ApplicationStateNotFoundError("Session not found in this World.")
    if run.lifecycle_status != "active":
        raise ApplicationStateConflictError("Reopen this session from Trash before using its cues.")
    _resolve_world_run_pin(conn, run, world_id=world_id)
    _, manifest, _ = _verified_aggregate(run, runs.get_manifest(conn, work_id))
    if not isinstance(manifest, PlayRunReferenceManifestV2):
        raise ApplicationStateConflictError("This session has no saved Adventure cards.")
    return run.playable_work_object_id, manifest.scenes


def _scene_source(
    conn, world_id: str, surface: Surface, work_id: UUID, scene_id: str, *, read_prep_snapshot: bool = False,
) -> UUID:
    if surface == "prep":
        verify_revision = read_pinned_playable_revision if read_prep_snapshot else resolve_pinned_playable_revision
        source = _prep_source(conn, world_id, work_id, verify_revision)
        playable_id, scenes = work_id, _prep_scenes(source.revision.markdown)
    else:
        playable_id, scenes = _run_scenes(conn, world_id, work_id)
    if all(item.scene_id != scene_id for item in scenes):
        raise ApplicationStateNotFoundError("Card not found in the selected Adventure.")
    return playable_id


@contextmanager
def _prep_cue_snapshot():
    """Read the World, saved scene, and cues as of the same committed state."""
    with unit_of_work() as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        assert_connection_at_head(conn)
        yield conn


@contextmanager
def _scene_cue_read(world_id: str, surface: Surface, work_id: UUID, scene_id: str, owner_subject: str | None):
    read_prep_snapshot = surface == "prep"
    transaction = _prep_cue_snapshot if read_prep_snapshot else checked_unit_of_work
    with transaction() as conn, conn.cursor(row_factory=dict_row) as cur:
        _require_world(cur, world_id, owner_subject)
        playable_id = _scene_source(conn, world_id, surface, work_id, scene_id, read_prep_snapshot=read_prep_snapshot)
        yield cur, (world_id, playable_id, scene_id)


def _pins(cur, key) -> list[ScenePin]:
    cur.execute("""
        SELECT pin.thread_id, thread.title, pin.cue
        FROM loose_ends.scene_pin pin
        JOIN loose_ends.thread thread USING (world_id, thread_id)
        WHERE pin.world_id = %s AND pin.playable_id = %s AND pin.scene_id = %s
        ORDER BY lower(thread.title), pin.thread_id
        """, key)
    return [ScenePin.model_validate(row) for row in cur.fetchall()]


def list_pins(world_id: str, surface: Surface, work_id: UUID, scene_id: str, *, owner_subject: str | None):
    with _scene_cue_read(world_id, surface, work_id, scene_id, owner_subject) as (cur, key):
        return _pins(cur, key)


def change_pin(
    world_id: str, surface: Surface, work_id: UUID, scene_id: str, command: PinCommand, *,
    owner_subject: str | None,
):
    try:
        with checked_unit_of_work() as conn, conn.cursor(row_factory=dict_row) as cur:
            _require_world(cur, world_id, owner_subject, lock=True)
            playable_id = _scene_source(conn, world_id, surface, work_id, scene_id)
            _thread(cur, world_id, command.thread_id)
            key = (world_id, playable_id, scene_id)
            if command.pinned:
                cur.execute("""
                    INSERT INTO loose_ends.scene_pin AS pin (world_id, playable_id, scene_id, thread_id, cue)
                    VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (world_id, playable_id, scene_id, thread_id) DO UPDATE SET cue = excluded.cue
                    WHERE pin.cue IS DISTINCT FROM excluded.cue
                    """, (*key, command.thread_id, command.cue))
            else:
                cur.execute("""
                    DELETE FROM loose_ends.scene_pin
                    WHERE world_id = %s AND playable_id = %s AND scene_id = %s AND thread_id = %s
                    """, (*key, command.thread_id))
            return _pins(cur, key)
    except (LockNotAvailable, ObjectNotInPrerequisiteState) as exc:
        raise ApplicationStateConflictError("This World is being changed. Reopen it before pinning.") from exc


def _idea_cues(cur, key) -> list[IdeaCue]:
    cur.execute("""
        SELECT cue_id, idea_title AS title, cue FROM loose_ends.scene_pin
        WHERE world_id = %s AND playable_id = %s AND scene_id = %s AND thread_id IS NULL
        ORDER BY lower(idea_title), cue_id
        """, key)
    return [IdeaCue.model_validate(row) for row in cur.fetchall()]


def list_ideas(world_id: str, surface: Surface, work_id: UUID, scene_id: str, *, owner_subject: str | None):
    with _scene_cue_read(world_id, surface, work_id, scene_id, owner_subject) as (cur, key):
        return _idea_cues(cur, key)


def save_idea(cur, key, cue: IdeaCue) -> list[IdeaCue]:
    cur.execute("""
        INSERT INTO loose_ends.scene_pin (world_id, playable_id, scene_id, cue_id, idea_title, cue)
        VALUES (%s, %s, %s, %s, %s, %s) ON CONFLICT DO NOTHING
        """, (*key, cue.cue_id, cue.title, cue.cue))
    saved = _idea_cues(cur, key)
    if cue not in saved:
        raise ApplicationStateConflictError("A different cue already uses this identity.")
    return saved


def change_idea(world_id: str, surface: Surface, work_id: UUID, scene_id: str, command: IdeaCue | UUID, *,
                owner_subject: str | None):
    try:
        with checked_unit_of_work() as conn, conn.cursor(row_factory=dict_row) as cur:
            _require_world(cur, world_id, owner_subject, lock=True)
            playable_id = _scene_source(conn, world_id, surface, work_id, scene_id)
            key = world_id, playable_id, scene_id
            if isinstance(command, IdeaCue):
                return save_idea(cur, key, command)
            cur.execute("""
                DELETE FROM loose_ends.scene_pin WHERE world_id = %s AND playable_id = %s AND scene_id = %s
                AND cue_id = %s AND thread_id IS NULL
                """, (*key, command))
            return _idea_cues(cur, key)
    except (LockNotAvailable, ObjectNotInPrerequisiteState) as exc:
        raise ApplicationStateConflictError("This World is being changed. Reopen it before pinning.") from exc


def review_adventure_pins(conn, world_id: str, document_id: UUID) -> tuple[int, str]:
    """Read the consent stamp while the caller holds the Adventure row lock."""
    count, digest = conn.execute("""
        SELECT count(*), sha256(string_agg(pg_catalog.record_send(pin.*), ''::bytea ORDER BY scene_id, thread_id, cue_id))
        FROM loose_ends.scene_pin pin WHERE world_id = %s AND playable_id = %s
        """, (world_id, document_id)).fetchone()
    return count, digest.hex() if digest else ""


def remove_adventure_pins(conn, world_id: str, document_id: UUID) -> None:
    conn.execute("DELETE FROM loose_ends.scene_pin WHERE world_id = %s AND playable_id = %s",
                 (world_id, document_id))
