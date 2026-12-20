"""Reconcile the exact operations from a frozen World selection after reconnect."""

from enum import StrEnum
from uuid import UUID

from dungeonmind.domain.canonical import canonical_sha256

from application_state.errors import ApplicationStateValidationError
from application_state.world_catalog.purge_transactions import purge_transaction
from application_state.world_catalog.types import _validate_subject


class WorldPurgeStatus(StrEnum):
    NOT_STARTED = "not_started"
    UNAVAILABLE = "unavailable"
    RECOVER_NATIVE = "recover_native"
    FINISH_LOCAL = "finish_local"
    FINISH_FILES = "finish_files"
    COMPLETE = "complete"


def world_purge_statuses(*, actor_subject: str, operations: dict[str, UUID]) -> dict[str, WorldPurgeStatus]:
    """One read for the batch. A status is never authority to issue a new deletion.

    Keep absent, foreign, mismatched and inconsistent operations indistinguishable.
    A missing receipt, including after acknowledgement, requires native readback.
    """
    return _snapshot(actor_subject, operations)[0]


def _snapshot(actor_subject: str, operations: dict[str, UUID]):
    """Keep verified journal receipts private to the recovery worker."""
    try:
        if not _validate_subject(actor_subject) or not isinstance(operations, dict):
            raise ValueError
        if any(not isinstance(world, str) or not world or world.strip() != world or "\x00" in world
               or not isinstance(op, UUID) for world, op in operations.items()):
            raise ValueError
        if len(set(operations.values())) != len(operations):
            raise ValueError
    except ValueError as exc:
        raise ApplicationStateValidationError("Expected distinct World deletion operations.") from exc
    result = dict.fromkeys(operations, WorldPurgeStatus.UNAVAILABLE)
    receipts = {}
    if not operations:
        return result, receipts

    with purge_transaction() as conn:
        rows = conn.execute("""
            SELECT requested.world_id, p.acknowledgement_sha256, p.receipt, p.cleaned_at IS NOT NULL,
                   EXISTS (SELECT FROM workspace.managed_world w WHERE w.world_id=p.world_id),
                   EXISTS (SELECT FROM agent.conversation_erasure_file e
                           WHERE e.world_operation_id=p.operation_id), c.operation_id IS NOT NULL
            FROM unnest(%s::text[], %s::uuid[]) AS requested(world_id,operation_id)
            LEFT JOIN workspace.purge_operation p USING (world_id,operation_id)
            LEFT JOIN workspace.world_cancellation c USING (world_id,operation_id)
            WHERE (p.owner_subject=%s AND p.request->>'target_kind'='world' AND c.operation_id IS NULL)
               OR (c.owner_subject=%s AND p.operation_id IS NULL)
        """, (list(operations), list(operations.values()), actor_subject, actor_subject)).fetchall()
    for world, digest, receipt, cleaned, present, pending_files, cancelled in rows:
        if cancelled:
            result[world] = WorldPurgeStatus.NOT_STARTED
            continue
        if cleaned == present:
            continue
        if receipt is None:
            result[world] = WorldPurgeStatus.RECOVER_NATIVE
        elif canonical_sha256(receipt) != digest:
            continue
        elif not cleaned:
            receipts[world] = receipt
            result[world] = WorldPurgeStatus.FINISH_LOCAL
        elif pending_files:
            result[world] = WorldPurgeStatus.FINISH_FILES
        else:
            result[world] = WorldPurgeStatus.COMPLETE
    return result, receipts


def pending_world_deletions(actor_subject: str, allowed: frozenset[str]) -> list[dict[str, str]]:
    """Locate unfinished owner operations without recovering or dispatching them."""
    if not _validate_subject(actor_subject):
        raise ApplicationStateValidationError("Expected an authenticated owner.")
    with purge_transaction() as conn:
        rows = conn.execute("""
            SELECT p.world_id, p.operation_id
            FROM workspace.purge_operation p
            LEFT JOIN workspace.managed_world w USING (world_id)
            WHERE p.owner_subject=%s AND p.request->>'target_kind'='world'
              AND ((p.cleaned_at IS NULL AND w.owner_subject=p.owner_subject
                    AND p.world_id=ANY(%s::text[]))
                OR (p.cleaned_at IS NOT NULL AND w.world_id IS NULL
                    AND EXISTS (SELECT FROM agent.conversation_erasure_file e
                                WHERE e.world_operation_id=p.operation_id)))
            ORDER BY p.world_id
        """, (actor_subject, list(allowed))).fetchall()
    return [dict(world_id=world, operation_id=str(operation)) for world, operation in rows]
