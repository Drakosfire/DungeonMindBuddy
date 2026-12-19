"""Bind World draft review to the job files retained for each selected draft."""

import stat
from dataclasses import dataclass, replace
from hashlib import sha256
from pathlib import Path

from apps.live_control_server.services import (
    statblock_acceptance_reconciliation as acceptance,
    statblock_candidate_cache as cache,
    statblock_generation_reconciliation as generation,
    statblock_revise_reconciliation as revision,
)
from application_state.errors import ApplicationStateIntegrityError
from apps.live_control_server.services.world_draft_inventory import WorldDraftInventory, review_draft_batch


@dataclass(frozen=True)
class JobFile:
    draft_id: str
    journal: str
    filename: str
    sha256: str
    state: str
    candidate_id: str | None
    request_id: str | None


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


def _jobs(root: Path, draft_id: str, world: str | None, statblock: str | None) -> tuple[JobFile, ...]:
    # Acquire each journal lock separately, after the draft scan released its lock.
    jobs = []
    directory = acceptance.acceptance_root(root) / draft_id
    if _present(directory, directory / acceptance.LOCK_NAME):
        with acceptance._draft_acceptance_lock(root, draft_id):
            files = _files(directory, acceptance.LOCK_NAME)
            for record in acceptance._list_operations_unlocked(root, draft_id=draft_id):
                name = record.operation_id + ".json"
                reference = acceptance._pdf_reference(record.request_body)
                if world is not None and reference is not None and reference[0] != world:
                    raise ValueError("Other World owns PDF review")
                if world is not None and record.locator is not None and record.locator.statblock_id != statblock:
                    raise ValueError("Unmatched mechanics")
                jobs.append(JobFile(draft_id, "acceptance", name, files.pop(name),
                                    record.authority_state, record.source_candidate_id, None))
            if files:
                raise ValueError("Unverified acceptance files")

    directory = revision.revise_root(root) / draft_id
    if _present(directory, directory / revision.LOCK_NAME):
        with revision._draft_revise_lock(root, draft_id):
            files = _files(directory, revision.LOCK_NAME)
            for record in revision._list_operations_unlocked(root, draft_id=draft_id):
                name = record.request_id + ".json"
                jobs.append(JobFile(draft_id, "revision", name, files.pop(name), record.status,
                                    record.candidate_id, record.request_id))
            if files:
                raise ValueError("Unverified revision files")

    directory = generation.reconciliation_root(root) / draft_id
    if _present(directory, directory.parent / generation.LOCK_NAME):
        with generation._reconciliation_lock(root):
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
    result = {}
    uncertain = False
    batch, uses = review_draft_batch(root, world_ids)
    for world, drafts in batch.items():
        jobs = []
        blockers = set(drafts.blockers)
        for draft in drafts.files:
            try:
                jobs.extend(_jobs(root, draft.draft_id, world, draft.statblock_id))
            except (OSError, ValueError, TypeError, KeyError, ApplicationStateIntegrityError):
                uncertain = True
                blockers.add("Verify the statblock job history before deletion.")
        if any(job.state not in {"terminal_failure", "terminal_expired", "reconciled"} for job in jobs):
            blockers.add("Resolve unfinished statblock jobs before deletion.")
        result[world] = WorldStatblockInventory(drafts, tuple(jobs), tuple(sorted(blockers)))
    _review_candidates(root, result, uses, uncertain)
    return result


def _other_jobs(root: Path, selected: set[str]):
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
        yield from _jobs(root, key, None, None)


def _review_candidates(
    root: Path, batch: dict[str, WorldStatblockInventory], uses: dict[str, set[str]], uncertain: bool,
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
    remaining = _other_jobs(root, selected)

    directory = cache.candidate_cache_root(root)
    for world, targets in requests.items():
        review = batch[world]
        files = []
        blockers = set(review.blockers)
        for key, expected in sorted(targets.items()):
            try:
                if directory.is_symlink() or cache.validate_candidate_id(key) != key:
                    raise ValueError("Unsafe candidate path")
                path = directory / (key + ".json")
                if not _regular(path):
                    continue
                # Only scan other histories once, and only for retained files.
                if remaining is not None and not uncertain:
                    try:
                        for job in remaining:
                            if job.candidate_id:
                                uses.setdefault(job.candidate_id, set()).add(job.draft_id)
                    except (OSError, ValueError, TypeError, KeyError, ApplicationStateIntegrityError):
                        uncertain = True
                    remaining = None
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
