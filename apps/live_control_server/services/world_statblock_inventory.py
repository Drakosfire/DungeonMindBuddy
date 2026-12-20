"""Bind World draft review to the job files retained for each selected draft."""

import fcntl
import stat
from contextlib import ExitStack, contextmanager, nullcontext
from dataclasses import dataclass, replace
from hashlib import sha256
from pathlib import Path

from apps.live_control_server.services import (
    statblock_acceptance_reconciliation as acceptance,
    statblock_candidate_cache as cache,
    statblock_generation_reconciliation as generation,
    statblock_revise_reconciliation as revision,
)
from apps.live_control_server.services.statblock_saved_revision import matches_origin
from application_state.errors import ApplicationStateConflictError, ApplicationStateIntegrityError
from apps.live_control_server.services.world_draft_inventory import WorldDraftInventory, locked_draft_batch, review_draft_batch


@dataclass(frozen=True)
class JobFile:
    draft_id: str
    journal: str
    filename: str
    sha256: str
    state: str
    candidate_id: str | None
    request_id: str | None
    verified_acceptance_id: str | None = None
    accepted_statblock_id: str | None = None


@dataclass(frozen=True)
class CandidateFile:
    candidate_id: str
    sha256: str


@dataclass(frozen=True)
class WorldStatblockInventory:
    drafts: WorldDraftInventory
    jobs: tuple[JobFile, ...]
    blockers: tuple[str, ...]
    candidates: tuple[CandidateFile, ...] = ()


def _regular(path: Path) -> bool:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError("Unsafe journal file")
    return True


def _present(directory: Path, lock: Path) -> bool:
    if directory.parent.is_symlink() or directory.is_symlink():
        raise ValueError("Linked journal directory")
    try:
        mode = directory.stat().st_mode
    except FileNotFoundError:
        return False
    if not stat.S_ISDIR(mode):
        raise ValueError("Invalid journal directory")
    _regular(lock)
    return True


def _files(directory: Path, lock_name: str | None) -> dict[str, str]:
    result = {}
    for path in directory.iterdir():
        if not _regular(path):
            raise ValueError("Missing journal file")
        if path.name != lock_name:
            if path.suffix != ".json":
                raise ValueError("Unexpected journal file")
            result[path.name] = sha256(path.read_bytes()).hexdigest()
    return result


class _JournalLocks(ExitStack):
    """Cleanup already holds the draft store. Never wait in reverse lock order."""

    def __init__(self):
        super().__init__()
        self.held = set()

    def pin(self, path: Path):
        if path not in self.held:
            handle = self.enter_context(path.open("a+"))
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise ApplicationStateConflictError("Statblock jobs are busy. Retry cleanup.") from exc
            self.held.add(path)
        return nullcontext()


def _jobs(
    root: Path, draft_id: str, world: str | None, accepted, locks: _JournalLocks | None,
) -> tuple[JobFile, ...]:
    jobs = []
    directory = acceptance.acceptance_root(root) / draft_id
    path = directory / acceptance.LOCK_NAME
    if _present(directory, path):
        with locks.pin(path) if locks else acceptance._draft_acceptance_lock(root, draft_id):
            files = _files(directory, acceptance.LOCK_NAME)
            for record in acceptance._list_operations_unlocked(root, draft_id=draft_id):
                name = record.operation_id + ".json"
                reference = acceptance._pdf_reference(record.request_body)
                if world is not None and reference is not None and reference[0] != world:
                    raise ValueError("Other World owns PDF review")
                if world is not None and record.locator is not None and (
                    accepted is None or record.locator.statblock_id != accepted.statblock_id
                ):
                    raise ValueError("Unmatched mechanics")
                jobs.append(JobFile(draft_id, "acceptance", name, files.pop(name),
                                    record.authority_state, record.source_candidate_id, None,
                                    record.operation_id if accepted and matches_origin(record, accepted) else None,
                                    record.locator.statblock_id if record.locator else None))
            if files:
                raise ValueError("Unverified acceptance files")

    directory = revision.revise_root(root) / draft_id
    path = directory / revision.LOCK_NAME
    if _present(directory, path):
        with locks.pin(path) if locks else revision._draft_revise_lock(root, draft_id):
            files = _files(directory, revision.LOCK_NAME)
            for record in revision._list_operations_unlocked(root, draft_id=draft_id):
                name = record.request_id + ".json"
                jobs.append(JobFile(draft_id, "revision", name, files.pop(name), record.status,
                                    record.candidate_id, record.request_id))
            if files:
                raise ValueError("Unverified revision files")

    directory = generation.reconciliation_root(root) / draft_id
    path = directory.parent / generation.LOCK_NAME
    if _present(directory, path):
        with locks.pin(path) if locks else generation._reconciliation_lock(root):
            files = _files(directory, None)
            for entry in generation._list_draft_entries_unlocked(root, draft_id=draft_id):
                name = f"v{entry.draft_version}__{entry.request_id}.json"
                state = entry.outcome if isinstance(entry, generation.GenerationTombstoneV1) else entry.status
                jobs.append(JobFile(draft_id, "generation", name, files.pop(name), state,
                                    entry.candidate_id, entry.request_id))
            if files:
                raise ValueError("Unverified generation files")
    return tuple(jobs)


def review_world_statblocks(root: Path, world_ids: set[str]) -> dict[str, WorldStatblockInventory]:
    """Review selected draft histories. Repeat under World admission before confirmation."""
    return _review(root, *review_draft_batch(root, world_ids), locks=None)


@contextmanager
def locked_statblock_review(root: Path, world: str, *, removed_index: frozenset[str] = frozenset()):
    """Hold current drafts, cache publication and retained journals through unlink."""
    with locked_draft_batch(root, {world}, removed_index=removed_index) as batch, _JournalLocks() as locks:
        yield _review(root, *batch, locks=locks)[world]


def _review(root, batch, uses, locks):
    result = {}
    uncertain = False
    for world, drafts in batch.items():
        jobs = []
        blockers = set(drafts.blockers)
        for draft in drafts.files:
            try:
                jobs.extend(_jobs(root, draft.draft_id, world, draft.accepted, locks))
            except (OSError, ValueError, TypeError, KeyError, ApplicationStateIntegrityError):
                uncertain = True
                blockers.add("Verify the statblock job history before deletion.")
        if any(job.state not in {"terminal_failure", "terminal_expired", "reconciled"} for job in jobs):
            blockers.add("Resolve unfinished statblock jobs before deletion.")
        result[world] = WorldStatblockInventory(drafts, tuple(jobs), tuple(sorted(blockers)))
    _review_candidates(root, result, uses, uncertain, locks)
    return result


def _other_jobs(root: Path, selected: set[str], locks: _JournalLocks | None):
    # A removed draft can leave a journal behind. Its references still count.
    keys = set()
    for base in (acceptance.acceptance_root(root), revision.revise_root(root), generation.reconciliation_root(root)):
        if base.is_symlink():
            raise ValueError("Linked journal store")
        try:
            paths = list(base.iterdir())
        except FileNotFoundError:
            continue
        for path in paths:
            if base == generation.reconciliation_root(root) and path.name == generation.LOCK_NAME:
                _regular(path)
                continue
            if path.is_symlink() or not path.is_dir() or acceptance.require_draft_id(path.name) != path.name:
                raise ValueError("Unverified journal directory")
            if path.name not in selected:
                keys.add(path.name)
    for key in keys:
        yield from _jobs(root, key, None, None, locks)


def _review_candidates(
    root: Path, batch: dict[str, WorldStatblockInventory], uses: dict[str, set[str]], uncertain: bool,
    locks: _JournalLocks | None,
) -> None:
    requests = {}
    selected = set()
    owners = {}
    for world, review in batch.items():
        requests[world] = {}
        owners[world] = {draft.draft_id for draft in review.drafts.files}
        selected.update(owners[world])
        for draft in review.drafts.files:
            for candidate, request in draft.candidates:
                requests[world].setdefault(candidate, set()).add(request)
        for job in review.jobs:
            if job.candidate_id:
                uses.setdefault(job.candidate_id, set()).add(job.draft_id)
                if job.request_id:
                    requests[world].setdefault(job.candidate_id, set()).add(job.request_id)
    foreign_mechanics = set()

    def scan_other_jobs():
        nonlocal uncertain
        try:
            for job in _other_jobs(root, selected, locks):
                if job.candidate_id:
                    uses.setdefault(job.candidate_id, set()).add(job.draft_id)
                if job.accepted_statblock_id:
                    foreign_mechanics.add(job.accepted_statblock_id)
        except (OSError, ValueError, TypeError, KeyError, ApplicationStateIntegrityError):
            uncertain = True

    saved = {world: {item.statblock_id for item in review.drafts.files if item.accepted}
             for world, review in batch.items()}
    scanned = any(saved.values())
    if scanned:
        scan_other_jobs()
    directory = cache.candidate_cache_root(root)
    for world, targets in requests.items():
        review = batch[world]
        files = []
        blockers = set(review.blockers)
        if saved[world] and (uncertain or saved[world] & foreign_mechanics):
            blockers.add("Verify competing statblock acceptance records before deletion.")
        for key, expected in sorted(targets.items()):
            try:
                if directory.is_symlink() or cache.validate_candidate_id(key) != key:
                    raise ValueError("Unsafe candidate path")
                path = directory / (key + ".json")
                if not _regular(path):
                    continue
                if not scanned:
                    scan_other_jobs()
                    scanned = True
                if uncertain or uses[key] - owners[world]:
                    blockers.add("Verify shared candidate references before deletion.")
                    continue
                payload, data = cache.read_candidate_snapshot(root, key)
                receipt = payload.generation_receipt
                if receipt is None or expected != {receipt.request_id}:
                    raise ValueError("Candidate origin changed")
                files.append(CandidateFile(key, sha256(data).hexdigest()))
            except (OSError, ValueError, TypeError):
                blockers.add("Verify the saved candidate file before deletion.")
        batch[world] = replace(review, candidates=tuple(files), blockers=tuple(sorted(blockers)))


def plan_world_statblocks(conn, review: WorldStatblockInventory):
    """Resolve each saved provider target from the same draft and acceptance scan."""
    from uuid import UUID

    from application_state.mechanics_revisions.service import world_purge_history
    from application_state.world_mechanics.types import MechanicsLocator
    from apps.live_control_server.services.statblock_saved_revision import verified_purge_plan

    if review.blockers or review.drafts.blockers:
        raise ApplicationStateConflictError("Statblock ownership or jobs remain unresolved.")
    saved = [item for item in review.drafts.files if item.accepted is not None]
    proofs = {}
    for job in review.jobs:
        if job.accepted_statblock_id and not job.verified_acceptance_id:
            raise ApplicationStateIntegrityError("Unverified statblock acceptance record")
        if job.verified_acceptance_id:
            proofs.setdefault(job.draft_id, []).append(job.verified_acceptance_id)
    world = review.drafts.world_id
    history = world_purge_history(
        conn, world_id=world, targets={UUID(item.draft_id): item.statblock_id for item in saved},
    )
    plans = []
    for item in saved:
        accepted = proofs.get(item.draft_id, [])
        if len(accepted) != 1:
            raise ApplicationStateIntegrityError("Original mechanics have no unique acceptance proof")
        origin = MechanicsLocator.model_validate(item.accepted.to_mechanics_locator().model_dump())
        plans.append(verified_purge_plan(
            world, item.draft_id, item.version, origin, accepted[0], history[UUID(item.draft_id)],
        ))
    return tuple(plans)


def confirm_world_statblocks(conn, review: WorldStatblockInventory, expected):
    """Recheck the preview under locked_statblock_review in the World claim transaction."""
    from application_state.mechanics_revisions.purge import lock_world_statblocks

    # Acquire the whole batch without waiting under the file locks. A separate
    # history query sees links and saves committed since the original preview.
    lock_world_statblocks(conn, (item.statblock_id for item in review.drafts.files if item.accepted))
    plans = plan_world_statblocks(conn, review)
    if plans != expected:
        raise ApplicationStateConflictError("Saved statblocks changed. Review World deletion again.")
    return provider_targets(plans)


def provider_targets(plans):
    from uuid import UUID
    from application_state.mechanics_revisions.purge import PurgeTarget

    return tuple(
        PurgeTarget(plan.lineage[-1].statblock_id, plan.world_id, UUID(plan.draft_id),
                    plan.draft_version, plan.lineage[-1].revision_id)
        for plan in plans
    )
