import asyncio
import json
from types import SimpleNamespace
import pytest
from evals import twm_wire as wire


def test_order():
    assert len(wire.ORDER) == 18
    for i in range(9):
        assert wire.ORDER[2 * i : 2 * i + 2] == [(i, i % 2), (i, 1 - i % 2)]


@pytest.mark.parametrize(
    "change",
    [
        dict(choice="z"),
        dict(choice="b"),
        dict(probabilities={"a": 1}),
        dict(probabilities={"a": 0.9, "b": 0.3}),
        dict(confidence=True),
        dict(confidence=float("nan")),
        dict(type="noul"),
    ],
)
def test_probability_validation(change):
    vote = dict(
        choice="a", type="choice", confidence=0.6, probabilities=dict(a=0.6, b=0.4)
    )

    def check():
        raw = json.dumps(
            dict(
                model=wire.MODEL,
                answers=dict(requested_work=vote),
                usage=dict(input_tokens=5, output_tokens=1),
            )
        )
        return wire.validate(raw, ["a", "b"])

    assert check() == vote
    vote.update(change)
    with pytest.raises(ValueError):
        check()


def test_duplicate():
    with pytest.raises(ValueError):
        wire.unique([("a", 0), ("a", 1)])


def test_wire(tmp_path):
    q = SimpleNamespace(
        question="what", options=["a"], option_descriptions={"a": "description"}
    )
    d = SimpleNamespace(state={}, questions=[q])
    p = SimpleNamespace(
        model=wire.MODEL,
        body=json.dumps(
            dict(
                model=wire.MODEL,
                state={},
                questions=dict(
                    requested_work=dict(
                        type="choice",
                        instructions="what",
                        criteria=q.option_descriptions,
                    )
                ),
            )
        ).encode(),
    )
    from generationengine.decision_dispatch import PreparedDecisionDispatch
    from uuid import uuid4
    from dataclasses import replace

    p = PreparedDecisionDispatch(
        str(uuid4()),
        "typesafe",
        "vercel_ai_gateway",
        wire.MODEL,
        "POST",
        "https://ai-gateway.vercel.sh/typesafe/v1/systemone",
        p.body,
        wire.sha256(p.body).hexdigest(),
        len(p.body),
    )
    with pytest.raises(ValueError):
        asyncio.run(wire.Wire(d).authorize(replace(p, url="https://example.invalid")))
    probe = wire.Wire(d)
    assert asyncio.run(probe.authorize(p))
    with pytest.raises(ValueError):
        asyncio.run(probe.authorize(p))
    with pytest.raises(ValueError):
        asyncio.run(wire.Wire(d, "wrong", tmp_path).authorize(p))
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("key", ["request", "screen"])
def test_changed_projection(key):
    row = dict(request={}, screen=None, operations={"x": []})
    with pytest.raises(ValueError):
        wire.bind(row, dict(row, **{key: "other"}), {"choice": "x"})
