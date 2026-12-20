"""Recover a World's local removal after native receipt verification."""

from functools import partial
from uuid import UUID

from anyio import to_thread
from psycopg.types.json import Jsonb

from application_state.errors import ApplicationStateConflictError
from application_state.world_catalog.purge_transactions import purge_transaction
from application_state.world_catalog.purge import _lock_review_binding, journal_world_binding
from application_state.world_catalog.purge_saved_work import finish_world_cleanup
from apps.live_control_server.services.conversation_erasure import finish_world_conversation_erasure
from apps.live_control_server.services.world_image_erasure import erase_world_images
from apps.live_control_server.services.world_statblock_erasure import (
    erase_world_provider_statblocks, erase_world_statblock_files,
)


def _remaining(actor_subject: str, world_id: str, operation_id: UUID, verified_receipt: dict):
    # Recover the original binding from the journal even after catalog removal.
    with purge_transaction() as conn:
        row = conn.execute("""
            SELECT p.request, p.owner_preview #> '{statblock_files,binding}', p.cleaned_at IS NOT NULL,
                   EXISTS (SELECT FROM mechanics_revision.purge s WHERE s.world_operation_id=p.operation_id
                           AND NOT s.provider_confirmed),
                   EXISTS (SELECT FROM media.asset a JOIN media.storage s USING (asset_id)
                           WHERE a.owner_id='hosted_world:' || p.world_id AND s.state='ready'
                             AND NOT EXISTS (SELECT FROM workspace.image_erasure_ack k
                                             WHERE k.operation_id=p.operation_id AND k.asset_id=a.asset_id))
            FROM workspace.purge_operation p
            WHERE p.operation_id=%s AND p.owner_subject=%s AND p.world_id=%s
              AND p.request->>'target_kind'='world' AND p.receipt=%s
              AND p.owner_preview #>> '{statblock_files,binding,owner_subject}'=p.owner_subject
              AND p.owner_preview #>> '{statblock_files,binding,managed_world_id}'=p.world_id
              AND p.owner_preview #>> '{statblock_files,binding,space_id}'=p.space_id
        """, (operation_id, actor_subject, world_id, Jsonb(verified_receipt))).fetchone()
        if row is None:
            raise ApplicationStateConflictError("Expected the verified World removal receipt and binding.")
        binding = journal_world_binding(row[1], row[0])
        if not row[2] and _lock_review_binding(conn, actor_subject, world_id) != binding:
            raise ApplicationStateConflictError("World binding changed before cleanup.")
        return binding, *row[2:]


async def finish_local_world(*, actor_subject: str, world_id: str, operation_id: UUID,
                             verified_receipt: dict) -> bool:
    """The caller verifies native proof first. Retry false results with the original operation."""
    scope = dict(actor_subject=actor_subject, world_id=world_id, operation_id=operation_id)
    verified = dict(scope, verified_receipt=verified_receipt)
    binding, committed, mechanics, images = await to_thread.run_sync(partial(_remaining, **verified))
    if not committed:
        providers_done = True
        if mechanics:
            providers_done = await to_thread.run_sync(partial(erase_world_provider_statblocks, **verified))
        if images and not await erase_world_images(**scope):
            return False
        if not providers_done:
            return False
        await to_thread.run_sync(partial(erase_world_statblock_files, **verified))
    # A replay checks the catalog really disappeared before reporting success.
    await to_thread.run_sync(finish_world_cleanup, binding, operation_id, verified_receipt)
    return await to_thread.run_sync(partial(finish_world_conversation_erasure, **scope))
