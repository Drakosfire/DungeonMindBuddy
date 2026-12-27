"""The signed-in GM's private Adventure ledger."""

import asyncio
import json
import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Body, HTTPException, Path, Request, Response
from fastapi.responses import StreamingResponse
from starlette.concurrency import run_in_threadpool

from application_state.errors import ApplicationStateError
from application_state.loose_ends import history_scan, history_scope, opportunities, recap_review, scene_pins, service
from application_state.loose_ends.history_scan_types import HistoryScan, StartHistoryScan
from application_state.loose_ends.recap_review_types import Decision, Inbox, Setting
from application_state.loose_ends.types import Command, Detail, Thread

from apps.live_control_server.services.agent_graph_auth import enforce_native_graph_gm
from apps.live_control_server.services.loose_end_history_model import infer_history
from apps.live_control_server.services.hosted_native_graph_access import (
    HostedOwnerGraphPrincipal, loose_ends_principal,
)

LOOSE_ENDS_PATH = "/api/live/worlds/{world_id}/loose-ends"
LOOSE_END_PATH = LOOSE_ENDS_PATH + "/{thread_id}"
SCENE_PINS_SUFFIX = "/scene-pins/{surface}/{work_id}/{scene_id}"
SCENE_PINS_PATH = LOOSE_ENDS_PATH + SCENE_PINS_SUFFIX
SCENE_IDEAS_SUFFIX = SCENE_PINS_SUFFIX + "/ideas"
SCENE_IDEAS_PATH = LOOSE_ENDS_PATH + SCENE_IDEAS_SUFFIX
SCENE_IDEA_PATH = SCENE_IDEAS_PATH + "/{cue_id}"
OPPORTUNITIES_PATH = LOOSE_ENDS_PATH + "/opportunities"
HISTORY_CATALOG_PATH = LOOSE_ENDS_PATH + "/history/catalog"
HISTORY_REVIEW_PATH = LOOSE_ENDS_PATH + "/history/review"
HISTORY_LATEST_PATH = LOOSE_ENDS_PATH + "/history/latest"
HISTORY_SCANS_PATH = LOOSE_ENDS_PATH + "/history/scans"
HISTORY_SCAN_SUFFIX = "/history/scans/{scan_id}"
HISTORY_SCAN_PATH = LOOSE_ENDS_PATH + HISTORY_SCAN_SUFFIX
HISTORY_ADVANCE_SUFFIX = "/history/scans/{scan_id}/advance"
HISTORY_ADVANCE_PATH = LOOSE_ENDS_PATH + HISTORY_ADVANCE_SUFFIX
RECAP_REVIEWS_PATH = LOOSE_ENDS_PATH + "/recaps/reviews"
RECAP_SETTING_PATH = LOOSE_ENDS_PATH + "/recaps/setting"
RECAP_RETRY_SUFFIX = "/recaps/reviews/{work_id}/retry"
RECAP_RETRY_PATH = LOOSE_ENDS_PATH + RECAP_RETRY_SUFFIX
RECAP_DECISION_SUFFIX = "/recaps/reviews/{work_id}/versions/{result_version}/suggestions/{slot}"
RECAP_DECISION_PATH = LOOSE_ENDS_PATH + RECAP_DECISION_SUFFIX
router = APIRouter(prefix=LOOSE_ENDS_PATH, tags=["loose ends"])

WorldId = Annotated[str, Path(pattern=r"^[a-z][a-z0-9_-]{0,62}$")]
_HISTORY_STREAM = "application/x-ndjson"
_HISTORY_HEARTBEAT_SECONDS = 10
_history_steps: set[asyncio.Task] = set()
logger = logging.getLogger(__name__)


def _checked_principal(request, world_id):
    principal = loose_ends_principal(request, world_id, authorize_local=enforce_native_graph_gm)
    if principal.role != "gm":
        raise HTTPException(403, "Loose ends are private to the GM")
    if request.query_params:
        raise HTTPException(422, "Unexpected loose ends selector")
    return principal


def _call(request, response, world_id, operation, *args, write=False, model_work=False):
    principal = _checked_principal(request, world_id)
    hosted = isinstance(principal, HostedOwnerGraphPrincipal)
    identity = {"owner_subject": principal.dms_subject if hosted else None}
    if write:
        identity["actor"] = principal.subject
    if model_work:
        def authorize():
            current = loose_ends_principal(request, world_id, authorize_local=enforce_native_graph_gm)
            if current.role != "gm" or current.subject != principal.subject:
                raise HTTPException(403, "Loose end discovery is private to the GM")

        identity.update(authorize=authorize, infer=infer_history)
    try:
        result = operation(world_id, *args, **identity)
    except ApplicationStateError as exc:
        detail = str(exc) if exc.status_code < 500 else "The loose ends ledger is unavailable"
        raise HTTPException(exc.status_code, detail) from exc
    if hosted:
        loose_ends_principal(request, world_id, authorize_local=enforce_native_graph_gm)
    response.headers["Cache-Control"] = "no-store"
    return result


@router.get("", response_model=list[Thread])
def list_loose_ends(world_id: WorldId, request: Request, response: Response):
    return _call(request, response, world_id, service.list_threads)


@router.get("/{thread_id}", response_model=Detail)
def read_loose_end(world_id: WorldId, thread_id: UUID, request: Request, response: Response):
    return _call(request, response, world_id, service.read_thread, thread_id)


@router.post("", response_model=Detail)
def change_loose_end(world_id: WorldId, body: Annotated[Command, Body()], request: Request, response: Response):
    return _call(request, response, world_id, service.apply_command, body, write=True)


SceneId = Annotated[str, Path(pattern=scene_pins.SCENE_PATTERN)]


@router.get(SCENE_PINS_SUFFIX, response_model=list[scene_pins.ScenePin])
def list_scene_pins(
    world_id: WorldId, surface: scene_pins.Surface, work_id: UUID, scene_id: SceneId,
    request: Request, response: Response,
):
    return _call(request, response, world_id, scene_pins.list_pins, surface, work_id, scene_id)


@router.get(SCENE_IDEAS_SUFFIX, response_model=list[scene_pins.IdeaCue])
def list_scene_ideas(
    world_id: WorldId, surface: scene_pins.Surface, work_id: UUID, scene_id: SceneId,
    request: Request, response: Response,
):
    return _call(request, response, world_id, scene_pins.list_ideas, surface, work_id, scene_id)


@router.post(SCENE_IDEAS_SUFFIX, response_model=list[scene_pins.IdeaCue])
def pin_scene_idea(
    world_id: WorldId, surface: scene_pins.Surface, work_id: UUID, scene_id: SceneId, body: scene_pins.IdeaCue,
    request: Request, response: Response,
):
    return _call(request, response, world_id, scene_pins.change_idea, surface, work_id, scene_id, body)


@router.delete(SCENE_IDEAS_SUFFIX + "/{cue_id}", response_model=list[scene_pins.IdeaCue])
def unpin_scene_idea(
    world_id: WorldId, surface: scene_pins.Surface, work_id: UUID, scene_id: SceneId, cue_id: UUID,
    request: Request, response: Response,
):
    return _call(request, response, world_id, scene_pins.change_idea, surface, work_id, scene_id, cue_id)


@router.post("/opportunities", response_model=opportunities.Suggestions)
def suggest_opportunities(world_id: WorldId, body: opportunities.Request, request: Request, response: Response):
    return _call(request, response, world_id, opportunities.suggest, body, model_work=True)


@router.post(SCENE_PINS_SUFFIX, response_model=list[scene_pins.ScenePin])
def change_scene_pin(
    world_id: WorldId, surface: scene_pins.Surface, work_id: UUID, scene_id: SceneId,
    body: scene_pins.PinCommand, request: Request, response: Response,
):
    return _call(request, response, world_id, scene_pins.change_pin, surface, work_id, scene_id, body)


@router.get("/history/catalog", response_model=list[history_scope.CatalogRecap])
def history_catalog(world_id: WorldId, request: Request, response: Response):
    return _call(request, response, world_id, history_scope.list_scope_recaps)


@router.post("/history/review", response_model=history_scope.ScopeReview)
def review_history(world_id: WorldId, body: history_scope.HistoryScope, request: Request, response: Response):
    return _call(request, response, world_id, history_scope.review_history_scope, body)


@router.get("/history/latest", response_model=HistoryScan | None)
def latest_history(world_id: WorldId, request: Request, response: Response):
    return _call(request, response, world_id, history_scan.latest_history_scan)


@router.post("/history/scans", response_model=HistoryScan)
def start_history(world_id: WorldId, body: StartHistoryScan, request: Request, response: Response):
    return _call(request, response, world_id, history_scan.start_history_scan, body, write=True)


@router.get(HISTORY_SCAN_SUFFIX, response_model=HistoryScan)
def read_history(world_id: WorldId, scan_id: UUID, request: Request, response: Response):
    return _call(request, response, world_id, history_scan.read_history_scan, scan_id)


async def _history_step_events(request: Request, world_id: str, scan_id: UUID):
    async def advance():
        try:
            scan = await run_in_threadpool(
                _call, request, Response(), world_id, history_scan.advance_history_scan, scan_id, model_work=True,
            )
            return {"scan": scan.model_dump(mode="json")}
        except HTTPException as exc:
            return {"error": {"status": exc.status_code, "detail": exc.detail}}
        except Exception:
            logger.exception("Historical scan step failed")
            return {"error": {"status": 500, "detail": "The historical scan step could not finish."}}

    # The active step owns its database transaction even if the browser leaves.
    # A resumed scan reads that checkpoint or sees the existing concurrent-operation check.
    step = asyncio.create_task(advance())
    _history_steps.add(step)
    step.add_done_callback(_history_steps.discard)
    yield "\n"
    while not step.done():
        done, _ = await asyncio.wait((step,), timeout=_HISTORY_HEARTBEAT_SECONDS)
        if not done:
            yield "\n"
    yield json.dumps(step.result(), ensure_ascii=False) + "\n"


@router.post(HISTORY_ADVANCE_SUFFIX, response_model=HistoryScan)
async def advance_history(world_id: WorldId, scan_id: UUID, request: Request, response: Response):
    if request.headers.get("accept") == _HISTORY_STREAM:
        await run_in_threadpool(_checked_principal, request, world_id)
        return StreamingResponse(
            _history_step_events(request, world_id, scan_id), media_type=_HISTORY_STREAM,
            headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
        )
    return await run_in_threadpool(
        _call, request, response, world_id, history_scan.advance_history_scan, scan_id, model_work=True,
    )


@router.get("/recaps/reviews", response_model=Inbox)
def read_recap_reviews(world_id: WorldId, request: Request, response: Response):
    return _call(request, response, world_id, recap_review.read_inbox)


@router.post("/recaps/setting", response_model=Inbox)
def set_recap_review(world_id: WorldId, body: Setting, request: Request, response: Response):
    return _call(request, response, world_id, recap_review.update_setting, body, write=True)


@router.post(RECAP_RETRY_SUFFIX, response_model=Inbox)
def retry_recap_review(world_id: WorldId, work_id: int, request: Request, response: Response):
    return _call(request, response, world_id, recap_review.retry, work_id, write=True)


@router.post(RECAP_DECISION_SUFFIX, response_model=Inbox)
def review_recap_suggestion(
    world_id: WorldId, work_id: int, result_version: int, slot: int, body: Annotated[Decision, Body()],
    request: Request, response: Response,
):
    return _call(request, response, world_id, recap_review.review, work_id, result_version, slot, body, write=True)
