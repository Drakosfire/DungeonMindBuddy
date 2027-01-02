"""Authenticated conversation history and explicit APP-owned continuation."""

from collections import OrderedDict
from contextlib import nullcontext
from hashlib import sha256
import json
import logging
from threading import Lock
from time import monotonic
from typing import Literal
from uuid import UUID
from fastapi.responses import JSONResponse
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, Response
from application_state.agent_conversation import library
from application_state.agent_conversation.creative_management import Edit as CreativeEdit
from application_state.agent_conversation.offer_lineage import BUILD_HISTORY_LIMIT, WORLD_HISTORY_LIMIT
from application_state.errors import ApplicationStateError
from application_state.agent_conversation.retry import AuthoringRetryRequiredError
from apps.live_control_server.services import conversation_warmup
from apps.live_control_server.services.agent_graph_auth import enforce_native_graph_gm
from apps.live_control_server.services.hosted_native_graph_access import require_conversation_access
from apps.live_control_server.routes.agent import _verified_world_id, _conversation_service
from apps.live_control_server.services.conversation_connection import turn_connection
from apps.live_control_server.services.agent_turn_http_timing import AgentReadHttpTiming
from application_state.agent_conversation.types import (
    ArchiveCommand, ConversationCommandReceipt, ConversationDeleteCommand, ConversationTrashCommand, ReopenCommand,
)
from apps.live_control_server.services.conversation_erasure import finish_conversation_erasure

router = APIRouter(
    prefix="/api/live/agent/worlds/{world_id}/conversations",
    tags=["conversation library"],
)


def _selectors_match(request, allowed):
    return set(request.query_params) <= set(allowed) and all(
        len(request.query_params.getlist(k)) == 1 for k in request.query_params
    )


def scope(request, world, allowed):
    require_conversation_access(request, world, authorize_local=enforce_native_graph_gm)
    if not _selectors_match(request, allowed):
        raise HTTPException(422, detail="Unexpected or repeated conversation selector")
    return _verified_world_id(world)


def _require_signed_in_history(request):
    if getattr(request.state, "guest_conversation_world", None) is not None:
        raise HTTPException(403, detail="Saved turn inspection requires a signed-in World")


def _saved_turn_scope(request, world, allowed):
    verified_world = scope(request, world, allowed)
    _require_signed_in_history(request)
    return verified_world


def _active_history_scope(request, world, allowed, *, signed_in=False):
    if not _selectors_match(request, allowed):
        return scope(request, world, allowed)
    try:
        owned_world = require_conversation_access(
            request, world, authorize_local=enforce_native_graph_gm, read_owned_world=True,
        )
    except HTTPException as exc:
        if exc.status_code != 503:
            raise
        # Recheck access through the usual scope to preserve distinct metadata errors.
        verified_world = scope(request, world, allowed)
    else:
        verified_world = (
            _verified_world_id(world, owned_world=owned_world) if owned_world is not None
            else _verified_world_id(world)
        )
    if signed_in:
        _require_signed_in_history(request)
    return verified_world


def _statement_authorizer(request, world):
    def authorize(frames):
        from apps.live_control_server.services.hosted_native_graph_access import conversation_graph_principal
        from apps.live_control_server.services.native_statement_delivery import visible_answers

        principal = conversation_graph_principal(request, world, authorize_local=enforce_native_graph_gm)
        return visible_answers(world, principal, frames)

    return authorize


def call(function, *args, **kwargs):
    try:
        return function(*args, **kwargs)
    except AuthoringRetryRequiredError as exc:
        raise HTTPException(exc.status_code, detail={"code":"build_authoring_retry_required","message":str(exc)}) from exc
    except ApplicationStateError as exc:
        raise HTTPException(exc.status_code, detail=str(exc)) from exc


async def _no_inverse_arguments(request: Request):
    if await request.body():
        raise HTTPException(422, detail="Undo accepts only the saved turn")


@router.post("/{conversation_id}/turns/{turn_id}/undo", dependencies=[Depends(_no_inverse_arguments)])
def undo_saved_action(world_id: str, conversation_id: UUID, turn_id: UUID, request: Request):
    from application_state.agent_conversation.loose_end_action import KEY as LOOSE_ENDS
    from apps.live_control_server.services.conversation_opening import undo_action
    from apps.live_control_server.services.hosted_native_graph_access import conversation_graph_principal

    world = _saved_turn_scope(request, world_id, set())
    principal = conversation_graph_principal(request, world, authorize_local=enforce_native_graph_gm)
    if principal.role != "gm" or principal.auth_method not in {"hosted_owner", "local_operator", "local_session"}:
        raise HTTPException(403, detail="Only the World owner can undo a saved action")
    required_capability = None if principal.auth_method == "hosted_owner" else LOOSE_ENDS
    receipt = call(undo_action, world, conversation_id, turn_id, principal, required_capability=required_capability)
    require_conversation_access(request, world, authorize_local=enforce_native_graph_gm)
    return {"turn_id": turn_id, "undo": receipt}


@router.get("")
def list_conversations(
    world_id: str,
    request: Request,
    status: str = Query("all", pattern="^(all|recent|archived|explicitly_archived|trashed)$"),
    limit: int = Query(25, ge=1, le=50),
    before: str | None = Query(None, max_length=100),
):
    world = scope(request, world_id, {"status", "limit", "before"})
    return call(library.list_library, world, status=status, limit=limit, before=before)


_dialogue_warmup_lock = Lock()
_dialogue_warmup_snapshots = OrderedDict()
_DIALOGUE_WARMUP_SNAPSHOT_LIMIT = 16
_dialogue_warmup_logger = logging.getLogger("uvicorn.error")


def _warm_measured_dialogue(service, world, conversation, pointer_revision, slots, timing: AgentReadHttpTiming | None):
    measure = timing.measure_storage if timing is not None else nullcontext
    surface = "adventure" if slots is None else "build"
    with measure(f"{surface}_dialogue_warmup"):
        outcome = _warm_dialogue_snapshot(service, world, conversation, pointer_revision, slots)
    if timing is not None:
        timing.warmup[surface] = outcome


def _warm_dialogue_snapshot(service, world, conversation, pointer_revision, slots):
    if not _dialogue_warmup_lock.acquire(blocking=False):
        return "lock_busy"
    started = monotonic()
    # Build projections depend on the latest slots. Adventure only primes
    # exact validation once per selection, never once per reply.
    kind = "adventure" if slots is None else "build"
    key = (world, conversation, pointer_revision, slots)
    try:
        if key in _dialogue_warmup_snapshots:
            return "already_warm"
        pointer = service.get_world_pointer(world)
        if (pointer.active_conversation_id, pointer.revision) != (conversation, pointer_revision):
            return "pointer_changed"
        if slots is None:
            service.opening_context(world, conversation)
        else:
            service.list_build_dialogue(world, conversation)
        _dialogue_warmup_snapshots[key] = None
        if len(_dialogue_warmup_snapshots) > _DIALOGUE_WARMUP_SNAPSHOT_LIMIT:
            _dialogue_warmup_snapshots.popitem(last=False)
        _dialogue_warmup_logger.info(
            f"buddy_{kind}_dialogue_warmup status=ready elapsed_ms=%.1f",
            (monotonic() - started) * 1000,
        )
        return "ready"
    except Exception as exc:
        _dialogue_warmup_logger.warning(
            f"buddy_{kind}_dialogue_warmup status=error error_type=%s elapsed_ms=%.1f",
            type(exc).__name__, (monotonic() - started) * 1000,
        )
        return "error"
    finally:
        _dialogue_warmup_lock.release()


@router.get("/turn-outcome")
def turn_outcome(
    world_id: str,
    request: Request,
    response: Response,
    client_turn_id: str = Query(),
    view: Literal["status"] | None = Query(None),
    expected_conversation_id: UUID | None = Query(None),
):
    from application_state.agent_conversation.types import world_turn_key

    world = _saved_turn_scope(request, world_id, {"client_turn_id", "expected_conversation_id", "view"})
    client_turn_id = client_turn_id.strip()
    if not 1 <= len(client_turn_id) <= 128:
        raise HTTPException(422, detail="Invalid client turn identity")
    response.headers["Cache-Control"] = "no-store"
    if view == "status":
        return call(library.read_turn_status, world, client_turn_id,
                    expected_conversation_id=expected_conversation_id)
    outcome = call(
        library.read_saved_outcome, world, world_turn_key(world, client_turn_id),
        expected_conversation_id=expected_conversation_id, statement_authorizer=_statement_authorizer(request, world),
    )
    if outcome is None:
        return {"status": "unseen"}
    _project_loose_end_reply(request, outcome)
    return {"status": "found", "saved_turn": outcome}


def _project_loose_end_reply(request, message):
    if request.headers.get("x-buddy-loose-ends") == "1":
        return
    message.pop("saved_loose_end", None)
    question = message.get("user_question")
    if question and any(choice["kind"] in {"Pin to card", "Track in ledger"} for choice in question["choices"]):
        message.pop("user_question")


def _project_selected_passages(request, rows):
    formats = {item.strip() for item in request.headers.get("accept", "").split(",")}
    if "application/vnd.buddy.selected-passage-v1+json" not in formats:
        for row in rows:
            row.pop("selected_passage", None)


@router.get("/active/messages")
def active_messages(
    world_id: str,
    request: Request,
    background_tasks: BackgroundTasks,
    limit: int = Query(50, ge=1, le=100),
    before_sequence: int | None = Query(None, gt=0),
    retry_lineage: bool = Query(False),
    warm_conversation: UUID | None = Query(None),
    warm_revision: int | None = Query(None, ge=0),
    warm_surface: Literal["build", "adventure"] | None = Query(None),
    view: Literal["selection"] | None = Query(None),
    first_turn_id: str | None = Query(None, pattern=r"^[a-zA-Z0-9_-]{1,128}$"),
):
    timing = getattr(request.state, "agent_read_http_timing", None)
    measure = timing.measure_storage if timing is not None else nullcontext
    # Separate transactions on one session. Release before background work.
    with turn_connection(request, history=True):
        with measure("route_scope"):
            if view == "selection":
                world = _active_history_scope(request, world_id, {"view", "first_turn_id"}, signed_in=True)
                selectors = {"first_turn_id": first_turn_id} if first_turn_id is not None else {}
                return JSONResponse(call(library.read_active_selection, world, **selectors),
                                    headers={"Cache-Control": "no-store"})
            if warm_conversation is not None or warm_revision is not None or warm_surface is not None:
                world = _active_history_scope(
                    request, world_id, {"warm_conversation", "warm_revision", "warm_surface"}, signed_in=True,
                )
                if warm_conversation is None or warm_revision is None:
                    raise HTTPException(422, detail="Conversation warming requires the exact selection")
                # An empty slot tuple primes Build once per selection. Normal
                # history refreshes retain their exact nonempty slot keys.
                slots = () if warm_surface == "build" else None
                background_tasks.add_task(
                    _warm_measured_dialogue, _conversation_service(request), world,
                    warm_conversation, warm_revision, slots, timing,
                )
                return Response(status_code=204, headers={"Cache-Control": "no-store"})
            world = _active_history_scope(request, world_id, {"limit", "before_sequence", "retry_lineage"})
        options = {"limit": limit, "before_sequence": before_sequence}
        if retry_lineage:
            options["retry_lineage"] = True
        with measure("active_message_app_read"):
            page = call(library.read_active_messages, world, statement_authorizer=_statement_authorizer(request, world), **options)
    # Older open tabs reject an entire history page on unknown fields.
    if retry_lineage and "application/vnd.buddy.placement-v1+json" not in request.headers.get("accept", "").split(","):
        for message in page["messages"]:
            message.pop("build_chat_only", None)
    for message in page["messages"]:
        _project_loose_end_reply(request, message)
    _project_selected_passages(request, page["messages"])
    if timing is not None:
        timing.rows = len(page["messages"])

    if before_sequence is None and limit >= BUILD_HISTORY_LIMIT and page.get("active_conversation_id"):
        rows = page["messages"][-BUILD_HISTORY_LIMIT:]
        # A Build reply can be newest when reopening a shared Adventure chat.
        # Prime its longer opening once per pointer, even after six Build turns.
        if (rows and rows[-1]["status"] == "completed"
                and rows[-1]["provenance"]["surface_id"] in {"plan", "build"}
                and any(row["status"] == "completed" and row["provenance"]["surface_id"] == "plan"
                        for row in page["messages"][-WORLD_HISTORY_LIMIT:])):
            background_tasks.add_task(
                _warm_measured_dialogue, _conversation_service(request), world,
                UUID(page["active_conversation_id"]), page["pointer_revision"], None, timing,
            )
        if rows and rows[-1]["status"] not in {"accepted", "running"} and any(
            row["status"] == "completed" and row["provenance"]["surface_id"] == "build"
            for row in rows
        ):
            background_tasks.add_task(
                _warm_measured_dialogue,
                _conversation_service(request),
                world,
                UUID(page["active_conversation_id"]),
                page["pointer_revision"],
                tuple((row["turn_id"], row["revision"], row["status"]) for row in rows),
                timing,
            )
    if before_sequence is None and limit >= BUILD_HISTORY_LIMIT:
        conversation_warmup.schedule(background_tasks)

    if timing is not None:
        timing.mark("handler_return")
    return page


@router.get("/{conversation_id:uuid}/messages")
def messages(
    world_id: str,
    conversation_id: UUID,
    request: Request,
    limit: int = Query(50, ge=1, le=100),
    before_sequence: int | None = Query(None, gt=0),
):
    world = scope(request, world_id, {"limit", "before_sequence"})
    page = call(library.read_messages, world, conversation_id, limit=limit, before_sequence=before_sequence,
                statement_authorizer=_statement_authorizer(request, world))
    _project_selected_passages(request, page["messages"])
    return page


@router.get("/{conversation_id}/turns")
def turns(
    world_id: str,
    conversation_id: UUID,
    request: Request,
    response: Response,
    limit: int = Query(50, ge=1, le=100),
    before_sequence: int | None = Query(None, gt=0),
    view: Literal["full", "digest", "saved"] | None = Query(None),
):
    selectors = {"limit", "before_sequence", "view"}
    if view == "saved":
        world = _saved_turn_scope(request, world_id, selectors)
        response.headers["Cache-Control"] = "no-store"
        page = call(library.read_saved_turns, world, conversation_id, limit=limit, before_sequence=before_sequence,
                    statement_authorizer=_statement_authorizer(request, world))
        for turn in page["turns"]:
            _project_loose_end_reply(request, turn)
        return page
    world = scope(request, world_id, selectors)
    page = call(
        library.read_turns,
        world,
        conversation_id,
        limit=limit,
        before_sequence=before_sequence,
        statement_authorizer=_statement_authorizer(request, world),
    )

    _project_selected_passages(request, page["turns"])
    if view is None:
        return page
    encoded = json.dumps(page, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    digest = sha256(encoded.encode("ascii")).hexdigest()
    if view == "full":
        return {**page, "page_sha256": digest}
    return {
        "schema": "dmb_conversation_library_turn_digest_v1",
        "world_id": page["world_id"],
        "conversation_id": page["conversation_id"],
        "next_before_sequence": page["next_before_sequence"],
        "page_sha256": digest,
    }


@router.get("/{conversation_id}/name")
def name(world_id: str, conversation_id: UUID, request: Request):
    return call(library.get_name, scope(request, world_id, ()), conversation_id)


@router.put("/{conversation_id}/name")
def rename(
    world_id: str, conversation_id: UUID, body: library.NameChange, request: Request
):
    world = scope(request, world_id, ())
    from apps.live_control_server.services import hosted_auth

    if hosted_auth.deployment_environment() in hosted_auth.LOCAL_ENVIRONMENTS:
        return call(library.rename, world, conversation_id, body)

    def recheck_owner():
        require_conversation_access(request, world, authorize_local=enforce_native_graph_gm)

    return call(library.rename, world, conversation_id, body, authorize_write=recheck_owner)


@router.get("/{conversation_id}/retry-context")
def retry_context(
    world_id: str, conversation_id: UUID, request: Request, turn_ids: str
):
    from application_state.agent_conversation.retry import read_context

    timing = getattr(request.state, "agent_read_http_timing", None)
    measure = timing.measure_storage if timing is not None else nullcontext
    with measure("route_scope"):
        world = scope(request, world_id, {"turn_ids"})
    parts = turn_ids.split(",")
    if not 1 <= len(parts) <= 100:
        raise HTTPException(422, detail="Select one to 100 turns")
    try:
        ids = [UUID(value) for value in parts]
    except ValueError as exc:
        raise HTTPException(422, detail="Invalid retry turn identity") from exc
    with measure("history_retry_context_read"):
        result = call(read_context, world, conversation_id, ids)
    if timing is not None:
        timing.rows = len(result["turns"])
        timing.mark("handler_return")
    return result


@router.get("/{conversation_id}/turns/{turn_id}/retry-attempts")
def retry_attempts(
    world_id: str,
    conversation_id: UUID,
    turn_id: UUID,
    request: Request,
    limit: int = Query(50, ge=1, le=50),
    before_sequence: int | None = Query(None, gt=0),
):
    world = scope(request, world_id, {"limit", "before_sequence"})
    result = call(
        library.read_retry_attempts,
        world,
        conversation_id,
        turn_id,
        limit=limit,
        before_sequence=before_sequence,
        statement_authorizer=_statement_authorizer(request, world),
    )
    require_conversation_access(request, world, authorize_local=enforce_native_graph_gm)
    return result


@router.get("/{conversation_id}/turns/{turn_id}/discussion-retry-input")
def discussion_retry_input(world_id: str, conversation_id: UUID, turn_id: UUID, request: Request, response: Response, revision: int = Query(..., ge=1)):
    from application_state.agent_conversation.retry import read_discussion_retry_input
    from apps.live_control_server.services import hosted_auth

    result = call(read_discussion_retry_input, scope(request, world_id, {"revision"}), conversation_id, turn_id, revision)
    if hosted_auth.deployment_environment() not in hosted_auth.LOCAL_ENVIRONMENTS:
        require_conversation_access(request, world_id, authorize_local=enforce_native_graph_gm)
    response.headers["Cache-Control"] = "no-store"
    return result


@router.post("/{conversation_id}/resume", response_model=ConversationCommandReceipt)
def resume(world_id: str, conversation_id: UUID, body: ReopenCommand, request: Request):
    world = scope(request, world_id, ())
    if body.world_id != world or body.conversation_id != conversation_id:
        raise HTTPException(422, detail="Resume command differs from this World or conversation")
    from apps.live_control_server.services import hosted_auth

    service = _conversation_service(request)
    if hosted_auth.deployment_environment() in hosted_auth.LOCAL_ENVIRONMENTS:
        return call(service.reopen_conversation, body)

    def recheck_owner():
        require_conversation_access(request, world, authorize_local=enforce_native_graph_gm)

    result = call(service.reopen_conversation, body, authorize_write=recheck_owner)
    recheck_owner()
    return result


@router.post("/{conversation_id}/archive", response_model=ConversationCommandReceipt)
def archive(world_id: str, conversation_id: UUID, body: ArchiveCommand, request: Request):
    world = scope(request, world_id, ())
    if body.world_id != world or body.conversation_id != conversation_id:
        raise HTTPException(422, detail="Archive command differs from this World or conversation")
    from apps.live_control_server.services import hosted_auth

    service = _conversation_service(request)
    if hosted_auth.deployment_environment() in hosted_auth.LOCAL_ENVIRONMENTS:
        return call(service.archive_conversation, body)

    def recheck_owner():
        require_conversation_access(request, world, authorize_local=enforce_native_graph_gm)

    result = call(service.archive_conversation, body, authorize_write=recheck_owner)
    recheck_owner()
    return result


@router.post("/{conversation_id}/trash", response_model=ConversationCommandReceipt)
@router.post("/{conversation_id}/restore", response_model=ConversationCommandReceipt)
def set_trash(world_id: str, conversation_id: UUID, body: ConversationTrashCommand, request: Request):
    world = scope(request, world_id, ())
    if body.world_id != world or body.conversation_id != conversation_id:
        raise HTTPException(422, detail="Lifecycle command differs from this World or conversation")
    from apps.live_control_server.services import hosted_auth

    service = _conversation_service(request)
    restore = request.url.path.endswith("/restore")
    if hosted_auth.deployment_environment() in hosted_auth.LOCAL_ENVIRONMENTS:
        return call(service.set_conversation_trash, body, restore=restore)

    def recheck_owner():
        require_conversation_access(request, world, authorize_local=enforce_native_graph_gm)

    result = call(service.set_conversation_trash, body, restore=restore, authorize_write=recheck_owner)
    recheck_owner()
    return result


@router.post("/{conversation_id}/delete", response_model=ConversationCommandReceipt)
def delete_conversation(world_id: str, conversation_id: UUID, body: ConversationDeleteCommand, request: Request):
    world = scope(request, world_id, ())
    if body.world_id != world or body.conversation_id != conversation_id:
        raise HTTPException(422, detail="Delete command differs from this World or conversation")
    service = _conversation_service(request)

    def recheck_owner():
        require_conversation_access(request, world, authorize_local=enforce_native_graph_gm)

    result = call(service.delete_conversation, body, authorize_write=recheck_owner)
    call(finish_conversation_erasure, conversation_id)
    recheck_owner()
    return result


def _creative_owner(request: Request, world_id: str):
    world = world_id
    from application_state.agent_conversation.conversation_objective import actor_key
    from apps.live_control_server.services.hosted_native_graph_access import conversation_graph_principal
    from application_state.agent_conversation.creative_decisions import decision_scope

    _require_signed_in_history(request)
    if request.query_params:
        raise HTTPException(422, detail="Unexpected decision selector")
    principal = conversation_graph_principal(request, world, authorize_local=enforce_native_graph_gm)
    if principal.role != "gm" or principal.auth_method not in ("local_operator", "local_session", "hosted_owner"):
        raise HTTPException(403, detail="Only the World GM can manage preparation")
    verified = _verified_world_id(world)
    if verified != world:
        raise HTTPException(403, detail="World scope changed")
    from application_state.agent_conversation.creative_grounding import Grounding
    from apps.live_control_server.services.native_statement_clause_reads import revision_readers

    scope = decision_scope(world, actor_key(principal.subject), hosted=principal.auth_method == "hosted_owner")
    return Grounding(scope, revision_readers(principal))


def _creative_library(request, world, access, change=None):
    owner = access.scope
    from application_state.agent_conversation.creative_capture import authorized_pair
    from application_state.agent_conversation.creative_library import entries
    from application_state.agent_conversation.creative_management import apply
    from application_state.unit_of_work import checked_unit_of_work

    with checked_unit_of_work() as conn:
        def authorize(scope, row):
            return authorized_pair(conn, scope, row, grounding=access)

        if change is not None:
            adoption, edit = change
            try:
                apply(conn, owner, adoption, authorize, edit)
            except ValueError as exc:
                raise HTTPException(409, detail="This choice changed or is unavailable. Refresh your choices.") from exc
        items = entries(conn, owner, authorize)
        if owner != _creative_owner(request, world).scope:
            raise HTTPException(403, detail="Decision access changed")
        return JSONResponse({"choices": [item.model_dump(mode="json") for item in items]},
                            headers={"Cache-Control": "private, no-store"})


@router.get("/creative-decisions")
def list_creative_decisions(world_id: str, request: Request):
    return _creative_library(request, world_id, _creative_owner(request, world_id))


async def _creative_edit(request: Request):
    from apps.live_control_server.services.hosted_auth import request_world_ids

    await request_world_ids(request, collect_body_worlds=False)
    try:
        return CreativeEdit.model_validate_json(await request.body())
    except ValueError as exc:
        raise HTTPException(422, detail="Invalid preparation change") from exc


@router.post("/creative-decisions/{adoption_id}")
def change_creative_decision(world_id: str, adoption_id: UUID, request: Request,
                             owner=Depends(_creative_owner), body: CreativeEdit = Depends(_creative_edit)):
    return _creative_library(request, world_id, owner, (adoption_id, body))
