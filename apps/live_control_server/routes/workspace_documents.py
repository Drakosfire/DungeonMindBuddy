"""Workspace document registry API for opaque /plan authoring documents."""

from __future__ import annotations

from contextlib import nullcontext
from pathlib import Path
from datetime import datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from apps.live_control_server.config import (
    ManagedWorldDataRootError,
    managed_world_data_root,
    repo_root,
)
from apps.live_control_server.integrations.dungeonmind.native_world_source_admission import (
    NativeWorldSourceAdmissionError,
    NativeWorldSourceAdmissionStatus,
    admit_native_world_source,
    get_native_world_source_status as read_native_world_source_status,
)
from apps.live_control_server.services.hosted_native_graph_access import (
    require_hosted_document_inventory,
    require_hosted_build_page_world,
    require_hosted_build_native_source,
    require_hosted_plan_world_context,
)
from apps.live_control_server.services.workspace_document_registry import (
    CreateWorkspaceDocumentRequest,
    UpdateWorkspaceDocumentMetadataRequest,
    WorkspaceDocumentRecord,
    WorkspaceDocumentRecordAny,
    WorkspaceDocumentRegistryError,
    WorkspaceDocumentRevisionRequest,
    WorkspaceDocumentSnapshot,
    WorkspaceDocumentSnapshotAny,
    CreateWorldOwnedPlanRequestV2,
    WorldOwnedPlanRecordV2,
    WorldOwnedPlansResponseV2,
    WorldPlanOptions,
    get_world_plan_options,
    CreateWorldOwnedRunbookRequestV2,
    WorldOwnedRunbookRecordV2,
    WorldOwnedRunbooksResponseV2,
    WorkspaceCommittedRevisionAny,
    WorkspaceDocumentsListResponse,
    _UNSET,
    create_workspace_document,
    discard_workspace_document,
    get_committed_playable_revision,
    get_world_runbook_revision,
    get_workspace_document,
    get_workspace_document_snapshot,
    get_committed_page_snapshot,
    list_workspace_documents,
    list_workspace_page_campaign_tags,
    list_world_owned_plans_v2,
    create_world_owned_plan_v2,
    create_world_owned_runbook_v2,
    get_world_owned_runbook_v2,
    get_world_owned_runbook_snapshot_v2,
    list_world_owned_runbooks_v2,
    restore_workspace_document,
    update_workspace_document_metadata,
)
from apps.live_control_server.services.tiptap_markdown_write import (
    TiptapMarkdownWriteCommitRequest,
    TiptapMarkdownWriteCommitResponse,
    TiptapMarkdownWriteError,
    TiptapMarkdownWritePrepareRequest,
    TiptapMarkdownWritePrepareResponse,
    commit_tiptap_markdown_write,
    prepare_tiptap_markdown_write,
)

from uuid import UUID, NAMESPACE_URL, uuid5
from apps.live_control_server.services.agent_graph_auth import enforce_native_graph_gm
from apps.live_control_server.models.connected_page import ConnectedPageRequest
from apps.live_control_server.services.connected_page_authoring import (
    ConnectedPageError, prepare_connected_page, confirm_connected_page, get_connected_page,
)
from apps.live_control_server.services.graph_object_authoring_prepare import GraphObjectAuthoringError
from apps.live_control_server.services.source_artifact_registry import SourceArtifactRegistryError
from apps.live_control_server.services.world_graph_projection import WorldGraphProjectionServiceError


router = APIRouter(prefix="/api/live", tags=["workspace-documents"])


def _managed_world_root() -> Path:
    """Resolve file-backed World authority independently from code resources."""
    try:
        return managed_world_data_root(repo_root())
    except ManagedWorldDataRootError as exc:
        raise HTTPException(
            status_code=503,
            detail="Managed World storage is unavailable.",
        ) from exc


class NativeWorldSourceAdmissionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(ge=1)
    expected_body_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


def _record_response(record: WorkspaceDocumentRecordAny) -> dict[str, Any]:
    return record.model_dump(mode="json")


@router.get("/workspace-documents", response_model=WorkspaceDocumentsListResponse)
def get_workspace_documents(
    world_id: Annotated[str | None, Query()] = None,
    campaign_id: Annotated[str | None, Query()] = None,
    kind: Annotated[
        Literal["plan", "runbook", "worldbuilding_source"] | None, Query()
    ] = None,
    status: Annotated[Literal["active", "discarded"] | None, Query()] = "active",
) -> dict[str, Any]:
    try:
        records = list_workspace_documents(
            repo_root(),
            world_id=world_id,
            campaign_id=campaign_id,
            kind=kind,
            status=status,
        )
    except WorkspaceDocumentRegistryError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    return WorkspaceDocumentsListResponse(records=records).model_dump(mode="json")


class WorkspacePageInventoryResponse(WorkspaceDocumentsListResponse):
    campaign_tags: list[str] | None = None
    next_before_updated_at: str | None = None
    next_before_document_id: str | None = None


@router.get("/workspace-documents/pages/inventory", response_model=WorkspacePageInventoryResponse)
def get_workspace_page_inventory(
    request: Request,
    response: Response,
    world_id: Annotated[str | None, Query()] = None,
    campaign_id: Annotated[str | None, Query()] = None,
    status: Annotated[Literal["active", "discarded"] | None, Query()] = "active",
    limit: Annotated[int, Query(ge=1, le=100)] = 100,
    before_updated_at: datetime | None = None,
    before_document_id: UUID | None = None,
    title_query: Annotated[str | None, Query(min_length=1, max_length=120)] = None,
) -> WorkspacePageInventoryResponse:
    if title_query is not None and (not world_id or not title_query.strip()):
        raise HTTPException(422, "Title search requires a World and a nonblank query.")
    require_hosted_document_inventory(request, world_id)
    before = None
    if before_updated_at is not None or before_document_id is not None:
        if before_updated_at is None or before_document_id is None or before_updated_at.utcoffset() is None:
            raise HTTPException(422, "Provide both cursor values with a timezone-aware timestamp.")
        before = (before_updated_at, before_document_id)
    try:
        inventory = list_workspace_documents(
            repo_root(), world_id=world_id, campaign_id=campaign_id,
            kind="worldbuilding_source", status=status, limit=limit + 1, before=before,
            **({"title_query": title_query.strip()} if title_query else {}),
        )
        campaign_tags = None
        if before is None and title_query is None:
            if len(inventory) <= limit:
                campaign_tags = sorted({row.campaign_id for row in inventory if row.campaign_id is not None})
            else:
                campaign_tags = list_workspace_page_campaign_tags(
                    world_id=world_id, campaign_id=campaign_id, status=status,
                )
    except WorkspaceDocumentRegistryError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    require_hosted_document_inventory(request, world_id)
    response.headers["Cache-Control"] = "no-store"
    records = inventory[:limit]
    boundary = records[-1] if len(inventory) > limit else None
    return WorkspacePageInventoryResponse(
        records=records,
        campaign_tags=campaign_tags,
        next_before_updated_at=boundary.updated_at if boundary else None,
        next_before_document_id=boundary.document_id if boundary else None,
    )


def _first_save_document(request: Request, body: CreateWorkspaceDocumentRequest | CreateWorldOwnedPlanRequestV2) -> str | None:
    """The client names an attempt. Only the host can assign its document identity."""
    operation, world_id = body.first_save_id, body.world_id
    if operation is None:
        return None
    if world_id and world_id != world_id.strip():
        raise HTTPException(422, detail="Expected an exact World ID")
    if not world_id or getattr(request.state, "guest_build_world", None) is not None:
        raise HTTPException(403, detail="First save requires an authorized World")
    from apps.live_control_server.services import hosted_auth

    subject = "local"
    if hosted_auth.deployment_environment() == hosted_auth.PRODUCTION_ENVIRONMENT:
        if isinstance(body, CreateWorkspaceDocumentRequest):
            require_hosted_build_page_world(request, world_id)
        subject = request.state.dms_principal.subject
    return str(uuid5(NAMESPACE_URL, f"buddy:first-save:{subject}:{world_id}:{operation}"))


@router.post("/workspace-documents", response_model=WorkspaceDocumentRecord)
def post_workspace_document(body: CreateWorkspaceDocumentRequest, request: Request) -> dict[str, Any]:
    try:
        from apps.live_control_server.services.guest_build_access import guest_write_capacity
        guest = getattr(request.state, "guest_build_world", None)
        if body.require_processing_intent:
            import os
            from apps.live_control_server.services import hosted_auth

            if guest is not None or os.environ.get("DMB_BUILD_AUTOSAVE") != "1":
                raise HTTPException(403, detail="New Build drafts are unavailable.")
            if hosted_auth.deployment_environment() == hosted_auth.PRODUCTION_ENVIRONMENT:
                require_hosted_build_page_world(request, body.world_id)
        record = create_workspace_document(
            repo_root(),
            first_save_document=_first_save_document(request, body),
            require_processing_intent=body.require_processing_intent,
            **({"authorize_allocation": lambda conn, world: guest_write_capacity(request, conn, world, creating=True)} if guest else {}),
            title=body.title,
            campaign_id=body.campaign_id,
            kind=body.kind,
            world_id=body.world_id,
            target_session=body.target_session,
            target_relpath=body.target_relpath,
            source_domain=body.source_domain,
            document_class=body.document_class,
            authority_state=body.authority_state,
            visibility_state=body.visibility_state,
        )
    except WorkspaceDocumentRegistryError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    return _record_response(record)


@router.get("/workspace-documents/world-plans")
def get_world_owned_plans(
    world_id: Annotated[str, Query(min_length=1)],
    request: Request,
) -> WorldPlanOptions:
    require_hosted_plan_world_context(request, world_id)
    unsupported = sorted(set(request.query_params.keys()) - {"world_id"})
    if unsupported:
        raise HTTPException(
            status_code=422,
            detail=f"World Plan inventory accepts only world_id; unsupported selectors: {', '.join(unsupported)}",
        )
    try:
        _managed_world_root()
        options = get_world_plan_options(world_id)
    except WorkspaceDocumentRegistryError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    require_hosted_plan_world_context(request, world_id)
    return options


class WorldPlanInventoryPage(WorldOwnedPlansResponseV2):
    next_before_updated_at: str | None = None
    next_before_document_id: str | None = None


@router.get("/workspace-documents/world-plans/page", response_model=WorldPlanInventoryPage)
def get_world_plan_inventory_page(
    world_id: Annotated[str, Query(min_length=1)],
    limit: Annotated[int, Query(ge=1, le=100)] = 100,
    before_updated_at: datetime | None = None,
    before_document_id: UUID | None = None,
    title_query: Annotated[str | None, Query(min_length=1, max_length=120)] = None,
    request: Request = None,
) -> WorldPlanInventoryPage:
    if title_query is not None and not title_query.strip():
        raise HTTPException(422, "Enter a nonblank document title.")
    require_hosted_document_inventory(request, world_id)
    before = None
    if before_updated_at is not None or before_document_id is not None:
        if before_updated_at is None or before_document_id is None or before_updated_at.utcoffset() is None:
            raise HTTPException(422, "Provide both cursor values with a timezone-aware timestamp.")
        before = (before_updated_at, before_document_id)
    try:
        inventory = list_world_owned_plans_v2(
            _managed_world_root(), world_id=world_id, limit=limit + 1, before=before,
            **({"title_query": title_query.strip()} if title_query else {}),
        )
    except WorkspaceDocumentRegistryError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    records = inventory.records[:limit]
    boundary = records[-1] if len(inventory.records) > limit else None
    page = WorldPlanInventoryPage(
        world_id=inventory.world_id,
        records=records,
        next_before_updated_at=boundary.updated_at if boundary else None,
        next_before_document_id=boundary.document_id if boundary else None,
    )
    require_hosted_document_inventory(request, world_id)
    return page


@router.post("/workspace-documents/world-plans", response_model=WorldOwnedPlanRecordV2)
def post_world_owned_plan(body: CreateWorldOwnedPlanRequestV2, request: Request) -> dict[str, Any]:
    require_hosted_plan_world_context(request, body.world_id)
    try:
        from apps.live_control_server.services.guest_build_access import guest_write_capacity
        guest = getattr(request.state, "guest_build_world", None)
        record = create_world_owned_plan_v2(
            _managed_world_root(), world_id=body.world_id, title=body.title,
            first_save_document=_first_save_document(request, body),
            **({"authorize_allocation": lambda conn, world: guest_write_capacity(request, conn, world, creating=True)} if guest else {}),
        )
    except WorkspaceDocumentRegistryError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    return record.model_dump(mode="json")


@router.get(
    "/workspace-documents/world-runbooks",
    response_model=WorldOwnedRunbooksResponseV2,
)
def get_world_owned_runbooks(
    world_id: Annotated[str, Query(min_length=1)],
    request: Request,
) -> dict[str, Any]:
    require_hosted_plan_world_context(request, world_id)
    unsupported = sorted(set(request.query_params.keys()) - {"world_id"})
    if unsupported:
        raise HTTPException(
            status_code=422,
            detail=f"World Runbook inventory accepts only world_id; unsupported selectors: {', '.join(unsupported)}",
        )
    try:
        inventory = list_world_owned_runbooks_v2(
            _managed_world_root(), world_id=world_id
        ).model_dump(mode="json")
    except WorkspaceDocumentRegistryError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    require_hosted_plan_world_context(request, world_id)
    return inventory


@router.post(
    "/workspace-documents/world-runbooks",
    response_model=WorldOwnedRunbookRecordV2,
)
def post_world_owned_runbook(
    body: CreateWorldOwnedRunbookRequestV2, request: Request = None,
) -> dict[str, Any]:
    require_hosted_plan_world_context(request, body.world_id)
    try:
        record = create_world_owned_runbook_v2(
            _managed_world_root(), world_id=body.world_id, title=body.title,
            authorize_world=lambda world: require_hosted_plan_world_context(request, world),
        )
    except WorkspaceDocumentRegistryError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    require_hosted_plan_world_context(request, body.world_id)
    return record.model_dump(mode="json")


@router.get(
    "/workspace-documents/world-runbooks/{document_id}",
    response_model=WorldOwnedRunbookRecordV2,
)
def get_world_owned_runbook(
    document_id: str,
    world_id: Annotated[str, Query(min_length=1)],
    request: Request,
) -> dict[str, Any]:
    require_hosted_plan_world_context(request, world_id)
    unsupported = sorted(set(request.query_params.keys()) - {"world_id"})
    if unsupported:
        raise HTTPException(
            status_code=422,
            detail=f"World Runbook read accepts only world_id; unsupported selectors: {', '.join(unsupported)}",
        )
    try:
        record = get_world_owned_runbook_v2(
            _managed_world_root(), world_id=world_id, document_id=document_id
        )
    except WorkspaceDocumentRegistryError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    require_hosted_plan_world_context(request, world_id)
    return record.model_dump(mode="json")


@router.get(
    "/workspace-documents/world-runbooks/{document_id}/snapshot",
    response_model=WorkspaceDocumentSnapshotAny,
)
def get_world_owned_runbook_snapshot(
    document_id: str,
    world_id: Annotated[str, Query(min_length=1)],
    request: Request,
) -> dict[str, Any]:
    require_hosted_plan_world_context(request, world_id)
    unsupported = sorted(set(request.query_params.keys()) - {"world_id"})
    if unsupported:
        raise HTTPException(
            status_code=422,
            detail=f"World Runbook snapshot accepts only world_id; unsupported selectors: {', '.join(unsupported)}",
        )
    try:
        snapshot = get_world_owned_runbook_snapshot_v2(
            _managed_world_root(), world_id=world_id, document_id=document_id
        )
    except WorkspaceDocumentRegistryError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    require_hosted_plan_world_context(request, world_id)
    return snapshot.model_dump(mode="json")


@router.post(
    "/workspace-documents/world-runbooks/{document_id}/tiptap/prepare",
    response_model=TiptapMarkdownWritePrepareResponse,
)
def post_world_owned_runbook_tiptap_prepare(
    document_id: str,
    world_id: Annotated[str, Query(min_length=1)],
    body: TiptapMarkdownWritePrepareRequest,
    request: Request = None,
) -> dict[str, Any]:
    from apps.live_control_server.services import hosted_auth
    from apps.live_control_server.services.hosted_native_graph_access import hosted_world_media_owner

    require_hosted_plan_world_context(request, world_id)
    if (
        body.document_id != document_id
        or body.schema_version != "dmb_tiptap_markdown_write_prepare_v2"
        or body.scope_mode != "world"
        or body.world_id != world_id
    ):
        raise HTTPException(
            status_code=422,
            detail="World Runbook prepare requires matching V2 World scope and document identity",
        )
    try:
        world_root = _managed_world_root()
        get_world_owned_runbook_v2(
            world_root, world_id=world_id, document_id=document_id
        )
        response = prepare_tiptap_markdown_write(root=world_root, request=body,
            media_owner=(hosted_world_media_owner(world_id)
                         if hosted_auth.deployment_environment() == hosted_auth.PRODUCTION_ENVIRONMENT
                         else "local_operator"),
        )
    except WorkspaceDocumentRegistryError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    except TiptapMarkdownWriteError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    require_hosted_plan_world_context(request, world_id)
    return response.model_dump(mode="json")


@router.post(
    "/workspace-documents/world-runbooks/{document_id}/tiptap/commit",
    response_model=TiptapMarkdownWriteCommitResponse,
)
def post_world_owned_runbook_tiptap_commit(
    document_id: str,
    world_id: Annotated[str, Query(min_length=1)],
    body: TiptapMarkdownWriteCommitRequest,
    request: Request = None,
) -> dict[str, Any]:
    from apps.live_control_server.services import hosted_auth
    from apps.live_control_server.services.hosted_native_graph_access import hosted_world_media_owner

    def authorize_locked_runbook(locked_world):
        if locked_world != world_id:
            raise HTTPException(status_code=404, detail="Runbook not found in this World")
        require_hosted_plan_world_context(request, world_id)

    require_hosted_plan_world_context(request, world_id)
    if (
        body.document_id != document_id
        or body.schema_version != "dmb_tiptap_markdown_write_commit_v2"
        or body.scope_mode != "world"
        or body.world_id != world_id
    ):
        raise HTTPException(
            status_code=422,
            detail="World Runbook commit requires matching V2 World scope and document identity",
        )
    try:
        world_root = _managed_world_root()
        get_world_owned_runbook_v2(
            world_root, world_id=world_id, document_id=document_id
        )
        response = commit_tiptap_markdown_write(root=world_root, request=body,
            authorize_runbook_world=authorize_locked_runbook,
            media_owner=(hosted_world_media_owner(world_id)
                         if hosted_auth.deployment_environment() == hosted_auth.PRODUCTION_ENVIRONMENT
                         else "local_operator"),
        )
    except WorkspaceDocumentRegistryError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    except TiptapMarkdownWriteError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    require_hosted_plan_world_context(request, world_id)
    return response.model_dump(mode="json")


@router.get(
    "/workspace-documents/world-runbooks/{document_id}/committed-revision",
    response_model=WorkspaceCommittedRevisionAny,
)
def get_world_owned_runbook_current_revision(
    document_id: str,
    world_id: Annotated[str, Query(min_length=1)],
    request: Request,
) -> dict[str, Any]:
    require_hosted_plan_world_context(request, world_id)
    unsupported = sorted(set(request.query_params.keys()) - {"world_id"})
    if unsupported:
        raise HTTPException(
            status_code=422,
            detail=f"World Runbook revision read accepts only world_id; unsupported selectors: {', '.join(unsupported)}",
        )
    try:
        _managed_world_root()
        committed = get_world_runbook_revision(
            document_id, world_id=world_id
        )
    except WorkspaceDocumentRegistryError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    require_hosted_plan_world_context(request, world_id)
    return committed.model_dump(mode="json")


@router.get(
    "/workspace-documents/world-runbooks/{document_id}/committed-revision/{revision_n}",
    response_model=WorkspaceCommittedRevisionAny,
)
def get_world_owned_runbook_exact_revision(
    document_id: str,
    revision_n: int,
    world_id: Annotated[str, Query(min_length=1)],
    expected_sha256: Annotated[
        str, Query(min_length=64, max_length=64, pattern=r"^[0-9a-f]{64}$")
    ],
    request: Request,
) -> dict[str, Any]:
    require_hosted_plan_world_context(request, world_id)
    unsupported = sorted(
        set(request.query_params.keys()) - {"world_id", "expected_sha256"}
    )
    if unsupported:
        raise HTTPException(
            status_code=422,
            detail=f"World Runbook revision read accepts only world_id and expected_sha256; unsupported selectors: {', '.join(unsupported)}",
        )
    try:
        _managed_world_root()
        committed = get_world_runbook_revision(
            document_id,
            revision_n=revision_n,
            expected_sha256=expected_sha256,
            world_id=world_id,
        )
    except WorkspaceDocumentRegistryError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    require_hosted_plan_world_context(request, world_id)
    return committed.model_dump(mode="json")


def _require_campaign_workspace_document(document_id: str) -> WorkspaceDocumentRecordAny:
    try:
        record = get_workspace_document(repo_root(), document_id)
    except WorkspaceDocumentRegistryError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    if isinstance(record, WorldOwnedRunbookRecordV2):
        raise HTTPException(
            status_code=404,
            detail="World-owned Runbooks require the World-scoped V2 route",
        )
    return record


def _require_document_read(request: Request, record: WorkspaceDocumentRecordAny) -> None:
    from apps.live_control_server.services import hosted_auth

    if isinstance(record, WorldOwnedRunbookRecordV2):
        raise HTTPException(
            status_code=404,
            detail="World-owned Runbooks require the World-scoped V2 route",
        )
    if isinstance(record, WorldOwnedPlanRecordV2):
        require_hosted_plan_world_context(request, record.world_id)
    elif hosted_auth.deployment_environment() == hosted_auth.PRODUCTION_ENVIRONMENT:
        if record.kind != "worldbuilding_source" or not record.world_id:
            raise HTTPException(status_code=403, detail="Expected a World Page")
        require_hosted_build_page_world(request, record.world_id)


@router.get(
    "/workspace-documents/{document_id}", response_model=WorkspaceDocumentRecordAny
)
def get_workspace_document_route(document_id: str, request: Request) -> dict[str, Any]:
    try:
        record = get_workspace_document(repo_root(), document_id)
    except WorkspaceDocumentRegistryError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    _require_document_read(request, record)
    return _record_response(record)


class SavedPagePassage(BaseModel):
    model_config = ConfigDict(extra="forbid")
    record: WorkspaceDocumentRecord
    committed_markdown: str | None
    committed_content_sha256: str | None


COMPACT_EDITOR_SNAPSHOT_HEADER = "X-Buddy-Compact-Editor-Snapshot"


@router.get(
    "/workspace-documents/{document_id}/snapshot",
    response_model=WorkspaceDocumentSnapshotAny | SavedPagePassage,
)
def get_workspace_document_snapshot_route(
    document_id: str, request: Request, response: Response, background_tasks: BackgroundTasks,
    view: Literal["editor", "committed", "passage"] = "editor",
) -> WorkspaceDocumentSnapshotAny | SavedPagePassage | JSONResponse:
    try:
        reader = get_workspace_document_snapshot if view == "editor" else get_committed_page_snapshot
        snapshot = reader(repo_root(), document_id)
    except WorkspaceDocumentRegistryError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    _require_document_read(request, snapshot.record)
    if view == "editor":
        from apps.live_control_server.services import conversation_warmup

        conversation_warmup.schedule(background_tasks)
        response.headers.append("Vary", COMPACT_EDITOR_SNAPSHOT_HEADER)
        if (
            request.headers.get(COMPACT_EDITOR_SNAPSHOT_HEADER) == "1"
            and isinstance(snapshot, WorkspaceDocumentSnapshot)
            and snapshot.committed_markdown == snapshot.markdown
            and snapshot.committed_content_sha256 == snapshot.content_sha256
        ):
            payload = snapshot.model_dump(mode="json", exclude={"committed_markdown"})
            payload["committed_markdown_from_editor"] = True
            return JSONResponse(payload, headers=dict(response.headers))
    if view == "passage":
        return SavedPagePassage(
            record=snapshot.record,
            committed_markdown=snapshot.committed_markdown,
            committed_content_sha256=snapshot.committed_content_sha256,
        )
    return snapshot


@router.get(
    "/workspace-documents/{document_id}/committed-revision",
    response_model=WorkspaceCommittedRevisionAny,
)
def get_workspace_document_current_committed_revision(
    document_id: str, request: Request = None,
) -> dict[str, Any]:
    timing = getattr(request.state, "agent_read_http_timing", None) if request is not None else None
    measure_storage = timing.measure_storage if timing is not None else nullcontext
    try:
        with measure_storage("plan_revision_read"):
            committed = get_committed_playable_revision(document_id)
    except WorkspaceDocumentRegistryError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    with measure_storage("plan_revision_binding"):
        require_hosted_plan_world_context(
            request, getattr(committed, "world_id", None) if committed.kind == "plan" else None, owner_only=True
        )
    phase = timing.phase if timing is not None else nullcontext
    with phase("plan_revision_response"):
        response = committed.model_dump(mode="json")
    if timing is not None:
        timing.mark("handler_return")
    return response


@router.get(
    "/workspace-documents/{document_id}/committed-revision/{revision_n}",
    response_model=WorkspaceCommittedRevisionAny,
)
def get_workspace_document_exact_committed_revision(
    document_id: str, revision_n: int, request: Request = None
) -> dict[str, Any]:
    try:
        committed = get_committed_playable_revision(document_id, revision_n=revision_n)
    except WorkspaceDocumentRegistryError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    require_hosted_plan_world_context(
        request, getattr(committed, "world_id", None) if committed.kind == "plan" else None
    )
    return committed.model_dump(mode="json")


@router.get("/workspace-documents/{document_id}/recap-campaigns")
def get_recap_campaigns(document_id: str, request: Request, response: Response) -> dict[str, Any]:
    from apps.live_control_server.services import hosted_auth
    from apps.live_control_server.services.managed_world_graph_projection import WorldGraphProjectionServiceError
    from apps.live_control_server.services.recap_ingest_context import RecapIngestContextError, list_recap_campaigns

    record = _require_campaign_workspace_document(document_id)
    if (request.query_params or record.kind != "worldbuilding_source" or record.status != "active"
            or not record.world_id or getattr(request.state, "guest_build_world", None) is not None):
        raise HTTPException(status_code=403, detail="Campaign listing requires an active World page.")
    hosted = hosted_auth.deployment_environment() == hosted_auth.PRODUCTION_ENVIRONMENT
    if hosted:
        require_hosted_build_page_world(request, record.world_id)
    try:
        token, campaigns = list_recap_campaigns(record.world_id)
    except (RecapIngestContextError, WorldGraphProjectionServiceError) as exc:
        raise HTTPException(status_code=exc.status_code, detail="Campaign listing unavailable.") from exc
    if hosted:
        require_hosted_build_page_world(request, record.world_id)
    response.headers["Cache-Control"] = "private, no-store"
    return {"world_id": record.world_id, "binding": token, "campaign_ids": campaigns, "can_create": True}


@router.patch(
    "/workspace-documents/{document_id}", response_model=WorkspaceDocumentRecordAny
)
def patch_workspace_document_metadata(
    document_id: str,
    body: UpdateWorkspaceDocumentMetadataRequest,
    request: Request,
) -> dict[str, Any]:
    from apps.live_control_server.services import hosted_auth

    from apps.live_control_server.services.recap_ingest_context import (
        RecapIngestContextError, recap_binding_token, register_recap_campaign, resolve_verified_recap_campaign,
    )
    from apps.live_control_server.services.managed_world_graph_projection import (
        WorldGraphProjectionServiceError, resolve_managed_world_binding,
    )

    record = _require_campaign_workspace_document(document_id)
    hosted = hosted_auth.deployment_environment() == hosted_auth.PRODUCTION_ENVIRONMENT
    fields_set = body.model_fields_set - {"recap_binding"}
    if "recap_binding" in body.model_fields_set and (not body.recap_binding or not body.recap_campaign_id):
        raise HTTPException(status_code=422, detail="A listed campaign requires a World binding.")
    registering = body.register_recap_campaign is True
    if registering and (fields_set != {"recap_campaign_id", "recap_session", "expected_revision", "register_recap_campaign"}
                         or record.kind != "worldbuilding_source" or record.status != "active"
                         or not body.recap_campaign_id or len(body.recap_campaign_id) > 128
                         or body.recap_session is None
                         or record.campaign_id not in {None, record.world_id, body.recap_campaign_id}):
        raise HTTPException(status_code=422, detail="Campaign creation requires an active World page and a valid recap session")
    if getattr(record, "require_processing_intent", False) and body.expected_revision is None:
        raise HTTPException(422, detail="An enrolled page requires its saved revision.")
    plan_title = "world_id" in body.model_fields_set
    if plan_title:
        if (body.model_fields_set != {"world_id", "title", "expected_revision"}
                or not isinstance(record, WorldOwnedPlanRecordV2) or record.world_id != body.world_id
                or record.content_status != "draft" or record.status != "active"
                or not body.title or not body.title.strip() or not body.expected_revision):
            raise HTTPException(403, detail="Expected an active World Adventure draft")
        require_hosted_plan_world_context(request, record.world_id)
    classify = fields_set == {"document_class", "expected_revision"} and body.document_class == "lore"
    if hosted and not plan_title:
        if classify and (not getattr(record, "require_processing_intent", False) or getattr(request.state, "guest_build_world", None) is not None):
            raise HTTPException(403, detail="Classification requires an enrolled World page")
        if record.kind != "worldbuilding_source" or not classify and fields_set not in (
            {"title", "expected_revision"}, {"recap_campaign_id", "recap_session", "expected_revision"},
            {"recap_campaign_id", "recap_session", "expected_revision", "register_recap_campaign"},
        ):
            raise HTTPException(status_code=403, detail="Hosted Build allows a title or recap session update")
        if registering and getattr(request.state, "guest_build_world", None) is not None:
            raise HTTPException(status_code=403, detail="Only the World owner can create a campaign")
        require_hosted_build_page_world(request, record.world_id)
    recap_context = None
    if body.recap_campaign_id is not None or body.recap_session is not None:
        if not record.world_id or not body.recap_campaign_id or body.recap_session is None:
            raise HTTPException(status_code=422, detail="Recap requires a World, campaign and session")
        if not registering:
            try:
                recap_context = resolve_verified_recap_campaign(
                    managed_world_id=record.world_id, campaign_id=body.recap_campaign_id,
                )
            except RecapIngestContextError as exc:
                raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc

    def authorize_update(world):
        if plan_title:
            if world != body.world_id:
                raise HTTPException(403, detail="Adventure World changed")
            require_hosted_plan_world_context(request, world)
        elif hosted:
            require_hosted_build_page_world(request, world)
        if recap_context is not None or registering:
            try:
                binding = resolve_managed_world_binding(world)
            except WorldGraphProjectionServiceError as exc:
                raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
            if body.recap_binding and recap_binding_token(binding) != body.recap_binding:
                raise HTTPException(status_code=409, detail="World binding changed. Refresh campaigns.")
            if recap_context is not None and (binding.managed_world_id, binding.native_world_id, binding.binding_version) != (
                recap_context.managed_world_id, recap_context.native_world_id, recap_context.binding_version,
            ):
                raise HTTPException(status_code=409, detail="World Graph binding changed while saving recap settings")
            if registering:
                try:
                    register_recap_campaign(binding, body.recap_campaign_id)
                except RecapIngestContextError as exc:
                    raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc

    try:
        record = update_workspace_document_metadata(
            repo_root(),
            document_id,
            title=body.title if "title" in fields_set else _UNSET,
            target_session=body.target_session
            if "target_session" in fields_set
            else _UNSET,
            target_relpath=body.target_relpath
            if "target_relpath" in fields_set
            else _UNSET,
            document_class=body.document_class
            if "document_class" in fields_set
            else _UNSET,
            authority_state=body.authority_state
            if "authority_state" in fields_set
            else _UNSET,
            visibility_state=body.visibility_state
            if "visibility_state" in fields_set
            else _UNSET,
            expected_revision=body.expected_revision,
            recap_session=body.recap_session,
            recap_campaign_id=body.recap_campaign_id,
            authorize_world=authorize_update,
            **({"draft_title_only": True} if plan_title else {}),
        )
    except WorkspaceDocumentRegistryError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    return _record_response(record)


@router.post(
    "/workspace-documents/{document_id}/discard", response_model=WorkspaceDocumentRecordAny
)
def post_workspace_document_discard(
    document_id: str,
    body: WorkspaceDocumentRevisionRequest | None = None,
) -> dict[str, Any]:
    _require_campaign_workspace_document(document_id)
    try:
        record = discard_workspace_document(
            repo_root(),
            document_id,
            expected_revision=None if body is None else body.expected_revision,
        )
    except WorkspaceDocumentRegistryError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    return _record_response(record)


@router.post(
    "/workspace-documents/{document_id}/restore", response_model=WorkspaceDocumentRecordAny
)
def post_workspace_document_restore(
    document_id: str,
    body: WorkspaceDocumentRevisionRequest | None = None,
) -> dict[str, Any]:
    _require_campaign_workspace_document(document_id)
    try:
        record = restore_workspace_document(
            repo_root(),
            document_id,
            expected_revision=None if body is None else body.expected_revision,
        )
    except WorkspaceDocumentRegistryError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    return _record_response(record)


@router.post("/workspace-documents/{document_id}/source-artifact", response_model=dict)
def post_workspace_document_source_artifact(
    document_id: str,
    body: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Create an immutable SourceArtifact from a committed workspace revision.

    Source bytes are read from the committed BLD-02 target. Optional
    ``expected_content_sha256`` is an assertion only.
    """
    from apps.live_control_server.services.source_artifact_registry import (
        SourceArtifactRegistryError,
        create_source_artifact_from_workspace_document,
    )

    payload = body or {}
    if "markdown" in payload:
        raise HTTPException(
            status_code=422,
            detail="markdown is not accepted; source bytes are server-resolved from the committed target",
        )
    expected_revision = payload.get("expected_revision")
    if expected_revision is not None and not isinstance(expected_revision, int):
        raise HTTPException(status_code=422, detail="expected_revision must be an int")
    expected_content_sha256 = payload.get("expected_content_sha256")
    if expected_content_sha256 is not None and not isinstance(
        expected_content_sha256, str
    ):
        raise HTTPException(
            status_code=422, detail="expected_content_sha256 must be a string"
        )
    try:
        artifact = create_source_artifact_from_workspace_document(
            repo_root(),
            document_id=document_id,
            expected_revision=expected_revision,
            expected_content_sha256=expected_content_sha256,
        )
    except SourceArtifactRegistryError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    return artifact.model_dump(mode="json")


@router.get(
    "/workspace-documents/{document_id}/native-world-source",
    response_model=NativeWorldSourceAdmissionStatus,
)
def get_native_world_source_status(
    document_id: str,
    expected_revision: Annotated[int | None, Query(ge=1)] = None,
    request: Request = None,
) -> dict[str, Any]:
    try:
        status = read_native_world_source_status(
            repo_root(), document_id, expected_revision=expected_revision
        )
        require_hosted_build_native_source(request, status.world_id)
        return status.model_dump(mode="json")
    except NativeWorldSourceAdmissionError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": str(exc)},
        ) from exc


@router.post(
    "/workspace-documents/{document_id}/native-world-source",
    response_model=NativeWorldSourceAdmissionStatus,
)
def post_native_world_source_admission(
    document_id: str,
    body: NativeWorldSourceAdmissionRequest,
    request: Request = None,
) -> dict[str, Any]:
    try:
        return admit_native_world_source(
            repo_root(),
            document_id,
            expected_revision=body.expected_revision,
            expected_body_sha256=body.expected_body_sha256,
            authorize_world=lambda world: require_hosted_build_native_source(request, world),
        ).model_dump(mode="json")
    except NativeWorldSourceAdmissionError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": str(exc)},
        ) from exc

# A connected page is one retained operation. Generic Create never accepts a
# reserved ID; native publication remains the governed Graph Review owner.


class ConnectedPageConfirmation(BaseModel):
    model_config = ConfigDict(extra='forbid')
    operation_id: UUID
    world_id: str = Field(pattern=r'^[a-z0-9][a-z0-9_-]{0,62}$')
    confirm_token: str = Field(min_length=1)


from apps.live_control_server.services.connected_page_native_graph import ConnectedGraphError, NATIVE_ERRORS

_CONNECTED_ERRORS = (ConnectedGraphError,ConnectedPageError, WorkspaceDocumentRegistryError,
    TiptapMarkdownWriteError, GraphObjectAuthoringError, SourceArtifactRegistryError,
    WorldGraphProjectionServiceError) + NATIVE_ERRORS


def _connected_page_principal(request: Request, world_id: str):
    from apps.live_control_server.services.hosted_native_graph_access import (
        conversation_graph_principal, require_conversation_access,
    )

    principal = conversation_graph_principal(request, world_id, authorize_local=enforce_native_graph_gm)

    def authorize():
        require_conversation_access(request, world_id, authorize_local=enforce_native_graph_gm)

    return principal, {"authorize": authorize} if principal.auth_method == "hosted_owner" else {}


@router.post('/connected-pages/prepare')
def post_connected_page_prepare(body: ConnectedPageRequest, request: Request):
    principal, guard = _connected_page_principal(request, body.world_id)
    try:
        return prepare_connected_page(_managed_world_root(), body, principal=principal, **guard)
    except _CONNECTED_ERRORS as exc:
        raise HTTPException(status_code=getattr(exc, 'status_code', 409), detail=str(exc)) from exc


@router.post('/connected-pages/confirm')
def post_connected_page_confirm(body: ConnectedPageConfirmation, request: Request):
    principal, guard = _connected_page_principal(request, body.world_id)
    try:
        return confirm_connected_page(_managed_world_root(), body.operation_id, body.world_id, body.confirm_token, principal=principal, **guard)
    except _CONNECTED_ERRORS as exc:
        raise HTTPException(status_code=getattr(exc, 'status_code', 409), detail=str(exc)) from exc


@router.get('/connected-pages/{operation_id}')
def read_connected_page(operation_id: UUID, world_id: str, request: Request):
    principal, guard = _connected_page_principal(request, world_id)
    try:
        return get_connected_page(_managed_world_root(), operation_id, world_id, principal=principal, **guard)
    except _CONNECTED_ERRORS as exc:
        raise HTTPException(status_code=getattr(exc, 'status_code', 409), detail=str(exc)) from exc


@router.get("/workspace-documents/pages/cited-recap")
def get_cited_recap(
    request: Request, response: Response, world_id: str,
    source: Annotated[str, Query(pattern=r"^srev:[a-f0-9]{64}$")],
    digest: Annotated[str, Query(pattern=r"^[a-f0-9]{64}$")],
):
    from application_state.content.pages import cited_recap

    if getattr(request.state, "guest_build_world", None) is not None:
        raise HTTPException(403)
    require_hosted_document_inventory(request, world_id)
    result = cited_recap(world_id, source, digest)
    require_hosted_document_inventory(request, world_id)
    response.headers["Cache-Control"] = "private, no-store"
    return result
