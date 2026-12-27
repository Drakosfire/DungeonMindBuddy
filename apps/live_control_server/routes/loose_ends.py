"""The signed-in GM's private Adventure ledger."""

import asyncio
import logging
from functools import partial
from typing import Annotated, Literal
from uuid import UUID

from anyio import CapacityLimiter, to_thread
from fastapi import APIRouter, Body, HTTPException, Path, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel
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
_HISTORY_RUN = "application/vnd.buddy.history-run+json"
_history_runs: dict[tuple[str, UUID], asyncio.Task[str | None]] = {}
logger = logging.getLogger(__name__)


class HistoryRun(BaseModel):
    scan: HistoryScan
    state: Literal["idle", "running", "failed"]
    error: str | None = None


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
async def read_history(world_id: WorldId, scan_id: UUID, request: Request, response: Response):
    show_run = request.headers.get("accept") == _HISTORY_RUN
    key = world_id, scan_id
    task = _history_runs.get(key) if show_run else None
    scan = await run_in_threadpool(_call, request, response, world_id, history_scan.read_history_scan, scan_id)
    if show_run:
        return _run_response(scan, _history_runs.get(key) or task)
    return scan


def _run_response(scan: HistoryScan, task: asyncio.Task[str | None] | None):
    error = task.result() if task is not None and task.done() and not task.cancelled() else None
    if scan.findings is not None:
        run = HistoryRun(scan=scan, state="idle")
    elif error:
        run = HistoryRun(scan=scan, state="failed", error=error)
    else:
        # A task may finish between reading the checkpoint and building this response.
        run = HistoryRun(scan=scan, state="running" if task is not None and not task.cancelled() else "idle")
    return JSONResponse(
        run.model_dump(mode="json"), media_type=_HISTORY_RUN, headers={"Cache-Control": "no-store"},
    )


def _start_history_run(request: Request, world_id: str, scan_id: UUID):
    limiter = getattr(request.app.state, "loose_end_history_workers", None)
    if limiter is None:
        # Keep slow model calls out of the thread capacity that serves navigation and progress reads.
        limiter = request.app.state.loose_end_history_workers = CapacityLimiter(4)
    step = partial(_call, request, Response(), world_id, history_scan.advance_history_scan, scan_id, model_work=True)

    async def run():
        try:
            while True:
                scan = await to_thread.run_sync(step, limiter=limiter)
                if scan.findings is not None:
                    return None
        except HTTPException as exc:
            if isinstance(exc.detail, str):
                return exc.detail
            return "Buddy could not continue the historical scan. Reopen your saved scan to resume."
        except Exception:
            logger.exception("Historical scan failed")
            return "The historical scan could not finish. You can resume from saved progress."

    key = world_id, scan_id
    loop = asyncio.get_running_loop()
    task = loop.create_task(run())
    _history_runs[key] = task

    def retire(finished):
        def forget():
            if _history_runs.get(key) is finished:
                del _history_runs[key]

        if not finished.cancelled() and finished.result():
            loop.call_later(300, forget)
        else:
            forget()

    task.add_done_callback(retire)
    return task


@router.post(HISTORY_ADVANCE_SUFFIX, response_model=HistoryScan)
async def advance_history(world_id: WorldId, scan_id: UUID, request: Request, response: Response):
    if request.headers.get("accept") == _HISTORY_RUN:
        scan = await run_in_threadpool(_call, request, response, world_id, history_scan.read_history_scan, scan_id)
        task = _history_runs.get((world_id, scan_id))
        if scan.findings is None and (task is None or task.done()):
            # An explicit GM action starts this saved scope. Each step rechecks access
            # and commits its own progress for recovery after a process restart.
            task = _start_history_run(request, world_id, scan_id)
        return _run_response(scan, task)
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
