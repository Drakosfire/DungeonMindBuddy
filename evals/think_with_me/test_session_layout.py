import pytest
from evals.think_with_me.session_layout import pack, unpack, ORDER

ROW = dict(
    session_group=1,
    ended_at="2026-01-01T00:00:00Z",
    kind="review",
    passages=[{"selection_id": "x"}],
    title="same",
)
EMPTY = dict(ROW, passages=[], truncated=True)


@pytest.mark.parametrize(
    "override",
    [
        dict(session_group=True),
        dict(session_group=0),
        dict(kind="unknown"),
        dict(ended_at="different"),
        dict(passages=ROW["passages"]),
    ],
)
def test_invalid(override):
    with pytest.raises(ValueError):
        pack([ROW, {**EMPTY, **override}])


def test_tied_and_repeated():
    rows = [ROW, dict(EMPTY, session_group=2), EMPTY]
    groups = pack(rows)
    assert len(groups) == 2 and unpack(groups) == rows
    assert "plan" not in groups[1]
    assert len(set(ORDER)) == len(ORDER) == 16
    groups[1]["review"][0]["index"] = 0
    with pytest.raises(ValueError):
        unpack(groups)


def test_packet_inverse():
    import json
    from evals.think_with_me.session_layout import change, check_wire, MODEL

    work = dict(
        completed_sessions=dict(records=[ROW, EMPTY], truncated=True),
        dialogue_reference=[],
    )
    body = dict(
        model=MODEL,
        tools=[],
        store=False,
        parallel_tool_calls=False,
        stream=True,
        service_tier="fast",
        reasoning={"effort": "low"},
        text={"format": {"name": "surface_native_evidence_selectors_v12"}},
        input=[dict(content=json.dumps(work, sort_keys=True, separators=(",", ":")))],
    )
    grouped = change(body)
    check_wire(json.dumps(grouped))
    assert (
        json.loads(grouped["input"][0]["content"])["completed_sessions"]["truncated"]
        is True
    )
    assert change(grouped, reverse=True) == body
    with pytest.raises(ValueError):
        change(grouped)
