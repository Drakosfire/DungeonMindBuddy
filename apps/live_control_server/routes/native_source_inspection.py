"""Authenticated read-only source browsing, independent of object Graph availability."""

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from contextlib import nullcontext
from dungeonmind.domain.errors import DungeonMindError
from apps.live_control_server.models.native_graph_inspection import InspectionScope
from apps.live_control_server.models.native_source_inspection import (
    NativeSourceDocumentRead, NativeSourceRead, PublishedRecapObjectsRead, PublishedRecapRead,
)
from apps.live_control_server.services import native_source_inspection as service
from apps.live_control_server.services.native_graph_explorer import NativeGraphExplorerError, hosted_response_binding
from apps.live_control_server.routes.strict_json import StrictJSONRoute

from apps.live_control_server.services.hosted_native_graph_access import native_graph_explorer_dependency, HostedGuestGraphPrincipal

def _guest_response_binding(principal, world_id):
    return hosted_response_binding(principal, world_id) if isinstance(principal, HostedGuestGraphPrincipal) else nullcontext()

router = APIRouter(
    prefix="/api/live/native-source-inspection",
    tags=["native-source-inspection"],
    route_class=StrictJSONRoute,
)


def _call(fn, body, principal):
    try:
        return JSONResponse(fn(body, principal), headers={"Cache-Control": "no-store"})
    except (ValueError, DungeonMindError) as exc:
        raise HTTPException(
            getattr(exc, "status_code", 409),
            detail={
                "code": getattr(exc, "code", "native_source_inspection_unavailable"),
                "message": "The selected source is unavailable. Refresh and inspect again.",
            },
        ) from exc


@router.post("/catalog")
def catalog(body: InspectionScope, principal=Depends(native_graph_explorer_dependency)):
    try:
        with _guest_response_binding(principal, body.managed_world_id):
            return _call(service.catalog, body, principal)
    except NativeGraphExplorerError as exc:
        raise HTTPException(status_code=exc.status, detail={"code": exc.code}) from None


@router.post("/read")
def inspect(body: NativeSourceRead, principal=Depends(native_graph_explorer_dependency)):
    try:
        with _guest_response_binding(principal, body.scope.managed_world_id):
            return _call(service.inspect, body, principal)
    except NativeGraphExplorerError as exc:
        raise HTTPException(status_code=exc.status, detail={"code": exc.code}) from None

@router.post("/document")
def document(body: NativeSourceDocumentRead, principal=Depends(native_graph_explorer_dependency)):
    try:
        with _guest_response_binding(principal, body.scope.managed_world_id):
            return _call(service.document, body, principal)
    except NativeGraphExplorerError as exc:
        raise HTTPException(status_code=exc.status, detail={"code": exc.code}) from None


@router.post("/published-recap")
def published_recap(body: PublishedRecapRead, principal=Depends(native_graph_explorer_dependency)):
    try:
        with hosted_response_binding(principal, body.managed_world_id):
            return _call(service.published_recap, body, principal)
    except NativeGraphExplorerError as exc:
        raise HTTPException(status_code=exc.status, detail={"code": exc.code}) from None


@router.post("/published-recap/objects")
def published_recap_objects(body: PublishedRecapObjectsRead, principal=Depends(native_graph_explorer_dependency)):
    try:
        with hosted_response_binding(principal, body.managed_world_id):
            return _call(service.published_recap_objects, body, principal)
    except NativeGraphExplorerError as exc:
        raise HTTPException(status_code=exc.status, detail={"code": exc.code}) from None


@router.post("/coverage")
def coverage(body: InspectionScope, principal=Depends(native_graph_explorer_dependency)):
    from apps.live_control_server.services.document_coverage import coverage as report

    if principal.role != "gm" or principal.auth_method not in {"hosted_owner", "local_operator", "local_session"}:
        raise HTTPException(status_code=403)
    from apps.live_control_server.services.hosted_native_graph_access import require_explorer_access

    require_explorer_access(principal, body.managed_world_id)
    response = _call(report, body, principal)
    require_explorer_access(principal, body.managed_world_id)
    return response
