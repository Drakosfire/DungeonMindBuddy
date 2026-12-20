import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextvars import ContextVar
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Event, Thread

import httpx2
import pytest

from apps.live_control_server.services.idle_jev import IdleJev


def test_idle_jev_reuses_socket_across_workers_without_client_state():
    observed = []
    scope = ContextVar("request")

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def do_GET(self):
            observed.append((self.client_address, self.headers["X-Turn"], self.headers.get("Cookie")))
            self.send_response(200)
            self.send_header("Set-Cookie", "private=first")
            self.send_header("Content-Length", "2")
            self.end_headers()
            self.wfile.write(b"ok")

    slot = IdleJev()
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever)
        thread.start()
        try:
            async def request(transport):
                async with httpx2.AsyncClient(transport=transport) as client:
                    response = await client.get(f"http://127.0.0.1:{server.server_port}/",
                                                headers={"X-Turn": scope.get()})
                    assert response.text == "ok"
                    scope.set("changed")

            def send(value):
                scope.set(value)
                slot.run(request)
                assert scope.get() == value

            send("first")
            with ThreadPoolExecutor(1) as worker:
                worker.submit(send, "second").result(timeout=10)
            assert observed == [(observed[0][0], value, None) for value in ("first", "second")]
            loop = slot._runner.get_loop()
        finally:
            slot.close()
            server.shutdown()
            thread.join()
        assert loop.is_closed()


def test_idle_jev_busy_failure_and_shutdown():
    slot = IdleJev()
    entered, release = Event(), Event()
    loops = []

    async def failing(transport):
        assert transport is not None
        loops.append(asyncio.get_running_loop())
        entered.set()
        assert release.wait(5)
        raise ValueError("interrupted")

    async def borrowed(transport):
        return transport is not None

    with ThreadPoolExecutor(1) as worker:
        pending = worker.submit(slot.run, failing)
        try:
            assert entered.wait(5)
            assert not slot.run(borrowed)
        finally:
            release.set()
        with pytest.raises(ValueError, match="interrupted"):
            pending.result()
    assert loops[0].is_closed()
    assert slot.run(borrowed)
    slot.close()
    assert not slot.run(borrowed)


def test_idle_jev_requires_new_authorization_on_every_borrow(monkeypatch):
    from generationengine import BinaryDecisionQuestion, DecisionRequest, GenerationEngineError
    from apps.live_control_server.services.plan_jev_dispatch import decision_client

    slot = IdleJev()
    sends = []
    attempts = []

    async def send(self, request):
        sends.append(self)
        return httpx2.Response(200, request=request, json={"model": "jev-1.14.0", "usage": {},
            "answers": {"yes": {"type": "noul", "noul": 0.8}}})

    monkeypatch.setattr(httpx2.AsyncHTTPTransport, "handle_async_request", send)

    async def decide(transport):
        async def authorize(prepared):
            attempts.append(prepared.attempt_id)
            return len(attempts) != 2

        async def record(event):
            return True

        client = decision_client(authorize=authorize, record=record, transport=transport,
                                 api_key="synthetic-not-a-credential")
        try:
            return await client.decide(DecisionRequest(provider="typesafe", model="jev-1.14.0",
                state={"fixture": "test"}, max_transport_retries=0,
                questions=(BinaryDecisionQuestion(name="yes", question="Ready?"),)))
        finally:
            await client.aclose()

    try:
        assert slot.run(decide).answers["yes"].value
        first = slot._runner.get_loop()
        with pytest.raises(GenerationEngineError):
            slot.run(decide)
        assert first.is_closed()
        assert slot.run(decide).answers["yes"].value
        assert len(set(attempts)) == 3
        assert len(sends) == 2 and sends[0] is not sends[1]
    finally:
        slot.close()


def test_idle_jev_discards_runner_with_unfinished_work():
    slot = IdleJev()
    cancelled = Event()

    async def background():
        try:
            await asyncio.Event().wait()
        finally:
            cancelled.set()

    async def leave_task(transport):
        asyncio.create_task(background())
        await asyncio.sleep(0)
        return asyncio.get_running_loop(), transport.handle_async_request.__self__

    async def fresh(transport):
        return transport.handle_async_request.__self__

    try:
        loop, original = slot.run(leave_task)
        assert cancelled.is_set() and loop.is_closed()
        assert slot.run(fresh) is not original
    finally:
        slot.close()


def test_build_opening_releases_before_followup_on_turn_thread(monkeypatch):
    from contextlib import contextmanager
    from threading import get_ident
    from apps.live_control_server.services.build_jev_harness import BuildJevHarness

    owner = get_ident()
    harness = BuildJevHarness()
    slot = harness.idle_jev = IdleJev()

    @contextmanager
    def decision(adapter, driver):
        async def dispatch(transport):
            assert get_ident() == owner
            return transport.handle_async_request

        async def finish(first):
            assert get_ident() == owner
            async def borrow(transport):
                return transport.handle_async_request

            second = await asyncio.to_thread(slot.run, borrow)
            assert first == second
            return "finished"

        yield dispatch, finish

    monkeypatch.setattr(harness, "_decision", decision)
    try:
        assert harness._opening_decision(None, None) == "finished"
    finally:
        slot.close()


def test_plan_second_decision_borrows_after_scope_and_preserves_overrides(monkeypatch):
    from types import SimpleNamespace
    from apps.live_control_server.services.plan_jev_harness import PlanJevHarness

    harness = PlanJevHarness()
    slot = harness.idle_jev = IdleJev()
    seen = []

    async def run(*, transport, api_key, **options):
        seen.append((transport, api_key, options))
        return 'different_destination', ()

    first = SimpleNamespace(run=run, parent=SimpleNamespace(intent_opening=None),
                            call=None, selection_event='clarify')
    from apps.live_control_server.services import plan_jev_harness as plan
    from apps.live_control_server.services.agent_turn_service import AgentTurnServiceError
    from application_state.agent_conversation import types as t
    from application_state.agent_conversation import native_writer

    second = SimpleNamespace(run=run, call=None)
    receipt = t.PlanSourceContextReceiptV1.model_construct(
        assembled_input=t.PlanSourceProviderInputV1.model_construct())
    adapter = SimpleNamespace(work=SimpleNamespace(plan_markdown='# Plan'),
        turn=SimpleNamespace(graph_context_receipt=receipt), fence=None)
    monkeypatch.setattr(native_writer, 'recoverable_writer_handoff', lambda turn: False)
    monkeypatch.setattr(plan, 'PlanRulesRuntime', lambda *args: None)
    monkeypatch.setattr(plan.PlanJevDispatch, 'requested_work', lambda *args, **kw: second)
    try:
        assert harness._observe_author_scope(first, []) == 'clarify'
        with pytest.raises(AgentTurnServiceError) as rejected:
            harness.execute(adapter)
        assert rejected.value.code == 'plan_authoring_destination_unavailable'
        assert seen[0][0].handle_async_request == seen[1][0].handle_async_request
        assert seen[0][2] == {'opening': None} and seen[1][2] == {}
        harness.decision_api_key = 'test-only'
        harness._run_decision(second)
        assert seen[-1] == (None, 'test-only', {})
        harness.decision_api_key = None
        harness.decision_transport = object()
        harness._run_decision(second)
        assert seen[-1] == (harness.decision_transport, None, {})
    finally:
        slot.close()
