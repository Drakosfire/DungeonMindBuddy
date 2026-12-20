"""Persist trusted provider previews with local evidence. Never dispatch a purge here."""

from uuid import UUID

from dungeonmind.domain.canonical import canonical_sha256
from psycopg.types.json import Jsonb

from application_state.errors import ApplicationStateConflictError, ApplicationStateIntegrityError
from application_state.world_catalog.purge import ProvisioningReservation, world_request_identity
from apps.live_control_server.services.world_local_review import LocalWorldReview, confirm_local_world


def worldkeeper_preview(owner_preview: dict, inventory_sha256: str) -> dict:
    """Return only WorldKeeper's original wire object for strict recovery validation."""
    local = owner_preview.copy()
    provider = local.pop("worldkeeper", None)
    if not isinstance(provider, dict) or not provider or canonical_sha256(local) != inventory_sha256:
        raise ApplicationStateIntegrityError("World removal inventory does not match the native request.")
    return provider


def validate_world_preview(*, actor_subject: str, operation_id: UUID, expected: LocalWorldReview,
                           native_preview: dict, provider_preview: dict, confirmation: str,
                           local: dict) -> tuple[dict, str]:
    """Match provider evidence to the same owner, operation and local snapshot."""
    binding = expected.binding
    target = {"space_id": binding.space_id}
    if isinstance(binding, ProvisioningReservation):
        target["absent_provisioning_id"] = binding.provisioning_id
    native = native_preview.copy()
    version = native.pop("preview_sha256", None)
    request = native.get("request")
    if (not isinstance(request, dict) or native.get("schema_version") != "dm_deletion_preview_v1"
            or version != canonical_sha256(native) or provider_preview.get("authority_version") != version
            or provider_preview.get("owner_id") != actor_subject
            or provider_preview.get("target") != target
            or provider_preview.get("blockers") != [] or not confirmation
            or provider_preview.get("confirmation") != confirmation):
        raise ApplicationStateConflictError("Expected an eligible World preview and exact confirmation.")
    intent = dict(world_request_identity(binding), operation_id=str(operation_id), target_kind="world",
                  target_id=binding.space_id, inventory_sha256=canonical_sha256(local))
    if not isinstance(binding, ProvisioningReservation):
        head = request.get("expected_revision_id")
        if not isinstance(head, str) or not head.strip():
            raise ApplicationStateConflictError("Expected a reviewed native World revision.")
        intent["expected_revision_id"] = head
    if canonical_sha256(intent) != canonical_sha256(request):
        raise ApplicationStateConflictError("Native request no longer matches the reviewed World.")
    return intent, version


def claim_world_purge(*, actor_subject: str, world_id: str, operation_id: UUID,
                      expected: LocalWorldReview, native_preview: dict, provider_preview: dict,
                      confirmation: str) -> None:
    """Host only. Both wire previews must come from the trusted provider adapter.

    The caller authenticates the actor and validates the provider models. Only
    the confirmation string comes from the owner's response. Recheck local
    inventory and commit its reservations before the native operation starts.
    """
    with confirm_local_world(actor_subject=actor_subject, world_id=world_id, expected=expected) as (conn, local):
        intent, version = validate_world_preview(
            actor_subject=actor_subject, operation_id=operation_id, expected=expected,
            native_preview=native_preview, provider_preview=provider_preview,
            confirmation=confirmation, local=local,
        )
        # confirm_local_world holds the managed World lock until commit.
        # Recovery holds that same lock while expiring an unclaimed operation.
        if conn.execute("""
            SELECT 1 FROM workspace.expired_world_review WHERE world_id=%s AND operation_id=%s
        """, (world_id, operation_id)).fetchone():
            raise ApplicationStateConflictError("World review expired. Review deletion again.")
        inserted = conn.execute("""
            INSERT INTO workspace.purge_operation
                (operation_id,owner_subject,world_id,space_id,request,native_preview,owner_preview,
                 confirmation,request_sha256,preview_sha256,purge_id)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT DO NOTHING RETURNING operation_id
        """, (operation_id, actor_subject, world_id, expected.binding.space_id, Jsonb(intent),
              Jsonb(native_preview), Jsonb(dict(local, worldkeeper=provider_preview)),
              Jsonb(dict(confirmed_by=actor_subject, confirmation=confirmation)),
              canonical_sha256(intent), version, provider_preview["purge_id"])).fetchone()
        if not inserted:
            raise ApplicationStateConflictError("World deletion already claimed. Check the original operation.")
