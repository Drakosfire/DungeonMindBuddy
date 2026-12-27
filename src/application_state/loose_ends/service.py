"""World-scoped Adventure writes and their atomic decision history."""

from uuid import UUID, uuid4

from psycopg.errors import LockNotAvailable, ObjectNotInPrerequisiteState
from psycopg.rows import dict_row

from application_state.errors import (
    ApplicationStateConflictError, ApplicationStateNotFoundError, ApplicationStateValidationError,
)
from application_state.unit_of_work import checked_unit_of_work

from .types import (
    AttachEvidence, Command, Create, Decide, Decision, Detail, Edit, ManualEvidence, Merge,
    Split, Thread, ThreadText,
)

_THREADS = """
    SELECT thread_id, title, description, actors, scope_label, status, version, updated_at
    FROM loose_ends.thread WHERE world_id = %s
"""
_TRANSITIONS = {
    "track": ({"parked"}, "open"),
    "set_aside": ({"open"}, "parked"),
    "dismiss": ({"open", "parked"}, "dismissed"),
    "close": ({"open", "parked"}, "closed"),
    "reopen": ({"closed", "dismissed", "parked"}, "open"),
}


def _require_world(cur, world_id: str, owner_subject: str | None, *, lock: bool = False) -> None:
    sql = "SELECT owner_subject FROM workspace.managed_world WHERE world_id = %s"
    cur.execute(sql + (" FOR SHARE" if lock else ""), (world_id,))
    row = cur.fetchone()
    if row is None or (owner_subject is not None and row["owner_subject"] != owner_subject):
        raise ApplicationStateNotFoundError("World not found")


def list_threads(world_id: str, *, owner_subject: str | None) -> list[Thread]:
    with checked_unit_of_work() as conn, conn.cursor(row_factory=dict_row) as cur:
        _require_world(cur, world_id, owner_subject)
        cur.execute(_THREADS + " ORDER BY updated_at DESC, thread_id", (world_id,))
        return [Thread.model_validate(row) for row in cur.fetchall()]


def _thread(cur, world_id: str, thread_id: UUID, *, lock: bool = False) -> Thread:
    sql = _THREADS + " AND thread_id = %s"
    cur.execute(sql + (" FOR UPDATE" if lock else ""), (world_id, thread_id))
    row = cur.fetchone()
    if row is None:
        raise ApplicationStateNotFoundError("Loose end not found")
    return Thread.model_validate(row)


def _detail(cur, world_id: str, thread: Thread) -> Detail:
    key = (world_id, thread.thread_id)
    cur.execute("""
        SELECT version, actor, action, previous_status, status, reason, related_thread_id, decided_at
        FROM loose_ends.decision WHERE world_id = %s AND thread_id = %s ORDER BY version
        """, key)
    history = [Decision.model_validate(row) for row in cur.fetchall()]
    cur.execute("""
        SELECT evidence_id, source_label, excerpt FROM loose_ends.manual_evidence
        WHERE world_id = %s AND thread_id = %s ORDER BY source_label, evidence_id
        """, key)
    return Detail(
        thread=thread, history=history,
        manual_evidence=[ManualEvidence.model_validate(row) for row in cur.fetchall()],
    )


def read_thread(world_id: str, thread_id: UUID, *, owner_subject: str | None) -> Detail:
    with checked_unit_of_work() as conn, conn.cursor(row_factory=dict_row) as cur:
        _require_world(cur, world_id, owner_subject, lock=True)
        return _detail(cur, world_id, _thread(cur, world_id, thread_id, lock=True))


def _record(cur, world_id, thread_id, version, actor, action, prior, status, reason, related):
    cur.execute("""
        INSERT INTO loose_ends.decision
          (world_id, thread_id, version, actor, action, previous_status, status, reason, related_thread_id)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (world_id, thread_id, version, actor, action, prior, status, reason, related))


def _fields(fields: ThreadText) -> tuple[str, str, str, str]:
    return fields.title, fields.description, fields.actors, fields.scope_label


def _insert(cur, world_id, thread_id, fields, actor, *, status="open", action="create", reason="", related=None):
    cur.execute("""
        INSERT INTO loose_ends.thread (world_id, thread_id, title, description, actors, scope_label, status, version)
        VALUES (%s, %s, %s, %s, %s, %s, %s, 1)
        ON CONFLICT (world_id, thread_id) DO NOTHING
        """, (world_id, thread_id, *_fields(fields), status))
    if not cur.rowcount:
        raise ApplicationStateConflictError("A loose end already uses this identity")
    _record(cur, world_id, thread_id, 1, actor, action, None, status, reason, related)


def _change(cur, world_id, thread, actor, action, *, fields=None, status=None, reason="", related=None):
    status = status or thread.status
    version = thread.version + 1
    cur.execute("""
        UPDATE loose_ends.thread SET title = %s, description = %s, actors = %s, scope_label = %s,
            status = %s, version = %s, updated_at = now()
        WHERE world_id = %s AND thread_id = %s
        """, (*_fields(fields or thread), status, version, world_id, thread.thread_id))
    _record(cur, world_id, thread.thread_id, version, actor, action, thread.status, status, reason, related)


def _require_version(thread: Thread, version: int) -> None:
    if thread.version != version:
        raise ApplicationStateConflictError("This loose end changed. Reload it before saving.")
    if thread.status == "merged":
        raise ApplicationStateConflictError("Open the surviving loose end to make changes.")


def _merge(cur, world_id, command: Merge, actor: str) -> None:
    target_id, source_id = command.thread_id, command.source_id
    if target_id == source_id:
        raise ApplicationStateValidationError("Choose two different loose ends.")
    # Overlapping merges acquire the same locks in the same order.
    pair = {key: _thread(cur, world_id, key, lock=True) for key in sorted((target_id, source_id))}
    target, source = pair[target_id], pair[source_id]
    _require_version(target, command.version)
    _require_version(source, command.source_version)
    cur.execute("""
        INSERT INTO loose_ends.manual_evidence (world_id, thread_id, evidence_id, source_label, excerpt)
        SELECT world_id, %s, evidence_id, source_label, excerpt FROM loose_ends.manual_evidence
        WHERE world_id = %s AND thread_id = %s ON CONFLICT DO NOTHING
        """, (target_id, world_id, source_id))
    _change(cur, world_id, source, actor, "merge_into", status="merged", reason=command.reason, related=target_id)
    _change(cur, world_id, target, actor, "merge", reason=command.reason, related=source_id)


def _apply(cur, world_id, command, actor) -> None:
    thread_id = command.thread_id
    if isinstance(command, Create):
        _insert(cur, world_id, thread_id, command, actor)
        return
    if isinstance(command, Merge):
        _merge(cur, world_id, command, actor)
        return

    thread = _thread(cur, world_id, thread_id, lock=True)
    _require_version(thread, command.version)
    if isinstance(command, Edit):
        _change(cur, world_id, thread, actor, command.action, fields=command)
    elif isinstance(command, Decide):
        allowed, following = _TRANSITIONS[command.action]
        if thread.status not in allowed:
            raise ApplicationStateConflictError("This decision is unavailable for the current status.")
        if command.action == "close" and not command.reason:
            raise ApplicationStateValidationError("Enter a reason for closing this loose end.")
        _change(cur, world_id, thread, actor, command.action, status=following, reason=command.reason)
    elif isinstance(command, AttachEvidence):
        cur.execute("""
            INSERT INTO loose_ends.manual_evidence (world_id, thread_id, evidence_id, source_label, excerpt)
            VALUES (%s, %s, %s, %s, %s)
            """, (world_id, thread_id, uuid4(), command.source_label, command.excerpt))
        _change(cur, world_id, thread, actor, command.action)
    elif isinstance(command, Split):
        if thread.status not in {"open", "parked"}:
            raise ApplicationStateConflictError("Track or reopen this loose end before splitting it.")
        _insert(cur, world_id, command.new_thread_id, command.separated, actor,
                status=thread.status, action="split_from", reason=command.reason, related=thread_id)
        _change(cur, world_id, thread, actor, command.action, fields=command.remaining,
                reason=command.reason, related=command.new_thread_id)


def apply_command(world_id: str, command: Command, *, actor: str, owner_subject: str | None) -> Detail:
    try:
        with checked_unit_of_work() as conn, conn.cursor(row_factory=dict_row) as cur:
            _require_world(cur, world_id, owner_subject, lock=True)
            _apply(cur, world_id, command, actor)
            return _detail(cur, world_id, _thread(cur, world_id, command.thread_id))
    except (LockNotAvailable, ObjectNotInPrerequisiteState) as exc:
        raise ApplicationStateConflictError("This World is being changed. Reopen it before saving.") from exc
