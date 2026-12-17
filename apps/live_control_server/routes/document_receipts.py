"""Owner-only receipt reads. Never acquire a processing lease or recover by replay."""
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from apps.live_control_server.routes.document_processing import _authorize
from apps.live_control_server.services.document_receipts import read_receipts

router = APIRouter()


@router.get("/document-receipts")
def receipts(request: Request, managed_world_id: str, document_id: UUID):
    return _read(request, managed_world_id, document_id)


@router.get("/document-receipts/{reference}")
def exact(request: Request, managed_world_id: str, document_id: UUID, reference: UUID):
    return _read(request, managed_world_id, document_id, reference)


def _read(request, managed_world_id, document_id, reference=None):
    subject = _authorize(request, managed_world_id)
    try:
        if reference is None and request.headers.get("x-build-receipt") == "outcome":
            result = read_receipts(managed_world_id, document_id, subject, defer_support=True)
        else:
            result = read_receipts(managed_world_id, document_id, subject, reference)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(503, "Processing details are unavailable.") from exc
    if _authorize(request, managed_world_id) != subject:
        raise HTTPException(403, "Processing details are unavailable.")
    return JSONResponse(jsonable_encoder(result), headers={"Cache-Control": "private, no-store"})
