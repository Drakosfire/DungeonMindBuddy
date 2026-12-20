"""One read of the shared statblock draft store per World review batch."""

import json
import stat
from collections import Counter
from contextlib import contextmanager
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from uuid import UUID, uuid4

from apps.live_control_server.services import threat_draft_store as store
from live_store import load_json, write_json

_STORE_ID = "world-store-id.json"


@dataclass(frozen=True)
class DraftFile:
    draft_id: str
    version: int
    sha256: str
    indexed: bool
    archived: bool
    accepted: store.AcceptedMechanicsRefV1 | None
    candidates: tuple[tuple[str, str], ...]

    @property
    def statblock_id(self) -> str | None:
        return self.accepted.statblock_id if self.accepted else None


@dataclass(frozen=True)
class WorldDraftInventory:
    world_id: str
    store_id: str
    files: tuple[DraftFile, ...]
    blockers: tuple[str, ...]


def review_world_drafts(root: Path, world_ids: set[str]) -> dict[str, WorldDraftInventory]:
    return review_draft_batch(root, world_ids)[0]


def review_draft_batch(
    root: Path, world_ids: set[str],
) -> tuple[dict[str, WorldDraftInventory], dict[str, set[str]]]:
    """Use only after ownership checks. Repeat under exclusive World admission.

    Do not acquire acceptance locks here. Return identifiers and hashes so
    the caller can check provider history after releasing the draft lock.
    """
    if not world_ids:
        return {}, {}
    with locked_draft_batch(root, world_ids) as batch:
        return batch


@contextmanager
def locked_draft_batch(root: Path, world_ids: set[str], *, removed_index: frozenset[str] = frozenset()):
    directory = store.threat_drafts_root(root)
    try:
        component = root
        for name in (directory / store.LOCK_NAME).relative_to(root).parts:
            component /= name
            if component.is_symlink():
                raise store.ThreatDraftStoreError("Linked draft store", status_code=409)
        with store._store_lock(root):
            batch = _scan(root, directory, world_ids, removed_index)
            yield batch
    except store.ThreatDraftStoreError:
        raise
    except (OSError, ValueError, TypeError) as exc:
        raise store.ThreatDraftStoreError("Cannot verify draft storage", status_code=500) from exc


def _scan(
    root: Path, directory: Path, world_ids: set[str], removed_index: frozenset[str],
) -> tuple[dict[str, WorldDraftInventory], dict[str, set[str]]]:
    paths = {}
    store_id = None
    for path in directory.iterdir():
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise store.ThreatDraftStoreError("Unsafe draft storage entry", status_code=409)
        if path.name == _STORE_ID:
            value = load_json(path).get("store_id")
            if not isinstance(value, str) or str(UUID(value)) != value:
                raise store.ThreatDraftStoreError("Invalid statblock store identity", status_code=409)
            store_id = value
            continue
        if path.name in {store.INDEX_NAME, store.LOCK_NAME, store.PURGE_FENCES_NAME}:
            continue
        if path.suffix != ".json" or store._validated_draft_id(path.stem) != path.stem:
            raise store.ThreatDraftStoreError("Unrecognized draft storage entry", status_code=409)
        paths[path.stem] = path

    index = store._load_index(root)
    indexed = set(index.draft_ids)
    archived = set(index.archived_draft_ids)
    if not archived <= indexed <= paths.keys():
        raise store.ThreatDraftStoreError("Incomplete draft index", status_code=409)
    fences = store._purge_fences(root)
    fenced_ids = set(fences.values())
    claims = Counter()
    references: dict[str, set[str]] = {}
    uses: dict[str, set[str]] = {}
    files = {world: [] for world in world_ids}
    blockers = {world: set() for world in world_ids}
    for key, path in sorted(paths.items()):
        data = path.read_bytes()
        draft = store.parse_threat_draft(json.loads(data.decode("utf-8")))
        if draft.draft_id != key:
            raise store.ThreatDraftStoreError("Draft identity mismatch", status_code=409)
        ref = draft.accepted_mechanics_ref
        statblock = ref.statblock_id if ref else None
        if statblock is not None:
            claims[statblock] += 1
        for candidate in draft.candidate_refs:
            uses.setdefault(candidate.candidate_id, set()).add(key)
            if candidate.lineage and candidate.lineage.accepted_revision:
                source = candidate.lineage.accepted_revision.statblock_id
                references.setdefault(source, set()).add(draft.world_id)
            if candidate.lineage and candidate.lineage.candidate:
                uses.setdefault(candidate.lineage.candidate.source_candidate_id, set()).add(key)
        if ref and ref.accepted_from_candidate_id:
            uses.setdefault(ref.accepted_from_candidate_id, set()).add(key)
        world = draft.world_id
        if world not in files:
            continue
        if key in fences or statblock in fenced_ids:
            blockers[world].add("Finish the pending statblock deletion.")
        if statblock is not None and ((key not in indexed and key not in removed_index)
                                      or not isinstance(draft, store.ThreatDraftV2)):
            blockers[world].add("Verify the saved statblock origin before deletion.")
        files[world].append(DraftFile(
            key, draft.version, sha256(data).hexdigest(), key in indexed, key in archived, ref,
            tuple((item.candidate_id, item.request_id) for item in draft.candidate_refs),
        ))

    # The draft lock serializes first review. A replacement volume gets a
    # distinct identity even when mounted at the same deployment path.
    if store_id is None:
        store_id = str(uuid4())
        write_json(directory / _STORE_ID, {"store_id": store_id})
    result = {}
    for world, entries in files.items():
        if any(claims[entry.statblock_id] > 1 for entry in entries):
            blockers[world].add("Multiple drafts claim the same statblock.")
        if any(references.get(entry.statblock_id, set()) - {world} for entry in entries):
            blockers[world].add("Another World references a saved statblock.")
        result[world] = WorldDraftInventory(world, store_id, tuple(entries), tuple(sorted(blockers[world])))
    return result, uses
