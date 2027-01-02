"""Content domain service. Admitted kinds: plan, runbook."""

from __future__ import annotations

import re
from collections.abc import Callable
from contextlib import nullcontext
from datetime import datetime
from typing import Literal
from uuid import UUID, uuid4

from psycopg import Connection
from pydantic import BaseModel

from application_state.content import page_presentation as presentation
from application_state.content import repository as repo
from application_state.content.types import (
    AdmittedKind,
    _StoredContentObject,
    _StoredKind,
    CommittedPlayableRevision,
    ContentSnapshot,
    WorkObject,
    WorkRevision,
    WorkingCopy,
    normalize_markdown,
    sha256_utf8,
)
from application_state.errors import (
    ApplicationStateConflictError,
    ApplicationStateIntegrityError,
    ApplicationStateNotFoundError,
    ApplicationStateValidationError,
)
from application_state.unit_of_work import checked_unit_of_work


class CurrentWorldPlanRead(BaseModel):
    """Immutable current Plan bytes and the complete Content basis that selected them."""

    world_id: str
    document_id: UUID
    object_revision: int
    work_revision_id: UUID
    revision_n: int
    markdown: str
    content_sha256: str
    committed_status: Literal["committed"] = "committed"
    has_divergent_working_copy: bool


def _require_uuid(document_id: str) -> UUID:
    try:
        return UUID(document_id.strip())
    except ValueError as exc:
        raise ApplicationStateValidationError(
            "invalid document_id: must be a UUID"
        ) from exc


def _require_title(title: str) -> str:
    cleaned = title.strip()
    if not cleaned:
        raise ApplicationStateValidationError("title is required")
    return cleaned


def _require_kind(obj: _StoredContentObject, kind: AdmittedKind | None) -> WorkObject:
    if not isinstance(obj, WorkObject):
        raise ApplicationStateValidationError("Authored pages require their page-specific Content owner")
    if kind is not None and obj.kind != kind:
        raise ApplicationStateNotFoundError(
            f"workspace document not found: {obj.work_object_id}"
        )
    return obj


def create_work_object(
    *,
    kind: AdmittedKind,
    title: str,
    campaign_id: str | None,
    world_id: str | None = None,
    target_session: int | None = None,
    target_relpath: str | None = None,
    document_id: str | None = None,
    authorize_world: Callable[[str | None], None] | None = None,
    authorize_allocation: Callable | None = None,
    first_save: bool = False,
) -> WorkObject:
    cleaned_world = world_id.strip() if world_id is not None else None
    cleaned_campaign = campaign_id.strip() if campaign_id is not None else None
    if cleaned_world is not None:
        if not cleaned_world:
            raise ApplicationStateValidationError("world_id is required")
        if cleaned_campaign is not None:
            raise ApplicationStateValidationError(
                "World-owned content cannot also have campaign_id"
            )
        if target_session is not None:
            raise ApplicationStateValidationError(
                "World-owned content cannot have target_session"
            )
    elif not cleaned_campaign:
        raise ApplicationStateValidationError("campaign_id is required")
    work_object_id = _require_uuid(document_id) if document_id else uuid4()
    now = repo.now_utc()
    obj = WorkObject(
        work_object_id=work_object_id,
        kind=kind,
        campaign_id=cleaned_campaign,
        world_id=cleaned_world,
        title=_require_title(title),
        target_session=target_session,
        target_relpath=target_relpath,
        status="active",
        current_revision_id=None,
        object_revision=1,
        created_at=now,
        updated_at=now,
    )
    with checked_unit_of_work() as conn:
        if authorize_world is not None:
            authorize_world(obj.world_id)
        if authorize_allocation is not None:
            authorize_allocation(conn, obj.world_id)
        if first_save:
            if kind != "plan" or not cleaned_world or not document_id:
                raise ApplicationStateValidationError("A first save needs a World Plan allocation")
            prior = repo.first_save_allocation(
                conn, work_object_id, kind=kind, world_id=cleaned_world, title=title, campaign_id=None,
            )
            if prior is not None:
                return _require_kind(prior, kind)
        return repo.insert_work_object(conn, obj)


def create_plan(
    *,
    title: str,
    campaign_id: str | None = None,
    world_id: str | None = None,
    target_session: int | None = None,
    target_relpath: str | None = None,
    document_id: str | None = None,
) -> WorkObject:
    return create_work_object(
        kind="plan",
        title=title,
        campaign_id=campaign_id,
        world_id=world_id,
        target_session=target_session,
        target_relpath=target_relpath,
        document_id=document_id,
    )


def create_world_plan(
    *,
    title: str,
    world_id: str,
    target_relpath: str | None = None,
    document_id: str | None = None,
    authorize_allocation: Callable | None = None,
    first_save: bool = False,
) -> WorkObject:
    return create_work_object(
        kind="plan",
        title=title,
        campaign_id=None,
        world_id=world_id,
        target_session=None,
        target_relpath=target_relpath,
        document_id=document_id,
        authorize_allocation=authorize_allocation,
        first_save=first_save,
    )


def create_world_runbook(
    *,
    title: str,
    world_id: str,
    target_relpath: str | None = None,
    document_id: str | None = None,
    authorize_world: Callable[[str | None], None] | None = None,
) -> WorkObject:
    return create_work_object(
        kind="runbook",
        title=title,
        campaign_id=None,
        world_id=world_id,
        target_session=None,
        target_relpath=target_relpath,
        document_id=document_id,
        authorize_world=authorize_world,
    )


def create_runbook(
    *,
    title: str,
    campaign_id: str,
    target_session: int | None = None,
    target_relpath: str | None = None,
    document_id: str | None = None,
) -> WorkObject:
    return create_work_object(
        kind="runbook",
        title=title,
        campaign_id=campaign_id,
        target_session=target_session,
        target_relpath=target_relpath,
        document_id=document_id,
    )


def get_content_optional(document_id: str, *, connection: Connection | None = None) -> WorkObject | None:
    work_object_id = _require_uuid(document_id)
    with (checked_unit_of_work() if connection is None else nullcontext(connection)) as conn:
        obj = repo.get_work_object(conn, work_object_id)
        return None if obj is None else _require_kind(obj, None)


def get_plan(document_id: str) -> WorkObject:
    found = get_plan_optional(document_id)
    if found is None:
        raise ApplicationStateNotFoundError(
            f"workspace document not found: {document_id}"
        )
    return found


def get_plan_optional(document_id: str) -> WorkObject | None:
    found = get_content_optional(document_id)
    if found is None or found.kind != "plan":
        return None
    return found


def get_runbook(document_id: str) -> WorkObject:
    found = get_runbook_optional(document_id)
    if found is None:
        raise ApplicationStateNotFoundError(
            f"workspace document not found: {document_id}"
        )
    return found


def get_runbook_optional(document_id: str) -> WorkObject | None:
    found = get_content_optional(document_id)
    if found is None or found.kind != "runbook":
        return None
    return found


def campaign_target_owner(target_relpath: str | None) -> UUID | None:
    if not target_relpath:
        return None
    with checked_unit_of_work() as conn:
        return repo.campaign_target_owner(conn, target_relpath)


def list_world_plan_options(*, world_id: str) -> list[tuple[str, str, int]]:
    with checked_unit_of_work() as conn:
        repo.require_inventory_world(conn, world_id)
        return repo.list_world_plan_options(conn, world_id=world_id)


def list_plans(
    *,
    campaign_id: str | None = None,
    world_id: str | None = None,
    status: str | None = "active",
    limit: int | None = None,
    before: tuple[datetime, UUID] | None = None,
    title_query: str | None = None,
) -> list[WorkObject]:
    if campaign_id is not None and world_id is not None:
        raise ApplicationStateValidationError(
            "campaign_id and world_id are mutually exclusive scopes"
        )
    with checked_unit_of_work() as conn:
        if world_id is not None:
            repo.require_inventory_world(conn, world_id)
        return repo.list_work_objects(
            conn, kind="plan", campaign_id=campaign_id, world_id=world_id, status=status,
            limit=limit, before=before,
            **({"title_query": title_query} if title_query else {}),
        )


def list_runbooks(
    *,
    campaign_id: str | None = None,
    status: str | None = "active",
) -> list[WorkObject]:
    with checked_unit_of_work() as conn:
        return repo.list_work_objects(
            conn, kind="runbook", campaign_id=campaign_id, status=status
        )


def _snapshot_body(conn, obj: _StoredContentObject) -> tuple[str, str, bool, WorkingCopy | None, WorkRevision | None]:
    """Shared body selection; callers own aggregate admission and transaction scope."""
    working = repo.get_working_copy(conn, obj.work_object_id)
    committed = None
    if obj.current_revision_id is not None:
        committed = repo.get_work_revision(conn, obj.current_revision_id)
        if committed is None:
            raise ApplicationStateConflictError("committed workspace document is missing its WorkRevision")
        _require_revision_owner(obj, committed)
    if working is not None and (
        committed is None or working.content_sha256 != committed.content_sha256
    ):
        if sha256_utf8(working.markdown) != working.content_sha256:
            raise ApplicationStateIntegrityError("working copy content SHA does not match its Markdown")
        return working.markdown, working.content_sha256, True, working, committed
    if committed is not None:
        return committed.markdown, committed.content_sha256, False, working, committed
    return "", sha256_utf8(""), False, working, None


def snapshot_content(document_id: str) -> ContentSnapshot:
    work_object_id = _require_uuid(document_id)
    with checked_unit_of_work() as conn:
        obj = repo.get_work_object(conn, work_object_id)
        if obj is None:
            raise ApplicationStateNotFoundError(f"workspace document not found: {document_id}")
        return _content_snapshot(conn, _require_kind(obj, None))


def _content_snapshot(conn, obj: WorkObject) -> ContentSnapshot:
    markdown, digest, from_working, _copy, committed = _snapshot_body(conn, obj)
    layout = presentation.read(conn, committed) if obj.kind == "plan" else None
    if layout is not None and from_working:
        raise ApplicationStateConflictError(
            "composed Plan has a divergent Markdown-only working copy"
        )
    return ContentSnapshot(work_object=obj, markdown=markdown, content_sha256=digest,
                           committed_revision_n=committed.revision_n if committed and not from_working else None,
                           loaded_revision=obj.object_revision, from_working_copy=from_working,
                           page_presentation=layout)


def snapshot_plan(document_id: str) -> ContentSnapshot:
    snap = snapshot_content(document_id)
    _require_kind(snap.work_object, "plan")
    return snap


def snapshot_runbook(document_id: str) -> ContentSnapshot:
    snap = snapshot_content(document_id)
    _require_kind(snap.work_object, "runbook")
    return snap


def _require_kind_for_mutation(obj: _StoredContentObject, kind: _StoredKind) -> _StoredContentObject:
    if obj.kind != kind:
        raise ApplicationStateValidationError(
            f"workspace document kind mismatch: expected {kind}, current {obj.kind}"
        )
    return obj


def _require_world_plan_scope(obj: _StoredContentObject, world_id: str | None) -> _StoredContentObject:
    """Recheck the exact immutable World owner inside a Content transaction."""
    if world_id is None:
        return obj
    if (
        obj.kind != "plan"
        or obj.world_id != world_id
        or obj.campaign_id is not None
        or obj.target_session is not None
    ):
        raise ApplicationStateConflictError(
            f"workspace document is not owned by selected World {world_id}"
        )
    return obj


def _update_metadata(
    document_id: str,
    *,
    kind: AdmittedKind,
    title: str | None = None,
    target_session: int | None | object = None,
    expected_revision: int | None = None,
    status: str | None = None,
    target_session_set: bool = False,
    draft_title_only: bool = False,
    authorize_world: Callable[[str | None], None] | None = None,
) -> WorkObject:
    work_object_id = _require_uuid(document_id)
    with checked_unit_of_work() as conn:
        obj = repo.lock_work_object(conn, work_object_id)
        if obj is None:
            raise ApplicationStateNotFoundError(
                f"workspace document not found: {document_id}"
            )
        _require_kind_for_mutation(obj, kind)
        if expected_revision is not None and obj.object_revision != expected_revision:
            raise ApplicationStateConflictError(
                f"revision mismatch: expected {expected_revision}, current {obj.object_revision}"
            )
        if authorize_world is not None:
            authorize_world(obj.world_id)
        if draft_title_only:
            if (kind != "plan" or not obj.world_id or obj.status != "active" or obj.current_revision_id is not None
                    or repo.get_working_copy(conn, work_object_id) is not None):
                raise ApplicationStateConflictError("Adventure is no longer an empty draft")
        expected = obj.object_revision
        updates: dict = {"updated_at": repo.now_utc(), "object_revision": expected + 1}
        if title is not None:
            updates["title"] = _require_title(title)
        if target_session_set:
            updates["target_session"] = target_session
        if status is not None:
            if status not in {"active", "discarded"}:
                raise ApplicationStateValidationError(f"invalid status: {status}")
            updates["status"] = status
        updated = obj.model_copy(update=updates)
        persisted = repo.update_work_object(
            conn, updated, expected_object_revision=expected
        )
        if persisted is None:
            raise ApplicationStateConflictError(
                f"revision mismatch: concurrent {kind} update"
            )
        return persisted


def update_plan_metadata(
    document_id: str,
    *,
    title: str | None = None,
    target_session: int | None | object = None,
    expected_revision: int | None = None,
    status: str | None = None,
    target_session_set: bool = False,
    draft_title_only: bool = False,
    authorize_world: Callable[[str | None], None] | None = None,
) -> WorkObject:
    return _update_metadata(
        document_id,
        kind="plan",
        title=title,
        target_session=target_session,
        expected_revision=expected_revision,
        status=status,
        target_session_set=target_session_set,
        authorize_world=authorize_world,
        draft_title_only=draft_title_only,
    )


def _autosave_in_connection(
    conn, document_id: str, markdown: str, *, kind: _StoredKind,
    expected_revision: int | None = None, expected_world_id: str | None = None,
) -> _StoredContentObject:
    """Shared draft CAS in the caller's transaction after aggregate admission."""
    work_object_id = _require_uuid(document_id)
    content = normalize_markdown(markdown)
    digest = sha256_utf8(content)
    obj = repo.lock_work_object(conn, work_object_id)
    if obj is None:
        raise ApplicationStateNotFoundError(
            f"workspace document not found: {document_id}"
        )
    _require_kind_for_mutation(obj, kind)
    _require_world_plan_scope(obj, expected_world_id)
    if obj.status == "discarded":
        raise ApplicationStateConflictError(
            f"workspace document is discarded: {document_id}"
        )
    if expected_revision is not None and obj.object_revision != expected_revision:
        raise ApplicationStateConflictError(
            f"revision mismatch: expected {expected_revision}, current {obj.object_revision}"
        )
    if kind == "plan" and obj.current_revision_id is not None:
        current = repo.get_work_revision(conn, obj.current_revision_id)
        if current is not None:
            _require_revision_owner(obj, current)
        if presentation.read(conn, current) is not None:
            raise ApplicationStateValidationError(
                "composed Plan cannot accept a Markdown-only working copy"
            )
    existing = repo.get_working_copy(conn, work_object_id)
    wc_revision = 1 if existing is None else existing.working_copy_revision + 1
    copy = WorkingCopy(
        work_object_id=work_object_id,
        markdown=content,
        content_sha256=digest,
        base_revision_id=obj.current_revision_id,
        working_copy_revision=wc_revision,
        updated_at=repo.now_utc(),
    )
    if existing is None:
        repo.insert_working_copy(conn, copy)
    else:
        persisted_copy = repo.update_working_copy(
            conn,
            copy,
            expected_working_copy_revision=existing.working_copy_revision,
        )
        if persisted_copy is None:
            raise ApplicationStateConflictError(
                f"working copy revision mismatch: concurrent {kind} autosave"
            )
    expected = obj.object_revision
    updated = obj.model_copy(
        update={
            "object_revision": expected + 1,
            "updated_at": repo.now_utc(),
        }
    )
    persisted = repo.update_work_object(
        conn, updated, expected_object_revision=expected
    )
    if persisted is None:
        raise ApplicationStateConflictError(
            f"revision mismatch: concurrent {kind} autosave"
        )
    return persisted


def _autosave(
    document_id: str, markdown: str, *, kind: AdmittedKind,
    expected_revision: int | None = None, expected_world_id: str | None = None,
    connection: Connection | None = None,
) -> WorkObject:
    with (checked_unit_of_work() if connection is None else nullcontext(connection)) as conn:
        return _autosave_in_connection(conn, document_id, markdown, kind=kind,
                                      expected_revision=expected_revision,
                                      expected_world_id=expected_world_id)


def autosave_plan(
    document_id: str,
    markdown: str,
    *,
    expected_revision: int | None = None,
    expected_world_id: str | None = None,
    connection: Connection | None = None,
) -> WorkObject:
    """Persist a Plan draft, optionally in a caller-owned checked transaction."""
    return _autosave(
        document_id,
        markdown,
        kind="plan",
        expected_revision=expected_revision,
        expected_world_id=expected_world_id,
        connection=connection,
    )


def _commit_in_connection(
    conn,
    document_id: str,
    markdown: str,
    *,
    kind: _StoredKind,
    expected_revision: int | None = None,
    expected_world_id: str | None = None,
    title: str | None = None,
    page_presentation_changed: bool = False,
    plan_presentation=presentation.UNSET,
    authorize_world: Callable[[str | None], None] | None = None,
    authorize_commit: Callable | None = None,
) -> tuple[_StoredContentObject, WorkRevision]:
    """Use the caller's transaction; never commit or allocate another connection."""
    if page_presentation_changed and kind != "worldbuilding_source":
        raise ApplicationStateValidationError("presentation revisions are Page-only")
    canonical_title = _require_title(title) if title is not None else None
    if canonical_title is not None and (kind != "plan" or expected_world_id is None):
        raise ApplicationStateValidationError(
            "title intent requires a selected World-owned Plan"
        )
    work_object_id = _require_uuid(document_id)
    content = normalize_markdown(markdown)
    digest = sha256_utf8(content)
    obj = repo.lock_work_object(conn, work_object_id)
    if obj is None:
        raise ApplicationStateNotFoundError(
            f"workspace document not found: {document_id}"
        )
    _require_kind_for_mutation(obj, kind)
    if authorize_world is not None:
        authorize_world(obj.world_id)
    _require_world_plan_scope(obj, expected_world_id)
    if obj.status == "discarded":
        raise ApplicationStateConflictError(
            f"workspace document is discarded: {document_id}"
        )
    if plan_presentation is not presentation.UNSET and (
        kind != "plan" or expected_world_id is None or expected_revision is None
    ):
        raise ApplicationStateValidationError(
            "Plan presentation requires an exact World and revision"
        )
    current = None
    if obj.current_revision_id is not None:
        current = repo.get_work_revision(conn, obj.current_revision_id)
        if current is not None:
            _require_revision_owner(obj, current)
    layout = current_layout = None
    if kind == "plan":
        current_layout = presentation.read(conn, current)
        if current_layout is not None and (plan_presentation is None or plan_presentation is presentation.UNSET):
            raise ApplicationStateValidationError(
                "composed Plan requires an explicit retained presentation"
            )
        layout = presentation.candidate(plan_presentation, content, current_layout)
        if layout is not None and layout.schema_version != "dmb_page_presentation_v1":
            raise ApplicationStateValidationError("Plan does not support this presentation version")
        page_presentation_changed = layout != current_layout
    if expected_revision is not None and obj.object_revision != expected_revision:
        if (
            current is not None
            and current.content_sha256 == digest
            and layout == current_layout
            and (canonical_title is None or obj.title == canonical_title)
            and expected_revision == obj.object_revision - 1
        ):
            if authorize_commit is not None:
                authorize_commit(conn, obj.world_id, len(content.encode("utf-8")), True)
            return obj, current
        raise ApplicationStateConflictError(
            f"revision mismatch: expected {expected_revision}, current {obj.object_revision}"
        )
    if current is not None and current.content_sha256 == digest and not page_presentation_changed:
        if canonical_title is not None and obj.title != canonical_title:
            updated = obj.model_copy(
                update={
                    "title": canonical_title,
                    "object_revision": obj.object_revision + 1,
                    "updated_at": repo.now_utc(),
                }
            )
            if authorize_world is not None:
                authorize_world(obj.world_id)
            if authorize_commit is not None:
                authorize_commit(conn, obj.world_id, len(content.encode("utf-8")), True)
            persisted = repo.update_work_object(
                conn, updated, expected_object_revision=obj.object_revision
            )
            if persisted is None:
                raise ApplicationStateConflictError(
                    "revision mismatch: concurrent Plan title update"
                )
            return persisted, current
        if authorize_commit is not None:
            authorize_commit(conn, obj.world_id, len(content.encode("utf-8")), True)
        return obj, current
    revision_n = repo.next_revision_n(conn, work_object_id)
    revision = WorkRevision(
        work_revision_id=uuid4(),
        work_object_id=work_object_id,
        world_id=obj.world_id,
        revision_n=revision_n,
        markdown=content,
        content_sha256=digest,
        created_at=repo.now_utc(),
    )
    if authorize_world is not None:
        authorize_world(obj.world_id)
    if authorize_commit is not None:
        authorize_commit(conn, obj.world_id, len(content.encode("utf-8")), False)
    repo.insert_work_revision(conn, revision)
    if layout is not None:
        presentation.insert(conn, revision, layout)
    expected = obj.object_revision
    updated = obj.model_copy(
        update={
            "current_revision_id": revision.work_revision_id,
            "title": canonical_title if canonical_title is not None else obj.title,
            "object_revision": expected + 1,
            "updated_at": repo.now_utc(),
        }
    )
    if kind == "worldbuilding_source" and current is not None and current.content_sha256 != digest:
        # Advance before the revision trigger snapshots the ingest context.
        # Restoring old bytes must not revive evidence from an earlier save.
        conn.execute(
            "UPDATE content.page_metadata SET recap_source_revision_floor = %s WHERE work_object_id = %s",
            (updated.object_revision, work_object_id),
        )
    persisted = repo.update_work_object(
        conn, updated, expected_object_revision=expected
    )
    if persisted is None:
        raise ApplicationStateConflictError(
            f"revision mismatch: concurrent {kind} commit"
        )
    existing_copy = repo.get_working_copy(conn, work_object_id)
    repo.replace_working_copy(
        conn,
        WorkingCopy(
            work_object_id=work_object_id,
            markdown=content,
            content_sha256=digest,
            base_revision_id=revision.work_revision_id,
            working_copy_revision=(
                1
                if existing_copy is None
                else existing_copy.working_copy_revision + 1
            ),
            updated_at=repo.now_utc(),
        ),
    )
    return persisted, revision


def _commit(
    document_id: str,
    markdown: str,
    *,
    kind: AdmittedKind,
    expected_revision: int | None = None,
    expected_world_id: str | None = None,
    title: str | None = None,
    plan_presentation=presentation.UNSET,
    authorize_world: Callable[[str | None], None] | None = None,
    authorize_commit: Callable | None = None,
    connection: Connection | None = None,
) -> tuple[WorkObject, WorkRevision]:
    with (checked_unit_of_work() if connection is None else nullcontext(connection)) as conn:
        return _commit_in_connection(
            conn, document_id, markdown, kind=kind,
            expected_revision=expected_revision,
            expected_world_id=expected_world_id, title=title,
            plan_presentation=plan_presentation,
            authorize_world=authorize_world,
            authorize_commit=authorize_commit,
        )


def commit_plan(
    document_id: str,
    markdown: str,
    *,
    expected_revision: int | None = None,
    expected_world_id: str | None = None,
    title: str | None = None,
    page_presentation=presentation.UNSET,
    authorize_world: Callable[[str | None], None] | None = None,
    authorize_commit: Callable | None = None,
    connection: Connection | None = None,
) -> tuple[WorkObject, WorkRevision]:
    """Commit a World Plan, optionally in a caller-owned checked transaction."""
    return _commit(
        document_id,
        markdown,
        kind="plan",
        expected_revision=expected_revision,
        expected_world_id=expected_world_id,
        title=title,
        plan_presentation=page_presentation,
        authorize_world=authorize_world,
        authorize_commit=authorize_commit,
        connection=connection,
    )


def commit_plan_in_connection(
    conn,
    document_id: str,
    markdown: str,
    *,
    expected_revision: int,
    expected_world_id: str,
    title: str | None = None,
    page_presentation=presentation.UNSET,
) -> tuple[WorkObject, WorkRevision]:
    """Commit Plan content atomically with an owning command's durable receipt.

    The caller owns schema readiness, transaction and preceding domain locks.
    Every Content validation, CAS, revision and working-copy update is shared
    with ordinary commit_plan; this function does not commit its connection.
    """
    return _commit_in_connection(
        conn, document_id, markdown, kind="plan",
        expected_revision=expected_revision,
        expected_world_id=expected_world_id, title=title,
        plan_presentation=page_presentation,
    )


def current_committed_revision(
    document_id: str,
    *,
    kind: AdmittedKind | None = None,
) -> CommittedPlayableRevision:
    work_object_id = _require_uuid(document_id)
    with checked_unit_of_work() as conn:
        obj = repo.get_work_object(conn, work_object_id)
        if obj is None:
            raise ApplicationStateNotFoundError(
                f"workspace document not found: {document_id}"
            )
        _require_kind(obj, kind)
        if obj.current_revision_id is None:
            raise ApplicationStateConflictError(
                "runbook workspace document is not committed"
            )
        committed = repo.get_work_revision(conn, obj.current_revision_id)
        if committed is None:
            raise ApplicationStateConflictError(
                "committed workspace document is missing its WorkRevision"
            )
        _require_revision_owner(obj, committed)
        divergent = repo.working_copy_differs(conn, committed)
        return CommittedPlayableRevision(
            work_object=obj,
            work_revision=committed,
            has_divergent_working_copy=divergent,
        )


def _require_revision_n(revision_n: int) -> None:
    if not isinstance(revision_n, int) or isinstance(revision_n, bool) or revision_n <= 0:
        raise ApplicationStateValidationError("revision_n must be a positive integer")


def _read_revision_pin(
    conn, obj: WorkObject, revision_n: int, expected_sha256: str | None,
    validated_current: WorkRevision | None = None,
) -> WorkRevision:
    if validated_current is not None and validated_current.revision_n == revision_n:
        revision = validated_current
    else:
        revision = repo.get_work_revision_by_n(conn, obj.work_object_id, revision_n)
        if revision is None:
            raise ApplicationStateNotFoundError("historical revision bytes were never retained")
        _require_revision_owner(obj, revision)
    if expected_sha256 is not None and revision.content_sha256 != expected_sha256:
        raise ApplicationStateConflictError("playable content SHA mismatch")
    return revision


def exact_committed_revision(
    document_id: str,
    revision_n: int,
    *,
    kind: AdmittedKind | None = None,
    expected_sha256: str | None = None,
    expected_world_id: str | None = None,
) -> CommittedPlayableRevision:
    _require_revision_n(revision_n)
    work_object_id = _require_uuid(document_id)
    with checked_unit_of_work() as conn:
        obj = repo.get_work_object(conn, work_object_id)
        if obj is None:
            raise ApplicationStateNotFoundError(
                f"workspace document not found: {document_id}"
            )
        _require_kind(obj, kind)
        if obj.kind == "runbook" and obj.world_id is not None and expected_sha256 is None:
            raise ApplicationStateValidationError(
                "expected_sha256 is required for an exact World Runbook revision"
            )
        if expected_world_id is not None:
            expected_world = expected_world_id.strip()
            if not expected_world:
                raise ApplicationStateValidationError("expected_world_id is required")
            if obj.world_id != expected_world:
                raise ApplicationStateConflictError(
                    f"workspace document is not owned by selected World {expected_world}"
                )
        revision = _read_revision_pin(conn, obj, revision_n, expected_sha256)
        # Historical reads compare drafts against the current commit, not the pin.
        current = None
        if obj.current_revision_id == revision.work_revision_id:
            current = revision
        elif obj.current_revision_id is not None:
            current = repo.get_work_revision(conn, obj.current_revision_id)
            if current is not None:
                _require_revision_owner(obj, current)
        divergent = current is not None and repo.working_copy_differs(conn, current)
        return CommittedPlayableRevision(
            work_object=obj,
            work_revision=revision,
            has_divergent_working_copy=divergent,
        )


def read_current_world_plan_revision(
    document_id: str,
    *,
    expected_world_id: str,
    expected_revision: int,
    expected_revision_n: int,
    expected_content_sha256: str,
) -> CurrentWorldPlanRead:
    """Read the exact pinned current revision of an active World-owned Plan.

    The WorkObject row is locked for the duration of the Content transaction, so
    the ownership, active status, current revision, immutable bytes, and working
    copy divergence all describe one serialized observation.
    """

    if (
        not isinstance(expected_revision, int)
        or isinstance(expected_revision, bool)
        or expected_revision <= 0
    ):
        raise ApplicationStateValidationError(
            "expected_revision must be a positive integer"
        )
    if (
        not isinstance(expected_revision_n, int)
        or isinstance(expected_revision_n, bool)
        or expected_revision_n <= 0
    ):
        raise ApplicationStateValidationError(
            "expected_revision_n must be a positive integer"
        )
    expected_world = expected_world_id.strip()
    if not expected_world:
        raise ApplicationStateValidationError("expected_world_id is required")
    expected_digest = expected_content_sha256.strip().lower()
    if re.fullmatch(r"[0-9a-f]{64}", expected_digest) is None:
        raise ApplicationStateValidationError(
            "expected_content_sha256 must be a full SHA-256 digest"
        )

    work_object_id = _require_uuid(document_id)
    with checked_unit_of_work() as conn:
        obj = repo.lock_work_object(conn, work_object_id)
        if obj is None:
            raise ApplicationStateNotFoundError(
                f"workspace document not found: {document_id}"
            )
        if obj.object_revision != expected_revision:
            raise ApplicationStateConflictError(
                "World Plan object revision does not match the requested pin"
            )
        _require_kind(obj, "plan")
        if obj.world_id != expected_world:
            raise ApplicationStateConflictError(
                f"workspace Plan is not owned by selected World {expected_world}"
            )
        if obj.status != "active":
            raise ApplicationStateConflictError(
                f"workspace Plan is not active: {document_id}"
            )
        if obj.current_revision_id is None:
            raise ApplicationStateConflictError(
                "World Plan has no current committed revision"
            )

        committed = repo.get_work_revision(conn, obj.current_revision_id)
        if committed is None:
            raise ApplicationStateConflictError(
                "current committed World Plan revision is missing"
            )
        _require_revision_owner(obj, committed)
        if committed.revision_n != expected_revision_n:
            raise ApplicationStateConflictError(
                "World Plan current revision number does not match the requested pin"
            )
        if committed.content_sha256 != expected_digest:
            raise ApplicationStateConflictError(
                "World Plan current revision SHA does not match the requested pin"
            )

        divergent = repo.working_copy_differs(conn, committed)
        return CurrentWorldPlanRead(
            world_id=expected_world,
            document_id=obj.work_object_id,
            object_revision=obj.object_revision,
            work_revision_id=committed.work_revision_id,
            revision_n=committed.revision_n,
            markdown=committed.markdown,
            content_sha256=committed.content_sha256,
            has_divergent_working_copy=divergent,
        )


def _require_revision_owner(obj: _StoredContentObject, revision: WorkRevision) -> None:
    if revision.work_object_id != obj.work_object_id:
        raise ApplicationStateIntegrityError(
            "committed revision belongs to a different WorkObject"
        )
    if revision.world_id != obj.world_id:
        raise ApplicationStateIntegrityError(
            "committed revision World owner does not match its WorkObject"
        )
    if sha256_utf8(revision.markdown) != revision.content_sha256:
        raise ApplicationStateIntegrityError(
            "committed revision content SHA does not match its Markdown"
        )


def autosave_runbook(
    document_id: str,
    markdown: str,
    *,
    expected_revision: int | None = None,
) -> WorkObject:
    return _autosave(
        document_id, markdown, kind="runbook", expected_revision=expected_revision
    )


def commit_runbook(
    document_id: str,
    markdown: str,
    *,
    expected_revision: int | None = None,
    authorize_world: Callable[[str | None], None] | None = None,
) -> tuple[WorkObject, WorkRevision]:
    return _commit(
        document_id, markdown, kind="runbook", expected_revision=expected_revision,
        authorize_world=authorize_world,
    )


def update_runbook_metadata(
    document_id: str,
    *,
    title: str | None = None,
    target_session: int | None | object = None,
    expected_revision: int | None = None,
    status: str | None = None,
    target_session_set: bool = False,
    authorize_world: Callable[[str | None], None] | None = None,
) -> WorkObject:
    return _update_metadata(
        document_id,
        kind="runbook",
        title=title,
        target_session=target_session,
        expected_revision=expected_revision,
        status=status,
        target_session_set=target_session_set,
        authorize_world=authorize_world,
    )
