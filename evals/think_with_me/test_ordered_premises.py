import json
import pytest
from jsonschema import ValidationError
from evals.think_with_me.ordered_premises import change, flatten, MODEL, ORDER


def body():
    records = [
        dict(session_group=i, passages=[dict(kind=k, selection_id=f"{i}{k}")])
        for i in (1, 2)
        for k in ("scene_note", "original_plan")
    ]
    text = {"type": "string"}
    fields = dict(
        kind={"const": "session_record_claim"},
        text=text,
        supporting_quote=text,
        selection_id={"enum": [r["passages"][0]["selection_id"] for r in records]},
    )
    choices = [
        dict(
            type="object",
            properties=fields,
            required=list(fields),
            additionalProperties=False,
        ),
        dict(type="object", properties=dict(kind={"const": "discussion"}, text=text)),
    ]
    schema = dict(
        properties=dict(answer_segments=dict(type="array", items=dict(anyOf=choices)))
    )
    return dict(
        model=MODEL,
        tools=[],
        store=False,
        parallel_tool_calls=False,
        stream=True,
        service_tier="fast",
        reasoning=dict(effort="low"),
        instructions="base",
        text=dict(
            format=dict(name="surface_native_evidence_selectors_v12", schema=schema)
        ),
        input=[
            dict(content=json.dumps(dict(completed_sessions=dict(records=records))))
        ],
    )


def example():
    return dict(
        kind="session_comparison_1",
        premises=[
            dict(kind=k, text=k, selection_id=s, supporting_quote="quote")
            for k, s in [("play", "1scene_note"), ("intent", "1original_plan")]
        ],
        conclusion="Idea",
    )


def verify(p):
    if p["supporting_quote"] != "quote":
        raise ValueError("quote")


def test_order_and_round_trip():
    b = body()
    candidate = change(b)
    assert candidate["input"] == b["input"]
    assert change(candidate, reverse=True) == b == body()
    with pytest.raises(ValueError):
        change(candidate)
    assert len(set(ORDER)) == len(ORDER) == 16
    result = flatten(b, dict(answer_segments=[example()]), verify)
    assert [s["text"] for s in result["answer_segments"]] == ["play", "intent", "Idea"]
    assert flatten(b, result, verify) == result


@pytest.mark.parametrize(
    "fault", ["stage", "session", "quote", "one", "overflow", "combined", "unoffered"]
)
def test_rejection(fault):
    s = example()
    first, second = s["premises"]
    if fault == "stage":
        first["kind"] = "intent"
    if fault == "session":
        first["selection_id"] = "2scene_note"
    if fault == "quote":
        first["supporting_quote"] = "altered"
    if fault == "one":
        s["premises"] = [second, second]
    if fault == "overflow":
        s["premises"] *= 64
    if fault == "unoffered":
        s["kind"] = "session_comparison_3"
    with pytest.raises((ValueError, ValidationError)):
        flatten(
            body(),
            dict(answer_segments=[s] * (43 if fault == "combined" else 1)),
            verify,
        )


def test_first_premise_before_ordinary_text():
    from evals.think_with_me.ordered_premises import first_text
    from evals.jev_creative import first_prose

    deltas = [
        (
            1,
            '{"answer_segments":[{"kind":"session_comparison_1","premises":[{"text":" ',
        ),
        (2, "A"),
        (3, '"}]},{"text":"B"}]}'),
    ]
    assert first_text(deltas) == 2
    assert first_prose(deltas) == 3
    assert first_text(deltas[:1]) is None
