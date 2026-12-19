"""Bind World draft review to the job files retained for each selected draft."""

import stat
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

from apps.live_control_server.services import (
    statblock_acceptance_reconciliation as acceptance,
    statblock_generation_reconciliation as generation,
    statblock_revise_reconciliation as revision,
)
from application_state.errors import ApplicationStateIntegrityError
from apps.live_control_server.services.world_draft_inventory import WorldDraftInventory, review_world_drafts


@dataclass(frozen=True)
class JobFile:
    draft_id: str
    journal: str
    filename: str
    sha256: str
    state: str
    candidate_id: str | None


@dataclass(frozen=True)
class WorldStatblockInventory:
    drafts: WorldDraftInventory
    jobs: tuple[JobFile, ...]
    blockers: tuple[str, ...]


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


def _jobs(root: Path, draft_id: str, world: str, statblock: str | None) -> tuple[JobFile, ...]:
    # Acquire each journal lock separately, after the draft scan released its lock.
    jobs = []
    directory = acceptance.acceptance_root(root) / draft_id
    if _present(directory, directory / acceptance.LOCK_NAME):
        with acceptance._draft_acceptance_lock(root, draft_id):
            files = _files(directory, acceptance.LOCK_NAME)
            for record in acceptance._list_operations_unlocked(root, draft_id=draft_id):
                name = record.operation_id + ".json"
                reference = acceptance._pdf_reference(record.request_body)
                if reference is not None and reference[0] != world:
                    raise ValueError("Other World owns PDF review")
                if record.locator is not None and record.locator.statblock_id != statblock:
                    raise ValueError("Unmatched mechanics")
                jobs.append(JobFile(draft_id, "acceptance", name, files.pop(name),
                                    record.authority_state, record.source_candidate_id))
            if files:
                raise ValueError("Unverified acceptance files")

    directory = revision.revise_root(root) / draft_id
    if _present(directory, directory / revision.LOCK_NAME):
        with revision._draft_revise_lock(root, draft_id):
            files = _files(directory, revision.LOCK_NAME)
            for record in revision._list_operations_unlocked(root, draft_id=draft_id):
                name = record.request_id + ".json"
                jobs.append(JobFile(draft_id, "revision", name, files.pop(name), record.status, record.candidate_id))
            if files:
                raise ValueError("Unverified revision files")

    directory = generation.reconciliation_root(root) / draft_id
    if _present(directory, directory.parent / generation.LOCK_NAME):
        with generation._reconciliation_lock(root):
            files = _files(directory, None)
            for entry in generation._list_draft_entries_unlocked(root, draft_id=draft_id):
                name = f"v{entry.draft_version}__{entry.request_id}.json"
                state = entry.outcome if isinstance(entry, generation.GenerationTombstoneV1) else entry.status
                jobs.append(JobFile(draft_id, "generation", name, files.pop(name), state, entry.candidate_id))
            if files:
                raise ValueError("Unverified generation files")
    return tuple(jobs)


def review_world_statblocks(root: Path, world_ids: set[str]) -> dict[str, WorldStatblockInventory]:
    """Review selected draft histories. Repeat under World admission before confirmation."""
    result = {}
    for world, drafts in review_world_drafts(root, world_ids).items():
        jobs = []
        blockers = set(drafts.blockers)
        for draft in drafts.files:
            try:
                jobs.extend(_jobs(root, draft.draft_id, world, draft.statblock_id))
            except (OSError, ValueError, TypeError, KeyError, ApplicationStateIntegrityError):
                blockers.add("Verify the statblock job history before deletion.")
        if any(job.state not in {"terminal_failure", "terminal_expired", "reconciled"} for job in jobs):
            blockers.add("Resolve unfinished statblock jobs before deletion.")
        result[world] = WorldStatblockInventory(drafts, tuple(jobs), tuple(sorted(blockers)))
    return result
