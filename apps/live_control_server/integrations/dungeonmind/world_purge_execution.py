"""First native dispatch for a newly committed World claim. No browser inputs."""

import json
from contextlib import contextmanager
from functools import partial
from uuid import UUID

from dungeonmind.domain.canonical import canonical_sha256
from dungeonmind.infrastructure.postgres import PostgresDatabase

from application_state.errors import ApplicationStateConflictError, ApplicationStateIntegrityError
from application_state.unit_of_work import checked_unit_of_work
from application_state.world_catalog.purge import (
    journal_world_binding, locked_world_review, world_request_identity,
)
from application_state.world_catalog.purge_journal import pin_receipt_sha256, store_verified_receipt
from apps.live_control_server.integrations.dungeonmind.world_purge_preview import _provider_wire
from apps.live_control_server.services.world_purge_consent import worldkeeper_preview


def dispatch_native_world(database: PostgresDatabase, *, actor_subject: str, operation_id: UUID) -> None:
    """Only the caller elected by claim_world_purge may invoke this once. Retry via readback."""
    from dungeonmind.contracts.vnext.deletion import DeletionRequest, DeletionScope
    from dungeonmind.infrastructure.postgres.vnext_deletion import PostgresDeletionAuthority
    from worldkeeper import OwnerScopedPurgeCoordinator
    from worldkeeper.integrations.dungeonmind import DungeonMindPurgeAuthority

    with checked_unit_of_work() as conn:
        row = conn.execute("""
            SELECT request, native_preview, owner_preview, confirmation,
                   request_sha256, preview_sha256, purge_id
            FROM workspace.purge_operation
            WHERE operation_id=%s AND owner_subject=%s AND request->>'target_kind'='world'
              AND acknowledgement_sha256 IS NULL AND receipt IS NULL AND cleaned_at IS NULL
        """, (operation_id, actor_subject)).fetchone()
    if row is None:
        raise ApplicationStateConflictError("Expected a newly confirmed World operation.")
    request, native, inventory, consent, digest, version, purge_id = row
    intent = DeletionRequest.model_validate(request)
    binding = journal_world_binding(inventory["statblock_files"]["binding"], request)
    owner = worldkeeper_preview(inventory, intent.inventory_sha256)
    wire = _provider_wire()
    preview = wire.validate_json(json.dumps(owner), strict=True)
    if (intent.wire() != request or canonical_sha256(request) != digest
            or intent.operation_id != str(operation_id) or intent.owner_subject != actor_subject
            or wire.dump_python(preview, mode="json") != owner
            or preview.owner_id != actor_subject or preview.purge_id != purge_id
            or preview.authority_version != version
            or consent != {"confirmed_by": actor_subject, "confirmation": preview.confirmation}):
        raise ApplicationStateIntegrityError("Stored World deletion consent is inconsistent.")

    scope = dict(world_request_identity(binding), actor_subject=actor_subject, inventory_sha256=intent.inventory_sha256,
                 fenced_request_sha256=digest, confirmed_purge_id=purge_id, confirmed_preview_sha256=version)

    @contextmanager
    def guard(candidate, action):
        if candidate != intent or action not in ("confirm", "receipt"):
            raise ApplicationStateIntegrityError("World operation changed.")
        if action == "receipt":
            yield DeletionScope(**scope, exclusive=False, mode="recovery")
            return
        # The journal is immutable except for progress. Recheck ownership and
        # lock progress through the native transaction, then release both locks
        # before WorldKeeper independently pins the acknowledgement.
        with locked_world_review(actor_subject=actor_subject, world_id=intent.managed_world_id) as (conn, current):
            if current != binding or conn.execute("""
                SELECT FROM workspace.purge_operation
                WHERE operation_id=%s AND owner_subject=%s AND world_id=%s AND space_id=%s
                  AND request_sha256=%s AND preview_sha256=%s AND purge_id=%s
                  AND acknowledgement_sha256 IS NULL AND receipt IS NULL AND cleaned_at IS NULL
                FOR UPDATE NOWAIT
            """, (operation_id, actor_subject, current.managed_world_id, current.space_id,
                  digest, version, purge_id)).fetchone() is None:
                raise ApplicationStateConflictError("World claim is no longer available for first dispatch.")
            yield DeletionScope(**scope, exclusive=True, mode="active")

    adapter = DungeonMindPurgeAuthority(
        authority=PostgresDeletionAuthority(database, guard=guard),
        actor_subject=actor_subject, request=request, native_preview=native,
        pin_receipt_sha256=partial(pin_receipt_sha256, actor_subject=actor_subject, operation_id=operation_id),
    )
    OwnerScopedPurgeCoordinator(adapter).commit_purge(preview, preview.confirmation, actor_subject)
    store_verified_receipt(actor_subject=actor_subject, operation_id=operation_id,
                           purge_id=purge_id, receipt=adapter.native_receipt)
