"""Read-only native World impact for the owner-scoped Library review."""

from contextlib import contextmanager
from functools import cache
from uuid import UUID

from dungeonmind.domain.canonical import canonical_sha256
from dungeonmind.infrastructure.postgres import PostgresDatabase, PostgresNativeSourceEvidenceRepository
from pydantic import TypeAdapter

from application_state.errors import ApplicationStateIntegrityError
from application_state.world_catalog.purge import ProvisioningReservation, PurgeBinding, locked_world_review
from apps.live_control_server.services.world_local_review import LocalWorldReview, local_inventory


@cache
def _provider_wire():
    from worldkeeper import PurgePreview

    return TypeAdapter(PurgePreview)


def preview_native_world(database: PostgresDatabase, *, actor_subject: str, operation_id: UUID,
                         local: LocalWorldReview[PurgeBinding | ProvisioningReservation]) -> tuple[dict, dict] | None:
    """Reopen the exact owner binding before looking up a head. Never initialize a space."""
    # Only the isolated provider lane has the paired readers until #6844 is released.
    from dungeonmind.contracts.vnext.deletion import DeletionRequest, DeletionScope
    from dungeonmind.infrastructure.postgres.vnext_deletion import PostgresDeletionAuthority
    from worldkeeper import OwnerScopedPurgeCoordinator, PurgePreviewRequest, WorldPurgeTarget
    from worldkeeper.integrations.dungeonmind import DungeonMindPurgeAuthority

    world = local.binding.managed_world_id
    with locked_world_review(actor_subject=actor_subject, world_id=world) as (conn, binding):
        reserved = isinstance(binding, ProvisioningReservation)
        space = binding.reserved_space_id if reserved else binding.space_id
        if binding != local.binding or conn.execute("""
            SELECT FROM workspace.purge_operation
            WHERE (world_id=%s OR space_id=%s) AND (cleaned_at IS NULL OR request->>'target_kind'='world')
            UNION ALL SELECT FROM workspace.expired_world_review WHERE world_id=%s AND operation_id=%s
            LIMIT 1
        """, (world, space, world, operation_id)).fetchone() is not None:
            return None
        # Sequential transactions on one read-only connection. Core rechecks
        # the selected head in its own repeatable-read inventory snapshot.
        with database.read_scope() as reads:
            identity = dict(owner_subject=binding.owner_subject, managed_world_id=world, space_id=space,
                            catalog_revision=binding.catalog_revision, binding_version=binding.binding_version,
                            inventory_sha256=canonical_sha256(local_inventory(local)))
            if reserved:
                from worldkeeper import ReservedWorldPurgeTarget

                # Only Core can prove absence. Never turn a discovered head into deletion authority.
                identity["absent_provisioning_id"] = binding.provisioning_id
                target = ReservedWorldPurgeTarget(space, binding.provisioning_id)
                revision = {}
            else:
                head = PostgresNativeSourceEvidenceRepository(reads).get_head(space)
                if head is None:
                    return None
                target = WorldPurgeTarget(space)
                revision = {"expected_revision_id": head.head_revision_id}
            intent = DeletionRequest(**identity, operation_id=str(operation_id), target_kind="world",
                                     target_id=space, **revision)

            @contextmanager
            def guard(candidate, action):
                if candidate != intent or action != "preview":
                    raise ApplicationStateIntegrityError("World preview scope changed.")
                yield DeletionScope(**identity, actor_subject=actor_subject, exclusive=True, mode="active")

            adapter = DungeonMindPurgeAuthority(
                authority=PostgresDeletionAuthority(reads, guard=guard),
                actor_subject=actor_subject, request=intent.wire(),
            )
            preview = OwnerScopedPurgeCoordinator(adapter).preview_purge(
                PurgePreviewRequest(actor_subject, target))
            native = adapter.native_preview
            if not preview.eligible or native is None:
                return None
            return native, _provider_wire().dump_python(preview, mode="json")
