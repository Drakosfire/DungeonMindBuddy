"""C3 roster arguments. Synthetic conclusions exercise binding, not live selection."""
import asyncio
from hashlib import sha256
from uuid import uuid4

import pytest

from apps.live_control_server.services import roster_selection as selection


@pytest.fixture(autouse=True)
def grounding(monkeypatch):
    from types import SimpleNamespace

    observed = []

    async def decide(action, request, project):
        observed.append(request.state)
        supported = request.state["proposed_roster"] == [
            {"creature": "Warden", "quote": "Two Wardens", "count": 2},
            {"creature": "Shade", "quote": "A Shade", "count": 1}]
        answers = {"grounding": "supported" if supported else "unresolved"}
        project(answers, SimpleNamespace(answers={
            "grounding": SimpleNamespace(probabilities={answers["grounding"]: 0.99})}))
        return answers

    monkeypatch.setattr(selection, "decide_arguments", decide)
    return observed


@pytest.mark.parametrize("swapped", [False, True])
def test_unresolved_quantities_or_swapped_passages_cannot_become_commands(monkeypatch, grounding, swapped):
    inputs = offer()
    rows = [dict(creature="creature_0", quote="Two Wardens", count=99),
            dict(creature="creature_1", quote="A Shade", count=1)]
    if swapped:
        rows[0].update(count=1, quote="A Shade")
        rows[1].update(count=2, quote="Two Wardens")
    with pytest.raises(ValueError, match="Unresolved roster evidence"):
        exercise(monkeypatch, inputs, rows)
    assert grounding == [{"card": inputs["body"], "proposed_roster": [
        dict(row, creature=name) for row, name in zip(rows, ["Warden", "Shade"], strict=True)]}]


def offer():
    return dict(operation_id=uuid4(), title="Cellar", expected=None,
                pin=dict(document_id=uuid4(), scene_id="scene:cellar", revision_n=1,
                         work_revision_id=uuid4(), content_sha256="a" * 64),
                body="🐉 Two Wardens guard the gate. A Shade waits below. More might come.\n",
                mechanics=[(name, uuid4(), dict(provider="dungeonmind", statblock_id=f"sb_{i}",
                    revision_id=f"rev_{i}", contract="dungeonmind.dungeonbuddy-statblocks",
                    contract_version="1.0.0", definition_digest="sha256:" + "a" * 64))
                    for i, name in enumerate(("Warden", "Shade"))])


def exercise(monkeypatch, inputs, rows):
    async def capture(action, state, *, instructions, schema, name, effort, validate):
        assert state == {"card": inputs["body"], "creatures": {
            f"creature_{i}": entry[0] for i, entry in enumerate(inputs["mechanics"])}}
        assert name == "scene_roster"
        assert schema["properties"]["rows"]["items"]["properties"]["creature"]["enum"] == list(state["creatures"])
        return validate({"rows": rows})[0]

    monkeypatch.setattr(selection, "resolve_arguments", capture)
    return asyncio.run(selection.select_roster(None, **inputs))


@pytest.mark.parametrize("support", [0.5, 0.95])
def test_jev_grounding_wire_requires_a_majority(monkeypatch, support):
    import json
    import httpx2
    from types import SimpleNamespace
    from apps.live_control_server.services.action_arguments import decide_arguments

    proposal = [dict(creature="Warden", quote="Two Wardens", count=2)]
    body = "Two Wardens guard the gate."
    monkeypatch.setattr(selection, "decide_arguments", decide_arguments)
    monkeypatch.setenv("TYPESAFE_JEV_API_KEY", "synthetic-only")

    class Wire(httpx2.AsyncBaseTransport):
        async def handle_async_request(self, request):
            payload = json.loads(request.content)
            assert payload["state"] == {"card": body, "proposed_roster": proposal}
            assert set(payload["questions"]) == {"grounding"}
            answer = dict(type="choice", choice="supported", confidence=support,
                          probabilities={"supported": support, "unresolved": 1 - support})
            return httpx2.Response(200, request=request, json={"model": payload["model"],
                "usage": {"input_tokens": 45, "output_tokens": 5}, "answers": {"grounding": answer}})

    action = SimpleNamespace(renew=lambda: None, transport=Wire(), calls=[], trace=None, observe=None)
    assert asyncio.run(selection._supported(action, body, proposal)) == (support > 0.5)
    assert len(action.calls) == 1 and action.calls[0]["usage"]["input_tokens"] == 45


def test_roster_provider_envelope(monkeypatch):
    import json
    from types import SimpleNamespace
    import httpx
    from apps.live_control_server.services import action_arguments, plan_jev_writer

    provider = plan_jev_writer.PlanWriterProvider
    inputs = offer()
    calls, renewed = [], []
    action = SimpleNamespace(renew=lambda: renewed.append(True), calls=calls, trace=None, observe=None)

    def respond(request):
        wire = json.loads(request.content)
        assert not wire["tools"] and wire["text"]["format"]["name"] == "scene_roster"
        assert json.loads(wire["input"][0]["content"]) == {
            "card": inputs["body"], "creatures": {"creature_0": "Warden", "creature_1": "Shade"}}
        for value in (inputs["operation_id"], inputs["pin"]["document_id"],
                      inputs["mechanics"][0][1], inputs["mechanics"][0][2]["definition_digest"]):
            assert str(value) not in request.content.decode()
        answer = {"rows": [dict(creature="creature_0", quote="Two Wardens", count=2),
                           dict(creature="creature_1", quote="A Shade", count=1)]}
        return httpx.Response(200, json=dict(
            id="resp_test", object="response", created_at=1, status="completed", model=action_arguments.MODEL,
            output=[dict(type="message", id="msg_test", role="assistant", status="completed",
                         content=[dict(type="output_text", text=json.dumps(answer), annotations=[])])],
            usage=dict(input_tokens=60, output_tokens=30, total_tokens=90,
                       input_tokens_details=dict(cached_tokens=0), output_tokens_details=dict(reasoning_tokens=0))))

    monkeypatch.setattr(plan_jev_writer, "PlanWriterProvider",
                        lambda **kw: provider(api_key="test", transport=httpx.MockTransport(respond), **kw))
    result = asyncio.run(selection.select_roster(action, **inputs))
    assert sum(row.count for row in result.rows) == 3
    assert renewed == [True] and len(calls) == 1 and calls[0]["usage"]["input_tokens"] == 60


def test_exact_host_binding_and_unicode_offsets(monkeypatch):
    inputs = offer()
    result = exercise(monkeypatch, inputs, [
        dict(creature="creature_0", quote="Two Wardens", count=2),
        dict(creature="creature_1", quote="A Shade", count=1)])
    assert result.operation_id == inputs["operation_id"] and result.expected is None
    assert result.body_sha256 == sha256(inputs["body"].encode()).hexdigest()
    assert result.rows[0].start == 2
    for row, (_, draft, locator) in zip(result.rows, inputs["mechanics"], strict=True):
        assert row.draft_id == draft and row.locator.revision_id == locator["revision_id"]
        assert inputs["body"][row.start:row.end] == row.quote


@pytest.mark.parametrize("failure", ["ambiguous", "unknown", "invented", "repeated", "overlap",
                                     "duplicate", "boolean", "excess", "missing", "injected", "overflow"])
def test_decline_unbound_roster(monkeypatch, failure):
    inputs = offer()
    row = dict(creature="creature_0", quote="Two Wardens", count=2)
    rows = [row]
    if failure == "ambiguous":
        inputs["mechanics"].append(("  wArDen ", uuid4(), inputs["mechanics"][1][2]))
    elif failure == "unknown":
        row["creature"] = "creature_2"
    elif failure == "invented":
        row["quote"] = "Seven Wardens"
    elif failure == "repeated":
        inputs["body"] += row["quote"]
    elif failure == "overlap":
        rows.append(dict(creature="creature_1", quote="Wardens guard the gate. A Shade", count=1))
    elif failure == "duplicate":
        rows.append(dict(row, quote="A Shade"))
    elif failure == "boolean":
        row["count"] = True
    elif failure == "excess":
        row["count"] = 101
    elif failure == "missing":
        rows.clear()
    elif failure == "injected":
        row["locator"] = {}
    elif failure == "overflow":
        inputs["mechanics"] *= 130
    with pytest.raises(ValueError):
        exercise(monkeypatch, inputs, rows)
