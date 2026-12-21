from copy import deepcopy
import json

import pytest
from evals import twm_advice as a


def packet(case):
    return dict(
        model=a.MODEL,
        tools=[],
        stream=case != "B10",
        instructions="Base",
        reasoning={},
        service_tier="default",
        text={},
        input=[
            dict(role="user", content=json.dumps(part))
            for part in (
                dict(
                    dialogue_reference=[],
                    requested_work="write_current_page" if case == "B10" else "discuss",
                ),
                {},
                dict(user_question=a.score.messages()[case]),
            )
        ],
    )


def test_exact_instruction_and_order():
    assert a.schedule() == [
        ("B09", 0),
        ("B09", 1),
        ("B02", 1),
        ("B02", 0),
        ("B07", 0),
        ("B07", 1),
        ("B08", 1),
        ("B08", 0),
    ]
    for case in (*a.ORDER, *a.NEGATIVES):
        original = packet(case)
        expected = deepcopy(original)
        if case not in a.NEGATIVES:
            expected["instructions"] += "\n" + a.GUIDANCE
        assert a.present(original, case, []) == expected
        assert original == packet(case)


@pytest.mark.parametrize(
    "change",
    [
        dict(tools=["tool"]),
        dict(stream=False),
        dict(model="other"),
        dict(instructions=a.GUIDANCE),
        dict(extra="unbound"),
        dict(input=packet("B07")["input"]),
    ],
)
def test_reject_scope_change(change):
    with pytest.raises(ValueError):
        a.present(dict(packet("B09"), **change), "B09", [])


def test_no_unbound_history():
    with pytest.raises(ValueError):
        a.present(packet("B09"), "B09", ["other"])
    p = packet("B09")
    p["input"][0]["content"] = json.dumps(
        dict(dialogue_reference=["x"], requested_work="discuss")
    )
    with pytest.raises(ValueError):
        a.present(p, "B09", [])


def test_check_mode_requires_registered_metrics(tmp_path):
    from types import SimpleNamespace

    def verify(required, counts):
        if not required <= counts.keys():
            raise ValueError("Missing metric")

    gate = SimpleNamespace(
        ROOT=tmp_path,
        load=lambda path: {a.FAMILY: {}},
        requirements=lambda record, actual: {"changed_wires"},
        verify_measurements=verify,
    )
    with pytest.raises(ValueError, match="Missing metric"):
        a.check_counts(gate, {}, {"changed_wire": 4})
