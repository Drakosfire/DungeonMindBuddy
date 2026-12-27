"""Confirm one reviewed selection and dispatch only newly committed World claims."""

import logging
from copy import deepcopy
from dataclasses import dataclass
from functools import partial
from typing import Protocol
from uuid import UUID

from anyio import create_memory_object_stream, create_task_group, to_thread
from dungeonmind.domain.canonical import canonical_sha256

from application_state.errors import ApplicationStateConflictError
from apps.live_control_server.services.world_batch_recovery import NativeReadback, recover_world_batch
from apps.live_control_server.services.world_local_review import LocalWorldReview, local_inventory
from apps.live_control_server.services.world_purge_consent import claim_world_purge
from apps.live_control_server.services.world_purge_status import WorldPurgeStatus

_LOG = logging.getLogger(__name__)


@dataclass(frozen=True)
class ReviewedWorld:
    """Trusted server-side evidence. Never accept these fields from the browser."""

    operation_id: UUID
    local: LocalWorldReview
    native: dict
    provider: dict


class NativeDispatch(Protocol):
    def __call__(self, *, actor_subject: str, operation_id: UUID) -> object:
        """Reauthorize and commit the exact durable claim, then journal its verified receipt."""
        ...


def batch_confirmation(actor_subject: str, selection: tuple[ReviewedWorld, ...]) -> str:
    """Bind one owner decision to all eligible previews in their displayed order."""
    worlds, spaces, operations = set(), set(), set()
    items = []
    for item in selection:
        binding = item.local.binding
        world = binding.managed_world_id
        if (binding.owner_subject != actor_subject or item.provider.get("owner_id") != actor_subject
                or item.provider.get("blockers") != [] or not item.provider.get("confirmation")
                or not isinstance(item.operation_id, UUID) or item.operation_id in operations
                or world in worlds or binding.space_id in spaces):
            raise ApplicationStateConflictError("Expected distinct eligible Worlds for one owner.")
        worlds.add(world)
        spaces.add(binding.space_id)
        operations.add(item.operation_id)
        items.append(dict(world=world, name=item.local.name, counts=item.local.counts,
                          operation=str(item.operation_id), native=item.native,
                          provider=item.provider, local=local_inventory(item.local)))
    if not items:
        raise ApplicationStateConflictError("Select at least one World.")
    return canonical_sha256(dict(action="delete_worlds", owner=actor_subject, items=items))


def _claim(actor: str, item: ReviewedWorld) -> None:
    # The unique operation ID elects just one first caller. Never dispatch on
    # conflict or an ambiguous commit. Only receipt readback is safe then.
    claim_world_purge(actor_subject=actor, world_id=item.local.binding.managed_world_id,
                      operation_id=item.operation_id, expected=item.local, native_preview=item.native,
                      provider_preview=item.provider, confirmation=item.provider["confirmation"])


async def confirm_world_batch(*, actor_subject: str, selection: tuple[ReviewedWorld, ...],
                              confirmation: str, dispatch: NativeDispatch,
                              readback: NativeReadback) -> dict[str, WorldPurgeStatus]:
    """First submission only. Reconnect with recover_world_batch and the original IDs."""
    frozen = deepcopy(selection)
    if confirmation != batch_confirmation(actor_subject, frozen):
        raise ApplicationStateConflictError("Review the changed World selection before deleting.")
    operations = {item.local.binding.managed_world_id: item.operation_id for item in frozen}
    # Both phases have shared locks (draft store and native source epoch).
    # Overlap one fresh claim with one dispatch, never two of either kind.
    # The unbuffered handoff bounds how far committed claims can get ahead.
    send, receive = create_memory_object_stream[UUID](0)

    async def claim_in_order():
        async with send:
            for item in frozen:
                try:
                    await to_thread.run_sync(_claim, actor_subject, item)
                except Exception as exc:
                    _LOG.warning("World claim interrupted: %s", type(exc).__name__)
                    continue
                await send.send(item.operation_id)

    # Cancel the producer before closing a receiver it may be waiting on.
    async with receive, create_task_group() as group:
        group.start_soon(claim_in_order)
        async for operation in receive:
            try:
                await to_thread.run_sync(partial(dispatch, actor_subject=actor_subject, operation_id=operation))
            except Exception as exc:
                _LOG.warning("World dispatch interrupted: %s", type(exc).__name__)
    # Drain dispatches before exclusive catalog cleanup.
    return await recover_world_batch(actor_subject=actor_subject, operations=operations, readback=readback)


_PROVIDER_COUNTS = frozenset({
    "objects", "assertions", "evidence_refs", "source_records", "source_bytes",
    "citations", "publications", "revisions", "receipts",
})


def _counts(values: dict, keys: frozenset[str]) -> dict[str, int]:
    if not isinstance(values, dict) or values.keys() != keys or any(
        type(value) is not int or not 0 <= value <= 2**53 - 1 for value in values.values()
    ):
        raise ApplicationStateConflictError("World impact counts are unavailable.")
    return values.copy()


def provider_impact(provider: dict) -> tuple[dict[str, int], dict[str, int]]:
    return (_counts(provider.get("affected"), _PROVIDER_COUNTS),
            _counts(provider.get("protected_shared"), _PROVIDER_COUNTS))


def batch_summary(actor_subject: str, selection: tuple[ReviewedWorld, ...]) -> dict:
    """Only aggregate consent and display fields may leave the host."""
    confirmation = batch_confirmation(actor_subject, selection)
    worlds = []
    totals = {}
    for item in selection:
        local = item.local
        affected, protected = provider_impact(item.provider)
        counts = _counts(local.counts, frozenset({
            "pages", "adventures", "runbooks", "saved_versions", "sessions", "encounters",
            "loose_ends", "historical_scans", "conversations", "turns", "images", "source_artifacts",
        }))
        counts.update(affected)
        counts["saved_statblocks"] = len(local.plans)
        counts["statblock_files"] = len(local.files["files"])
        for key, count in counts.items():
            totals[key] = totals.get(key, 0) + count
            if totals[key] > 2**53 - 1:
                raise ApplicationStateConflictError("World impact totals exceed the display range.")
        # A protected dependency can be shared by multiple Worlds. Never
        # add those counts together as though they were distinct objects.
        worlds.append(dict(world_id=local.binding.managed_world_id, name=local.name,
                           operation_id=str(item.operation_id), affected=counts, protected=protected))
    return dict(confirmation=confirmation, worlds=worlds, totals=totals)
