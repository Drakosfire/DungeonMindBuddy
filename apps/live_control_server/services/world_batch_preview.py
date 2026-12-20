"""Read-only preparation of an ordered, owner-scoped World deletion selection."""

from dataclasses import dataclass
import logging
from typing import Protocol
from uuid import UUID, uuid4

from application_state.errors import ApplicationStateConflictError, ApplicationStateValidationError
from apps.live_control_server.services.world_batch_confirmation import ReviewedWorld, batch_summary, provider_impact
from apps.live_control_server.services.world_local_review import LocalWorldReview, local_inventory, ordered_world_reads, review_local_selection
from apps.live_control_server.services.world_purge_consent import validate_world_preview


class NativePreview(Protocol):
    def __call__(self, *, actor_subject: str, operation_id: UUID,
                 local: LocalWorldReview) -> tuple[dict, dict] | None:
        """Concurrent per World. Return native and WorldKeeper JSON, or None when blocked."""
        ...


@dataclass(frozen=True)
class WorldBatchPreview:
    """Keep eligible evidence server-side. Expose only display() to the owner."""

    owner: str
    eligible: tuple[ReviewedWorld, ...]
    unavailable: tuple[str, ...]

    def display(self, actor_subject: str) -> dict:
        if actor_subject != self.owner:
            raise ApplicationStateConflictError("World selection belongs to another owner.")
        summary = batch_summary(actor_subject, self.eligible) if self.eligible else None
        return {"eligible": summary, "unavailable": list(self.unavailable)}


def preview_world_batch(*, actor_subject: str, world_ids: list[str], allowed: frozenset[str],
                        preview: NativePreview, operations: dict[str, UUID] | None = None) -> WorldBatchPreview:
    """Release local inventory locks before the provider rechecks each binding."""
    if (not isinstance(world_ids, list) or not world_ids
            or any(not isinstance(key, str) or not key or key.strip() != key or "\x00" in key
                             for key in world_ids) or len(set(world_ids)) != len(world_ids)):
        raise ApplicationStateValidationError("Expected distinct exact World IDs.")
    requested = tuple(world_ids)
    local = review_local_selection(actor_subject=actor_subject,
                                   authorized=tuple(key for key in requested if key in allowed))

    def read(key: str) -> ReviewedWorld | None:
        item = local[key]
        operation = operations[key] if operations is not None else uuid4()
        try:
            result = preview(actor_subject=actor_subject, operation_id=operation, local=item)
            if result is not None:
                native, provider = result
                provider_impact(provider)
                validate_world_preview(
                    actor_subject=actor_subject, operation_id=operation, expected=item,
                    native_preview=native, provider_preview=provider, confirmation=provider.get("confirmation"),
                    local=local_inventory(item),
                )
                return ReviewedWorld(operation, item, native, provider)
        except Exception as exc:
            logging.getLogger(__name__).warning("World preview unavailable: %s", type(exc).__name__)
        return None

    items = ordered_world_reads(read, local)
    eligible = tuple(item for item in items if item is not None)
    accepted = {item.local.binding.managed_world_id for item in eligible}
    return WorldBatchPreview(actor_subject, eligible, tuple(key for key in requested if key not in accepted))
