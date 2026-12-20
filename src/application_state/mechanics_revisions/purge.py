"""Identifier-only purge receipts sharing the saved revision write lock."""

from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from psycopg import Connection
from psycopg.errors import LockNotAvailable, ObjectNotInPrerequisiteState

from application_state.errors import ApplicationStateConflictError
from application_state.unit_of_work import checked_unit_of_work


@dataclass(frozen=True)
class PurgeTarget:
    statblock_id: str
    world_id: str
    draft_id: UUID
    draft_version: int
    expected_revision_id: str

    def key(self) -> tuple:
        return (
            self.statblock_id, self.world_id, self.draft_id, self.draft_version,
            self.expected_revision_id,
        )


def find_receipt(*, world_id: str, draft_id: UUID) -> tuple[PurgeTarget, bool] | None:
    """Read the exact retry target after the draft has left the store."""
    with checked_unit_of_work() as conn:
        row = conn.execute(
            """SELECT statblock_id, world_id, draft_id, draft_version, expected_revision_id, complete, world_operation_id
               FROM mechanics_revision.purge WHERE world_id=%s AND draft_id=%s""",
            (world_id, draft_id),
        ).fetchone()
    if row is None:
        return None
    statblock_id, bound_world, bound_draft, draft_version, revision_id, complete, operation = row
    if operation is not None:
        raise ApplicationStateConflictError("Statblock belongs to a World deletion")
    return PurgeTarget(statblock_id, bound_world, bound_draft, draft_version, revision_id), complete


@contextmanager
def draft_write(*, world_id: str, draft_id: UUID, statblock_id: str | None) -> Iterator[Connection]:
    """Hold shared World admission through the file and index writes under the store lock."""
    with checked_unit_of_work() as conn:
        try:
            blocked, = conn.execute(
                """SELECT EXISTS (SELECT FROM mechanics_revision.purge
                                  WHERE draft_id=%s OR statblock_id=%s)
                   FROM workspace.check_world_write(%s, false)""",
                (draft_id, statblock_id, world_id),
            ).fetchone()
        except (LockNotAvailable, ObjectNotInPrerequisiteState) as exc:
            raise ApplicationStateConflictError("World is being removed.") from exc
        if blocked:
            raise ApplicationStateConflictError("This statblock is being deleted or has been deleted")
        yield conn


def _lock(conn, statblock_id: str) -> None:
    conn.execute(
        "SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",
        (f"mechanics-revision:{statblock_id}",),
    )


def _receipt(conn, target: PurgeTarget):
    rows = conn.execute(
        """SELECT statblock_id, world_id, draft_id, draft_version, expected_revision_id, complete, world_operation_id
           FROM mechanics_revision.purge WHERE statblock_id=%s OR draft_id=%s""",
        (target.statblock_id, target.draft_id),
    ).fetchall()
    if not rows:
        return None
    if len(rows) != 1 or rows[0][-1] is not None or tuple(rows[0][:-2]) != target.key():
        raise ApplicationStateConflictError("Deletion already belongs to a different saved statblock")
    return rows[0][-2]


def claim(target: PurgeTarget, *, authorize) -> bool:
    """Return whether this exact deletion has already completed.

    The caller pins the draft before claiming and holds its filesystem lock
    through the claim. Exclude World removal before the callback persists a file fence.
    """
    with checked_unit_of_work() as conn:
        try:
            conn.execute("SELECT workspace.check_world_write(%s, false)", (target.world_id,))
        except (LockNotAvailable, ObjectNotInPrerequisiteState) as exc:
            raise ApplicationStateConflictError("World is being removed.") from exc
        authorize()
        _lock(conn, target.statblock_id)
        complete = _receipt(conn, target)
        if complete is not None:
            return complete
        unresolved = conn.execute(
            """SELECT 1 FROM mechanics_revision.operation
               WHERE statblock_id=%s AND state IN ('prepared','outcome_unknown') LIMIT 1""",
            (target.statblock_id,),
        ).fetchone()
        if unresolved:
            raise ApplicationStateConflictError("Resolve the pending mechanics save before deleting")
        # Preflight supplied a validated lineage. Recheck its unextended tip
        # under the same lock that admits revision writes.
        newer_revision = conn.execute(
            """SELECT 1 FROM mechanics_revision.operation
               WHERE statblock_id=%s AND state='committed'
                 AND payload #>> '{base,revision_id}' = %s LIMIT 1""",
            (target.statblock_id, target.expected_revision_id),
        ).fetchone()
        if newer_revision:
            raise ApplicationStateConflictError("Saved mechanics changed before deletion")
        conn.execute(
            """INSERT INTO mechanics_revision.purge
               (statblock_id, world_id, draft_id, draft_version, expected_revision_id)
               VALUES (%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING""",
            target.key(),
        )
        return _receipt(conn, target) is True


def require_available_statblocks(conn, statblock_ids: Iterable[str], *, wait: bool = True,
                                 retry: str = "Retry opening the encounter.") -> None:
    """Fence snapshot admission against a concurrently claimed deletion."""
    ids = sorted(set(statblock_ids))
    if not ids:
        return
    # Match deletion lock keys and acquire in the same order across rosters.
    lock = "pg_advisory_xact_lock" if wait else "pg_try_advisory_xact_lock_shared"
    acquired = conn.execute(
        f"""SELECT {lock}(hashtextextended('mechanics-revision:' || id, 0))
            FROM unnest(%s::text[]) WITH ORDINALITY AS batch(id, position)
            ORDER BY position""",
        (ids,),
    )
    if not wait and not all(row[0] for row in acquired):
        raise ApplicationStateConflictError(f"Statblock mechanics are changing. {retry}")
    # A separate statement sees claims committed while we waited for the locks.
    if conn.execute(
        "SELECT 1 FROM mechanics_revision.purge WHERE statblock_id = ANY(%s::text[]) LIMIT 1",
        (ids,),
    ).fetchone():
        raise ApplicationStateConflictError("This statblock is being deleted or has been deleted")


def redact_combat_draft(draft, statblock_id: str):
    """Preserve every tracker value while replacing the exact source payload."""
    from application_state.combat_encounters.types import DeletedCombatMechanics

    entities = []
    for actor in draft.entities:
        snapshot = actor.mechanics_snapshot
        if snapshot is not None and snapshot.locator.statblock_id == statblock_id:
            actor = actor.model_copy(update={
                "mechanics_snapshot": None,
                "deleted_mechanics": DeletedCombatMechanics(
                    statblock_id=statblock_id, revision_id=snapshot.locator.revision_id,
                ),
            })
        entities.append(actor)
    return draft.model_copy(update={"entities": entities})


def remove_current_combat_copies(target: PurgeTarget) -> None:
    """Replace live encounter copies with identifier-only references under the App receipt."""
    from application_state.combat_encounters import repository
    from application_state.combat_encounters.scene_templates import redact_saved_versions
    from application_state.errors import ApplicationStateIntegrityError

    with checked_unit_of_work() as conn:
        _lock(conn, target.statblock_id)
        if _receipt(conn, target) is None:
            raise ApplicationStateConflictError("Deletion has not been claimed")
        encounters = repository.lock_encounters_with_statblock(
            conn, world_id=target.world_id, statblock_id=target.statblock_id,
        )
        for encounter in encounters:
            draft = redact_combat_draft(encounter.draft, target.statblock_id)
            saved = repository.cas_replace_draft(
                conn, world_id=encounter.world_id, encounter_id=encounter.encounter_id,
                expected_revision=encounter.revision, draft=draft.model_dump(mode="json", by_alias=True),
                updated_at=datetime.now(UTC),
            )
            if saved is None:
                raise ApplicationStateIntegrityError("Locked encounter changed during statblock deletion")
        redact_saved_versions(conn, world_id=target.world_id, statblock_id=target.statblock_id)


def settle_after_cleanup(target: PurgeTarget, *, authorize) -> None:
    """Drop local revision request copies after downstream cleanup is verified."""
    authorize()
    with checked_unit_of_work() as conn:
        _lock(conn, target.statblock_id)
        if _receipt(conn, target) is None:
            raise ApplicationStateConflictError("Deletion has not been claimed")
        completed = conn.execute(
            "SELECT mechanics_revision.complete_statblock_purge(%s,%s,%s,%s,%s)",
            target.key(),
        ).fetchone()[0]
        if not completed:
            raise ApplicationStateConflictError("Deletion receipt changed")


def lock_world_statblocks(conn: Connection, statblock_ids: Iterable[str]) -> None:
    """Exclude saves and new associations until the World claim commits."""
    from psycopg.pq import TransactionStatus

    if conn.info.transaction_status != TransactionStatus.INTRANS:
        raise RuntimeError("Statblock confirmation requires an open World transaction")
    if conn.execute("SHOW transaction_isolation").fetchone()[0] != "read committed":
        raise RuntimeError("Statblock confirmation requires READ COMMITTED")
    ids = sorted(set(statblock_ids))
    if not ids:
        return
    rows = conn.execute(
        """SELECT pg_try_advisory_xact_lock(hashtextextended('mechanics-revision:' || id, 0))
           FROM unnest(%s::text[]) WITH ORDINALITY AS batch(id, position)
           ORDER BY position""",
        (ids,),
    )
    if not all(row[0] for row in rows):
        raise ApplicationStateConflictError("Statblock mechanics are changing. Retry World deletion.")


def world_statblock_manifest(world_id: str, targets: Iterable[PurgeTarget]) -> list[dict]:
    """Identifier-only statblock_targets for the immutable World owner preview."""
    result = []
    for target in sorted(targets, key=lambda item: item.draft_id):
        if target.world_id != world_id:
            raise ApplicationStateConflictError("Statblock belongs to another World")
        result.append(dict(statblock_id=target.statblock_id, draft_id=str(target.draft_id),
                           draft_version=target.draft_version, expected_revision_id=target.expected_revision_id))
    return result
