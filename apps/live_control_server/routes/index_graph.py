"""Local guest graph API mounted on Buddy's existing index surface."""

from __future__ import annotations

import json
import logging
import os
from datetime import UTC, datetime
from typing import Any, Callable

import psycopg
from dungeonmind.domain.errors import (
    PersistenceIntegrityError,
    PersistenceUnavailableError,
)
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool

from application_state.errors import ApplicationStateError, ApplicationStateUnavailableError
from application_state.index_graph.sessions import (
    COOKIE_PATH, HOSTED_COOKIE,
    bootstrap_cookie_credential, graph_cookie_path,
    SESSION_TTL,
    IndexGraphSession,
    IndexGraphSessionError,
    create_session,
    csrf_token,
    graph_cookie_name,
    hosted_guest_graph_enabled, hosted_guest_world_enabled,
    lookup_session,
    request_session,
    require_index_graph_boundary,
)
from application_state.index_graph.store import IndexGraphStoreUnavailable
from apps.live_control_server.native_graph_demo import DemoError, NativeGraphDemoService
from apps.live_control_server.services.index_graph import open_index_graph_service


router = APIRouter(prefix="/api/live/index-graph", tags=["index-graph"])


def _schedule_guest_conversation_cleanup(response: Response) -> Response:
    if (response.status_code == 200 and hosted_guest_world_enabled()
            and os.getenv('DMB_HOSTED_GUEST_CONVERSATION_ENABLED') == '1'):
        def run_cleanup():
            try:
                from application_state.index_graph.guest_conversation_cleanup import cleanup_expired_guest_conversations
                cleanup_expired_guest_conversations()
            except Exception:
                logging.getLogger(__name__).exception('Guest conversation cleanup could not start')
        response.background = BackgroundTask(run_cleanup)
    return response
MAX_REQUEST_BYTES = 16 * 1024
SESSION_NOTICE = (
    "This graph belongs to this private browser session. The session cookie is its only "
    "recovery link; if it is lost or expires, the graph remains stored but cannot be "
    "reattached automatically."
)


def _error(code: str, message: str, status: int) -> JSONResponse:
    response = JSONResponse({"code": code, "error": message}, status_code=status)
    response.headers["Cache-Control"] = "no-store"
    return response


def _http_exception(exc: HTTPException) -> JSONResponse:
    detail = exc.detail
    if isinstance(detail, dict):
        code = detail.get("code", "request_rejected")
        message = detail.get("message", "The graph request was rejected.")
    else:
        code = "request_rejected"
        message = (
            str(detail)
            if isinstance(detail, str)
            else "The graph request was rejected."
        )
    return _error(str(code), str(message), exc.status_code)


def _require_no_query(request: Request) -> None:
    if request.url.query:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "query_not_supported",
                "message": "This endpoint does not accept query parameters.",
            },
        )


def _resolve_session(
    request: Request, *, unsafe: bool
) -> tuple[str, IndexGraphSession]:
    require_index_graph_boundary(request, unsafe=unsafe)
    _require_no_query(request)
    return request_session(request, unsafe=unsafe)


def _with_service(
    request: Request,
    *,
    unsafe: bool,
    action: Callable[[NativeGraphDemoService], dict[str, Any]],
) -> JSONResponse:
    try:
        _credential, session = _resolve_session(request, unsafe=unsafe)
        with open_index_graph_service(session) as service:
            result = action(service)
        response = JSONResponse(result)
        response.headers["Cache-Control"] = "no-store"
        return response
    except HTTPException as exc:
        return _http_exception(exc)
    except IndexGraphSessionError as exc:
        return _error(exc.code, str(exc), exc.status)
    except DemoError as exc:
        return _error(exc.code, str(exc), exc.status)
    except (
        IndexGraphStoreUnavailable,
        ApplicationStateUnavailableError,
        psycopg.Error,
    ):
        return _error(
            "application_state_unavailable",
            "Buddy application state is unavailable, so the graph operation outcome could not be verified. Check the same operation ID before trying again.",
            503,
        )
    except PersistenceUnavailableError:
        return _error(
            "native_authority_unavailable",
            "DungeonMind native readback is unavailable. A durable reservation or source admission may already exist. Check this same operation ID and use it for any recovery attempt; do not create a replacement operation.",
            503,
        )
    except PersistenceIntegrityError:
        return _error(
            "native_authority_integrity_failure",
            "DungeonMind could not verify its saved native evidence. The operation outcome may be uncertain. Check this same operation ID before recovery; do not create a replacement or assume it was committed.",
            503,
        )
    except (OSError, TypeError, ValueError):
        # Adapter failures can occur before or after service work, so the
        # response preserves uncertainty instead of claiming no write occurred.
        return _error(
            "native_authority_unavailable",
            "The configured DungeonMind graph authority could not be verified. The operation outcome may be uncertain; check the same operation ID before trying again.",
            503,
        )


def _reject_body_size(request: Request) -> None:
    lengths = request.headers.getlist("content-length")
    if len(lengths) > 1:
        raise HTTPException(
            400,
            detail={
                "code": "invalid_request",
                "message": "The request body is malformed.",
            },
        )
    if lengths:
        declared = lengths[0].strip()
        if not declared.isascii() or not declared.isdecimal():
            raise HTTPException(
                400,
                detail={
                    "code": "invalid_request",
                    "message": "The request body is malformed.",
                },
            )
        if int(declared) > MAX_REQUEST_BYTES:
            raise HTTPException(
                413,
                detail={
                    "code": "limit_exceeded",
                    "message": "The request body is too large.",
                },
            )


async def _read_json(request: Request) -> dict[str, Any] | JSONResponse:
    _reject_body_size(request)
    content_lengths = request.headers.getlist("content-length")
    transfer_encodings = request.headers.getlist("transfer-encoding")
    if (
        len(transfer_encodings) > 1
        or (content_lengths and transfer_encodings)
        or (transfer_encodings and transfer_encodings[0].strip().lower() != "chunked")
    ):
        return _error("invalid_request", "The request body is malformed.", 400)
    content_types = request.headers.getlist("content-type")
    media_type = (
        content_types[0].partition(";")[0].strip().lower()
        if len(content_types) == 1
        else ""
    )
    if media_type != "application/json":
        return _error("invalid_request", "Send a JSON request body.", 415)
    raw = bytearray()
    async for chunk in request.stream():
        raw.extend(chunk)
        if len(raw) > MAX_REQUEST_BYTES:
            return _error("limit_exceeded", "The request body is too large.", 413)

    def unique_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate JSON key")
            result[key] = value
        return result

    try:
        payload = json.loads(raw, object_pairs_hook=unique_keys)
    except (json.JSONDecodeError, UnicodeDecodeError, ValueError):
        return _error("invalid_request", "The request body must be valid JSON.", 400)
    if not isinstance(payload, dict):
        return _error("invalid_request", "The request body must be a JSON object.", 400)
    return payload


@router.post("/session")
async def start_or_resume_session(request: Request) -> Response:
    try:
        require_index_graph_boundary(request, unsafe=True)
        restart_expired = request.scope.get("query_string") == b"restart_expired=1"
        if not restart_expired or not hosted_guest_graph_enabled():
            _require_no_query(request)
        _reject_body_size(request)
        if request.headers.getlist("transfer-encoding"):
            return _error(
                "invalid_request",
                "Session bootstrap does not accept a request body.",
                400,
            )
        body = bytearray()
        async for chunk in request.stream():
            body.extend(chunk)
            if body:
                return _error(
                    "invalid_request",
                    "Session bootstrap does not accept a request body.",
                    400,
                )
        return _schedule_guest_conversation_cleanup(await run_in_threadpool(_start_or_resume_session, request, restart_expired=restart_expired))
    except HTTPException as exc:
        return _http_exception(exc)


def _start_or_resume_session(request: Request, *, restart_expired: bool = False) -> Response:
    try:
        cookie_name = graph_cookie_name()
        cookies = request.headers.getlist("cookie")
        if len(cookies) > 1:
            raise IndexGraphSessionError(
                "session_cookie_invalid", "The guest session cookie is ambiguous."
            )
        # A supplied unknown or expired credential is never silently replaced
        # with a new graph.
        credential, reconcile_cookies = bootstrap_cookie_credential(request)
        if credential is None:
            credential, session = create_session()
            created = True
        else:
            try:
                session = lookup_session(credential)
            except IndexGraphSessionError as exc:
                if not restart_expired or exc.code != "session_expired":
                    raise
                credential, session = create_session()
                created = True
            else:
                if restart_expired:
                    return _error("session_still_active", "This guest session is still active. Retry opening it.", 409)
                created = False
        payload = {
            "csrf_token": csrf_token(credential, session.session_id),
            "notice": SESSION_NOTICE,
        }
        response = JSONResponse(payload, headers={"Cache-Control": "no-store"})
        if created or reconcile_cookies:
            response.set_cookie(
                cookie_name,
                credential,
                max_age=int(SESSION_TTL.total_seconds()),
                path=graph_cookie_path(),
                secure=hosted_guest_graph_enabled(),
                httponly=True,
                samesite="strict",
            )
        if hosted_guest_world_enabled() and (created or reconcile_cookies):
            response.set_cookie(HOSTED_COOKIE, credential, max_age=int(SESSION_TTL.total_seconds()),
                                path=COOKIE_PATH, secure=True, httponly=True, samesite="strict")
        return response
    except HTTPException as exc:
        return _http_exception(exc)
    except IndexGraphSessionError as exc:
        return _error(exc.code, str(exc), exc.status)


@router.post("/world")
async def get_guest_world(request: Request) -> Response:
    """Return only the managed World derived from this active guest session."""
    try:
        _reject_body_size(request)
        if request.headers.getlist("transfer-encoding"):
            return _error("invalid_request", "Guest World bootstrap does not accept a body.", 400)
        async for chunk in request.stream():
            if chunk:
                return _error("invalid_request", "Guest World bootstrap does not accept a body.", 400)
        return await run_in_threadpool(_get_guest_world, request)
    except HTTPException as exc:
        return _http_exception(exc)


def _get_guest_world(request: Request) -> Response:
    if not hosted_guest_world_enabled():
        return _error("guest_world_unavailable", "The guest World is unavailable.", 404)
    try:
        _credential, session = _resolve_session(request, unsafe=True)
        from apps.live_control_server.services.index_graph import ensure_guest_managed_world
        world = ensure_guest_managed_world(session)
        _current_credential, current = _resolve_session(request, unsafe=True)
        if current != session:
            raise IndexGraphSessionError("session_expired", "The guest session has changed.")
        remaining_ms = max(0, int((current.expires_at - datetime.now(UTC)).total_seconds() * 1000))
        return JSONResponse({"world_id": world.record.world_id, "name": world.record.name,
                             "session_remaining_ms": remaining_ms},
                            headers={"Cache-Control": "no-store"})
    except HTTPException as exc:
        return _http_exception(exc)
    except IndexGraphSessionError as exc:
        return _error(exc.code, str(exc), exc.status)
    except DemoError as exc:
        return _error(exc.code, str(exc), exc.status)
    except (ApplicationStateUnavailableError, IndexGraphStoreUnavailable, psycopg.Error,
            PersistenceUnavailableError, PersistenceIntegrityError, OSError, TypeError, ValueError):
        return _error("guest_world_unavailable", "The guest World could not be verified.", 503)
    except ApplicationStateError:
        return _error("guest_world_unavailable", "The guest World could not be verified.", 409)


@router.get("/graph")
def get_graph(request: Request) -> Response:
    include_order_keys = request.headers.get("X-Buddy-Graph-Display") == "name-keys-v1"
    return _with_service(
        request, unsafe=False, action=lambda service: service.graph(include_order_keys=True)
        if include_order_keys else service.graph(),
    )


@router.get("/nodes/{node_id}/sources")
def get_node_sources(node_id: str, request: Request) -> Response:
    if len(node_id) > 256:
        return _error("invalid_request", "The graph node is unavailable.", 400)
    return _with_service(request, unsafe=False, action=lambda service: service.node_sources(node_id))


@router.post("/reset")
async def reset_graph(request: Request) -> Response:
    try:
        require_index_graph_boundary(request, unsafe=True)
        _require_no_query(request)
        _reject_body_size(request)
        if request.headers.getlist("transfer-encoding"):
            return _error("invalid_request", "Reset does not accept a request body.", 400)
        async for chunk in request.stream():
            if chunk:
                return _error("invalid_request", "Reset does not accept a request body.", 400)
        return _schedule_guest_conversation_cleanup(await run_in_threadpool(_reset_graph_session, request))
    except HTTPException as exc:
        return _http_exception(exc)


def _reset_graph_session(request: Request) -> Response:
    try:
        credential, _session = _resolve_session(request, unsafe=True)
        new_credential, session = create_session(replace_credential=credential)
        response = JSONResponse({"csrf_token": csrf_token(new_credential, session.session_id)},
                                headers={"Cache-Control": "no-store"})
        response.set_cookie(graph_cookie_name(), new_credential, max_age=int(SESSION_TTL.total_seconds()),
                            path=graph_cookie_path(), secure=hosted_guest_graph_enabled(), httponly=True,
                            samesite="strict")
        if hosted_guest_world_enabled():
            response.set_cookie(HOSTED_COOKIE, new_credential, max_age=int(SESSION_TTL.total_seconds()),
                                path=COOKIE_PATH, secure=True, httponly=True, samesite="strict")
        return response
    except HTTPException as exc:
        return _http_exception(exc)
    except IndexGraphSessionError as exc:
        return _error(exc.code, str(exc), exc.status)


@router.get("/operations/{operation_id}")
def get_operation(operation_id: str, request: Request) -> Response:
    return _with_service(
        request,
        unsafe=False,
        action=lambda service: service.operation(operation_id),
    )


@router.post("/prepare")
async def prepare_operation(request: Request) -> Response:
    try:
        payload = await _read_json(request)
    except HTTPException as exc:
        return _http_exception(exc)
    if isinstance(payload, Response):
        return payload
    try:
        require_index_graph_boundary(request, unsafe=True)
        _require_no_query(request)
    except HTTPException as exc:
        return _http_exception(exc)
    return await run_in_threadpool(
        _with_service,
        request,
        unsafe=True,
        action=lambda service: service.prepare(payload),
    )


@router.post("/confirm")
async def confirm_operation(request: Request) -> Response:
    record_receipt_only = request.headers.get("X-Buddy-Graph-Response") == "change-v1"
    return await _review_operation(request, confirm=True, record_receipt_only=record_receipt_only)


@router.post("/operations/read")
async def read_operation_review(request: Request) -> Response:
    return await _review_operation(request, confirm=False, record_receipt_only=True)


async def _review_operation(request: Request, *, confirm: bool, record_receipt_only: bool) -> Response:
    try:
        payload = await _read_json(request)
    except HTTPException as exc:
        return _http_exception(exc)
    if isinstance(payload, Response):
        return payload
    required = {"operation_id", "draft"} if record_receipt_only else {"operation_id"}
    if (set(payload) != required or not isinstance(payload.get("operation_id"), str)
            or (record_receipt_only and not isinstance(payload.get("draft"), dict))):
        message = ("A verified operation requires the exact prepared draft and operation ID."
                   if record_receipt_only else "Confirm requires only the prepared operation_id.")
        return _error("invalid_request", message, 400)
    try:
        require_index_graph_boundary(request, unsafe=True)
        _require_no_query(request)
    except HTTPException as exc:
        return _http_exception(exc)
    def action(service: NativeGraphDemoService) -> dict[str, Any]:
        method = service.confirm if confirm else service.operation
        order_option = {"include_order_keys": True} if request.headers.get(
            "X-Buddy-Graph-Display",
        ) == "name-keys-v1" else {}
        return method(
            payload["operation_id"], record_receipt_only=record_receipt_only, draft=payload.get("draft"),
            **order_option,
        )

    return await run_in_threadpool(
        _with_service,
        request,
        unsafe=True,
        action=action,
    )
