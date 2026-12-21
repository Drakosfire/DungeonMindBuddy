import asyncio
import json
from types import SimpleNamespace
import pytest
from evals import twm_addition as study


def test_pairs():
    pairs = list(study.probe())
    assert len(pairs) == 8
    assert study.ORDER == [[i, a] for i in range(8) for a in (i % 2, 1 - i % 2)]
    pins = set()
    for i, arm in study.ORDER:
        request = pairs[i][arm]
        assert [q.name for q in request.questions] == ["target", "operation"][: 1 + arm]
        pin, votes = asyncio.run(study.decision(request))
        assert len(votes) == 1 + arm
        assert pin not in pins
        pins.add(pin)


@pytest.mark.parametrize(
    "fault", ["missing", "extra", "different", "unknown", "distribution", "model"]
)
def test_invalid_vote(fault):
    _, request = next(study.probe())
    answers = {}
    parsed = {}
    for q in request.questions:
        p = dict.fromkeys(q.options, 0.0)
        p["unresolved"] = 1.0
        answers[q.name] = dict(
            choice="unresolved", type="choice", probabilities=p, confidence=1.0
        )
        parsed[q.name] = SimpleNamespace(
            selected="unresolved", probabilities=p.copy(), confidence=1.0
        )
    result = SimpleNamespace(response_model=request.model, answers=parsed)
    raw = dict(
        model=request.model,
        answers=answers,
        usage=dict(input_tokens=1, output_tokens=2),
    )
    assert study.validate(json.dumps(raw), request, result) == answers
    if fault == "missing":
        del answers["target"]
    if fault == "extra":
        answers["other"] = answers["target"]
    if fault == "different":
        parsed["operation"].selected = "replace"
    if fault == "unknown":
        answers["target"]["choice"] = "insert"
    if fault == "distribution":
        answers["operation"]["probabilities"]["insert"] = 0.1
    if fault == "model":
        raw["model"] = "other"
    with pytest.raises(ValueError):
        study.validate(json.dumps(raw), request, result)
