"""Adventure edit and inverse in the caller's authorized turn transaction.

The journal owns command identity, permission checks and receipt persistence.
Only accept changes read from that journal for reversal.
"""
from uuid import UUID

from application_state.content import repository, service
from application_state.content.types import sha256_utf8
from application_state.errors import ApplicationStateConflictError as Conflict

from .document_receipt import PlanChange, PlanVersion, _presentation_hash, prove_restored, verify_undo


def _commit(conn, before, markdown, presentation):
    if (sha256_utf8(markdown) == before.content_sha256 or
            (presentation is None) != (before.presentation_sha256 is None)):
        raise Conflict("Expected a content edit preserving Adventure layout mode")
    service.commit_plan_in_connection(
        conn, str(before.document_id), markdown, expected_world_id=before.world_id,
        expected_revision=before.object_revision, page_presentation=presentation,
    )
    after = PlanVersion.locked(conn, before.world_id, before.document_id)
    if (after.content_sha256 != sha256_utf8(markdown)
            or after.presentation_sha256 != _presentation_hash(presentation)
            or after.title != before.title):
        raise Conflict("Adventure save differs from the selected edit")
    return after


def apply(conn, before: PlanVersion, *, working_copy_revision: int | None, markdown: str,
          presentation, turn_id: UUID, conversation_id: UUID, actor_key: str) -> PlanChange:
    current = PlanVersion.locked(conn, before.world_id, before.document_id)
    if (current != before or
            repository.get_working_copy_revision(conn, before.document_id) != working_copy_revision):
        raise Conflict("Adventure changed before save")
    after = _commit(conn, current, markdown, presentation)
    change = PlanChange(turn_id=turn_id, conversation_id=conversation_id, actor_key=actor_key,
                        before=current, after=after, inverse=False)
    prove_restored(change, after, ())
    return change


def reverse(conn, original: PlanChange, later: tuple[PlanChange, ...]) -> PlanChange:
    revision, layout = verify_undo(conn, original, later)
    current = later[-1].after if later else original.after
    restored = _commit(conn, current, revision.markdown, layout)
    if not restored.equivalent(original.before):
        raise Conflict("Adventure did not return to its original state")
    return original.model_copy(update={"before": current, "after": restored, "inverse": True})
