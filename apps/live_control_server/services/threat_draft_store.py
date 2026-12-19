"""Atomic durable ThreatDraft repository with optimistic concurrency."""
from __future__ import annotations

import fcntl
import os
import stat
import uuid
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Callable, Iterator, Literal

from apps.live_control_server.models.statblock_mechanics_acceptance import (
    AcceptedMechanicsRefV1,
)
from apps.live_control_server.models.threat_draft import (
    DEFAULT_LIST_LIMIT,
    MAX_CANDIDATE_REFS,
    MAX_LIST_LIMIT,
    CreateThreatDraftRequest,
    CreateWorldThreatDraftRequest,
    RequestedSourceStatusTransitionV1,
    ThreatDraftCandidateRefV1,
    ThreatDraftIndexV1,
    ThreatDraft,
    ThreatDraftSummary,
    ThreatDraftSummaryV1,
    ThreatDraftSummaryV2,
    ThreatDraftV1,
    ThreatDraftV2,
    UpdateThreatDraftRequest,
    require_draft_id,
    parse_threat_draft,
)
from application_state.config import APPLICATION_STATE_DSN_ENV
from application_state.errors import ApplicationStateConflictError, ApplicationStateError
from application_state.mechanics_revisions import purge
from live_store import load_json, write_json

DEFAULT_STORE_REL = "out/threat_drafts"
INDEX_NAME = "index.json"
LOCK_NAME = ".store.lock"
PURGE_FENCES_NAME = "purge-fences.json"


class ThreatDraftStoreError(ValueError):
    status_code: int = 422

    def __init__(self, message: str, *, status_code: int = 422) -> None:
        super().__init__(message)
        self.status_code = status_code


def _utc_now_iso() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def threat_drafts_root(repo_root: Path) -> Path:
    return repo_root / DEFAULT_STORE_REL


def _storage_unavailable() -> ThreatDraftStoreError:
    return ThreatDraftStoreError(
        "threat draft storage unavailable",
        status_code=500,
    )


@contextmanager
def _store_lock(root: Path) -> Iterator[None]:
    """Exclusive lock covering index and draft mutation for one store root.

    Lock orders involving this lock:
    - Acceptance: acceptance journal lock → this lock.
    - New generation admission: this lock → generation reconciliation lock.

    Do not acquire the acceptance journal lock while holding this lock.
    Callers may nest the generation reconciliation lock while holding this lock
    only for brand-new generation admission (claim must complete before release).
    """
    try:
        store_root = threat_drafts_root(root)
        store_root.mkdir(parents=True, exist_ok=True)
        lock_path = store_root / LOCK_NAME
        lock_file = open(lock_path, "a+", encoding="utf-8")
    except OSError:
        raise _storage_unavailable() from None

    try:
        try:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        except OSError:
            raise _storage_unavailable() from None
        try:
            yield
        finally:
            try:
                fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)
            except OSError:
                pass
    finally:
        lock_file.close()


def _validated_draft_id(draft_id: str) -> str:
    try:
        return require_draft_id(draft_id)
    except ValueError:
        raise ThreatDraftStoreError("invalid draft_id", status_code=422) from None


def _draft_path(root: Path, draft_id: str) -> Path:
    """Resolve a draft path that is always under the store directory."""
    return _draft_file(_resolved_store(root), _validated_draft_id(draft_id))


def _resolved_store(root: Path) -> Path:
    try:
        return threat_drafts_root(root).resolve()
    except OSError:
        raise _storage_unavailable() from None


def _draft_file(store_root: Path, cleaned: str, *, reading: bool = False) -> Path:
    # Canonical UUIDs are single path components. Resolve only actual links.
    path = store_root / f"{cleaned}.json"
    try:
        mode = path.lstat().st_mode
    except FileNotFoundError:
        mode = 0  # A new draft has no file yet.
    except OSError:
        raise _storage_unavailable() from None
    try:
        if stat.S_ISLNK(mode):
            path = path.resolve()
    except OSError:
        raise _storage_unavailable() from None
    if path.parent != store_root:
        raise ThreatDraftStoreError(
            "corrupt threat draft index",
            status_code=500,
        )
    if reading and not (path.is_file() if stat.S_ISLNK(mode) else stat.S_ISREG(mode)):
        raise ThreatDraftStoreError("threat draft not found", status_code=404)
    return path


def _index_path(root: Path) -> Path:
    return threat_drafts_root(root) / INDEX_NAME


def _load_index(root: Path) -> ThreatDraftIndexV1:
    path = _index_path(root)
    try:
        if not path.is_file():
            return ThreatDraftIndexV1()
        payload = load_json(path)
    except OSError:
        raise _storage_unavailable() from None
    try:
        return ThreatDraftIndexV1.model_validate(payload)
    except ThreatDraftStoreError:
        raise
    except Exception:
        raise ThreatDraftStoreError(
            "corrupt threat draft index",
            status_code=500,
        ) from None


def _save_index(root: Path, index: ThreatDraftIndexV1) -> None:
    path = _index_path(root)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        write_json(path, index.model_dump(mode="json", by_alias=True))
    except OSError:
        raise _storage_unavailable() from None


def _require_committed_draft_id(root: Path, draft_id: str) -> str:
    """Index membership is the commit authority for durable reads/updates."""
    cleaned = _validated_draft_id(draft_id)
    return _require_index_member(cleaned, _load_index(root).draft_ids)


def _require_index_member(cleaned: str, committed: list[str] | set[str]) -> str:
    if cleaned not in committed:
        raise ThreatDraftStoreError("threat draft not found", status_code=404)
    return cleaned


def _load_draft_unlocked(root: Path, draft_id: str) -> ThreatDraft:
    """Load one draft file and require embedded identity to match the requested ID."""
    return _read_draft_file(_resolved_store(root), draft_id)


def _read_draft_file(store_root: Path, draft_id: str) -> ThreatDraft:
    cleaned = _validated_draft_id(draft_id)
    try:
        path = _draft_file(store_root, cleaned, reading=True)
        payload = load_json(path)
    except ThreatDraftStoreError:
        raise
    except OSError:
        raise _storage_unavailable() from None
    except Exception:
        # JSONDecodeError / TypeError / other parse failures must fail closed
        # as a typed store error so recovery can retain journal authority.
        raise ThreatDraftStoreError(
            "corrupt threat draft record",
            status_code=500,
        ) from None
    try:
        draft = parse_threat_draft(payload)
    except ThreatDraftStoreError:
        raise
    except Exception:
        raise ThreatDraftStoreError(
            "corrupt threat draft record",
            status_code=500,
        ) from None
    if draft.draft_id != cleaned:
        raise ThreatDraftStoreError(
            "threat draft identity mismatch",
            status_code=500,
        )
    return draft


def _purge_fences(root: Path) -> dict[str, str]:
    path = threat_drafts_root(root) / PURGE_FENCES_NAME
    try:
        rows = load_json(path)
    except FileNotFoundError:
        return {}
    except (OSError, ValueError, TypeError) as exc:
        raise _storage_unavailable() from exc
    if not isinstance(rows, dict) or any(not isinstance(value, str) for value in rows.values()):
        raise _storage_unavailable()
    return rows


@contextmanager
def _draft_write(root: Path, draft: ThreatDraft) -> Iterator[None]:
    ref = draft.accepted_mechanics_ref
    fences = _purge_fences(root)
    if draft.draft_id in fences or (ref is not None and ref.statblock_id in fences.values()):
        raise ThreatDraftStoreError("This statblock is being deleted or has been deleted", status_code=409)
    if not os.getenv(APPLICATION_STATE_DSN_ENV):
        yield
        return
    try:
        with purge.draft_write(
            world_id=draft.world_id,
            draft_id=uuid.UUID(draft.draft_id),
            statblock_id=ref.statblock_id if ref is not None else None,
        ):
            yield
    except ApplicationStateConflictError as exc:
        raise ThreatDraftStoreError(str(exc), status_code=409) from exc
    except ApplicationStateError as exc:
        raise ThreatDraftStoreError("Statblock deletion state unavailable", status_code=503) from exc


def _save_draft_unlocked(root: Path, draft: ThreatDraft, *, as_draft_id: str) -> None:
    """Persist a draft only under the requested/committed ID path."""
    cleaned = _validated_draft_id(as_draft_id)
    if draft.draft_id != cleaned:
        raise ThreatDraftStoreError(
            "threat draft identity mismatch",
            status_code=500,
        )
    with _draft_write(root, draft):
        _write_draft_file(root, draft)


def _write_draft_file(root: Path, draft: ThreatDraft) -> None:
    path = _draft_path(root, draft.draft_id)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        write_json(path, draft.model_dump(mode="json", by_alias=True))
    except OSError:
        raise _storage_unavailable() from None


def _remove_draft_file(root: Path, draft_id: str) -> None:
    path = _draft_path(root, draft_id)
    try:
        path.unlink(missing_ok=True)
    except OSError:
        raise _storage_unavailable() from None


def create_threat_draft(
    root: Path, request: CreateThreatDraftRequest | CreateWorldThreatDraftRequest,
    *, stable_id: uuid.UUID | None = None,
) -> ThreatDraft:
    now = _utc_now_iso()
    world_owned = isinstance(request, CreateWorldThreatDraftRequest)
    if stable_id is not None and not world_owned:
        raise ThreatDraftStoreError("Stable creation requires a World draft", status_code=422)
    creation_fields = {}
    if stable_id is not None:
        from hashlib import sha256
        from json import dumps

        payload = dumps(request.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
        creation_fields["creation_intent_sha256"] = sha256(payload.encode()).hexdigest()
    draft_model = ThreatDraftV2 if world_owned else ThreatDraftV1
    draft = draft_model(
        **creation_fields,
        **({"scope_mode": "world"} if world_owned else {}),
        draft_id=str(stable_id or uuid.uuid4()),
        version=1,
        world_id=request.world_id,
        campaign_id=request.campaign_id,
        focus=request.focus,
        name=request.name,
        slug_hint=request.slug_hint,
        description=request.description,
        threat_kind=request.threat_kind,
        intended_roles=list(request.intended_roles),
        tags=list(request.tags),
        generation_intent=request.generation_intent,
        encounter_context=request.encounter_context,
        graph_context_snapshot=request.graph_context_snapshot,
        candidate_refs=[],
        accepted_mechanics_ref=None,
        workflow_state="drafting",
        created_by=request.created_by,
        created_at=now,
        updated_at=now,
    )
    with _store_lock(root):
        index = _load_index(root)
        if stable_id is not None and _draft_path(root, draft.draft_id).exists():
            existing = _load_draft_unlocked(root, draft.draft_id)
            if existing.world_id != draft.world_id or type(existing) is not type(draft):
                raise ThreatDraftStoreError("Draft creation identity belongs to another scope", status_code=409)
            if existing.creation_intent_sha256 != draft.creation_intent_sha256:
                raise ThreatDraftStoreError("Draft creation intent changed", status_code=409)
            with _draft_write(root, existing):
                if draft.draft_id not in index.draft_ids:
                    index.draft_ids.append(draft.draft_id)
                    _save_index(root, index)
            return existing
        if draft.draft_id in index.draft_ids:
            raise ThreatDraftStoreError(
                "draft_id collision",
                status_code=500,
            )
        with _draft_write(root, draft):
            draft_written = False
            try:
                _write_draft_file(root, draft)
                draft_written = True
                index.draft_ids.append(draft.draft_id)
                _save_index(root, index)
            except ThreatDraftStoreError:
                if draft_written:
                    try:
                        _remove_draft_file(root, draft.draft_id)
                    except ThreatDraftStoreError:
                        pass
                raise
    return draft


@contextmanager
def locked_threat_draft(root: Path, draft_id: str) -> Iterator[ThreatDraft]:
    """Read a committed snapshot while excluding concurrent draft writers.

    Keep consumers short: no provider or Graph calls under this lock. Consumers
    that join APP state acquire the filesystem lock before APP transaction locks.
    """
    with locked_threat_drafts(root, [draft_id]) as drafts:
        yield drafts[draft_id]


@contextmanager
def locked_threat_drafts(root: Path, draft_ids: list[str]) -> Iterator[dict[str, ThreatDraft]]:
    """One store lock for a batch CAS recheck. No nested lock or external IO."""
    with _store_lock(root):
        drafts: dict[str, ThreatDraft] = {}
        committed = None
        store_root = None
        for key in draft_ids:
            cleaned = _validated_draft_id(key)
            if committed is None:
                ids = _load_index(root).draft_ids
                committed = set(ids) if len(draft_ids) > 1 else ids
            _require_index_member(cleaned, committed)
            if key not in drafts:
                if store_root is None:
                    store_root = _resolved_store(root)
                drafts[key] = _read_draft_file(store_root, cleaned)
        yield drafts


def get_threat_draft(root: Path, draft_id: str) -> ThreatDraft:
    with locked_threat_draft(root, draft_id) as draft:
        return draft


def find_threat_draft_for_candidate(
    root: Path,
    candidate_id: str,
) -> tuple[ThreatDraft, ThreatDraftCandidateRefV1] | None:
    """Reverse-lookup the ThreatDraft that lists this candidate in candidate_refs."""
    cleaned = (candidate_id or "").strip()
    if not cleaned:
        return None
    with _store_lock(root):
        index = _load_index(root)
        try:
            store_root = _resolved_store(root)
        except ThreatDraftStoreError:
            return None  # Candidate source metadata is best effort.
        for draft_id in index.draft_ids:
            try:
                draft = _read_draft_file(store_root, draft_id)
            except ThreatDraftStoreError:
                continue
            for ref in draft.candidate_refs:
                if ref.candidate_id == cleaned:
                    return draft, ref
    return None


def read_committed_draft_version(root: Path, draft_id: str) -> int:
    """Read a committed draft's version under the ThreatDraft store lock.

    Callers that already hold the acceptance journal lock may nest this call
    (lock order: acceptance journal → ThreatDraft store). Do not call this
    while holding the generation reconciliation lock.
    """
    with _store_lock(root):
        committed_id = _require_committed_draft_id(root, draft_id)
        return _load_draft_unlocked(root, committed_id).version


def saved_mechanics_refs(root: Path, *, world_id: str) -> tuple[tuple[str, AcceptedMechanicsRefV1], ...]:
    """Detach only saved identities before taking any acceptance journal lock."""
    with _store_lock(root):
        store_root = _resolved_store(root)
        drafts = (_read_draft_file(store_root, key) for key in _load_index(root).draft_ids)
        return tuple(
            (draft.draft_id, draft.accepted_mechanics_ref) for draft in drafts
            if isinstance(draft, ThreatDraftV2)
            and draft.world_id == world_id
            and draft.workflow_state == "mechanics_saved"
            and draft.accepted_mechanics_ref is not None
        )


def verify_statblock_purge_owner(
    root: Path, *, world_id: str, draft_id: str, expected_version: int, statblock_id: str,
) -> None:
    with locked_statblock_purge_owner(
        root, world_id=world_id, draft_id=draft_id, expected_version=expected_version,
        statblock_id=statblock_id,
    ):
        pass


@contextmanager
def locked_statblock_purge_owner(
    root: Path, *, world_id: str, draft_id: str, expected_version: int, statblock_id: str,
) -> Iterator[Callable[[], None]]:
    """Pin ownership and let the caller fence filesystem writes before claiming in App."""
    with _store_lock(root):
        cleaned = _validated_draft_id(draft_id)
        ids = _load_index(root).draft_ids
        _require_index_member(cleaned, ids)
        store_root = _resolved_store(root)
        target = _read_draft_file(store_root, cleaned)
        ref = target.accepted_mechanics_ref
        if target.world_id != world_id or ref is None or ref.statblock_id != statblock_id:
            raise ThreatDraftStoreError("Saved statblock unavailable", status_code=404)
        if target.version != expected_version:
            raise ThreatDraftStoreError("Saved statblock changed", status_code=409)
        for key in ids:
            if key == target.draft_id:
                continue
            other = _read_draft_file(store_root, key).accepted_mechanics_ref
            if other is not None and other.statblock_id == statblock_id:
                raise ThreatDraftStoreError(
                    "Saved mechanics are claimed by another draft", status_code=409,
                )

        fences = _purge_fences(root)
        path = threat_drafts_root(root) / PURGE_FENCES_NAME
        added = False

        def write_fences(rows: dict[str, str]) -> None:
            try:
                write_json(path, rows)
            except OSError as exc:
                raise _storage_unavailable() from exc

        def persist_fence() -> None:
            nonlocal added
            existing = fences.get(target.draft_id)
            if existing is None:
                write_fences(fences | {target.draft_id: statblock_id})
                added = True
            elif existing != statblock_id:
                raise ThreatDraftStoreError("Deletion fence belongs to different mechanics", status_code=409)

        try:
            yield persist_fence
        except ApplicationStateConflictError:
            # A rejected claim did not dispatch the canonical delete. Keep an
            # earlier fence if this was already a retry.
            if added:
                write_fences(fences)
            raise


def ensure_statblock_purge_fence(
    root: Path, *, world_id: str, draft_id: str, expected_version: int, statblock_id: str,
) -> None:
    """Repin a receipt created without a local fence before dispatching a retry."""
    with _store_lock(root):
        if _purge_fences(root).get(draft_id) == statblock_id:
            return
    with locked_statblock_purge_owner(
        root, world_id=world_id, draft_id=draft_id, expected_version=expected_version,
        statblock_id=statblock_id,
    ) as persist_fence:
        persist_fence()


def remove_purged_threat_draft(
    root: Path, *, world_id: str, draft_id: str, expected_version: int, statblock_id: str,
) -> None:
    """Erase the exact draft after confirmed canonical purge, including interrupted retries."""
    with _store_lock(root):
        key = _validated_draft_id(draft_id)
        index = _load_index(root)
        if _draft_path(root, key).exists():
            draft = _load_draft_unlocked(root, key)
            ref = draft.accepted_mechanics_ref
            if draft.world_id != world_id or ref is None or ref.statblock_id != statblock_id:
                raise ThreatDraftStoreError("Saved statblock unavailable", status_code=404)
            if draft.version != expected_version:
                raise ThreatDraftStoreError("Saved statblock changed", status_code=409)
        elif key in index.draft_ids:
            raise ThreatDraftStoreError("Indexed statblock draft is missing", status_code=500)

        # Index membership controls visibility. An interrupted unlink can retry
        # with the same verified receipt even after index membership is gone.
        if key in index.draft_ids or key in index.archived_draft_ids:
            index.draft_ids = [item for item in index.draft_ids if item != key]
            index.archived_draft_ids = [item for item in index.archived_draft_ids if item != key]
            _save_index(root, index)
        _remove_draft_file(root, key)


def archive_saved_threat_draft(
    root: Path, *, world_id: str, draft_id: str, expected_version: int, authorize_world=None
) -> None:
    """Remove a saved statblock from discovery while preserving exact references."""
    with _store_lock(root):
        index = _load_index(root)
        draft_id = _require_committed_draft_id(root, draft_id)
        draft = _load_draft_unlocked(root, draft_id)
        if draft.world_id != world_id or not draft.accepted_mechanics_ref:
            raise ThreatDraftStoreError("Saved statblock unavailable", status_code=404)
        if draft.version != expected_version:
            raise ThreatDraftStoreError("Saved statblock changed", status_code=409)
        if authorize_world is not None:
            authorize_world(draft.world_id)
        if draft_id not in index.archived_draft_ids:
            with _draft_write(root, draft):
                index.archived_draft_ids.append(draft_id)
                _save_index(root, index)


def list_threat_drafts(
    root: Path,
    *,
    campaign_id: str | None = None,
    world_id: str | None = None,
    limit: int = DEFAULT_LIST_LIMIT,
    offset: int = 0,
) -> tuple[list[ThreatDraftSummary], int]:
    if limit < 1 or limit > MAX_LIST_LIMIT:
        raise ThreatDraftStoreError(
            f"limit must be between 1 and {MAX_LIST_LIMIT}",
            status_code=422,
        )
    if offset < 0:
        raise ThreatDraftStoreError("offset must be >= 0", status_code=422)

    summaries = _draft_summaries(root, world_id=world_id, campaign_id=campaign_id)
    page = []
    for row in summaries[offset : offset + limit]:
        model = ThreatDraftSummaryV2 if row["campaign_id"] is None else ThreatDraftSummaryV1
        page.append(model(**row))
    return page, len(summaries)


def world_picker_drafts(root: Path, world_id: str) -> list[dict]:
    """Return only picker fields from a single locked inventory scan."""
    if not world_id or not world_id.strip():
        raise ThreatDraftStoreError("World required", status_code=422)
    rows = _draft_summaries(root, world_id=world_id, picker=True)
    for row in rows:
        del row["updated_at"]
    return rows


def _draft_summaries(
    root: Path, *, world_id: str | None, campaign_id: str | None = None, picker: bool = False,
) -> list[dict]:
    with _store_lock(root):
        index = _load_index(root)
        store_root = _resolved_store(root)
        summaries: list[dict] = []
        archived = set(index.archived_draft_ids)
        for draft_id in index.draft_ids:
            if draft_id in archived:
                continue
            try:
                draft = _read_draft_file(store_root, draft_id)
            except ThreatDraftStoreError as exc:
                if exc.status_code == 404:
                    raise ThreatDraftStoreError(
                        "threat draft index integrity failure",
                        status_code=500,
                    ) from None
                raise
            if campaign_id and draft.campaign_id != campaign_id:
                continue
            if world_id and draft.world_id != world_id:
                continue
            row = {
                "draft_id": draft.draft_id,
                "version": draft.version,
                "world_id": draft.world_id,
                "name": draft.name,
                "saved_revision_id": draft.accepted_mechanics_ref.revision_id if draft.accepted_mechanics_ref else None,
                "updated_at": draft.updated_at,
            }
            if not picker:
                row.update(campaign_id=draft.campaign_id, threat_kind=draft.threat_kind, workflow_state=draft.workflow_state)
            summaries.append(row)
    summaries.sort(key=lambda item: (item["updated_at"], item["draft_id"]), reverse=True)
    return summaries


def update_threat_draft(
    root: Path,
    draft_id: str,
    request: UpdateThreatDraftRequest,
) -> ThreatDraft:
    with _store_lock(root):
        committed_id = _require_committed_draft_id(root, draft_id)
        current = _load_draft_unlocked(root, committed_id)
        if current.version != request.expected_version:
            raise ThreatDraftStoreError(
                "expected_version mismatch",
                status_code=409,
            )
        updated = current.model_copy(
            update={
                "version": current.version + 1,
                "focus": request.focus,
                "name": request.name,
                "slug_hint": request.slug_hint,
                "description": request.description,
                "threat_kind": request.threat_kind,
                "intended_roles": list(request.intended_roles),
                "tags": list(request.tags),
                "generation_intent": request.generation_intent,
                "encounter_context": request.encounter_context,
                "graph_context_snapshot": request.graph_context_snapshot,
                "updated_at": _utc_now_iso(),
            }
        )
        _save_draft_unlocked(root, updated, as_draft_id=committed_id)
        return updated


def append_candidate_ref(
    root: Path,
    *,
    draft_id: str,
    expected_version: int,
    candidate_ref: ThreatDraftCandidateRefV1,
    workflow_state: Literal["drafting", "candidate_ready"] | None = "candidate_ready",
) -> ThreatDraft:
    """Append candidate workflow evidence for a committed draft version.

    Authored concept fields and draft version are unchanged; only candidate_refs,
    optional workflow_state, and updated_at may change.

    Historical lineage is preserved: a ref generated from an earlier draft version
    may still be attached after the draft advances.

    Revise-created refs with embedded lineage must use
    ``reconcile_revise_candidate_ref`` (version-bumping CAS); this generation
    path rejects non-null lineage.
    """
    if candidate_ref.lineage is not None:
        raise ThreatDraftStoreError(
            "generation append rejects revise lineage; use reconcile_revise_candidate_ref",
            status_code=422,
        )
    if candidate_ref.generated_from_draft_version != expected_version:
        raise ThreatDraftStoreError(
            "candidate ref source version mismatch",
            status_code=422,
        )

    with _store_lock(root):
        committed_id = _require_committed_draft_id(root, draft_id)
        current = _load_draft_unlocked(root, committed_id)
        if expected_version > current.version:
            raise ThreatDraftStoreError(
                "expected_version mismatch",
                status_code=409,
            )

        refs = list(current.candidate_refs)
        existing = next(
            (ref for ref in refs if ref.candidate_id == candidate_ref.candidate_id),
            None,
        )
        if existing is not None:
            if existing.model_dump(mode="json") != candidate_ref.model_dump(mode="json"):
                raise ThreatDraftStoreError(
                    "candidate ref identity conflict",
                    status_code=409,
                )
            return current

        if len(refs) >= MAX_CANDIDATE_REFS:
            raise ThreatDraftStoreError(
                "candidate_refs limit exceeded",
                status_code=422,
            )
        refs.append(candidate_ref)
        updates: dict = {
            "candidate_refs": refs,
            "updated_at": _utc_now_iso(),
        }
        # Saved mechanics are monotonic in SBW07: never regress workflow_state
        # from mechanics_saved back to candidate_ready/drafting.
        if current.workflow_state == "mechanics_saved":
            updates["workflow_state"] = "mechanics_saved"
        elif workflow_state is not None:
            updates["workflow_state"] = workflow_state
        # Validate the full record before write so an over-limit or invalid
        # payload cannot be persisted and fail on reload.
        updated = parse_threat_draft(
            current.model_copy(update=updates).model_dump(mode="json", by_alias=True)
        )
        _save_draft_unlocked(root, updated, as_draft_id=committed_id)
        return updated


_TERMINAL_CANDIDATE_REF_STATUS = frozenset(
    {"superseded", "rejected", "expired", "accepted_source"}
)


def _ref_json(ref: ThreatDraftCandidateRefV1) -> dict:
    return ref.model_dump(mode="json")


def _validate_lineage_for_target_draft(
    draft: ThreatDraft,
    candidate_ref: ThreatDraftCandidateRefV1,
) -> None:
    """Bind origin-specific lineage to the committed draft and ref fields.

    SBW06b only proves ``edited_working_copy``. ``candidate`` and
    ``accepted_revision`` origins wait for owning slices with exact source proof.
    """
    lineage = candidate_ref.lineage
    if lineage is None:
        raise ThreatDraftStoreError(
            "revise candidate ref requires lineage",
            status_code=422,
        )
    if lineage.revise_request_id != candidate_ref.request_id:
        raise ThreatDraftStoreError(
            "candidate ref request_id must match lineage.revise_request_id",
            status_code=422,
        )
    if lineage.source_origin_kind != "edited_working_copy":
        raise ThreatDraftStoreError(
            "SBW06b revise CAS accepts edited_working_copy lineage only",
            status_code=422,
        )
    assert lineage.edited_working_copy is not None
    ewc = lineage.edited_working_copy
    if ewc.draft_id != draft.draft_id:
        raise ThreatDraftStoreError(
            "edited_working_copy lineage draft_id must match target draft",
            status_code=422,
        )
    if ewc.source_draft_version != candidate_ref.generated_from_draft_version:
        raise ThreatDraftStoreError(
            "edited_working_copy source_draft_version must match "
            "generated_from_draft_version",
            status_code=422,
        )
    # Historical sources are allowed (source <= committed); future versions are not.
    if ewc.source_draft_version > draft.version:
        raise ThreatDraftStoreError(
            "edited_working_copy source_draft_version exceeds committed draft version",
            status_code=422,
        )


def _parse_expires_at_utc(value: str) -> datetime:
    cleaned = value.strip()
    if cleaned.endswith("Z"):
        cleaned = cleaned[:-1] + "+00:00"
    parsed = datetime.fromisoformat(cleaned)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def _validate_source_status_transition(
    draft: ThreatDraft,
    refs: list[ThreatDraftCandidateRefV1],
    transition: RequestedSourceStatusTransitionV1,
) -> None:
    source = next(
        (ref for ref in refs if ref.candidate_id == transition.source_candidate_id),
        None,
    )
    if source is None:
        raise ThreatDraftStoreError(
            "source candidate ref not found",
            status_code=409,
        )
    current_status = source.status
    target = transition.to_status
    if current_status == target:
        return
    if current_status in _TERMINAL_CANDIDATE_REF_STATUS:
        raise ThreatDraftStoreError(
            "source candidate status transition forbidden",
            status_code=409,
        )
    if current_status != "active":
        raise ThreatDraftStoreError(
            "source candidate status transition forbidden",
            status_code=409,
        )
    if target == "expired":
        if not source.expires_at:
            raise ThreatDraftStoreError(
                "expired transition requires source expires_at",
                status_code=409,
            )
        if transition.exact_expires_at != source.expires_at:
            raise ThreatDraftStoreError(
                "expired transition requires exact expires_at evidence",
                status_code=409,
            )
        try:
            expires_at = _parse_expires_at_utc(source.expires_at)
        except ValueError as exc:
            raise ThreatDraftStoreError(
                "expired transition requires parseable expires_at",
                status_code=409,
            ) from exc
        if expires_at > datetime.now(UTC):
            raise ThreatDraftStoreError(
                "expired transition requires expires_at in the past",
                status_code=409,
            )
    if target == "accepted_source":
        accepted = draft.accepted_mechanics_ref
        if accepted is None or accepted.accepted_from_candidate_id != transition.source_candidate_id:
            raise ThreatDraftStoreError(
                "accepted_source transition requires accepted mechanics proof",
                status_code=409,
            )


def _apply_source_status_transition(
    refs: list[ThreatDraftCandidateRefV1],
    transition: RequestedSourceStatusTransitionV1,
) -> tuple[list[ThreatDraftCandidateRefV1], bool]:
    """Return updated refs and whether any status changed."""
    updated_refs: list[ThreatDraftCandidateRefV1] = []
    changed = False
    for ref in refs:
        if ref.candidate_id != transition.source_candidate_id:
            updated_refs.append(ref)
            continue
        if ref.status == transition.to_status:
            updated_refs.append(ref)
            continue
        updated_refs.append(ref.model_copy(update={"status": transition.to_status}))
        changed = True
    return updated_refs, changed


def _source_transition_satisfied(
    refs: list[ThreatDraftCandidateRefV1],
    transition: RequestedSourceStatusTransitionV1 | None,
) -> bool:
    if transition is None:
        return True
    source = next(
        (ref for ref in refs if ref.candidate_id == transition.source_candidate_id),
        None,
    )
    if source is None:
        return False
    return source.status == transition.to_status


def reconcile_revise_candidate_ref(
    root: Path,
    *,
    draft_id: str,
    expected_version: int,
    candidate_ref: ThreatDraftCandidateRefV1,
    requested_source_transition: RequestedSourceStatusTransitionV1 | None = None,
) -> ThreatDraft:
    """Atomic revise ref attach with required lineage and optional source transition."""
    if candidate_ref.lineage is None:
        raise ThreatDraftStoreError(
            "revise candidate ref requires lineage",
            status_code=422,
        )
    if candidate_ref.request_id != candidate_ref.lineage.revise_request_id:
        raise ThreatDraftStoreError(
            "candidate ref request_id must match lineage.revise_request_id",
            status_code=422,
        )

    with _store_lock(root):
        committed_id = _require_committed_draft_id(root, draft_id)
        current = _load_draft_unlocked(root, committed_id)
        if current.version != expected_version:
            raise ThreatDraftStoreError(
                "expected_version mismatch",
                status_code=409,
            )

        _validate_lineage_for_target_draft(current, candidate_ref)

        refs = list(current.candidate_refs)
        incoming_json = _ref_json(candidate_ref)
        existing_by_cid = next(
            (ref for ref in refs if ref.candidate_id == candidate_ref.candidate_id),
            None,
        )
        existing_by_rid = next(
            (ref for ref in refs if ref.request_id == candidate_ref.request_id),
            None,
        )

        if existing_by_cid is not None:
            if existing_by_cid.request_id != candidate_ref.request_id:
                raise ThreatDraftStoreError(
                    "candidate ref identity conflict",
                    status_code=409,
                )
            if _ref_json(existing_by_cid) != incoming_json:
                raise ThreatDraftStoreError(
                    "candidate ref identity conflict",
                    status_code=409,
                )
        if existing_by_rid is not None:
            if existing_by_rid.candidate_id != candidate_ref.candidate_id:
                raise ThreatDraftStoreError(
                    "candidate ref identity conflict",
                    status_code=409,
                )

        idempotent_ref_present = existing_by_cid is not None and _ref_json(
            existing_by_cid
        ) == incoming_json

        if not idempotent_ref_present and candidate_ref.status != "active":
            raise ThreatDraftStoreError(
                "revise candidate ref must begin active",
                status_code=422,
            )

        working_refs = refs
        if requested_source_transition is not None:
            _validate_source_status_transition(
                current, working_refs, requested_source_transition
            )

        transition_needed = (
            requested_source_transition is not None
            and not _source_transition_satisfied(working_refs, requested_source_transition)
        )

        if idempotent_ref_present:
            if not transition_needed:
                return current
            working_refs, _ = _apply_source_status_transition(
                working_refs, requested_source_transition
            )
            updates: dict = {
                "candidate_refs": working_refs,
                "version": current.version + 1,
                "updated_at": _utc_now_iso(),
            }
            updated = parse_threat_draft(
                current.model_copy(update=updates).model_dump(mode="json", by_alias=True)
            )
            _save_draft_unlocked(root, updated, as_draft_id=committed_id)
            return updated

        if len(refs) >= MAX_CANDIDATE_REFS:
            raise ThreatDraftStoreError(
                "candidate_refs limit exceeded",
                status_code=422,
            )

        working_refs = list(refs)
        working_refs.append(candidate_ref)
        if requested_source_transition is not None:
            working_refs, _ = _apply_source_status_transition(
                working_refs, requested_source_transition
            )

        updates = {
            "candidate_refs": working_refs,
            "version": current.version + 1,
            "updated_at": _utc_now_iso(),
        }
        if current.workflow_state == "mechanics_saved":
            updates["workflow_state"] = "mechanics_saved"
        elif current.workflow_state == "drafting":
            updates["workflow_state"] = "candidate_ready"

        updated = parse_threat_draft(
            current.model_copy(update=updates).model_dump(mode="json", by_alias=True)
        )
        _save_draft_unlocked(root, updated, as_draft_id=committed_id)
        return updated


class AcceptedMechanicsRefConflictError(ThreatDraftStoreError):
    """Draft already holds a different accepted mechanics locator."""

    def __init__(self) -> None:
        super().__init__(
            "accepted mechanics ref conflict",
            status_code=409,
        )


def attach_accepted_mechanics_ref(
    root: Path,
    *,
    draft_id: str,
    expected_version: int,
    locator: AcceptedMechanicsRefV1,
) -> ThreatDraft:
    """Phase 1 ThreatDraft attach under store lock + version CAS.

    Does not mutate the acceptance journal.
    """
    from apps.live_control_server.integrations.dungeonmind_statblocks.mechanics_locator import (
        same_mechanics_locator,
    )

    with _store_lock(root):
        committed_id = _require_committed_draft_id(root, draft_id)
        current = _load_draft_unlocked(root, committed_id)
        if current.version != expected_version:
            raise ThreatDraftStoreError("expected_version mismatch", status_code=409)

        existing = current.accepted_mechanics_ref
        if existing is None:
            updated = current.model_copy(
                update={
                    "version": current.version + 1,
                    "accepted_mechanics_ref": locator,
                    "workflow_state": "mechanics_saved",
                    "updated_at": _utc_now_iso(),
                }
            )
            _save_draft_unlocked(root, updated, as_draft_id=committed_id)
            return updated

        if same_mechanics_locator(
            existing.to_mechanics_locator(), locator.to_mechanics_locator()
        ):
            if current.workflow_state == "mechanics_saved":
                return current
            updated = current.model_copy(
                update={
                    "version": current.version + 1,
                    "workflow_state": "mechanics_saved",
                    "updated_at": _utc_now_iso(),
                }
            )
            _save_draft_unlocked(root, updated, as_draft_id=committed_id)
            return updated

        raise AcceptedMechanicsRefConflictError()
