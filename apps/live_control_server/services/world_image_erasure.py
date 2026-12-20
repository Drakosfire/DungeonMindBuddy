"""Resume hosted image removal after native proof and before final APP cleanup."""

from contextlib import nullcontext
from functools import partial
from uuid import UUID

import httpx
from anyio import from_thread, to_thread
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from application_state.engine import connect
from application_state.errors import ApplicationStateConflictError, ApplicationStateIntegrityError
from application_state.media_deletion import check_foreign_image_links
from application_state.world_catalog.purge import locked_world_review, require_world_reservation
from apps.live_control_server.services import media_storage


async def erase_world_images(*, actor_subject: str, world_id: str, operation_id: UUID,
                             client: httpx.AsyncClient | None = None) -> bool:
    """False leaves at least one public copy unresolved. Retry with the same operation."""
    transport = nullcontext(client) if client else httpx.AsyncClient(timeout=15, follow_redirects=False)
    async with transport as active:
        return await to_thread.run_sync(_drain, actor_subject, world_id, operation_id, active)


def _drain(actor: str, world: str, operation: UUID, client: httpx.AsyncClient) -> bool:
    # Session lock only across network I/O. Each owner check releases the
    # shared catalog locks before HTTP. Closing this connection unlocks on error.
    with connect() as session:
        session.autocommit = True
        if not session.execute("SELECT pg_try_advisory_lock(hashtextextended(%s,0))",
                               ("world-image-erasure:" + world,)).fetchone()[0]:
            return False
        after = None
        complete = True
        while True:
            with locked_world_review(actor_subject=actor, world_id=world) as (conn, binding):
                claim = conn.execute("""
                    SELECT request FROM workspace.purge_operation
                    WHERE operation_id=%s AND owner_subject=%s AND world_id=%s AND space_id=%s
                      AND request->>'target_kind'='world' AND receipt IS NOT NULL AND cleaned_at IS NULL
                """, (operation, actor, world, binding.space_id)).fetchone()
                if claim is None:
                    raise ApplicationStateConflictError("Expected the current World removal receipt.")
                require_world_reservation(binding, claim[0])
                # The claim excludes further asset and link writes. Scan once per attempt.
                if after is None:
                    check_foreign_image_links(conn, world)
                row = conn.cursor(row_factory=dict_row).execute("""
                    SELECT a.asset_id,a.owner_id,a.content_sha256,a.provenance_sha256,s.receipt
                    FROM media.asset a JOIN media.storage s USING (asset_id)
                    WHERE a.owner_id=%s AND s.state='ready' AND (%s::uuid IS NULL OR a.asset_id>%s)
                      AND NOT EXISTS (SELECT FROM workspace.image_erasure_ack ack
                                      WHERE ack.asset_id=a.asset_id AND ack.operation_id=%s)
                    ORDER BY a.asset_id LIMIT 1
                """, ("hosted_world:" + world, after, after, operation)).fetchone()
            if row is None:
                return complete
            after = row["asset_id"]
            try:
                from_thread.run(partial(media_storage.remove_public_copy, row, client=client))
            except (media_storage.MediaStorageUnavailable, ApplicationStateIntegrityError):
                complete = False
                continue
            # Persist each success independently. A crash before this commit
            # is recovered by the adapter's exact-object missing response.
            session.execute("SELECT workspace.ack_world_image(%s,%s,%s,%s,%s)",
                            (operation, actor, world, after, Jsonb(row["receipt"])))
