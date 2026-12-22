import asyncio
from collections import Counter
import json
from types import SimpleNamespace

import pytest

from evals import jev_creative as study


def test_pair_order_and_ceiling():
    rows = study.schedule()
    assert len(rows) == 24
    assert set(study.CASES) - set(study.LIVE) == {"A03", "A09", "A10", "B08"}
    assert len(set(rows)) == 24
    assert Counter(case for _, case, _ in rows) == {case: 4 for case in study.LIVE}
    for i in range(0, 12, 2):
        assert [a for _, _, a in rows[i : i + 2]] == (
            ["offer", "empty"] if i % 4 == 0 else ["empty", "offer"]
        )
        assert [a for _, _, a in rows[i + 12 : i + 14]] == [
            a for _, _, a in reversed(rows[i : i + 2])
        ]


def fixture():
    return dict(
        model="gpt-6-luna",
        input=[dict(role="user", content="Invent a clue.")],
        instructions="Help the GM.",
        reasoning=dict(effort="low"),
        tools=[],
        stream=True,
        parallel_tool_calls=False,
        store=False,
        service_tier="fast",
        text=dict(
            format=dict(
                type="json_schema",
                name="reply",
                strict=True,
                schema=dict(
                    type="object",
                    properties={},
                    additionalProperties=False,
                    required=[],
                ),
            )
        ),
    )


def test_deny_before_network():
    packet = fixture()
    raw = asyncio.run(study.send(packet))
    assert json.loads(raw) == packet


@pytest.mark.parametrize("mutation", ["prefix", "flag", "schema", "tool"])
def test_reject_drift(monkeypatch, tmp_path, mutation):
    packet = fixture()
    raw = json.dumps(packet).encode()
    f = tmp_path / "wire"
    f.write_bytes(raw)
    altered = json.loads(raw)
    if mutation == "prefix":
        altered["input"][0]["content"] = "New question"
    elif mutation == "flag":
        altered["store"] = True
    elif mutation == "schema":
        altered["text"]["format"]["name"] = "changed"
    else:
        altered["tools"] = [{"name": "unauthorized"}]
    monkeypatch.setattr(study, "assemble", lambda *args: (packet, altered))

    async def serialize(body):
        return json.dumps(body).encode()

    monkeypatch.setattr(study, "send", serialize)
    monkeypatch.setattr(study, "CASES", ["trial"])
    with pytest.raises(ValueError, match="SDK equality"):
        study.construct(SimpleNamespace(), {"trial": (None, f)}, None, False)


def test_only_count_actual_prose():
    chunks = [
        (1, '{"answer_segments":['),
        (2, '{"kind":"discussion","text":"'),
        (3, "A ship"),
    ]
    assert study.first_prose(chunks[:2]) is None
    assert study.first_prose(chunks) == 3


@pytest.mark.parametrize(
    "bad",
    [
        "provider_response_id",
        "provider_request_id",
        "response_model",
        "provider_attempt_count",
        "input_tokens",
        "output_tokens",
        "retry_count",
        "state",
        "tool",
    ],
)
def test_stop_before_next_call(bad):
    usage = dict(
        provider="openai",
        state="completed",
        requested_model="gpt-6-luna",
        response_model="gpt-6-luna",
        provider_request_id="req",
        provider_response_id="resp",
        provider_attempt_count=1,
        retry_count=0,
        input_tokens=22,
        output_tokens=45,
    )
    result = dict(
        output='{"answer_segments":[{"text":"yes"}]}',
        usage=usage,
        events=["sending", "response_received"],
    )
    ids = set()
    study.account(result, ids)
    with pytest.raises(ValueError):
        study.account(result, ids)
    if bad == "tool":
        result["output"] = {"name": "read_source"}
    else:
        usage[bad] = None
    with pytest.raises(ValueError):
        study.account(result, set())


def test_tool_removal_cannot_reorder_fields(tmp_path, monkeypatch):
    packet = dict(fixture(), tools=[{"name": "read_source"}])
    f = tmp_path / "wire"

    def encode(b):
        return json.dumps(b, separators=(",", ":")).encode()

    f.write_bytes(encode(packet))
    monkeypatch.setattr(study, "assemble", lambda *args: (packet, packet))
    monkeypatch.setattr(study, "CASES", ["A01"])

    async def serialize(body):
        return encode(body if body["tools"] else dict(reversed(body.items())))

    monkeypatch.setattr(study, "send", serialize)
    with pytest.raises(ValueError, match="one menu delta"):
        study.construct(SimpleNamespace(), {"A01": (None, f)}, None, True)
