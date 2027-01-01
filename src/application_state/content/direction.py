"""Build's singleton creative preference. The caller owns the App transaction."""

from collections.abc import Callable
from uuid import UUID, uuid4

from psycopg.rows import tuple_row
from pydantic import BaseModel

from application_state.content import repository as repo
from application_state.content.service import _commit_in_connection
from application_state.content.types import DirectionDocument, WorkRevision
from application_state.errors import (
    ApplicationStateConflictError,
    ApplicationStateIntegrityError,
    ApplicationStateNotFoundError,
)


class Direction(BaseModel):
    document: DirectionDocument
    revision: WorkRevision
    enabled: bool


def read(conn, world_id: str, *, authorize_world: Callable[[str], None]) -> Direction | None:
    authorize_world(world_id)
    repo.require_inventory_world(conn, world_id)
    with conn.cursor(row_factory=tuple_row) as cur:
        row = cur.execute("""
            SELECT to_jsonb(d), to_jsonb(r), d.direction_enabled
            FROM content.work_object d LEFT JOIN content.work_revision r
              ON r.work_revision_id=d.current_revision_id AND r.work_object_id=d.work_object_id
              AND r.world_id=d.world_id
            WHERE d.kind='creative_direction' AND d.world_id=%s
        """, (world_id,)).fetchone()
    if row is None:
        return None
    if row[1] is None:
        raise ApplicationStateIntegrityError("Missing Creative Direction revision")
    return Direction(document=row[0], revision=row[1], enabled=row[2])


def history(conn, world_id: str, *, authorize_world: Callable[[str], None]) -> list[WorkRevision]:
    state = read(conn, world_id, authorize_world=authorize_world)
    if state is None:
        return []
    with conn.cursor(row_factory=tuple_row) as cur:
        rows = cur.execute("""
            SELECT to_jsonb(r) FROM content.work_revision r
            WHERE work_object_id=%s AND world_id=%s AND revision_n <= %s
            ORDER BY revision_n DESC
        """, (state.document.work_object_id, world_id, state.revision.revision_n))
        return [WorkRevision.model_validate(row[0]) for row in rows]


def save(conn, world_id: str, *, expected_revision: int, markdown: str, enabled: bool,
         authorize_world: Callable[[str], None], authorize_commit: Callable,
         restore: UUID | None = None) -> Direction:
    """Serialize first creation and fence stale changes, including enable/disable."""
    authorize_world(world_id)
    if not conn.execute(
        "SELECT 1 FROM workspace.managed_world WHERE world_id=%s FOR UPDATE", (world_id,)
    ).fetchone():
        raise ApplicationStateNotFoundError("Unknown World")
    state = read(conn, world_id, authorize_world=authorize_world)
    if expected_revision != (state.document.object_revision if state else 0):
        raise ApplicationStateConflictError("Creative Direction has changed")
    if restore is not None:
        previous = repo.get_work_revision(conn, restore)
        if (not state or not previous or previous.world_id != world_id
                or previous.work_object_id != state.document.work_object_id):
            raise ApplicationStateNotFoundError("Unknown Creative Direction revision")
        markdown = previous.markdown
        enabled = state.enabled
    if state is None:
        now = repo.now_utc()
        document = repo.insert_work_object(conn, DirectionDocument(
            work_object_id=uuid4(), world_id=world_id, object_revision=1,
            created_at=now, updated_at=now,
        ))
    else:
        document = state.document
    updated, revision = _commit_in_connection(
        conn, str(document.work_object_id), markdown, kind="creative_direction",
        expected_revision=document.object_revision, authorize_world=authorize_world,
        authorize_commit=authorize_commit,
    )
    if enabled != (state.enabled if state else False):
        authorize_world(world_id)
        conn.execute("""
            UPDATE content.work_object SET direction_enabled=%s,
                object_revision=object_revision+%s, updated_at=clock_timestamp()
            WHERE work_object_id=%s AND world_id=%s AND kind='creative_direction'
        """, (enabled, int(updated.object_revision == expected_revision),
              document.work_object_id, world_id))
    result = read(conn, world_id, authorize_world=authorize_world)
    if result is None or result.revision != revision or result.enabled != enabled:
        raise ApplicationStateIntegrityError("Creative Direction save did not persist")
    return result
