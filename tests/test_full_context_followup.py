import asyncio
import json

import httpx2
import pytest

from evals.right_action_intent.full_context import (
    CHOICES,
    MODEL,
    capture,
    fixtures,
    grade,
    state_for,
)


def test_all_frozen_histories_survive_projection():
    cases, keys = fixtures()
    assert len(cases) == len(keys) == 54
    for messages in cases.values():
        state = state_for(messages)
        visible = [
            (role, value)
            for turn in state["interaction"]["history"]
            for role, value in turn.items()
        ]
        visible.append(("user", state["user_question"]))
        assert visible == [(m["role"], m["text"]) for m in messages]


@pytest.mark.parametrize("tie", [True, False])
def test_provider_wire_and_ties(tmp_path, tie):
    cases, _ = fixtures()
    key = next(k for k, m in cases.items() if m[0]["role"] == "assistant")
    path = tmp_path / "case.json"
    sent = []

    def reply(request):
        sent.append(request.content)
        probabilities = dict(zip(CHOICES, [0.5, 0.5, 0.0] if tie else [0.9, 0.1, 0.0]))
        return httpx2.Response(
            200,
            request=request,
            json={
                "model": MODEL,
                "answers": {
                    "route": {
                        "type": "choice",
                        "choice": "resolve_from_conversation",
                        "confidence": max(probabilities.values()),
                        "probabilities": probabilities,
                    }
                },
                "usage": {"input_tokens": 80, "output_tokens": 10},
            },
        )

    row = asyncio.run(
        capture(
            cases[key], path, transport=httpx2.MockTransport(reply), api_key="synthetic"
        )
    )
    assert sent == [path.read_bytes()]
    body = json.loads(sent[0])
    assert body["state"] == state_for(cases[key])
    assert list(body["questions"]["route"]["criteria"]) == list(CHOICES)
    assert key not in path.read_text() and "assessment" not in path.read_text()
    assert row["choice"] == ("invalid" if tie else "resolve_from_conversation")


def test_missing_and_invalid_decisions_fail_the_whole_contrast():
    cases = {i: [{"role": "user", "text": "Yes"}] for i in "abc"}
    keys = dict(zip(cases, CHOICES))
    rows = {"a": {"choice": keys["a"]}, "b": {"choice": "invalid"}}
    report = grade(cases, keys, rows)
    assert report["all"] == report["literal"]["Yes"] == [1, 3]
    assert report["contrasts"] == [0, 1]
    assert report["misses"] == ["b", "c"]


@pytest.mark.parametrize("in_place", [True, False])
def test_wire_with_host_metadata_never_leaves_the_process(
    monkeypatch, tmp_path, in_place
):
    from evals.right_action_intent import full_context

    original = full_context.sdk_request

    def inject(packet):
        request = original(packet)
        if in_place:
            request["state"]["case_id"] = "hidden"
        else:
            request["state"] = {**request["state"], "case_id": "hidden"}
        return request

    monkeypatch.setattr(full_context, "sdk_request", inject)
    cases, _ = fixtures()
    path = tmp_path / "case.json"
    transport = httpx2.MockTransport(lambda _: pytest.fail("unexpected provider call"))
    row = asyncio.run(
        capture(cases["SF-01"], path, transport=transport, api_key="synthetic")
    )
    assert row["choice"] == "error"
    assert not path.exists()
