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
