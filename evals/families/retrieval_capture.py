"""One isolated B03 World packet. No live entry point or network fallback."""

from contextlib import ExitStack, contextmanager
from dataclasses import asdict
import json
from time import monotonic_ns
from unittest.mock import patch
from uuid import UUID, uuid4

from evals.buddy_benchmark.artifacts import immutable_save
from evals.buddy_benchmark.context_capture import ContextCapture
from evals.buddy_benchmark.workflow import response_envelope
from .retrieval_routes import WORLD, Position

ROOT = f"/api/live/agent/worlds/{WORLD}/conversation"


@contextmanager
def offline():
    """Install before App startup in one dedicated process with synthetic keys."""
    import httpx
    import httpx2
    from tests.test_plan_jev_harness import Finish

    decisions = Finish()
    refused = []

    def deny(*args, **kwargs):
        refused.append(True)
        raise RuntimeError("Network disabled for B03 rehearsal")

    async def fake(transport, request):
        if (
            str(request.url) != "https://ai-gateway.vercel.sh/typesafe/v1/systemone"
            or request.method != "POST"
            or json.loads(request.content)["model"] != "jev-1.14.0"
        ):
            deny()
        return await decisions.handle_async_request(request)

    with ExitStack() as stack:
        for cls in {httpx.HTTPTransport, httpx2.HTTPTransport}:
            stack.enter_context(patch.object(cls, "handle_request", deny))
        for cls in {httpx.AsyncHTTPTransport, httpx2.AsyncHTTPTransport}:
            stack.enter_context(patch.object(cls, "handle_async_request", fake))
        yield decisions
        if refused:
            raise ValueError("Unexpected outbound transport")


def _fresh(client, directory):
    before = client.get(ROOT, follow_redirects=False)
    before.raise_for_status()
    old = before.json()
    if old["world_id"] != WORLD:
        raise ValueError("Unexpected original World")
    command = dict(
        schema="dmb_agent_new_conversation_v1",
        command_id=str(uuid4()),
        expected_pointer_revision=old["pointer_revision"],
        expected_active_conversation_id=old["active_conversation_id"],
    )
    immutable_save(directory, "new-conversation-request", command)
    response = client.post(ROOT + "/new", json=command, follow_redirects=False)
    immutable_save(directory, "new-conversation-response", response_envelope(response))
    response.raise_for_status()
    created = response.json()
    history = client.get(ROOT, follow_redirects=False)
    history.raise_for_status()
    fresh = history.json()
    if (
        created["world_id"] != WORLD
        or created["active_conversation_id"] != created["conversation_id"]
        or created["conversation_id"] != fresh["conversation_id"]
        or created["conversation_id"] == old["active_conversation_id"]
        or created["pointer_revision"] != fresh["pointer_revision"]
        or created["pointer_revision"] <= old["pointer_revision"]
    ):
        raise ValueError("New conversation mismatch")
    return fresh


def _close(client, directory, pos, sink):
    from application_state.agent_conversation import AgentConversationService
    from application_state.agent_conversation.types import world_turn_key

    after = client.get(
        ROOT, params={"include_turn_correlation": "true"}, follow_redirects=False
    )
    after.raise_for_status()
    history = after.json()
    immutable_save(directory, "history-after", response_envelope(after))
    if (
        history["world_id"] != WORLD
        or history["conversation_id"] != pos.conversation
        or history["active_conversation_id"] != pos.conversation
        or history["conversation_state"] != "active"
        or history.get("next_before_sequence") is not None
        or len(history["turns"]) != 1
    ):
        raise ValueError("Missing unique original turn")
    row = history["turns"][0]
    if row["idempotency_key"] != str(world_turn_key(WORLD, pos.client)):
        raise ValueError("World lookup mismatch")
    turn = UUID(row["turn_id"])
    trace = client.get(f"{ROOT}/turns/{turn}/context-trace", follow_redirects=False)
    immutable_save(directory, "context-trace", response_envelope(trace))
    from evals.trace_collection import retain_exports
    retain_exports(client, directory, ROOT, turn, trace)
    observed = AgentConversationService().inspect_turn(world_id=WORLD, turn_id=turn)
    sink.finalize(observed)
    trace.raise_for_status()
    if (
        observed.turn_id != turn
        or trace.json()["turn_id"] != str(turn)
        or trace.json()["world_id"] != WORLD
        or row["lifecycle_status"] != "interrupted"
        or row["assistant_text"] is not None
        or row["user_text"] != observed.user_text
        or row["sequence"] != 1
        or history["pointer_revision"] != pos.pointer
    ):
        raise ValueError("World inspection mismatch")


def _require_stop(surface, response):
    if (
        response.status_code != 503
        or response.json()["detail"]["code"] != f"{surface}_jev_delivery_failure"
    ):
        raise ValueError("Unexpected HTTP outcome at B03 writer stop")


def _post(client, directory, pos, sink, request, wire):
    from .retrieval_lab import closing_check

    def close_turn():
        _close(client, directory, pos, sink)

    with closing_check(close_turn), wire.send(), sink.install():
        sink.request_started_monotonic_ns = monotonic_ns()
        response = client.post(
            "/api/live/agent/turn",
            json=request,
            headers={"Prefer": "return=saved-turn"},
            follow_redirects=False,
        )
        immutable_save(directory, "answer-http", response_envelope(response))
        observed = json.loads(response.request.content)
        immutable_save(directory, "observed-request", observed)
    _require_stop(pos.surface, response)
    return observed


def _capture(client, directory, cases, route, case, wire, *, simulation):
    require_lab(client)
    directory.mkdir(mode=0o700, exist_ok=False)
    if simulation:
        immutable_save(
            directory, "simulation", dict(mode="synthetic-discussion", provider_calls=0)
        )
    fresh = _fresh(client, directory)
    pos = Position(
        route,
        case,
        str(uuid4()),
        str(uuid4()),
        fresh["conversation_id"],
        fresh["pointer_revision"],
    )
    request = pos.request(cases)
    pos.validate_send(cases, fresh, request)
    immutable_save(directory, "position", asdict(pos))
    immutable_save(directory, "fresh-history", fresh)
    immutable_save(directory, "request", request)
    sink = ContextCapture(
        directory,
        writer_transport=True,
        detailed_trace=True,
        surface_id=pos.surface,
        world_only=True,
    )
    immutable_save(directory, "dispatch", dict(automatic_restart=False))
    observed = _post(client, directory, pos, sink, request, wire)
    packet = [
        json.loads((directory / (name + ".json")).read_text())
        for name in ("context-ready", "context-request", "context-stop")
    ]
    result = pos.verify(cases, fresh, observed, *packet)
    immutable_save(directory, "route-binding", result)
    return result


def loopback(dsn):
    import os
    from psycopg.conninfo import conninfo_to_dict

    db = conninfo_to_dict(dsn)
    if (
        db.get("host") not in {"127.0.0.1", "::1"}
        or "hostaddr" in db
        or "service" in db
        or os.getenv("PGHOSTADDR")
        or os.getenv("PGSERVICE")
    ):
        raise ValueError("Require unambiguous loopback database")
    return db


def require_lab(client):
    from fastapi.testclient import TestClient

    if type(client) is not TestClient:
        raise ValueError("Require in-process application client")
    from evals.buddy_benchmark.cohort_capture import APP_DSN, CORE_DSN
    import os
    import re

    loopback(os.environ[CORE_DSN])
    db = loopback(os.environ[APP_DSN])
    if (
        not re.fullmatch("benchmark_run_[0-9a-f]{32}", db.get("dbname", ""))
        or os.environ.get("DMB_AUTH_MODE") != "local_operator"
        or os.environ.get("DMB_DEPLOYMENT_ENVIRONMENT") != "local"
    ):
        raise ValueError("Require disposable local B03 App clone")


def rehearse(client, directory, cases, route, case):
    require_lab(client)
    from .retrieval_wire import PacketWire

    if directory.exists():
        raise FileExistsError(directory)
    wire = PacketWire(directory.parent / (directory.name + "-synthetic"))
    with offline() as decisions, wire.guard():
        result = _capture(client, directory, cases, route, case, wire, simulation=True)
        if len(decisions.calls) != 1:
            raise ValueError("Expected one simulated discussion decision")
    immutable_save(
        directory, "simulation-complete", dict(provider_calls=0, synthetic_decisions=1)
    )
    return result
