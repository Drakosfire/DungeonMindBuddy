"""Bind owner-scoped World content and statblock files to one local review."""

from collections.abc import Callable, Collection
from concurrent.futures import ThreadPoolExecutor, wait
from contextlib import contextmanager
from contextvars import copy_context
from dataclasses import dataclass

from application_state.errors import ApplicationStateConflictError
from application_state.mechanics_revisions.purge import world_statblock_manifest
from application_state.world_catalog.purge import (
    ProvisioningReservation, PurgeBinding, locked_purge_binding, locked_world_review,
)
from application_state.world_catalog.purge_content import lock_world_confirmation, review_world_content
from apps.live_control_server.config import artifact_data_root
from apps.live_control_server.services.statblock_saved_revision import StatblockPurgePreflight
from apps.live_control_server.services.world_statblock_erasure import statblock_manifest
from apps.live_control_server.services.world_statblock_inventory import (
    WorldStatblockInventory, confirm_world_statblocks, locked_statblock_review, plan_world_statblocks,
    provider_targets, review_world_statblocks,
)


@dataclass(frozen=True)
class LocalWorldReview[T: PurgeBinding | ProvisioningReservation = PurgeBinding]:
    binding: T
    content_stamp: str
    name: str
    counts: dict[str, int]
    plans: tuple[StatblockPurgePreflight, ...]
    files: dict


def review_local_world(*, actor_subject: str, world_id: str) -> LocalWorldReview[PurgeBinding | ProvisioningReservation]:
    """Host-only evidence. Native proof and other external stores remain separate."""
    with locked_world_review(actor_subject=actor_subject, world_id=world_id) as (conn, binding):
        with locked_statblock_review(artifact_data_root(), world_id) as review:
            return _local_review(conn, binding, review)


def _local_review[T: PurgeBinding | ProvisioningReservation](
    conn, binding: T, review: WorldStatblockInventory,
) -> LocalWorldReview[T]:
    plans = plan_world_statblocks(conn, review)
    targets = provider_targets(plans)
    content = review_world_content(conn, binding, reviewed_statblocks=targets)
    return LocalWorldReview(binding, content.stamp, content.name, content.counts, plans,
                            statblock_manifest(binding, review, targets))


# Share the ceiling across batches. Single-World requests already run on a worker.
_review_pool = ThreadPoolExecutor(max_workers=3, thread_name_prefix="world-review")


def ordered_world_reads[T](read: Callable[[str], T], keys: Collection[str]) -> list[T]:
    if len(keys) < 2:
        return [read(key) for key in keys]
    pending = [_review_pool.submit(copy_context().run, read, key) for key in keys]
    try:
        return [task.result() for task in pending]
    except BaseException:
        for task in pending:
            task.cancel()
        wait(pending)
        raise


def review_local_selection(*, actor_subject: str, authorized: tuple[str, ...]) -> dict[str, LocalWorldReview]:
    """Scan hosted candidates once. Reauthorize each before returning private evidence."""
    from application_state.errors import ApplicationStateError

    if not authorized:
        return {}
    reviews = review_world_statblocks(artifact_data_root(), set(authorized))

    def read(world):
        try:
            with locked_purge_binding(actor_subject=actor_subject, world_id=world) as (conn, binding):
                return _local_review(conn, binding, reviews[world])
        except ApplicationStateError:
            return None

    items = ordered_world_reads(read, authorized)
    return {world: item for world, item in zip(authorized, items, strict=True) if item is not None}


@contextmanager
def confirm_local_world(*, actor_subject: str, world_id: str, expected: LocalWorldReview):
    """Insert the World journal on the yielded transaction before releasing the store lock."""
    if (actor_subject, world_id) != (expected.binding.owner_subject, expected.binding.managed_world_id):
        raise ApplicationStateConflictError("World review belongs to another owner or World.")
    with locked_statblock_review(artifact_data_root(), world_id) as review:
        with locked_purge_binding(actor_subject=actor_subject, world_id=world_id) as (conn, binding):
            if binding != expected.binding:
                raise ApplicationStateConflictError("World binding changed. Review deletion again.")
            lock_world_confirmation(conn, binding)
            targets = confirm_world_statblocks(conn, review, expected.plans)
            files = statblock_manifest(binding, review, targets)
            content = review_world_content(conn, binding, reviewed_statblocks=targets)
            if (files != expected.files or content.stamp != expected.content_stamp
                    or content.name != expected.name or content.counts != expected.counts):
                raise ApplicationStateConflictError("World contents changed. Review deletion again.")
            yield conn, _inventory(content.stamp, files, world_id, targets)


def local_inventory(review: LocalWorldReview[PurgeBinding | ProvisioningReservation]) -> dict:
    """Bind exactly the replayable local evidence into the native request digest."""
    return _inventory(review.content_stamp, review.files, review.binding.managed_world_id,
                      provider_targets(review.plans))


def _inventory(stamp, files, world_id, targets):
    return dict(content_stamp=stamp, statblock_files=files,
                statblock_targets=world_statblock_manifest(world_id, targets))
