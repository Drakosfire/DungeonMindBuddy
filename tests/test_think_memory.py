import json

import pytest

from evals.twm_memory import packet, trace

ROWS = [
    dict(role="user", content="Give me two details."),
    dict(role="assistant", content="A locked door or aaa."),
    dict(role="user", content="Keep the door."),
]
IDEA = dict(speaker="assistant", phrase="locked door")
GM = dict(speaker="user", phrase="Keep the door")


def record(*support):
    return dict(
        entries=[dict(status="decided", claim="Use the door", support=list(support))]
    )


def test_trace():
    assert trace(ROWS, record(IDEA, GM)) == dict(
        complete=True, locations=[[(1, 2), (2, 0)]]
    )
    assert not trace(ROWS, dict(entries=[]))["complete"]


@pytest.mark.parametrize(
    "support",
    [
        [],
        [IDEA],
        [GM, IDEA],
        [GM, GM],
        [dict(GM, speaker="assistant"), GM],
        [dict(IDEA, phrase="aa"), GM],
        [dict(GM, phrase="door"), GM, GM],
        [dict(GM, phrase="not present")],
        [dict(GM, phrase=" ")],
    ],
)
def test_unbound(support):
    assert trace(ROWS, record(*support)) == dict(complete=False, locations=[None])


def test_duplicate_across_turns():
    assert not trace(ROWS + [ROWS[-1]], record(GM))["complete"]


def test_visible_only():
    request = packet(ROWS)
    assert request["tools"] == []
    assert request["input"] == [
        dict(role="user", content=json.dumps(ROWS, ensure_ascii=False))
    ]
    assert request["text"]["format"]["strict"]
