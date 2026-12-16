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


@pytest.mark.parametrize("outcome", ["enough", "empty", "partial", "multiple", "same", "stale"])
def test_inspection_can_request_a_search_but_never_infer_a_unique_match(monkeypatch, outcome):
    question = "Record that Elira leads the city guard."
    command = connect.ConnectRequest(question)
    identity = chat._identity("managed", str(uuid4()), step=command.step)

    def candidates(world, actor, text):
        names = ["Elira"] + ([name for name in ("Northern Watch", "Harbor Guild") if name in text] if "Northern Watch" in text else [])
        return dict(
            native_world_id="native",
            binding_version=1,
            graph=dict(
                revision_id="two" if outcome == "stale" and reads else "one",
                completeness={"status": "complete"},
                capabilities=dict(connect=True, allowed_predicates=["leads"], allows_custom_predicates=False),
                nodes=[dict(id=n.replace(" ", "-"), presentation=dict(recorded_names=[n])) for n in names],
            ),
        )

    reads, decisions, commits = [], [], []

    def search(envelope, world, actor, query):
        reads.append(query)
        nodes = [SimpleNamespace(node_id="Northern-Watch", label="Northern Watch", summary="City guard")]
        if outcome == "same":
            nodes = [SimpleNamespace(node_id="Elira", label="Elira")]
        if outcome == "multiple":
            nodes.append(SimpleNamespace(node_id="Harbor-Guild", label="Harbor Guild", summary="Porters"))
        return SimpleNamespace(
            outcome="enough" if outcome in {"multiple","same","stale"} else outcome,
            nodes=nodes,
            matched_node_ids=[node.node_id for node in nodes],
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
        if "search_matches" in state:
            assert "search" not in state["actions"]
            assert state["descriptions"]["c"] == "City guard"
            return dict(action="connect", source="a", target="c", predicate="leads")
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
    events = []
    connect.execute(command, identity, None, renew=lambda: None, trace=None, calls=[], transport=None,
                    observe=events.append)
    if outcome in {"same", "stale", "empty", "partial"}:
        assert events[-1]["stage"] == ("unbound" if outcome == "stale" else "clarify")
    assert reads == ["city guard"]
    assert len(decisions) == (2 if outcome == "enough" else 1)
    assert commits == ([("Elira", "leads", "Northern-Watch")] if outcome in {"enough", "multiple"} else [])


@pytest.mark.parametrize(
    "decision",
    [
        dict(action="connect", source="b", target="a", predicate="leads"),
        dict(action="missing_relationship"),
        dict(action="missing_relationship", question="Saved in Graph"),
    ],
)
def test_reasoning_transport_is_scoped_and_metered(monkeypatch, decision):
    from apps.live_control_server.services import plan_jev_writer

    provider = plan_jev_writer.PlanWriterProvider
    calls, renewals = [], []
    state = dict(request="Reverse it", objects={"a": "Taylor", "b": "Raven"}, actions=["connect", "missing_relationship"])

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
    if "question" in decision:
        from generationengine import GenerationEngineError

        with pytest.raises(GenerationEngineError, match="schema"):
            asyncio.run(reasoning.interpret(action, state, ["leads"]))
    else:
        assert asyncio.run(reasoning.interpret(action, state, ["leads"])) == decision
    assert renewals == [True] and len(calls) == 1
    if "question" not in decision:
        assert calls[0]["usage"]["output_tokens"] == 30


@pytest.mark.parametrize("other", ["Elira", "Elira Reed"])
def test_pending_short_name_keeps_fixed_endpoint(other):
    names = [other, "Elira Vale", "Northern Watch"]
    graph = dict(
        completeness={},
        capabilities=dict(connect=True, allowed_predicates=["leads"], allows_custom_predicates=True),
        nodes=[dict(id=name, presentation=dict(recorded_names=[name])) for name in names],
    )
    original = "Connect Elira to Northern Watch as leads."
    assert "Elira Vale" in evidence.candidates(graph, original)
    options = evidence.candidates(graph, "Elira Vale", [original], pending=True)
    assert options.ids == ("Elira Vale", "Northern Watch")
    assert "leads" in options.predicates
    assert not any("elira" in label for label in options.predicates)


def test_lookup_with_two_objects_cannot_propose_a_write(monkeypatch):
    async def decide(request):
        assert "a_leads" in request.questions[0].options
        return {"action": "lookup"}

    async def interpret(action, state, predicates):
        assert "connect" not in state["actions"]
        return dict(action="search", query="the city guard")

    monkeypatch.setattr(reasoning, "interpret", interpret)
    action = SimpleNamespace(
        decide=decide,
        observation=dict(objects={"a": "Elira", "b": "Watch"}, request="Connect her to the city guard"),
        binding=connect.ConnectionOptions(("Elira", "Watch"), ("1", "2"), {("1", "2"): ("leads",)}),
        searched=False,
    )
    assert asyncio.run(evidence.choose_fact(action))["action"] == "search"


def test_identity_choices_follow_alias_order_independently_of_storage_keys():
    binding = connect.ConnectionOptions(
        ("Ari", "Ariel", "Tower"), ("z", "y", "a"),
        {("z", "a"): ("guards",), ("y", "a"): ("guards",)},
    )
    choice = dict(first="b", second="a", common="c", predicate="guards", missing="source")
    question = evidence.identity_question(binding, choice)
    assert "Ariel or Ari → guards → Tower" in question
    for invalid in (dict(common="a"), dict(predicate="unavailable")):
        with pytest.raises(ValueError):
            evidence.identity_question(binding, choice | invalid)
