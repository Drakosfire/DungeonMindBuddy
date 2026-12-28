"""Managed World collection, inventory and graph binding."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator

from application_state.world_catalog.purge import WorldLibraryImpact
from apps.live_control_server.routes.world_deletion import WorldDeletionProvider, router as deletion_router

from apps.live_control_server.services.agent_graph_auth import enforce_native_graph_gm
from apps.live_control_server.services.world_container_registry import (
    CreateWorldContainerRequest,
    WorldContainerPublicRecord,
    WorldContainerRegistryError,
    WorldContainersListResponse,
    create_world_container,
    list_world_containers,
)
from apps.live_control_server.services.world_graph_binding import (
    BindNativeGraphRequest,
    DeactivateNativeGraphBindingRequest,
    WorldGraphBindingError,
    bind_native_graph,
    deactivate_native_graph_binding,
    initialize_empty_world_graph,
)

router = APIRouter(prefix="/api/live", tags=["world-containers"])
router.include_router(deletion_router)


@router.get("/world-containers", response_model=WorldContainersListResponse)
def get_world_containers(request: Request = None) -> WorldContainersListResponse:
    from apps.live_control_server.services import hosted_auth
    from apps.live_control_server.services.hosted_native_graph_access import revalidate_hosted_owner_collection

    if hosted_auth.deployment_environment() == hosted_auth.PRODUCTION_ENVIRONMENT:
        if request is None or getattr(request.state, "hosted_world_collection", None) != {"owner_listing": True}:
            raise HTTPException(status_code=403, detail={"code": "owned_world_access_required"})
        listing = revalidate_hosted_owner_collection(request)
        listing.deletion_available = isinstance(getattr(request.app.state, "world_deletion_provider", None),
                                                WorldDeletionProvider)
        return listing
    try:
        records = list_world_containers()
    except WorldContainerRegistryError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    return WorldContainersListResponse(
        records=[WorldContainerPublicRecord.from_record(record) for record in records]
    )


class WorldInventoryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    world_ids: list[str] = Field(min_length=1, max_length=64)

    @field_validator("world_ids")
    @classmethod
    def exact_ids(cls, ids: list[str]) -> list[str]:
        if len(set(ids)) != len(ids) or any(not key or key.strip() != key or "\x00" in key for key in ids):
            raise ValueError("Expected distinct exact World IDs.")
        return ids


@router.post("/world-containers/inventory")
def world_inventory(body: WorldInventoryRequest, request: Request) -> dict[str, WorldLibraryImpact]:
    """Missing results mean unavailable. Counts do not authorize deletion."""
    from apps.live_control_server.services.hosted_native_graph_access import read_owner_inventory

    return read_owner_inventory(request, body.world_ids)


@router.get("/world-containers/lookup", response_model=WorldContainerPublicRecord)
def lookup_hosted_world_container(
    request: Request, response: Response, managed_world_id: str
) -> WorldContainerPublicRecord | JSONResponse:
    from apps.live_control_server.services.hosted_native_graph_access import read_hosted_world_lookup

    world = read_hosted_world_lookup(request, managed_world_id)
    response.headers["Cache-Control"] = "no-store"
    if request.headers.getlist("x-buddy-world-entry") == ["1"]:
        principal = request.state.dms_principal
        return JSONResponse(
            content={
                "schema_version": "dmb_hosted_world_entry_v1",
                "status": "authenticated",
                "subject": principal.subject,
                "display_name": principal.display_name,
                "world": world.model_dump(mode="json"),
            },
            headers={"Cache-Control": "no-store"},
        )
    return world


@router.post("/world-containers", response_model=WorldContainerPublicRecord)
def post_world_container(
    body: CreateWorldContainerRequest, request: Request = None, response: Response = None,
) -> WorldContainerPublicRecord:
    from apps.live_control_server.services import hosted_auth

    if hosted_auth.deployment_environment() == hosted_auth.PRODUCTION_ENVIRONMENT:
        from application_state.errors import ApplicationStateError
        from application_state.world_catalog.hosted_creation import create_owned_world
        from apps.live_control_server.services.hosted_native_graph_access import _hosted_subject

        if request is None or getattr(request.state, "hosted_world_collection", None) != {"owner_creation": True}:
            raise HTTPException(status_code=403, detail={"code": "owned_world_access_required"})
        subject = _hosted_subject(request)
        hosted_auth.require_hosted_write_origin(request)
        if body.request_key is None:
            raise HTTPException(status_code=422, detail={"code": "creation_key_required"})
        try:
            record = create_owned_world(subject=subject, name=body.name, request_key=body.request_key).record
        except ApplicationStateError as exc:
            raise HTTPException(status_code=exc.status_code, detail={"code": "world_creation_unavailable"}) from exc
        if response is not None:
            response.headers["Cache-Control"] = "no-store"
        return WorldContainerPublicRecord.from_record(record)
    if body.request_key is not None:
        raise HTTPException(status_code=422, detail={"code": "unexpected_creation_key"})
    try:
        record = create_world_container(name=body.name)
    except WorldContainerRegistryError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    return WorldContainerPublicRecord.from_record(record)


@router.post("/world-containers/initialize-graph", response_model=WorldContainerPublicRecord)
def initialize_world_graph(request: Request, response: Response, managed_world_id: str) -> WorldContainerPublicRecord:
    from apps.live_control_server.services import hosted_auth
    from apps.live_control_server.services.hosted_native_graph_access import _hosted_subject, _owned_world

    if hosted_auth.deployment_environment() == hosted_auth.PRODUCTION_ENVIRONMENT:
        if getattr(request.state, "hosted_graph_initialization_world", None) != managed_world_id:
            raise HTTPException(status_code=403, detail={"code": "owned_world_access_required"})
        subject = _hosted_subject(request)
        hosted_auth.require_hosted_write_origin(request)
        def authorize(world_id):
            _owned_world(subject, world_id)
    else:
        enforce_native_graph_gm(request)
        def authorize(world_id):
            enforce_native_graph_gm(request)
    try:
        record = initialize_empty_world_graph(managed_world_id, authorize_world=authorize)
        authorize(managed_world_id)
    except HTTPException:
        raise
    except (WorldGraphBindingError, WorldContainerRegistryError) as exc:
        raise HTTPException(status_code=exc.status_code, detail={"code": "graph_initialization_failed", "message": str(exc)}) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail={"code": "graph_initialization_unavailable", "message": "The Graph could not be opened. Please retry."}) from exc
    response.headers["Cache-Control"] = "no-store"
    return WorldContainerPublicRecord.from_record(record)


@router.put(
    "/world-containers/{managed_world_id}/native-graph-binding",
    response_model=WorldContainerPublicRecord,
)
def put_native_graph_binding(
    managed_world_id: str,
    body: BindNativeGraphRequest,
    request: Request,
) -> WorldContainerPublicRecord:
    enforce_native_graph_gm(request)
    try:
        record = bind_native_graph(
            managed_world_id,
            native_world_id=body.native_world_id,
            expected_binding_version=body.expected_binding_version,
        )
    except (WorldGraphBindingError, WorldContainerRegistryError) as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    return WorldContainerPublicRecord.from_record(record)


@router.post(
    "/world-containers/{managed_world_id}/native-graph-binding/deactivate",
    response_model=WorldContainerPublicRecord,
)
def post_deactivate_native_graph_binding(
    managed_world_id: str,
    body: DeactivateNativeGraphBindingRequest,
    request: Request,
) -> WorldContainerPublicRecord:
    enforce_native_graph_gm(request)
    try:
        record = deactivate_native_graph_binding(
            managed_world_id,
            expected_binding_version=body.expected_binding_version,
        )
    except (WorldGraphBindingError, WorldContainerRegistryError) as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    return WorldContainerPublicRecord.from_record(record)
