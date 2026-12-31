"""Owner-scoped commands and side-effect-free operation recovery for enrolled pages."""
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from application_state.errors import ApplicationStateConflictError, ApplicationStateValidationError
from application_state.ingest.processing_operation import lookup
from apps.live_control_server.services import hosted_auth
from apps.live_control_server.services.document_readiness import CorpusProfileRequired, request_processing
from apps.live_control_server.services.recap_ingest_context import RecapIngestContextError

router = APIRouter()


class ProcessingRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    document_id: UUID
    managed_world_id: str = Field(min_length=1)
    request_id: UUID
    expected_revision: int = Field(strict=True, gt=0)
    expected_content_sha256: str = Field(pattern="^[a-f0-9]{64}$")
    binding: str = Field(pattern="^[a-f0-9]{64}$")
    kind: Literal["recap", "worldbuilding"]
    campaign_id: str | None = None
    session: Annotated[int, Field(strict=True, ge=1, le=2147483647)] | None = None


def _authorize(request, world):
    from apps.live_control_server.services.agent_graph_auth import enforce_native_graph_gm
    from apps.live_control_server.services.hosted_native_graph_access import (
        require_hosted_build_native_source, _hosted_subject,
    )
    if hosted_auth.deployment_environment() in hosted_auth.LOCAL_ENVIRONMENTS:
        enforce_native_graph_gm(request)
        return None
    subject = _hosted_subject(request)
    require_hosted_build_native_source(request, world)
    return subject


def _read(request, world, document, key):
    _authorize(request, world)
    result = lookup(world, document, key)
    if result is None:
        raise HTTPException(404, "Processing operation not found.")
    _authorize(request, world)
    from fastapi.encoders import jsonable_encoder
    from fastapi.responses import JSONResponse
    return JSONResponse(jsonable_encoder(result), headers={"Cache-Control": "private, no-store"})


@router.get("/document-processing")
def latest(request: Request, managed_world_id: str, document_id: UUID):
    return _read(request, managed_world_id, document_id, None)


@router.get("/document-processing/{request_id}")
def recover(request: Request, managed_world_id: str, document_id: UUID, request_id: UUID):
    return _read(request, managed_world_id, document_id, request_id)


@router.post("/document-processing")
def process(request: Request, body: ProcessingRequest):
    if request.query_params:
        raise HTTPException(400, "Unexpected processing parameters.")
    subject = _authorize(request, body.managed_world_id)
    try:
        work = request_processing(
            world_id=body.managed_world_id, document_id=str(body.document_id),
            expected_revision=body.expected_revision, expected_content_sha256=body.expected_content_sha256,
            kind=body.kind, campaign_id=body.campaign_id, session=body.session,
            request_id=body.request_id, binding_token=body.binding, subject=subject,
        )
    except CorpusProfileRequired as exc:
        raise HTTPException(409, "Upgrade the World profile to support relationships before extraction.") from exc
    except ApplicationStateValidationError as exc:
        raise HTTPException(422, "Check the document classification and target.") from exc
    except (ApplicationStateConflictError, RecapIngestContextError) as exc:
        raise HTTPException(409, "Check the saved revision, World and campaign before processing.") from exc
    except Exception as exc:
        raise HTTPException(503, "Processing could not be confirmed. Check the original request.") from exc
    wake = getattr(request.app.state, "reader_wake", None)
    if wake is not None:
        wake.notify(work)
    return _read(request, body.managed_world_id, body.document_id, body.request_id)
