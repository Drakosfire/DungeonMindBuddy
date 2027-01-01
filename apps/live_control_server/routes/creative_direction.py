"""Owner-only Build controls for the current World's creative preference."""

from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, StrictBool

from application_state.content import direction
from apps.live_control_server.services import direction_draft
from application_state.content.types import WorkRevision
from application_state.errors import (
    ApplicationStateConflictError, ApplicationStateNotFoundError, ApplicationStateValidationError,
)
from application_state.unit_of_work import checked_unit_of_work
from apps.live_control_server.services.agent_graph_auth import enforce_native_graph_gm
from apps.live_control_server.services.hosted_native_graph_access import require_conversation_access

router = APIRouter(prefix="/api/live/worlds/{world_id}/creative-direction")


class Save(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_revision: int = Field(ge=0, strict=True)
    markdown: str
    enabled: StrictBool
    restore: UUID | None = None


def _access(request: Request, world_id: str):
    if request.query_params or getattr(request.state, "guest_conversation_world", None) is not None:
        raise HTTPException(403, "World owner required")
    require_conversation_access(request, world_id, authorize_local=enforce_native_graph_gm)


def _execute(request, response, world_id, operation, **options):
    def authorize(world):
        if world != world_id:
            raise HTTPException(403, "World mismatch")
        _access(request, world)

    authorize(world_id)
    response.headers["Cache-Control"] = "no-store"
    try:
        with checked_unit_of_work() as conn:
            result = operation(conn, world_id, authorize_world=authorize, **options)
            authorize(world_id)
            return result
    except ApplicationStateConflictError as exc:
        raise HTTPException(409, "Creative Direction changed. Reload before saving.") from exc
    except ApplicationStateNotFoundError as exc:
        raise HTTPException(404, "World or revision unavailable.") from exc
    except ApplicationStateValidationError as exc:
        raise HTTPException(422, "Check the document and try again.") from exc


@router.get("")
def read(request: Request, response: Response, world_id: str) -> direction.Direction | None:
    return _execute(request, response, world_id, direction.read)


@router.get("/history")
def history(request: Request, response: Response, world_id: str) -> list[WorkRevision]:
    return _execute(request, response, world_id, direction.history)


@router.post("")
def save(request: Request, response: Response, world_id: str, body: Save) -> direction.Direction:
    # Only owners and local GMs reach this route. Guest capacity is inapplicable.
    def commit(conn, world, size, replay):
        _access(request, world)

    return _execute(request, response, world_id, direction.save,
                    authorize_commit=commit, **body.model_dump())


@router.post("/draft")
def draft(request: Request, response: Response, world_id: str, body: direction_draft.Request):
    response.headers["Cache-Control"] = "no-store"
    return direction_draft.prepare(world_id, body, lambda world: _access(request, world))
