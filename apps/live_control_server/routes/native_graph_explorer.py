"""Authenticated selected-managed-World native graph explorer routes."""

from hashlib import sha256
from time import perf_counter
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import JSONResponse

from apps.live_control_server.models.native_graph_explorer import (
    NativeGraphExplorerGraphRequest,
    NativeGraphExplorerOperationRequest,
    NativeGraphExplorerPrepareRequest,
)
from apps.live_control_server.services.agent_graph_auth import (
    NativeGraphPrincipal,
)
from apps.live_control_server.services import native_graph_explorer as service
from apps.live_control_server.services.hosted_native_graph_access import (
    native_graph_explorer_dependency,
    require_explorer_access,
)


router = APIRouter(
    prefix="/api/live/native-graph-explorer",
    tags=["native-graph-explorer"],
)


def _call(operation, body, principal, *, service_guards_read=False):
    try:
        if service_guards_read:
            return operation(body, principal)
        require_explorer_access(principal, body.managed_world_id)
        with service.hosted_response_binding(principal, body.managed_world_id):
            result = operation(body, principal)
        require_explorer_access(principal, body.managed_world_id)
        return result
    except HTTPException:
        raise
    except service.NativeGraphExplorerError as exc:
        raise HTTPException(
            status_code=exc.status,
            detail={"code": exc.code, "message": str(exc), "error": str(exc)},
        ) from None
    except Exception:
        raise HTTPException(
            status_code=503,
            detail={
                "code": "native_graph_explorer_unavailable",
                "message": "The native Graph explorer could not verify the selected World or operation. The outcome is uncertain; keep the same operation ID and check its status before retrying.",
                "error": "The native Graph explorer could not verify the selected World or operation. The outcome is uncertain; keep the same operation ID and check its status before retrying.",
            },
        ) from None


@router.post("/graph")
def graph(
    body: NativeGraphExplorerGraphRequest,
    principal: Annotated[
        NativeGraphPrincipal, Depends(native_graph_explorer_dependency)
    ],
    request: Request,
    response: Response,
):
    validator = request.headers.get("x-buddy-graph-projection") if body.compact else None
    if request.headers.get("x-buddy-graph-timing") != "1":
        result = _call(service.graph, body, principal, service_guards_read=True)
        return _conditional_projection(result, validator, response)

    start = previous = perf_counter()
    metrics: list[str] = []
    core_metrics: dict[str, float] = {}

    def mark(stage: str) -> None:
        nonlocal previous
        now = perf_counter()
        metrics.append(f"{stage};dur={(now - previous) * 1000:.2f}")
        previous = now

    def measure(stage: str, seconds: float) -> None:
        core_metrics[stage] = core_metrics.get(stage, 0) + seconds

    result = _call(
        lambda payload, owner: service.graph(payload, owner, mark=mark, measure=measure),
        body, principal, service_guards_read=True,
    )
    mark("response_guard")
    projection_response = _conditional_projection(result, validator, response)
    if validator is not None:
        mark("conditional_encoding")
    metrics.append(f"route_total;dur={(previous - start) * 1000:.2f}")
    metrics.extend(f"{stage};dur={seconds * 1000:.2f}" for stage, seconds in core_metrics.items())
    timing_response = projection_response if isinstance(projection_response, Response) else response
    timing_response.headers.append("Server-Timing", ", ".join(metrics))
    return projection_response


def _conditional_projection(result, validator: str | None, response: Response):
    if validator is None:
        return result
    representation = JSONResponse(result)
    digest = sha256(representation.body).hexdigest()
    for key, value in response.headers.items():
        representation.headers[key] = value
    representation.headers["x-buddy-graph-projection"] = digest
    representation.headers["cache-control"] = "private, no-store"
    if validator == digest:
        headers = {key: value for key, value in representation.headers.items()
                   if key not in {"content-length", "content-type"}}
        return Response(status_code=204, headers=headers)
    return representation


@router.post("/prepare")
def prepare(
    body: NativeGraphExplorerPrepareRequest,
    principal: Annotated[
        NativeGraphPrincipal, Depends(native_graph_explorer_dependency)
    ],
):
    return _call(service.prepare, body, principal)


@router.post("/confirm")
def confirm(
    body: NativeGraphExplorerOperationRequest,
    principal: Annotated[
        NativeGraphPrincipal, Depends(native_graph_explorer_dependency)
    ],
):
    return _call(service.confirm, body, principal)


@router.post("/operations/read")
def read_operation(
    body: NativeGraphExplorerOperationRequest,
    principal: Annotated[
        NativeGraphPrincipal, Depends(native_graph_explorer_dependency)
    ],
):
    return _call(service.operation, body, principal)
