from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from typing import Any

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse
import pytest

from apps.live_control_server.services.dms_principal import DmsPrincipal
from apps.live_control_server.services.hosted_auth import (
    AUTH_MODE_ENV,
    CURRENT_USER_PATH,
    DMS_API_ORIGIN_ENV,
    DEPLOYMENT_ENVIRONMENT_ENV,
    HOSTED_WORLD_ACCESS_ENV,
    HOSTED_WORLD_ROUTE_POLICY_ERROR,
    LOGOUT_PATH,
    MAX_WORLD_SCOPE_BODY_BYTES,
    TRUSTED_FRONTEND_ORIGINS_ENV,
    authorize_world_access,
    install_hosted_request_boundary,
    require_local_unproxied_loopback,
    validate_hosted_auth_configuration,
)


FRONTEND_ORIGIN = "https://buddy.dungeonmind.net"


class _AsyncASGITestClient:
    """Run in-process ASGI requests without TestClient's worker-thread bridge."""

    def __init__(self, application: FastAPI) -> None:
        self.application = application

    def get(self, path: str, **kwargs: Any) -> httpx.Response:
        return asyncio.run(self._request("GET", path, **kwargs))

    def post(self, path: str, **kwargs: Any) -> httpx.Response:
        return asyncio.run(self._request("POST", path, **kwargs))

    async def _request(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(
                app=self.application,
                client=("127.0.0.1", 50000),
            ),
            base_url="http://testserver",
        ) as client:
            return await client.request(method, path, **kwargs)


def test_inventory_duration_only_on_successful_inventory_reads():
    import re
    from apps.live_control_server.main import HostedRequestTiming

    app = FastAPI()
    app.add_middleware(HostedRequestTiming)
    pages = "/api/live/workspace-documents/pages/inventory"
    plans = "/api/live/workspace-documents/world-plans/page"

    @app.get(pages)
    @app.get(plans)
    @app.post(plans)
    @app.get("/other")
    async def inventory(deny: bool = False):
        if deny:
            raise HTTPException(403)
        return {"records": []}

    client = _AsyncASGITestClient(app)
    for path in (pages, plans):
        response = client.get(path + "?title_query=private&world_id=secret")
        assert response.json() == {"records": []}
        assert re.fullmatch(r"buddy;dur=[0-9]+[.][0-9]", response.headers["server-timing"])
        assert "server-timing" not in client.get(path + "?deny=true").headers
    assert "server-timing" not in client.post(plans).headers
    assert "server-timing" not in client.get("/other").headers


@pytest.mark.parametrize("operation", ["prepare", "confirm"])
def test_graph_save_duration_only_on_opted_in_successful_save_posts(operation):
    import re
    from apps.live_control_server.main import HostedRequestTiming

    app = FastAPI()
    app.add_middleware(HostedRequestTiming)
    path = f"/api/live/native-graph-explorer/{operation}"

    @app.post(path)
    @app.get(path)
    @app.post("/api/live/native-graph-explorer/operations/read")
    async def save(deny: bool = False):
        if deny:
            raise HTTPException(403)
        return {"status": "fixture"}

    client = _AsyncASGITestClient(app)
    timing = {"X-Buddy-Graph-Timing": "1"}
    response = client.post(path, headers=timing)
    assert response.json() == {"status": "fixture"}
    assert re.fullmatch(r"buddy;dur=[0-9]+[.][0-9]", response.headers["server-timing"])
    assert "server-timing" not in client.post(path).headers
    assert "server-timing" not in client.post(path, headers={"X-Buddy-Graph-Timing": "0"}).headers
    assert "server-timing" not in client.post(path + "?deny=true", headers=timing).headers
    assert "server-timing" not in client.get(path, headers=timing).headers
    assert "server-timing" not in client.post("/api/live/native-graph-explorer/operations/read", headers=timing).headers


def _app(
    *,
    principal: DmsPrincipal | None,
    world_scope_resolvers: dict[tuple[str, str], Any] | None = None,
) -> tuple[_AsyncASGITestClient, list[str]]:
    app = FastAPI()
    app.state.dms_principal_resolver = _resolver(principal)
    observed: list[str] = []
    install_hosted_request_boundary(
        app,
        world_scope_resolvers=(
            _default_world_scope_resolvers()
            if world_scope_resolvers is None
            else world_scope_resolvers
        ),
    )

    @app.get(CURRENT_USER_PATH)
    async def current_user(request: Request) -> dict[str, str]:
        return {"sub": request.state.dms_principal.subject}

    @app.get("/api/probe/read")
    async def read_probe() -> dict[str, bool]:
        observed.append("read")
        return {"ok": True}

    @app.get("/api/media/image")
    async def media_probe() -> dict[str, bool]:
        observed.append("media")
        return {"ok": True}

    @app.post("/api/history")
    async def history_probe() -> dict[str, bool]:
        observed.append("history")
        return {"ok": True}

    @app.post("/api/jobs")
    async def jobs_probe() -> dict[str, bool]:
        observed.append("jobs")
        return {"ok": True}

    @app.post("/api/provider")
    async def provider_probe() -> dict[str, bool]:
        observed.append("provider")
        return {"ok": True}

    @app.get("/api/stream")
    async def stream_probe() -> StreamingResponse:
        observed.append("stream")

        async def events() -> AsyncIterator[str]:
            yield "data: ready\n\n"

        return StreamingResponse(events(), media_type="text/event-stream")

    @app.post(LOGOUT_PATH)
    async def logout_probe() -> dict[str, bool]:
        observed.append("logout")
        return {"ok": True}

    return _AsyncASGITestClient(app), observed


def _resolver(principal: DmsPrincipal | None):
    async def resolve(_request: Request) -> DmsPrincipal | None:
        return principal

    return resolve


async def _resolve_test_resource_world(request: Request) -> str | None:
    resource_id = request.query_params.get("resource_id")
    body = await request.body()
    if resource_id is None and body:
        payload = json.loads(body)
        if isinstance(payload, dict):
            resource_id = payload.get("resource_id")
    return {
        "resource-alpha": "world-alpha",
        "resource-beta": "world-beta",
    }.get(resource_id)


def _default_world_scope_resolvers() -> dict[tuple[str, str], Any]:
    resolver = _resolve_test_resource_world
    return {
        ("GET", "/api/probe/read"): resolver,
        ("GET", "/api/media/image"): resolver,
        ("GET", "/api/stream"): resolver,
        ("POST", "/api/history"): resolver,
        ("POST", "/api/jobs"): resolver,
        ("POST", "/api/provider"): resolver,
    }


@pytest.fixture(autouse=True)
def _hosted_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(DEPLOYMENT_ENVIRONMENT_ENV, "production")
    monkeypatch.setenv(AUTH_MODE_ENV, "hosted_dms")
    monkeypatch.setenv(
        HOSTED_WORLD_ACCESS_ENV,
        '{"world-alpha":["synthetic-managed-user"]}',
    )
    monkeypatch.setenv(TRUSTED_FRONTEND_ORIGINS_ENV, FRONTEND_ORIGIN)


@pytest.mark.parametrize("mode", ["json", "stream", "late_stream", "stream_error", "log_error", "denied"])
def test_hosted_turn_http_timing_correlates_only_the_existing_request(
    mode, tmp_path, monkeypatch, caplog,
):
    from types import SimpleNamespace
    from unittest.mock import Mock

    from apps.live_control_server.main import HostedRequestTiming
    from apps.live_control_server.routes import agent
    from apps.live_control_server.services import agent_turn_trace, build_construction_stream, hosted_native_graph_access
    from apps.live_control_server.services.agent_turn_http_timing import active_turn_http_timing, reply_projection_phase
    from application_state.storage_observation import storage_phase
    from tests.test_agent_turn_route import _payload

    path = "/api/live/agent/turn"
    principal = DmsPrincipal("synthetic-managed-user")
    principal_reads = Mock()

    async def resolve_principal(_request):
        principal_reads()
        return None if mode == "denied" else principal

    grant = Mock(wraps=authorize_world_access)
    monkeypatch.setattr(hosted_native_graph_access.hosted_auth, "authorize_world_access", grant)
    from application_state.agent_conversation import service as sessions
    idle = object()
    checks = []

    def owner(_world):
        checks.append(sessions._session.get())
        assert checks[-1].idle is idle and checks[-1].active
        return principal.subject

    world_owner = Mock(side_effect=owner)
    monkeypatch.setattr(hosted_native_graph_access.catalog, "get_world_owner", world_owner)
    monkeypatch.setattr(agent, "_conversation_service", lambda _request: None)
    monkeypatch.setattr(agent, "repo_root", lambda: tmp_path)
    monkeypatch.setattr(agent, "session_dir", lambda: tmp_path / "session")
    traces = []

    def capture_log(_format, _event, encoded):
        traces.append(json.loads(encoded))
        if mode == "log_error":
            raise OSError("log sink unavailable")

    def execute_turn(_body, *, trace_builder, **_kwargs):
        if mode == "stream_error":
            with reply_projection_phase("fresh_reply_receipt_projection"):
                raise HTTPException(503, detail={"code": "saved_turn_needs_checking"})
        if mode == "stream":
            trace_builder.finalize_and_log(status="ok", model_calls=[])
            with reply_projection_phase("fresh_reply_receipt_projection"):
                receipt = agent_turn_trace.AgentTurnTraceBuilder(
                    agent_thread_id=None, turn_id=_body.turn_id,
                    runtime="durable_receipt", backend="application_state", mode="replay",
                )
                receipt.finalize_and_log(status="ok", model_calls=[])
                with reply_projection_phase("receipt_plan_proposal_read", app_storage=True):
                    with storage_phase("sql_select"):
                        pass
        return SimpleNamespace(model_dump=lambda **_: {"answer": "saved"})

    monkeypatch.setattr(agent_turn_trace.LOGGER, "info", capture_log)
    execute = Mock(side_effect=execute_turn)
    monkeypatch.setattr(agent, "execute_agent_turn", execute)
    deferred_workers = []
    if mode == "late_stream":
        def defer_stream(worker, *_args, **_kwargs):
            deferred_workers.append(worker)
            return StreamingResponse(iter(()), media_type="text/event-stream")

        monkeypatch.setattr(build_construction_stream, "turn_stream", defer_stream)

    app = FastAPI()
    app.state.idle_turn_connection = idle
    app.state.dms_principal_resolver = resolve_principal
    app.include_router(agent.router, prefix="/api/live")
    install_hosted_request_boundary(app, world_scope_resolvers={
        ("POST", path): hosted_native_graph_access.resolve_hosted_chat_turn,
    })
    app.add_middleware(HostedRequestTiming)
    headers = {"Origin": FRONTEND_ORIGIN}
    streamed = mode in {"stream", "late_stream", "stream_error", "log_error"}
    if streamed:
        headers["Accept"] = "text/event-stream"
    payload = _payload() | {
        "turn_id": "synthetic-client-turn",
        "message": "synthetic-private-prompt",
        "surface": {"surface_id": "build", "instance_id": "synthetic-build"},
        "owner_scope": {"kind": "world", "world_id": "world-alpha"},
        "primary_work": {"kind": "build", "object_id": "synthetic-page",
                         "expected_revision": 1, "expected_content_sha256": "a" * 64},
        "client_work_state": "saved_clean",
    }
    with caplog.at_level("INFO", logger="uvicorn.error"):
        response = _AsyncASGITestClient(app).post(path, json=payload, headers=headers)
    [entry] = [record.getMessage() for record in caplog.records if "turn_timing=" in record.getMessage()]
    timing = json.loads(entry.split("turn_timing=", 1)[1])
    offsets = timing["offsets_ms"]

    def assert_ordered(*boundaries):
        values = [offsets[name] for name in boundaries]
        assert values == sorted(values)

    def trace_boundaries(prefix):
        return [
            f"{prefix}_{phase}_{edge}"
            for phase in ("finalize", "log_snapshot", "log_encode", "log_emit")
            for edge in ("start", "end")
        ]

    assert offsets["hosted_principal_start"] <= offsets["hosted_principal_end"]
    assert offsets["hosted_principal_end"] <= offsets["response_start"] <= offsets["response_body_sent"]
    assert offsets["response_start"] <= offsets["response_body_send_start"]
    assert offsets["response_body_send_start"] <= offsets["response_body_sent"] <= offsets["request_exit"]
    assert all(value not in entry for value in (payload["turn_id"], payload["message"], principal.subject, "world-alpha"))
    principal_reads.assert_called_once()
    if mode == "denied":
        assert response.status_code == 401
        assert timing["trace_id"] is None and not traces and "route_entry" not in offsets
        assert "turn_trace_finalize_start" not in offsets
        execute.assert_not_called()
        world_owner.assert_not_called()
    else:
        assert response.status_code == 200
        if mode == "late_stream":
            assert timing["trace_id"] is not None and not traces
            execute.assert_not_called()
            [worker] = deferred_workers
            assert worker() == {"answer": "saved"}
            assert active_turn_http_timing.get() is None
        execute.assert_called_once()
        assert grant.call_count == world_owner.call_count == (3 if streamed else 2)
        assert len({id(check) for check in checks}) == len(checks)
        assert all(not check.active for check in checks)
        trace = traces[0]
        assert len(traces) == (2 if mode == "stream" else 1)
        assert timing["trace_id"] == trace["trace_id"]
        trace_start = trace["http_start_to_turn_trace_ms"]
        route_auth = next(span for span in trace["spans"] if span["name"] == "route_auth")
        assert route_auth["status"] == "ok"
        assert offsets["hosted_principal_end"] <= offsets["hosted_write_origin_start"]
        assert offsets["hosted_write_origin_end"] <= offsets["hosted_world_selectors_start"]
        assert offsets["hosted_world_selectors_end"] <= offsets["hosted_world_access_start"]
        assert offsets["hosted_world_access_end"] <= offsets["route_entry"] <= trace_start
        if mode == "late_stream":
            assert offsets["request_exit"] <= trace_start
            assert "turn_trace_finalize_start" not in offsets
            assert "stream_terminal_enqueued" not in offsets
        else:
            primary = trace_boundaries("turn_trace")
            if mode == "stream":
                assert traces[1]["trace_id"] != trace["trace_id"]
                assert traces[1]["mode"] == "replay"
                assert_ordered(*primary, "fresh_reply_receipt_projection_start", *trace_boundaries("receipt_trace"),
                               "receipt_plan_proposal_read_start", "receipt_plan_proposal_read_end",
                               "fresh_reply_receipt_projection_end", "runtime_response_ready")
                storage = timing["app_storage"]["receipt_plan_proposal_read"]
                assert set(storage) == {"sql_select"} and storage["sql_select"]["count"] == 1
            elif mode == "stream_error":
                assert trace["status"] == "error"
                assert "runtime_response_ready" not in offsets
                assert "route_response_dump_start" not in offsets
                assert_ordered("fresh_reply_receipt_projection_start", "fresh_reply_receipt_projection_end", primary[0])
                assert_ordered(*primary, "stream_terminal_enqueued")
            else:
                assert_ordered("runtime_response_ready", *primary, "route_response_dump_start")
            assert offsets[primary[0]] >= trace_start
            if mode != "stream_error":
                assert_ordered("runtime_response_ready", "route_response_dump_start", "route_response_dump_end",
                               "stream_terminal_enqueued" if streamed else "response_start")
        if streamed:
            assert offsets["route_entry"] <= offsets["stream_preflight_auth_start"]
            assert offsets["stream_preflight_auth_end"] <= trace_start
            assert response.headers["content-type"].startswith("text/event-stream")
            if mode != "late_stream":
                assert_ordered("stream_terminal_enqueued", "stream_terminal_frame_start",
                               "stream_terminal_frame_end", "stream_terminal_delivery_start",
                               "stream_terminal_delivery_end", "response_body_send_start", "response_body_sent")
                [frame] = [json.loads(line.removeprefix("data: ")) for line in response.text.splitlines()
                           if line.startswith("data: ")]
                if mode == "stream_error":
                    assert frame["kind"] == "error"
                    assert frame["status"] == 503
                    assert frame["detail"] == {"code": "saved_turn_needs_checking"}
                else:
                    assert frame["kind"] == "result"
                    assert frame["response"] == {"answer": "saved"}
        else:
            assert "stream_preflight_auth_start" not in offsets
            assert response.json() == {"answer": "saved"}


def test_hosted_turn_http_timing_distinguishes_disconnect_from_completed_body(caplog):
    from apps.live_control_server.main import HostedRequestTiming

    async def receive():
        return {"type": "http.disconnect"}

    async def send(_message):
        pass

    async def interrupt(_scope, read, write):
        await write({"type": "http.response.start", "status": 200, "headers": []})
        assert await read() == {"type": "http.disconnect"}

    with caplog.at_level("INFO", logger="uvicorn.error"):
        asyncio.run(HostedRequestTiming(interrupt)(
            {"type": "http", "method": "POST", "path": "/api/live/agent/turn"}, receive, send,
        ))
    [entry] = [record.getMessage() for record in caplog.records if "turn_timing=" in record.getMessage()]
    offsets = json.loads(entry.split("turn_timing=", 1)[1])["offsets_ms"]
    assert offsets["response_start"] <= offsets["client_disconnect"] <= offsets["request_exit"]
    assert "response_body_sent" not in offsets
    assert "response_body_send_start" not in offsets


@pytest.mark.parametrize("case", ["current", "denied", "wrong_world", "exact"])
def test_hosted_committed_plan_revision_timing(case, monkeypatch, caplog):
    from unittest.mock import Mock
    from fastapi.testclient import TestClient
    from application_state.storage_observation import storage_phase

    from apps.live_control_server.main import HostedRequestTiming
    from apps.live_control_server.routes import workspace_documents as routes
    from apps.live_control_server.services import hosted_native_graph_access as access
    from apps.live_control_server.services.workspace_document_registry import WorldOwnedCommittedRevisionV2

    principal = DmsPrincipal("synthetic-managed-user")
    world = "world-alpha"
    document = "11111111-1111-4111-8111-111111111111"
    path = f"/api/live/workspace-documents/{document}/committed-revision"
    committed = WorldOwnedCommittedRevisionV2(
        world_id="world-beta" if case == "wrong_world" else world,
        document_id=document, kind="plan", title="Private plan", status="active",
        object_revision=2, work_revision_id="22222222-2222-4222-8222-222222222222",
        revision_n=1, markdown="Private content", content_sha256="a" * 64,
    )
    events = []

    async def owned_page(subject, document_id, *, plan_only):
        with storage_phase("sql_select"):
            events.append("owner")
        assert (subject, document_id, plan_only) == (principal.subject, document, True)
        return world

    def read(*args, **kwargs):
        with storage_phase("sql_select"):
            events.append("read")
        return committed

    def owned_world(subject, world_id):
        with storage_phase("sql_select"):
            events.append("binding")
        assert (subject, world_id) == (principal.subject, world)

    owner = Mock(side_effect=owned_page)
    reader = Mock(side_effect=read)
    binding = Mock(side_effect=owned_world)
    monkeypatch.setattr(access, "_owned_build_page", owner)
    monkeypatch.setattr(access, "_owned_world" if case == "exact" else "_require_world_owner", binding)
    monkeypatch.setattr(routes, "get_committed_playable_revision", reader)
    app = FastAPI()
    app.state.dms_principal_resolver = _resolver(None if case == "denied" else principal)
    app.include_router(routes.router)
    pattern = "/api/live/workspace-documents/{document_id}/committed-revision"
    install_hosted_request_boundary(app, world_scope_resolvers={
        ("GET", pattern): access.resolve_hosted_committed_plan,
        ("GET", pattern + "/{revision_n}"): access.resolve_hosted_committed_plan,
    })
    app.add_middleware(HostedRequestTiming)
    with caplog.at_level("INFO", logger="uvicorn.error"):
        response = TestClient(app).get(path + ("/1" if case == "exact" else ""))
    lines = [r.getMessage() for r in caplog.records if "plan_revision_timing=" in r.getMessage()]
    if case == "exact":
        assert response.status_code == 200
        assert response.json() == committed.model_dump(mode="json")
        assert not lines and "x-buddy-plan-revision-request" not in response.headers
        reader.assert_called_once_with(document, revision_n=1)
    else:
        [line] = lines
        receipt = json.loads(line.split("plan_revision_timing=", 1)[1])
        offsets = receipt["offsets_ms"]
        assert receipt["body_bytes"] == len(response.content)
        assert all(secret not in line for secret in (world, document, principal.subject, committed.markdown))
        assert offsets["hosted_principal_end"] <= offsets["response_start"]
        if case == "current":
            assert response.status_code == 200
            assert response.json() == committed.model_dump(mode="json")
            assert response.headers["x-buddy-plan-revision-request"] == receipt["trace_id"]
            assert offsets["hosted_world_access_end"] <= offsets["plan_revision_binding_start"]
            assert offsets["plan_revision_binding_end"] <= offsets["plan_revision_response_start"]
            assert offsets["plan_revision_response_end"] <= offsets["handler_return"] <= offsets["response_start"]
            for phase in ("plan_revision_world_access", "plan_revision_read", "plan_revision_binding"):
                assert receipt["app_storage"][phase]["sql_select"]["count"] == 1
            assert offsets["plan_revision_world_access_end"] <= offsets["plan_revision_read_start"]
            assert offsets["plan_revision_read_end"] <= offsets["plan_revision_binding_start"]
            reader.assert_called_once_with(document)
        else:
            assert response.status_code == (401 if case == "denied" else 403)
            assert "x-buddy-plan-revision-request" not in response.headers
    if case == "denied":
        owner.assert_not_called()
        reader.assert_not_called()
        binding.assert_not_called()
    else:
        owner.assert_called_once()
        if case == "wrong_world":
            assert events == ["owner", "read"]
            binding.assert_not_called()
        else:
            assert events == ["owner", "read", "binding"]
            binding.assert_called_once()


@pytest.mark.parametrize("case", [
    "warm", "already_warm", "mixed", "denied", "transferred", "invalid_selector", "corrupt", "root_error", "app_error",
])
def test_hosted_active_messages_join_foreground_and_warmup_receipt(case, monkeypatch, caplog):
    from types import SimpleNamespace
    from unittest.mock import ANY, Mock
    from uuid import uuid4

    from application_state.errors import ApplicationStateConflictError, ApplicationStateIntegrityError
    from application_state.storage_observation import storage_phase
    from apps.live_control_server.main import HostedRequestTiming
    from apps.live_control_server.routes import agent, conversation_library as routes
    from apps.live_control_server.services.world_container_registry import WorldContainerRegistryError
    from apps.live_control_server.services import hosted_native_graph_access as access

    principal = DmsPrincipal("synthetic-managed-user")
    world = "world-alpha"
    path = f"/api/live/agent/worlds/{world}/conversations/active/messages"
    conversation, turn = uuid4(), uuid4()
    page = {
        "active_conversation_id": str(conversation),
        "pointer_revision": 4,
        "messages": [{"turn_id": str(turn), "revision": 2, "status": "completed",
                      "user_text": "synthetic-private-message", "provenance": {"surface_id": "build"}}],
    }

    if case == "mixed":
        page["messages"].insert(0, {"turn_id": str(uuid4()), "revision": 1, "status": "completed",
                                    "user_text": "synthetic-private-message", "provenance": {"surface_id": "plan"}})

    from application_state.agent_conversation import service as sessions

    idle = object()
    grant = Mock(wraps=authorize_world_access)
    monkeypatch.setattr(access.hosted_auth, "authorize_world_access", grant)

    def check_root():
        assert sessions._session.get().idle is idle
        if case == "root_error":
            raise WorldContainerRegistryError("Managed World storage is unavailable.", status_code=503)

    def read_page(*_args, **_kwargs):
        assert sessions._session.get().idle is idle
        with storage_phase("history_message_fetch"):
            if case == "app_error":
                raise ApplicationStateConflictError("snapshot changed")
            return page

    def read_pointer(_world):
        assert sessions._session.get() is None
        with storage_phase("history_active_pointer"):
            return SimpleNamespace(active_conversation_id=conversation, revision=4)

    read = Mock(side_effect=read_page)
    service = SimpleNamespace(get_world_pointer=Mock(side_effect=read_pointer), list_build_dialogue=Mock(), opening_context=Mock())
    snapshots = routes.OrderedDict()
    if case in {"already_warm", "mixed"}:
        snapshots[(world, conversation, 4, tuple((row["turn_id"], row["revision"], row["status"]) for row in page["messages"]))] = None
    monkeypatch.setattr(routes, "_dialogue_warmup_snapshots", snapshots)
    monkeypatch.setattr(routes.library, "read_active_messages", read)
    root_check = Mock(side_effect=check_root)
    monkeypatch.setattr(agent, "_managed_world_root", root_check)
    monkeypatch.setattr(routes, "_conversation_service", lambda _request: service)
    checks = []

    def record_check(stage, selected):
        assert selected == world
        session = sessions._session.get()
        assert session.idle is idle and session.active
        checks.append((stage, session))

    def owner(selected):
        record_check("owner" if checks else "preflight", selected)
        return principal.subject

    def owned_world(selected, *, required_owner_subject=None):
        record_check("response" if required_owner_subject else "metadata", selected)
        if required_owner_subject is not None:
            assert required_owner_subject == principal.subject
        if case == "transferred":
            return None
        if case == "corrupt":
            raise ApplicationStateIntegrityError("invalid stored World metadata")
        return SimpleNamespace(record=SimpleNamespace(world_id=world, owner_subject=principal.subject))

    monkeypatch.setattr(access.catalog, "get_world_owner", owner)
    monkeypatch.setattr(access.catalog, "get_world", owned_world)

    app = FastAPI()
    app.state.idle_history_connection = idle
    app.state.dms_principal_resolver = _resolver(None if case == "denied" else principal)
    app.include_router(routes.router)
    install_hosted_request_boundary(app, world_scope_resolvers={
        ("GET", "/api/live/agent/worlds/{world_id}/conversations/active/messages"):
            access.resolve_hosted_conversation_world,
    })
    app.add_middleware(HostedRequestTiming)
    with caplog.at_level("INFO", logger="uvicorn.error"):
        params = {"retry_lineage": "true"}
        if case == "invalid_selector":
            params["unexpected"] = "1"
        response = _AsyncASGITestClient(app).get(path, params=params)
    [line] = [record.getMessage() for record in caplog.records if "history_timing=" in record.getMessage()]
    receipt = json.loads(line.split("history_timing=", 1)[1])
    offsets = receipt["offsets_ms"]
    assert offsets["hosted_principal_end"] <= offsets["response_start"]
    assert offsets["response_body_send_start"] <= offsets["response_body_sent"] <= offsets["request_exit"]
    assert receipt["body_bytes"] == len(response.content)
    assert all(identity not in line for identity in (
        world, principal.subject, str(conversation), str(turn), page["messages"][0]["user_text"],
    ))

    expected_checks = {
        "denied": [], "invalid_selector": ["preflight", "owner"],
        "corrupt": ["preflight", "response", "owner", "metadata"],
    }.get(case, ["preflight", "response"])
    assert [stage for stage, _ in checks] == expected_checks
    assert grant.call_count == sum(stage != "metadata" for stage in expected_checks)
    if checks:
        assert checks[0][1] is not checks[1][1]
        assert all(not session.active for _, session in checks)
        assert offsets["hosted_world_access_end"] <= offsets["route_scope_start"]
    if case in {"denied", "transferred", "invalid_selector"}:
        root_check.assert_not_called()
    else:
        root_check.assert_called_once()
    if case in {"denied", "transferred", "invalid_selector", "corrupt", "root_error"}:
        read.assert_not_called()
        assert "active_message_app_read_start" not in offsets
    else:
        assert offsets["route_scope_end"] <= offsets["active_message_app_read_start"]
        read.assert_called_once_with(
            world, limit=50, before_sequence=None, retry_lineage=True, statement_authorizer=ANY,
        )
        fetch = receipt["app_storage"]["active_message_app_read"]["history_message_fetch"]
        assert (fetch["count"], fetch["failures"]) == (1, int(case == "app_error"))

    if case in {"warm", "already_warm", "mixed"}:
        assert response.status_code == 200 and response.json() == page
        assert receipt["rows"] == len(page["messages"])
        assert response.headers["x-buddy-history-request"] == receipt["trace_id"]
        assert offsets["active_message_app_read_end"] <= offsets["handler_return"] <= offsets["response_start"]
        assert offsets["response_start"] <= offsets["build_dialogue_warmup_start"]
        assert offsets["build_dialogue_warmup_end"] <= offsets["request_exit"]
        if case == "warm":
            assert receipt["warmup"] == {"build": "ready"}
            assert receipt["app_storage"]["build_dialogue_warmup"]["history_active_pointer"]["count"] == 1
            service.get_world_pointer.assert_called_once_with(world)
            service.list_build_dialogue.assert_called_once_with(world, conversation)
        elif case == "mixed":
            assert receipt["warmup"] == {"adventure": "ready", "build": "already_warm"}
            assert offsets["response_start"] <= offsets["adventure_dialogue_warmup_start"]
            assert offsets["adventure_dialogue_warmup_end"] <= offsets["build_dialogue_warmup_start"]
            service.opening_context.assert_called_once_with(world, conversation)
            service.list_build_dialogue.assert_not_called()
        else:
            assert receipt["warmup"] == {"build": "already_warm"}
            assert receipt["app_storage"]["build_dialogue_warmup"] == {}
    else:
        assert response.status_code == {
            "denied": 401, "transferred": 403, "invalid_selector": 422,
            "corrupt": 500, "root_error": 503, "app_error": 409,
        }[case]
        if case == "corrupt":
            assert response.json()["detail"]["code"] == "world_owner_unavailable"
        assert "x-buddy-history-request" not in response.headers and receipt["rows"] is None
        assert receipt["warmup"] == {}
        assert "build_dialogue_warmup_start" not in offsets
    if case not in {"warm", "mixed"}:
        service.get_world_pointer.assert_not_called()
        service.list_build_dialogue.assert_not_called()


def test_signed_out_request_is_rejected_before_route_execution() -> None:
    client, observed = _app(principal=None)

    response = client.get(
        "/api/probe/read",
        params={"resource_id": "resource-alpha", "worldId": "world-alpha"},
    )

    assert response.status_code == 401
    assert observed == []


def test_permitted_dms_subject_and_auth_status_are_available() -> None:
    client, observed = _app(principal=DmsPrincipal(subject="synthetic-managed-user"))

    status = client.get(CURRENT_USER_PATH)
    response = client.get(
        "/api/probe/read",
        params={"resource_id": "resource-alpha", "worldId": "world-alpha"},
    )

    assert status.status_code == 200
    assert status.json() == {"sub": "synthetic-managed-user"}
    assert response.status_code == 200
    assert observed == ["read"]


def test_world_route_is_denied_until_its_resource_binding_is_reviewed() -> None:
    client, observed = _app(
        principal=DmsPrincipal(subject="synthetic-managed-user"),
        world_scope_resolvers={},
    )

    response = client.get(
        "/api/probe/read",
        params={"resource_id": "resource-alpha", "worldId": "world-alpha"},
    )

    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "hosted_world_route_policy_unverified"
    assert observed == []


@pytest.mark.parametrize(
    "path",
    (
        "/api/probe/read/",
        "/api/%70robe/read",
        "/api%2Fprobe%2Fread",
    ),
)
def test_api_path_variants_do_not_reach_an_unverified_handler(path: str) -> None:
    client, observed = _app(
        principal=DmsPrincipal(subject="synthetic-managed-user"),
        world_scope_resolvers={},
    )

    response = client.get(path, params={"world_id": "world-alpha"})

    assert response.status_code != 200
    assert observed == []


def test_path_only_world_route_opt_in_is_rejected() -> None:
    with pytest.raises(TypeError):
        install_hosted_request_boundary(
            FastAPI(),
            verified_world_routes=frozenset({"/api/probe/read"}),  # type: ignore[call-arg]
        )


def test_valid_server_side_resource_binding_authorizes_its_world() -> None:
    client, observed = _app(principal=DmsPrincipal(subject="synthetic-managed-user"))

    response = client.get(
        "/api/probe/read",
        params={"resource_id": "resource-alpha", "world_id": "world-alpha"},
    )

    assert response.status_code == 200
    assert observed == ["read"]


def test_confused_deputy_selector_cannot_override_resource_world() -> None:
    client, observed = _app(principal=DmsPrincipal(subject="synthetic-managed-user"))

    response = client.post(
        "/api/jobs",
        json={"resource_id": "resource-beta", "world_id": "world-alpha"},
        headers={"Origin": FRONTEND_ORIGIN},
    )

    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "hosted_world_context_mismatch"
    assert observed == []


def test_vendor_json_body_is_validated_and_authorizes_its_bound_world() -> None:
    client, observed = _app(principal=DmsPrincipal(subject="synthetic-managed-user"))

    response = client.post(
        "/api/jobs",
        content=json.dumps({"resource_id": "resource-alpha", "world_id": "world-alpha"}),
        headers={
            "Origin": FRONTEND_ORIGIN,
            "Content-Type": "application/vnd.dungeonmind.resource+json",
        },
    )

    assert response.status_code == 200
    assert observed == ["jobs"]


def test_vendor_json_conflicting_selector_is_denied_before_handler() -> None:
    client, observed = _app(principal=DmsPrincipal(subject="synthetic-managed-user"))

    response = client.post(
        "/api/jobs",
        content=json.dumps({"resource_id": "resource-beta", "world_id": "world-alpha"}),
        headers={
            "Origin": FRONTEND_ORIGIN,
            "Content-Type": "application/vnd.dungeonmind.resource+json",
        },
    )

    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "hosted_world_context_mismatch"
    assert observed == []


@pytest.mark.parametrize(
    ("body", "content_type"),
    (
        ('{"resource_id":"resource-alpha","world_id":"world-alpha"', "application/json"),
        (
            '{"resource_id":"resource-alpha","world_id":"world-alpha",'
            '"world_id":"world-beta"}',
            "application/json",
        ),
        ('"world_id":"world-alpha"', "application/json"),
        ("world_id=world-beta&resource_id=resource-alpha", "application/x-www-form-urlencoded"),
        ("world_id=world-beta", "text/plain"),
    ),
)
def test_malformed_ambiguous_or_unsupported_body_fails_before_resolver_or_handler(
    body: str,
    content_type: str,
) -> None:
    resolver_calls: list[str] = []

    async def resolver(_request: Request) -> str:
        resolver_calls.append("called")
        return "world-alpha"

    client, observed = _app(
        principal=DmsPrincipal(subject="synthetic-managed-user"),
        world_scope_resolvers={("POST", "/api/jobs"): resolver},
    )

    response = client.post(
        "/api/jobs",
        content=body,
        headers={"Origin": FRONTEND_ORIGIN, "Content-Type": content_type},
    )

    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "hosted_world_context_required"
    assert resolver_calls == []
    assert observed == []


def test_oversized_json_body_fails_closed_before_resolver_or_handler() -> None:
    resolver_calls: list[str] = []

    async def resolver(_request: Request) -> str:
        resolver_calls.append("called")
        return "world-alpha"

    client, observed = _app(
        principal=DmsPrincipal(subject="synthetic-managed-user"),
        world_scope_resolvers={("POST", "/api/jobs"): resolver},
    )
    body = json.dumps(
        {
            "resource_id": "resource-alpha",
            "world_id": "world-alpha",
            "padding": "x" * MAX_WORLD_SCOPE_BODY_BYTES,
        }
    )

    response = client.post(
        "/api/jobs",
        content=body,
        headers={"Origin": FRONTEND_ORIGIN, "Content-Type": "application/json"},
    )

    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "hosted_world_context_required"
    assert resolver_calls == []
    assert observed == []


@pytest.mark.parametrize(
    ("resolver", "code"),
    (
        (lambda _request: None, "hosted_world_context_required"),
        (lambda _request: "", "hosted_world_context_required"),
        (lambda _request: frozenset({"world-alpha", "world-beta"}), "hosted_world_context_required"),
    ),
)
def test_missing_empty_or_ambiguous_resolver_result_fails_closed(
    resolver: Any,
    code: str,
) -> None:
    client, observed = _app(
        principal=DmsPrincipal(subject="synthetic-managed-user"),
        world_scope_resolvers={("GET", "/api/probe/read"): resolver},
    )

    response = client.get(
        "/api/probe/read",
        params={"resource_id": "resource-alpha", "world_id": "world-alpha"},
    )

    assert response.status_code == 403
    assert response.json()["detail"]["code"] == code
    assert observed == []


def test_failing_resource_resolver_fails_closed_before_handler() -> None:
    def fail(_request: Request) -> str:
        raise RuntimeError("synthetic resolver failure")

    client, observed = _app(
        principal=DmsPrincipal(subject="synthetic-managed-user"),
        world_scope_resolvers={("GET", "/api/probe/read"): fail},
    )

    response = client.get(
        "/api/probe/read",
        params={"resource_id": "resource-alpha", "world_id": "world-alpha"},
    )

    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "hosted_world_context_required"
    assert observed == []


def test_cross_world_write_is_rejected_before_provider_or_job_side_effects() -> None:
    client, observed = _app(principal=DmsPrincipal(subject="synthetic-managed-user"))
    headers = {"Origin": FRONTEND_ORIGIN}
    for route in ("/api/provider", "/api/jobs", "/api/history"):
        response = client.post(
            route,
            json={"resource_id": "resource-beta", "world_id": "world-beta"},
            headers=headers,
        )
        assert response.status_code == 403
        assert response.json()["detail"]["code"] == "hosted_world_forbidden"
    for route in ("/api/probe/read", "/api/media/image", "/api/stream"):
        response = client.get(
            route,
            params={"resource_id": "resource-beta", "world_id": "world-beta"},
        )
        assert response.status_code == 403
    assert observed == []


def test_logout_requires_the_exact_dms_trusted_origin() -> None:
    client, observed = _app(principal=None)

    missing = client.post(LOGOUT_PATH)
    foreign = client.post(
        LOGOUT_PATH,
        headers={"Origin": "https://attacker.example"},
    )
    allowed = client.post(LOGOUT_PATH, headers={"Origin": FRONTEND_ORIGIN})

    assert missing.status_code == 403
    assert foreign.status_code == 403
    assert allowed.status_code == 200
    assert observed == ["logout"]


def test_hosted_logout_proxies_dms_cookie_and_returns_its_clear_cookie(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from apps.live_control_server.main import create_app

    monkeypatch.setenv(DMS_API_ORIGIN_ENV, "https://dms.test")
    app = create_app()
    seen: list[httpx.Request] = []

    def dms_logout(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(
            204,
            headers={
                "Set-Cookie": (
                    "dungeonmind_session=null; Domain=.dungeonmind.net; Path=/; "
                    "Secure; HttpOnly; SameSite=None"
                )
            },
        )

    dms_client = httpx.AsyncClient(transport=httpx.MockTransport(dms_logout))
    app.state.dms_http_client = dms_client
    client = _AsyncASGITestClient(app)

    try:
        rejected = client.post(LOGOUT_PATH)
        response = client.post(
            LOGOUT_PATH,
            headers={
                "Origin": FRONTEND_ORIGIN,
                "Cookie": "dungeonmind_session=synthetic-session-cookie",
            },
        )
    finally:
        asyncio.run(dms_client.aclose())

    assert rejected.status_code == 403
    assert response.status_code == 204
    assert len(seen) == 1
    assert seen[0].url == "https://dms.test/api/auth/logout"
    assert seen[0].headers["origin"] == FRONTEND_ORIGIN
    assert seen[0].headers["cookie"] == "dungeonmind_session=synthetic-session-cookie"
    assert response.headers.get_list("set-cookie") == [
        "dungeonmind_session=null; Domain=.dungeonmind.net; Path=/; Secure; "
        "HttpOnly; SameSite=None"
    ]


def test_readiness_stays_nonsensitive_and_not_ready_without_route_policies() -> None:
    from apps.live_control_server.main import create_app

    response = _AsyncASGITestClient(create_app()).get("/health/ready")

    assert response.status_code == 503
    assert response.json() == {
        "status": "not_ready",
        "code": "hosted_configuration_invalid",
    }
    assert "DATABASE_URL" not in response.text
    assert "synthetic-managed-user" not in response.text


def test_health_probes_respond_when_the_normal_worker_pool_is_busy(monkeypatch) -> None:
    from types import SimpleNamespace
    from unittest.mock import Mock

    from anyio import to_thread

    from apps.live_control_server import main
    from apps.live_control_server.services import runtime_preflight

    monkeypatch.setattr(main, "validate_hosted_auth_configuration", lambda **_: ())
    preflight = Mock(side_effect=[
        SimpleNamespace(status="READY"),
        SimpleNamespace(status="NOT READY"),
    ])
    monkeypatch.setattr(runtime_preflight, "run_runtime_preflight", preflight)

    async def check_probes():
        standard_workers = to_thread.current_default_thread_limiter()
        previous_capacity = standard_workers.total_tokens
        standard_workers.total_tokens = 1
        occupied = asyncio.Event()
        release = asyncio.Event()

        async def hold_worker_slot():
            async with standard_workers:
                occupied.set()
                await release.wait()

        blocker = asyncio.create_task(hold_worker_slot())
        try:
            await occupied.wait()
            client = _AsyncASGITestClient(main.create_app())
            async with asyncio.timeout(3):
                assert (await client._request("GET", "/health")).json() == {"status": "ok"}
                assert (await client._request("GET", "/health/live")).json() == {"status": "live"}
                success = await client._request("GET", "/health/ready")
                assert success.status_code == 200
                assert success.json() == {"status": "ready"}
                failure = await client._request("GET", "/health/ready")
                assert failure.status_code == 503
                assert failure.json() == {"status": "not_ready", "code": "runtime_preflight_failed"}
        finally:
            release.set()
            await blocker
            standard_workers.total_tokens = previous_capacity

    asyncio.run(check_probes())
    assert preflight.call_count == 2
    assert preflight.call_args.kwargs["include_operator_diagnostics"] is False


def test_production_graph_preview_prefix_mounts_only_scoped_build_extraction(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from apps.live_control_server.main import (
        HOSTED_WORLD_SCOPE_RESOLVERS,
        create_app,
        resolve_hosted_build_extraction,
        resolve_hosted_build_recap_recovery,
        resolve_hosted_exact_extraction_read,
        resolve_hosted_saved_recap,
    )

    monkeypatch.setenv(DEPLOYMENT_ENVIRONMENT_ENV, "production")
    monkeypatch.setenv("DMB_AUTH_MODE", "hosted_dms")

    prefix = "/api/live/graph-preview"
    expected = {
        ("POST", f"{prefix}/extraction-runs"): resolve_hosted_build_extraction,
        ("POST", f"{prefix}/build-recap-launches"): resolve_hosted_build_extraction,
        ("GET", f"{prefix}/build-recap-launches/{{request_id}}"): resolve_hosted_build_recap_recovery,
        ("POST", f"{prefix}/build-worldbuilding-launches"): resolve_hosted_build_extraction,
        ("GET", f"{prefix}/build-worldbuilding-launches/{{request_id}}"): resolve_hosted_build_recap_recovery,
        ("GET", f"{prefix}/extraction-runs/{{run_id}}"): resolve_hosted_exact_extraction_read,
        ("GET", f"{prefix}/extraction-runs/{{run_id}}/build-context"): resolve_hosted_exact_extraction_read,
        ("GET", f"{prefix}/extraction-runs"): resolve_hosted_saved_recap,
        ("GET", f"{prefix}/extraction-runs/{{run_id}}/recap-inspection"): resolve_hosted_saved_recap,
        ("GET", f"{prefix}/extraction-runs/{{run_id}}/usage"): resolve_hosted_saved_recap,
        ("GET", f"{prefix}/extraction-runs/{{run_id}}/candidate-projection"): resolve_hosted_saved_recap,
    }
    mounted = [
        (method, route.path)
        for route in create_app().routes
        if route.path.startswith(prefix)
        for method in getattr(route, "methods", ())
    ]

    # Exact inventory excludes every fixture-backed and unreviewed route.
    assert sorted(mounted) == sorted(expected)
    assert {key: HOSTED_WORLD_SCOPE_RESOLVERS.get(key) for key in mounted} == expected


def test_write_requires_one_exact_trusted_origin() -> None:
    client, observed = _app(principal=DmsPrincipal(subject="synthetic-managed-user"))
    body = {"resource_id": "resource-alpha", "world_id": "world-alpha"}

    missing = client.post("/api/provider", json=body)
    foreign = client.post(
        "/api/provider", json=body, headers={"Origin": "https://attacker.example"}
    )
    allowed = client.post(
        "/api/provider", json=body, headers={"Origin": FRONTEND_ORIGIN}
    )

    assert missing.status_code == 403
    assert foreign.status_code == 403
    assert allowed.status_code == 200
    assert observed == ["provider"]


def test_media_history_jobs_provider_and_streaming_require_an_authorized_world() -> None:
    client, observed = _app(principal=DmsPrincipal(subject="synthetic-managed-user"))

    for route in ("/api/media/image", "/api/stream"):
        assert client.get(route).status_code == 403
    for route in ("/api/history", "/api/jobs", "/api/provider"):
        response = client.post(route, json={"record_id": "opaque-only"}, headers={"Origin": FRONTEND_ORIGIN})
        assert response.status_code == 403

    assert observed == []


def test_authorized_media_history_jobs_provider_and_streaming_continue() -> None:
    client, observed = _app(principal=DmsPrincipal(subject="synthetic-managed-user"))

    assert client.get(
        "/api/media/image",
        params={"resource_id": "resource-alpha", "worldId": "world-alpha"},
    ).status_code == 200
    stream = client.get(
        "/api/stream",
        params={"resource_id": "resource-alpha", "world_id": "world-alpha"},
    )
    assert stream.status_code == 200
    assert stream.text == "data: ready\n\n"
    for route in ("/api/history", "/api/jobs", "/api/provider"):
        response = client.post(
            route,
            json={"resource_id": "resource-alpha", "scope": {"worldId": "world-alpha"}},
            headers={"Origin": FRONTEND_ORIGIN},
        )
        assert response.status_code == 200
    assert observed == ["media", "stream", "history", "jobs", "provider"]


def test_local_mode_rejects_loopback_requests_with_forwarded_metadata() -> None:
    from starlette.requests import Request as StarletteRequest

    request = StarletteRequest(
        {
            "type": "http",
            "http_version": "1.1",
            "method": "GET",
            "scheme": "http",
            "path": "/api/local",
            "raw_path": b"/api/local",
            "query_string": b"",
            "headers": [(b"x-forwarded-for", b"127.0.0.1")],
            "client": ("127.0.0.1", 50000),
            "server": ("127.0.0.1", 8000),
        }
    )

    with pytest.raises(HTTPException) as exc_info:
        require_local_unproxied_loopback(request)
    assert exc_info.value.status_code == 403


@pytest.mark.parametrize(
    ("mode", "expected_status"),
    (("local_operator", 200), (None, 503), ("unexpected", 503)),
)
def test_local_api_requires_explicit_local_operator_mode(
    monkeypatch: pytest.MonkeyPatch,
    mode: str | None,
    expected_status: int,
) -> None:
    monkeypatch.setenv(DEPLOYMENT_ENVIRONMENT_ENV, "local")
    if mode is None:
        monkeypatch.delenv(AUTH_MODE_ENV, raising=False)
    else:
        monkeypatch.setenv(AUTH_MODE_ENV, mode)
    client, observed = _app(principal=None)

    response = client.get("/api/probe/read")

    assert response.status_code == expected_status
    if expected_status == 200:
        assert observed == ["read"]
    else:
        assert response.json()["detail"]["code"] == "hosted_auth_unavailable"
        assert observed == []


def test_local_operator_mode_rejects_forwarded_proxy_request_before_handler(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(DEPLOYMENT_ENVIRONMENT_ENV, "local")
    monkeypatch.setenv(AUTH_MODE_ENV, "local_operator")
    client, observed = _app(principal=None)

    response = client.get(
        "/api/probe/read",
        headers={"X-Forwarded-For": "127.0.0.1"},
    )

    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "hosted_auth_local_boundary"
    assert observed == []


def test_production_configuration_is_explicit_and_separates_logical_databases(
    tmp_path: Any,
) -> None:
    roots = [tmp_path / name for name in ("worlds", "artifacts", "sessions", "graph")]
    for root in roots:
        root.mkdir()
    configuration = {
        DEPLOYMENT_ENVIRONMENT_ENV: "production",
        AUTH_MODE_ENV: "hosted_dms",
        "DUNGEONMIND_SERVER_API_ORIGIN": "https://api.dungeonmind.net",
        TRUSTED_FRONTEND_ORIGINS_ENV: FRONTEND_ORIGIN,
        HOSTED_WORLD_ACCESS_ENV: '{"world-alpha":["synthetic-managed-user"]}',
        "DUNGEONBUDDY_APPLICATION_STATE_DATABASE_URL": "postgresql://buddy:pw@db.example.test:5432/buddy_app",
        "DUNGEONMIND_WORLD_GRAPH_AUTHORITY_DATABASE_URL": "postgresql://mind:pw@db.example.test:5432/mind_worlds",
        "DMB_MANAGED_WORLD_DATA_ROOT": str(roots[0]),
        "DMB_ARTIFACT_DATA_ROOT": str(roots[1]),
        "DUNGEONMIND_LIVE_SESSION_DIR": str(roots[2]),
        "DUNGEONMIND_WORLD_GRAPH_ROOT": str(roots[3]),
    }

    assert validate_hosted_auth_configuration(configuration) == (
        "hosted_world_route_policy_unverified",
    )
    assert validate_hosted_auth_configuration(
        configuration,
        world_scope_resolvers={
            ("GET", "/api/probe/read"): _resolve_test_resource_world
        },
    ) == ()
    same_database = {
        **configuration,
        "DUNGEONMIND_WORLD_GRAPH_AUTHORITY_DATABASE_URL": configuration[
            "DUNGEONBUDDY_APPLICATION_STATE_DATABASE_URL"
        ],
    }
    errors = validate_hosted_auth_configuration(same_database)
    assert "DUNGEONBUDDY_APPLICATION_STATE_DATABASE_URL" in errors
    assert "DUNGEONMIND_WORLD_GRAPH_AUTHORITY_DATABASE_URL" in errors
    same_owner = {
        **configuration,
        "DUNGEONMIND_WORLD_GRAPH_AUTHORITY_DATABASE_URL": (
            "postgresql://buddy:other@db.example.test:5432/mind_worlds"
        ),
    }
    errors = validate_hosted_auth_configuration(same_owner)
    assert "DUNGEONBUDDY_APPLICATION_STATE_DATABASE_URL" in errors
    assert "DUNGEONMIND_WORLD_GRAPH_AUTHORITY_DATABASE_URL" in errors


def test_world_assignment_is_per_dms_subject_and_does_not_claim_ownership() -> None:
    assignment = {"world-alpha": frozenset({"synthetic-managed-user"})}
    authorize_world_access("synthetic-managed-user", frozenset({"world-alpha"}), access=assignment)
    with pytest.raises(HTTPException) as forbidden:
        authorize_world_access("synthetic-managed-user", frozenset({"world-other"}), access=assignment)
    assert forbidden.value.status_code == 403
    with pytest.raises(HTTPException) as unassigned:
        authorize_world_access("other-managed-user", frozenset({"world-alpha"}), access=assignment)
    assert unassigned.value.status_code == 403


@pytest.fixture
def hosted_owner_client():
    from apps.live_control_server.main import create_app

    app = create_app()
    app.state.dms_principal_resolver = _resolver(DmsPrincipal(subject="synthetic-owner"))
    return _AsyncASGITestClient(app)


def test_hosted_explorer_requires_world_context(hosted_owner_client):
    for operation in ("prepare", "confirm", "operations/read"):
        response = hosted_owner_client.post(
            f"/api/live/native-graph-explorer/{operation}", json={}, headers={"Origin": FRONTEND_ORIGIN}
        )
        assert response.status_code == 403, (operation, response.text)
        assert response.json()["detail"]["code"] == "hosted_world_context_required"


def test_hosted_launch_denies_deferred_product_apis(hosted_owner_client):
    response = hosted_owner_client.post("/api/live/query", json={}, headers={"Origin": FRONTEND_ORIGIN})
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == HOSTED_WORLD_ROUTE_POLICY_ERROR
    assert hosted_owner_client.application.openapi_url is None


def test_hosted_launch_denies_campaign_session_listing(hosted_owner_client):
    response = hosted_owner_client.get("/api/live/play-runs")
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == HOSTED_WORLD_ROUTE_POLICY_ERROR


def test_hosted_recap_ingest_only_mounts_exact_saved_source_forms(monkeypatch):
    from types import SimpleNamespace

    from apps.live_control_server import config
    from apps.live_control_server.main import create_app
    from apps.live_control_server.routes import recap_ingest
    from apps.live_control_server.services import world_container_registry

    monkeypatch.setenv("DMB_DEPLOYMENT_ENVIRONMENT", "production")
    monkeypatch.setenv("DMB_AUTH_MODE", "hosted_dms")
    monkeypatch.setenv("AUTH_TRUSTED_FRONTEND_ORIGINS", "https://buddy.dungeonmind.net")
    monkeypatch.setenv("DMB_HOSTED_WORLD_ACCESS_JSON", '{"owned":["synthetic-owner"]}')
    monkeypatch.setattr(config, "managed_world_data_root", lambda _root: None)
    monkeypatch.setattr(
        world_container_registry, "get_world_container",
        lambda world_id: SimpleNamespace(world_id=world_id),
    )
    calls = []

    def dispatch(body, _request):
        calls.append(body.managed_world_id)
        raise HTTPException(status_code=418, detail="Reached exact source handler")

    monkeypatch.setattr(recap_ingest, "_native_source_request", dispatch)
    app = create_app()
    app.state.dms_principal_resolver = _resolver(DmsPrincipal(subject="synthetic-owner"))
    client = _AsyncASGITestClient(app)
    path = "/api/live/recap-ingest"
    headers = {"Origin": "https://buddy.dungeonmind.net"}
    packet = {
        "managed_world_id": "owned", "campaign_id": "pilot", "session": 1,
        "operation": "build_graph_preview_bundle", "include_graph_extraction": False,
        "native_recap_source": {
            "source_artifact_id": "source",
            "source_revision_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
            "content_sha256": "a" * 64,
        },
    }
    for body in ({}, {**packet, "raw_text": "synthetic"}, {**packet, "managed_world_id": "foreign"}):
        assert client.post(path, json=body, headers=headers).status_code == 403
    assert client.post(path + "?unexpected=1", json=packet, headers=headers).status_code == 403
    assert calls == []
    response = client.post(path, json=packet, headers=headers)
    assert response.status_code == 418, response.text
    assert calls == ["owned"]


def test_hosted_generated_image_placement_reaches_validation_only_for_world_owner(monkeypatch):

    from apps.live_control_server.main import create_app
    from apps.live_control_server.services import hosted_native_graph_access

    monkeypatch.setattr(hosted_native_graph_access.catalog, "get_world_owner",
        lambda world: "synthetic-managed-user" if world == "world-alpha" else None)
    app = create_app()
    app.state.dms_principal_resolver = _resolver(DmsPrincipal(subject="synthetic-managed-user"))
    client = _AsyncASGITestClient(app)
    suffix = "/build-generated-images/00000000-0000-4000-8000-000000000001/validate-application"

    def post(world, origin=FRONTEND_ORIGIN):
        return client.post(f"/api/live/agent/worlds/{world}{suffix}", json={}, headers={"Origin": origin})

    allowed = post("world-alpha")
    assert allowed.status_code == 422, allowed.text
    assert {tuple(error["loc"]) for error in allowed.json()["detail"]} == {
        ("body", "after_editor_json"), ("body", "after_draft"),
    }
    assert post("world-other").status_code == 403
    assert post("world-alpha", origin="https://attacker.example").status_code == 403
    app.state.dms_principal_resolver = _resolver(None)
    assert post("world-alpha").status_code == 401


def test_explicit_fixture_frontend_requires_local_operator(tmp_path, monkeypatch):
    from apps.live_control_server import main

    (tmp_path / "index.html").write_text("<html>Fixture Buddy</html>")
    path = "/adventure"
    headers = {"Accept": "text/html"}

    monkeypatch.setenv("DMB_DEPLOYMENT_ENVIRONMENT", "local")
    monkeypatch.setenv("DMB_AUTH_MODE", "local_operator")
    assert _AsyncASGITestClient(main.create_app()).get(path, headers=headers).status_code == 404
    fixture_client = _AsyncASGITestClient(main.create_app(local_frontend=tmp_path))
    assert fixture_client.get(path, headers=headers).text == "<html>Fixture Buddy</html>"

    monkeypatch.setenv("DMB_AUTH_MODE", "hosted")
    assert fixture_client.get(path, headers=headers).status_code == 404
    monkeypatch.setenv("DMB_DEPLOYMENT_ENVIRONMENT", "production")
    assert fixture_client.get(path, headers=headers).status_code == 404


def test_hosted_cache_headers_follow_asset_fingerprints(tmp_path, monkeypatch):
    from apps.live_control_server import main

    apps = tmp_path / "apps"
    monkeypatch.setattr(main, "__file__", str(apps / "server" / "main.py"))
    dist = apps / "live-control-ui" / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<html>Buddy</html>")
    (dist / "assets" / "index-Abc_1234.js").write_text("export {};")
    (dist / "assets" / "stable.js").write_text("export {};")
    client = _AsyncASGITestClient(main.create_app())
    for path in ("/", "/graph", "/index.html", "/assets/stable.js"):
        response = client.get(path, headers={"Accept": "text/html"})
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-cache"
    response = client.get("/assets/index-Abc_1234.js")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "public, max-age=31536000, immutable"
    partial = client.get("/assets/index-Abc_1234.js", headers={"Range": "bytes=1-3"})
    assert partial.status_code == 206 and partial.content == b"xpo"
    assert partial.headers["content-range"] == "bytes 1-3/10"
    assert partial.headers["etag"] == response.headers["etag"]
    head = asyncio.run(client._request("HEAD", "/adventure", headers={"Accept": "text/html"}))
    assert head.status_code == 200 and head.content == b""
    assert int(head.headers["content-length"]) == len(b"<html>Buddy</html>")
    (dist / "index.html").write_text("<html>New build</html>")
    updated = client.get("/", headers={"Accept": "text/html"})
    assert updated.content == b"<html>New build</html>"
    assert updated.headers["etag"] != head.headers["etag"]
    assert client.get("/", headers={"Accept": "application/json"}).status_code == 404
    response = client.get("/assets/missing-Abc_1234.js", headers={"Accept": "text/html"})
    assert response.status_code == 404
    assert "cache-control" not in response.headers
    outside = tmp_path / "outside.html"
    outside.write_text("outside")
    (dist / "assets" / "outside.js").symlink_to(outside)
    assert client.get("/assets/outside.js", headers={"Accept": "text/html"}).status_code == 404
    (dist / "index.html").unlink()
    assert client.get("/assets/stable.js").status_code == 503
    (dist / "index.html").symlink_to(outside)
    assert client.get("/graph", headers={"Accept": "text/html"}).status_code == 503


@pytest.mark.parametrize("outcome", ["acquired", "busy", "unavailable"])
def test_hosted_recap_admission_lock_closes_its_dedicated_connection(monkeypatch, outcome):
    from unittest.mock import Mock

    import psycopg
    from apps.live_control_server.services import native_recap_execution_lock as lock

    connection = Mock()
    if outcome == "unavailable":
        connection.execute.side_effect = psycopg.OperationalError("synthetic error")
    else:
        connection.execute.return_value.fetchone.return_value = (outcome == "acquired",)
    monkeypatch.setattr(lock, "connect", lambda: connection)
    if outcome == "acquired":
        with lock.hosted_native_recap_lock("test-admission"):
            connection.close.assert_not_called()
    else:
        expected = "operation_busy" if outcome == "busy" else "execution_lock_unavailable"
        with pytest.raises(lock.NativeRecapExecutionConflict, match=expected):
            with lock.hosted_native_recap_lock("test-admission"):
                pytest.fail("Execution reached without an acquired lock")
    assert connection.autocommit is True
    assert connection.execute.call_args.args[1] == ("native-recap-admission:test-admission",)
    connection.close.assert_called_once()


@pytest.mark.parametrize("case", ["current", "denied", "query", "missing"])
def test_hosted_context_trace_timing_records_only_the_existing_read(case, monkeypatch, caplog):
    from types import SimpleNamespace
    from unittest.mock import Mock
    from uuid import uuid4

    from application_state.errors import ApplicationStateNotFoundError
    from application_state.storage_observation import storage_phase
    from fastapi.testclient import TestClient
    from apps.live_control_server.main import HOSTED_WORLD_SCOPE_RESOLVERS, HostedRequestTiming
    from apps.live_control_server.routes import agent
    from apps.live_control_server.services import hosted_native_graph_access as access

    principal = DmsPrincipal("synthetic-managed-user")
    world, turn_id = "world-alpha", uuid4()
    pattern = "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/context-trace"

    def read(**_binding):
        with storage_phase("sql_select"):
            if case == "missing":
                raise ApplicationStateNotFoundError("synthetic private error")
            return []

    def owner(_world):
        with storage_phase("sql_select"):
            return principal.subject

    store = Mock(side_effect=read)
    monkeypatch.setattr(access.catalog, "get_world_owner", owner)
    monkeypatch.setattr(agent, "_verified_world_id", lambda value: value)
    monkeypatch.setattr(agent, "_conversation_service", lambda _request: SimpleNamespace(list_context_trace_attempts=store))
    app = FastAPI()
    app.state.dms_principal_resolver = _resolver(None if case == "denied" else principal)
    app.add_api_route(pattern, agent.get_world_turn_context_trace, methods=["GET"])
    install_hosted_request_boundary(app, world_scope_resolvers={
        ("GET", pattern): HOSTED_WORLD_SCOPE_RESOLVERS[("GET", pattern)],
    })
    app.add_middleware(HostedRequestTiming)

    path = pattern.format(world_id=world, turn_id=turn_id)
    with caplog.at_level("INFO", logger="uvicorn.error"):
        response = TestClient(app).get(path + ("?world_id=synthetic-private-selector" if case == "query" else ""))
    [line] = [r.getMessage() for r in caplog.records if "context_trace_timing=" in r.getMessage()]
    receipt = json.loads(line.split("context_trace_timing=", 1)[1])
    assert all(secret not in line for secret in (world, principal.subject, "synthetic private", "synthetic-private-selector"))
    assert receipt["request_start_monotonic_ms"] > 0
    assert receipt["body_bytes"] == len(response.content)
    offsets = receipt["offsets_ms"]
    assert offsets["response_body_sent"] <= offsets["request_exit"]
    header = "x-buddy-context-trace-request"

    if case == "current":
        assert response.status_code == 200 and response.json()["attempts"] == []
        assert receipt["trace_id"] == response.headers[header]
        assert receipt["durable_turn_id"] == str(turn_id) and receipt["rows"] == 0
        assert offsets["hosted_principal_end"] <= offsets["context_trace_world_access_start"]
        assert offsets["context_trace_world_access_end"] <= offsets["context_trace_route_scope_start"]
        assert offsets["context_trace_route_scope_end"] <= offsets["context_trace_snapshot_start"]
        assert offsets["context_trace_snapshot_end"] <= offsets["context_trace_response_start"]
        assert offsets["context_trace_response_end"] <= offsets["handler_return"] <= offsets["response_start"]
        for phase in ("context_trace_world_access", "context_trace_route_scope", "context_trace_snapshot"):
            assert receipt["app_storage"][phase]["sql_select"]["count"] == 1
        store.assert_called_once_with(world_id=world, turn_id=turn_id)
    else:
        assert response.status_code == {"denied": 401, "query": 403, "missing": 404}[case]
        assert header not in response.headers and "durable_turn_id" not in receipt
        assert str(turn_id) not in line and "context_trace_response_start" not in offsets
        if case == "missing":
            store.assert_called_once_with(world_id=world, turn_id=turn_id)
            assert receipt["app_storage"]["context_trace_snapshot"]["sql_select"]["failures"] == 1
        else:
            store.assert_not_called()
            assert "context_trace_snapshot_start" not in offsets


@pytest.mark.parametrize("hosted,fail", [(True, False), (True, True), (False, False)])
def test_idle_turn_lifespan_owns_only_hosted_route_sessions(monkeypatch, hosted, fail):
    from threading import Event, get_ident
    from unittest.mock import AsyncMock, Mock
    from application_state.agent_conversation import service
    from application_state.config import APPLICATION_STATE_DSN_ENV
    from apps.live_control_server import main
    from apps.live_control_server.routes import agent
    from apps.live_control_server.services import build_jev_runtime, conversation_erasure, conversation_warmup

    started, release, finished = Event(), Event(), Event()
    threads = []

    def warm():
        threads.append(get_ident())
        started.set()
        assert release.wait(5)
        finished.set()
        if fail:
            raise RuntimeError("worker unavailable")

    schemas = Mock()
    monkeypatch.setattr(conversation_warmup, "warm_writer_events", schemas)
    monkeypatch.setattr(conversation_warmup, "_load", warm)
    admission = Mock(side_effect=RuntimeError("probe unavailable") if fail else None)
    monkeypatch.setattr(service.IdleTurnConnection, "warm_admission", admission)

    monkeypatch.delenv(APPLICATION_STATE_DSN_ENV, raising=False)
    monkeypatch.setenv(DMS_API_ORIGIN_ENV, "https://example.invalid")
    monkeypatch.setattr(main, "deployment_environment", lambda: "production" if hosted else "local")
    monkeypatch.setattr(main, "validate_hosted_auth_configuration", lambda **kw: [])
    monkeypatch.setattr(build_jev_runtime, "prepare_default_build_runtime", Mock())
    monkeypatch.setattr(conversation_erasure, "recover_conversation_erasures", AsyncMock())
    monkeypatch.setattr(agent, "_execute_turn_in_session", lambda *_: service._session.get().idle)

    async def run():
        app = FastAPI()
        async with main.lifespan(app):
            assert schemas.call_count == int(hosted)
            if hosted:
                assert await asyncio.to_thread(started.wait, 3)
                assert len(threads) == 1 and threads[0] != get_ident()
            else:
                assert not started.is_set()
            request = Request({"type": "http", "app": app})
            slot = agent._execute_agent_turn(Mock(), request)
            if hosted:
                assert isinstance(slot, service.IdleTurnConnection)
                assert slot is app.state.idle_turn_connection
                routing_close = Mock(wraps=app.state.idle_jev.close)
                monkeypatch.setattr(app.state.idle_jev, "close", routing_close)
                world_transport = app.state.idle_jev.world_transport
                world_shutdown = AsyncMock(wraps=world_transport.shutdown)
                monkeypatch.setattr(world_transport, "shutdown", world_shutdown)
                history = app.state.idle_history_connection
                assert isinstance(history, service.IdleTurnConnection)
                assert history is not slot
                assert history.catalog is None
                assert isinstance(slot.catalog, service.IdleTurnConnection)
                assert slot.catalog is not history
                assert slot._limit == 2 and history._limit == slot.catalog._limit == 1
                history_close = Mock(wraps=history.close)
                monkeypatch.setattr(history, "close", history_close)
                close = Mock(wraps=slot.close)
                monkeypatch.setattr(slot, "close", close)
                asyncio.get_running_loop().call_soon(release.set)
            else:
                assert slot is None
        if hosted:
            assert finished.is_set()
            assert app.state.dms_http_client.is_closed
            close.assert_called_once_with()
            history_close.assert_called_once_with()
            routing_close.assert_called_once_with()
            world_shutdown.assert_awaited_once_with()
        assert getattr(app.state, "idle_jev", None) is None
        assert admission.call_count == int(hosted)
        assert getattr(app.state, "idle_history_connection", None) is None
        assert getattr(app.state, "idle_turn_connection", None) is None

    asyncio.run(run())


@pytest.mark.parametrize("method,path", [
    ("POST", "/api/live/agent/turn"),
    ("GET", "/api/live/agent/worlds/{world_id}/conversations/active/messages"),
])
def test_chat_route_with_alternate_resolver_still_requires_grant(method, path):
    app = FastAPI()

    async def principal(_request):
        return DmsPrincipal("synthetic-managed-user")

    app.state.dms_principal_resolver = principal
    install_hosted_request_boundary(app, world_scope_resolvers={
        (method, path): lambda request: "world-other",
    })

    @app.api_route(path, methods=[method])
    def forbidden():
        pytest.fail("ungranted chat reached handler")

    client = _AsyncASGITestClient(app)
    response = (client.get(path.format(world_id="world-other")) if method == "GET"
                else client.post(path, json={}, headers={"Origin": FRONTEND_ORIGIN}))
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "hosted_world_forbidden"


def test_writer_schema_warmup_prepares_each_event_and_contains_failures(monkeypatch, caplog):
    from typing import get_args
    from openai.types.responses import ResponseStreamEvent
    from apps.live_control_server.services import conversation_warmup

    variants = get_args(get_args(ResponseStreamEvent)[0])
    assert len(variants) > 1
    visited = []
    for variant in variants:
        monkeypatch.setattr(variant, "model_rebuild", lambda v=variant: visited.append(v))
    conversation_warmup.warm_writer_events()
    assert visited == list(variants)

    def broken():
        raise ValueError("never log SDK exception details")

    monkeypatch.setattr(variants[0], "model_rebuild", broken)
    conversation_warmup.warm_writer_events()
    assert "buddy_writer_schema_warmup error_type=ValueError" in caplog.text
    assert "never log SDK exception details" not in caplog.text
