"""Resume previously confirmed operations without issuing new native deletes."""

import logging
from functools import partial
from typing import Protocol
from uuid import UUID

from anyio import create_task_group, to_thread

from application_state.world_catalog.purge import locked_purge_binding
from apps.live_control_server.services.conversation_erasure import finish_world_conversation_erasure
from apps.live_control_server.services.world_local_cleanup import finish_local_world
from apps.live_control_server.services.world_purge_status import WorldPurgeStatus as Status, _snapshot

_LOG = logging.getLogger(__name__)


class NativeReadback(Protocol):
    def __call__(self, *, actor_subject: str, operation_id: UUID) -> object:
        """Verify and journal the original native receipt, without dispatch."""
        ...


def _expire_unclaimed(actor: str, world: str, operation: UUID, reviewed_revision: int) -> Status:
    """Invalidate a late first submission under the same parent lock as claim_world_purge."""
    with locked_purge_binding(actor_subject=actor, world_id=world) as (conn, binding):
        # Re-read after taking the lock. A claim may have committed since _snapshot.
        # A different pending operation also requires its own receipt path.
        if reviewed_revision > binding.catalog_revision or conn.execute("""
            SELECT FROM workspace.purge_operation
            WHERE (owner_subject=%s AND operation_id=%s)
               OR ((world_id=%s OR space_id=%s) AND (cleaned_at IS NULL OR request->>'target_kind'='world'))
            LIMIT 1
        """, (actor, operation, world, binding.space_id)).fetchone() is not None:
            return Status.UNAVAILABLE
        # The aggregate digest includes the binding and confirm_local_world
        # compares it again while holding this lock. A higher revision already
        # invalidates this consent, including after a lost recovery response.
        if reviewed_revision == binding.catalog_revision:
            if conn.execute("""
                UPDATE workspace.managed_world SET revision=revision+1
                WHERE world_id=%s AND owner_subject=%s AND revision=%s
            """, (world, actor, reviewed_revision)).rowcount != 1:
                return Status.UNAVAILABLE
    return Status.NOT_STARTED


async def recover_world_batch(*, actor_subject: str, operations: dict[str, UUID],
                              readback: NativeReadback, allowed: frozenset[str] | None = None,
                              reviewed: dict[str, int] | None = None) -> dict[str, Status]:
    """Retry the frozen owner selection. Always derive outcomes from durable state."""
    if isinstance(operations, dict):
        operations = operations.copy()
    states, receipts = await to_thread.run_sync(_snapshot, actor_subject, operations)
    # Catalog removal revokes dynamic grants. Only terminal journal and
    # evidence checks may survive loss of the live World admission.
    if allowed is not None:
        for key, state in states.items():
            if key not in allowed and state not in (Status.FINISH_FILES, Status.COMPLETE):
                states[key] = Status.UNAVAILABLE
            elif key in allowed and state == Status.UNAVAILABLE and reviewed and key in reviewed:
                try:
                    states[key] = await to_thread.run_sync(
                        _expire_unclaimed, actor_subject, key, operations[key], reviewed[key])
                except Exception as exc:
                    _LOG.warning("Unclaimed World review could not be expired: %s", type(exc).__name__)
    pending = {key: operations[key] for key, state in states.items() if state == Status.RECOVER_NATIVE}
    if pending:
        queue = iter(pending.values())

        async def worker():
            for operation in queue:
                try:
                    await to_thread.run_sync(partial(readback, actor_subject=actor_subject,
                                                     operation_id=operation))
                except Exception as exc:
                    # A lost response can follow a committed receipt. Never
                    # expose provider messages or retry the destructive call.
                    _LOG.warning("World receipt readback interrupted: %s", type(exc).__name__)

        async with create_task_group() as group:
            for _ in range(min(3, len(pending))):
                group.start_soon(worker)
        refreshed, recovered = await to_thread.run_sync(_snapshot, actor_subject, pending)
        states.update(refreshed)
        receipts.update(recovered)

    # Local operations share catalog write locks and the draft index.
    attempted = {}
    for world, state in states.items():
        if state not in (Status.FINISH_LOCAL, Status.FINISH_FILES):
            continue
        attempted[world] = operations[world]
        scope = dict(actor_subject=actor_subject, world_id=world, operation_id=operations[world])
        try:
            if state == Status.FINISH_FILES:
                await to_thread.run_sync(partial(finish_world_conversation_erasure, **scope))
            else:
                await finish_local_world(**scope, verified_receipt=receipts[world])
        except Exception as exc:
            _LOG.warning("World cleanup interrupted: %s", type(exc).__name__)
    if attempted:
        states.update((await to_thread.run_sync(_snapshot, actor_subject, attempted))[0])
    return states
