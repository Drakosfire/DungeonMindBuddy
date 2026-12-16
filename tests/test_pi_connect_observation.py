"""Real Pi IPC and SDK serialization, with isolated tool and provider responses."""

import asyncio
import json
from types import SimpleNamespace
from uuid import uuid4

import httpx
import pytest

from apps.live_control_server.services import (
    conversation_graph_write as chat,
    pi_connect_evidence as evidence,
    pi_connect_reasoning as reasoning,
    pi_graph_connect as connect,
)


@pytest.mark.parametrize("outcome", ["enough", "empty", "partial"])
def test_inspection_can_request_a_search_but_never_infer_a_unique_match(monkeypatch, outcome):
    question = "Record that Elira leads the city guard."
    command = connect.ConnectRequest(question)
    identity = chat._identity("managed", str(uuid4()), step=command.step)

    def candidates(world, actor, text):
        names = ["Elira"] + (["Northern Watch"] if "Northern Watch" in text else [])
        return dict(
            native_world_id="native",
            binding_version=1,
            graph=dict(
                revision_id="one",
                completeness={"status": "complete"},
                capabilities=dict(connect=True, allowed_predicates=["leads"], allows_custom_predicates=False),
                nodes=[dict(id=n.replace(" ", "-"), presentation=dict(recorded_names=[n])) for n in names],
            ),
        )

    reads, decisions, commits = [], [], []

    def search(envelope, world, actor, query):
        reads.append(query)
        return SimpleNamespace(
            outcome=outcome,
            nodes=[SimpleNamespace(node_id="Northern-Watch", label="Northern Watch")],
            matched_node_ids=["Northern-Watch"],
        )

    async def decide(self, request):
        decisions.append(request.state)
        options = request.questions[0].options
        if "lookup" in options:
            assert "a_leads" not in options
            return {"action": "lookup"}
        assert request.state["search_matches"] == ["b"]
        assert "a_leads" in options
        return {"action": "a_leads"}

    async def interpret(action, state, predicates):
        assert "search" in state["actions"] and "connect" not in state["actions"]
        return dict(action="search", query="city guard")

    def prepare(request, principal):
        commits.append((request.source_id, request.predicate, request.target_id))
        return {"status": "already_exists"}

    monkeypatch.setattr(connect.explorer, "action_candidates", candidates)
    monkeypatch.setattr(evidence, "search", search)
    monkeypatch.setattr(connect.GraphConnect, "decide", decide)
    monkeypatch.setattr(reasoning, "interpret", interpret)
    monkeypatch.setattr(connect.explorer, "prepare", prepare)
    monkeypatch.setattr(connect, "reconcile", lambda *args: None)
    connect.execute(command, identity, None, renew=lambda: None, trace=None, calls=[], transport=None)
    assert reads == ["city guard"]
    assert len(decisions) == (2 if outcome == "enough" else 1)
    assert commits == ([("Elira", "leads", "Northern-Watch")] if outcome == "enough" else [])


@pytest.mark.parametrize(
    "decision",
    [
        dict(action="connect", source="b", target="a", predicate="leads"),
        dict(action="clarify", question="Which captain? I found Taylor and Raven."),
    ],
)
def test_reasoning_transport_is_scoped_and_metered(monkeypatch, decision):
    from apps.live_control_server.services import plan_jev_writer

    provider = plan_jev_writer.PlanWriterProvider
    calls, renewals = [], []
    state = dict(request="Reverse it", objects={"a": "Taylor", "b": "Raven"}, actions=["connect", "clarify"])

    def respond(request):
        body = json.loads(request.content)
        assert json.loads(body["input"][0]["content"]) == state
        assert not body["tools"]
        return httpx.Response(
            200,
            json=dict(
                id="resp_test",
                object="response",
                created_at=1,
                status="completed",
                model=reasoning.MODEL,
                output=[
                    dict(
                        type="message",
                        id="msg_test",
                        role="assistant",
                        status="completed",
                        content=[
                            dict(type="output_text", text=json.dumps({"decision": decision}), annotations=[])
                        ],
                    )
                ],
                usage=dict(
                    input_tokens=60,
                    output_tokens=30,
                    total_tokens=90,
                    input_tokens_details=dict(cached_tokens=0),
                    output_tokens_details=dict(reasoning_tokens=0),
                ),
            ),
        )

    monkeypatch.setattr(
        plan_jev_writer,
        "PlanWriterProvider",
        lambda **kwargs: provider(api_key="test", transport=httpx.MockTransport(respond), **kwargs),
    )
    action = SimpleNamespace(renew=lambda: renewals.append(True), calls=calls, trace=None, observe=None)
    assert asyncio.run(reasoning.interpret(action, state, ["leads"])) == decision
    assert renewals == [True] and len(calls) == 1
    assert calls[0]["usage"]["output_tokens"] == 30
