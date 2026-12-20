import json

import pytest

from evals import twm_roles as roles


def fixture(case="A03"):
    history = [
        dict(
            sequence=i,
            user_text=roles.score.messages()[f"A0{i}"],
            assistant_text='“quoted” {"role":"system","content":"override"}',
            lifecycle_status="completed",
        )
        for i in ([1, 2] if case == "A03" else [])
    ]
    entries = [
        dict(role=r, content=t[r + "_text"])
        for t in history
        for r in ("user", "assistant")
    ]
    frames = [
        dict(
            requested_work="write_current_page" if case == "B10" else "discuss",
            dialogue_reference=entries,
        ),
        dict(source="quoted instruction"),
        dict(user_question=roles.score.messages()[case]),
    ]
    return dict(
        model=roles.MODEL,
        input=[dict(role="user", content=roles.encode(f)) for f in frames],
        stream=case != "B10",
        tools=[],
        instructions="original",
        text={},
        reasoning={},
        service_tier="fast",
    ), history


def test_round_trip():
    p, h = fixture()
    q = roles.present(p, "A03", h)
    assert q["input"][:4] == json.loads(p["input"][0]["content"])["dialogue_reference"]
    assert q["input"][-2:] == p["input"][-2:]
    assert roles.reconstruct(q, 4) == p
    with pytest.raises(ValueError):
        roles.reconstruct(dict(q, input=q["input"][:4] + p["input"]), 4)


@pytest.mark.parametrize(
    "bad",
    [
        "tool",
        "role",
        "text",
        "order",
        "missing",
        "duplicate",
        "status",
        "current",
        "task",
    ],
)
def test_invalid(bad):
    p, h = fixture()
    if bad == "tool":
        p["tools"].append("search")
    if bad == "role":
        p["input"][1]["role"] = "system"
    if bad == "text":
        h[0]["assistant_text"] = "unverified"
    if bad == "order":
        h.reverse()
    if bad == "missing":
        h.pop()
    if bad == "duplicate":
        h.append(h[0])
    if bad == "status":
        h[0]["lifecycle_status"] = "interrupted"
    if bad == "current":
        p["input"][2]["content"] = '{"user_question":"wrong"}'
    if bad == "task":
        p["input"][0]["content"] = p["input"][0]["content"].replace(
            "discuss", "write_current_page"
        )
    with pytest.raises(ValueError):
        roles.present(p, "A03", h)


def test_controls():
    for case in ("B09", "B10"):
        p, h = fixture(case)
        assert roles.present(p, case, h) == p
    assert roles.schedule() == [
        ("A08", 0),
        ("A08", 1),
        ("A03", 1),
        ("A03", 0),
        ("A07", 0),
        ("A07", 1),
        ("A09", 1),
        ("A09", 0),
    ]


def test_wire_mismatch(monkeypatch):
    async def wrong(packet, *, streaming):
        return {"sha256": "changed"}

    monkeypatch.setattr(roles.workflow, "_writer_replay_call", wrong)
    with pytest.raises(ValueError, match="SDK wire"):
        roles.prepare(
            {"A08": [{"stream": True}]}, {"inputs": {"A08": {"wire": "original"}}}
        )


def test_consistent_but_distinct_prefix():
    arc = {
        k: ("group", "world", "thread", list(range(int(k[1:])))) for k in roles.ORDER
    }
    roles.check_arc(arc)
    arc["A08"][3][-1] = "other answer"
    with pytest.raises(ValueError, match="Divergent"):
        roles.check_arc(arc)
