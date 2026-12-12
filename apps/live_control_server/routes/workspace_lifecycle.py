"""Authenticated World Trash inventory and reversible lifecycle endpoints."""

from __future__ import annotations

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field

from application_state.errors import ApplicationStateConflictError, ApplicationStateNotFoundError
from application_state.content.deletion import document_deletion
from application_state.play.lifecycle import session_deletion
from apps.live_control_server.config import (
    ManagedWorldDataRootError,
    managed_world_data_root,
    repo_root,
)
from apps.live_control_server.services.agent_graph_auth import enforce_native_graph_gm
from apps.live_control_server.services.workspace_document_registry import (
    WorkspaceDocumentRegistryError,
)
from apps.live_control_server.services.workspace_lifecycle import (
    list_world_workspace_trash,
    set_world_document_trash,
    set_world_session_trash,
)
from apps.live_control_server.services.world_container_registry import (
    WorldContainerRegistryError,
    get_world_container,
)

router = APIRouter(prefix="/api/live/world-workspace", tags=["workspace-lifecycle"])


class DocumentLifecycleRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    expected_revision: int = Field(ge=1)


class SessionLifecycleRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    expected_revision: int = Field(ge=1)
    expected_content_revision: int = Field(ge=0)


def _root():
    try:
        return managed_world_data_root(repo_root())
    except ManagedWorldDataRootError as exc:
        raise HTTPException(
            status_code=503, detail="Managed World storage is unavailable."
        ) from exc


def _raise(exc: Exception) -> None:
    if isinstance(exc, HTTPException):
        raise exc
    if isinstance(exc, WorkspaceDocumentRegistryError):
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    if isinstance(exc, WorldContainerRegistryError):
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    raise HTTPException(
        status_code=503, detail="Workspace lifecycle is unavailable."
    ) from exc


def _authorize_workspace_world(request: Request, world_id: str) -> None:
    from apps.live_control_server.services import hosted_auth
    from apps.live_control_server.services.hosted_native_graph_access import require_hosted_plan_world_context

    hosted = hosted_auth.deployment_environment() == hosted_auth.PRODUCTION_ENVIRONMENT
    if hosted:
        require_hosted_plan_world_context(request, world_id)
    else:
        enforce_native_graph_gm(request)


@router.get("/trash")
def get_world_trash(request: Request, world_id: str = Query(min_length=1)) -> dict:
    _authorize_workspace_world(request, world_id)
    try:
        inventory = list_world_workspace_trash(_root(), world_id=world_id)
    except Exception as exc:
        _raise(exc)
    _authorize_workspace_world(request, world_id)
    return inventory


@router.post("/documents/{document_id}/{action}")
def mutate_world_document_trash(
    document_id: str,
    action: Literal["trash", "restore"],
    payload: DocumentLifecycleRequest,
    request: Request,
    world_id: str = Query(min_length=1),
) -> dict:
    _authorize_workspace_world(request, world_id)

    def authorize_locked_world(locked_world: str | None) -> None:
        if locked_world != world_id:
            raise HTTPException(status_code=404, detail="Item not found in this World")
        _authorize_workspace_world(request, world_id)

    try:
        result = set_world_document_trash(
            _root(),
            world_id=world_id,
            document_id=document_id,
            expected_revision=payload.expected_revision,
            restore=action == "restore",
            authorize_world=authorize_locked_world,
        )
    except Exception as exc:
        _raise(exc)
    _authorize_workspace_world(request, world_id)
    return result


class PermanentDeleteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    confirmation: str = Field(pattern=r"^[0-9a-f]{64}$")


def _deletion(request: Request, world_id: str, operation, **kwargs):
    def authorize():
        _authorize_workspace_world(request, world_id)

    authorize()
    try:
        return operation(world_id=world_id, authorize=authorize, **kwargs)
    except (ApplicationStateConflictError, ApplicationStateNotFoundError) as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    except Exception as exc:
        _raise(exc)


@router.get("/adventures/{document_id}/deletion")
def preview_adventure_deletion(document_id: UUID, request: Request, world_id: str = Query(min_length=1)):
    return _deletion(request, world_id, document_deletion, page=False, document_id=document_id)


@router.post("/adventures/{document_id}/delete")
def delete_adventure(document_id: UUID, payload: PermanentDeleteRequest, request: Request, world_id: str = Query(min_length=1)):
    return _deletion(request, world_id, document_deletion, page=False, document_id=document_id, confirmation=payload.confirmation)


@router.get("/pages/{document_id}/deletion")
def preview_page_deletion(document_id: UUID, request: Request, world_id: str = Query(min_length=1)):
    return _deletion(request, world_id, document_deletion, page=True, document_id=document_id)


@router.post("/pages/{document_id}/delete")
def delete_page(document_id: UUID, payload: PermanentDeleteRequest, request: Request, world_id: str = Query(min_length=1)):
    return _deletion(request, world_id, document_deletion, page=True, document_id=document_id, confirmation=payload.confirmation)


@router.get("/sessions/{run_id}/deletion")
def preview_session_deletion(run_id: UUID, request: Request, world_id: str = Query(min_length=1)):
    return _deletion(request, world_id, session_deletion, run_id=run_id)


@router.post("/sessions/{run_id}/delete")
def delete_session(run_id: UUID, payload: PermanentDeleteRequest, request: Request, world_id: str = Query(min_length=1)):
    return _deletion(request, world_id, session_deletion, run_id=run_id, confirmation=payload.confirmation)


@router.post("/sessions/{run_id}/{action}")
def mutate_world_session_trash(
    run_id: UUID,
    action: Literal["trash", "restore"],
    payload: SessionLifecycleRequest,
    request: Request,
    world_id: str = Query(min_length=1),
) -> dict:
    _authorize_workspace_world(request, world_id)

    def authorize_locked_world(locked_world: str | None) -> None:
        if locked_world != world_id:
            raise HTTPException(status_code=404, detail="Item not found in this World")
        _authorize_workspace_world(request, world_id)

    try:
        root = _root()
        world = get_world_container(world_id)
        if world.world_id != world_id:
            raise WorkspaceDocumentRegistryError(
                "World identity mismatch", status_code=404
            )
        result = set_world_session_trash(
            world_id=world_id,
            run_id=str(run_id),
            expected_revision=payload.expected_revision,
            expected_content_revision=payload.expected_content_revision,
            restore=action == "restore",
            authorize_world=authorize_locked_world,
        )
    except Exception as exc:
        _raise(exc)
    _authorize_workspace_world(request, world_id)
    return result
