"""Synthetic histories only."""

import json
import pytest
from evals.creative_partner import suite as s


def fixture(arm, failures=()):
    cases = s.cases()
    result = []
    for group in s.GROUPS:
        replies = []
        for key in group:
            request = s.dialogue([cases[k] for k in group], replies)
            answer = None if key in failures else arm + key
            result.append(
                dict(
                    id=key,
                    status="failed" if answer is None else "completed",
                    answer=answer,
                    input_sha256=s.binding(request),
                    private="SECRET",
                )
            )
            if answer is None:
                break
            replies.append(answer)
    return result


def test_frozen_prompts_and_history():
    rows = s.cases()
    arm = s.replay(fixture("x"))
    assert len(arm) == 28
    for key in s.IDS[:16]:
        assert arm[key]["request"] == [
            dict(
                role="user",
                content=rows[key]["context"] + "\n\n" + rows[key]["message"],
            )
        ]
    for arc in s.ARCS:
        history = arm[arc[-1]]["request"]
        assert [r["role"] for r in history] == ["user", "assistant"] * 5 + ["user"]
        assert [r["content"] for r in history[1::2]] == ["x" + key for key in arc[:-1]]
        assert [r["content"] for r in history[2::2]] == [
            rows[key]["message"] for key in arc[1:]
        ]


def test_originals_and_failure_boundary():
    rows = fixture("x", {"P1a", "A3"})
    result = s.replay(rows)
    assert result["P1b"]["status"] == result["B6"]["status"] == "completed"
    assert result["A3"]["status"] == "failed"
    assert result["A4"] == result["A6"] == {"status": "blocked"}
    for bad in (rows[:-1], rows + rows[:1], rows[1:], rows[:1] + rows):
        with pytest.raises(ValueError):
            s.replay(bad)
    rows[0]["answer"] = "unsaved"
    with pytest.raises(ValueError):
        s.replay(rows)


def test_mixed_history_fails():
    rows = fixture("left")
    rows[16]["answer"] = "foreign"
    with pytest.raises(ValueError, match="A2"):
        s.replay(rows)


def test_blind_pairs_and_baseline():
    arms = {"control": fixture("x"), "candidate": fixture("y")}
    (north, south), key = s.blind(arms)
    assert len(key) == 112
    for case in s.IDS:
        assert [key[r["token"]]["arm"] for r in north[case]] == [
            key[r["token"]]["arm"] for r in reversed(south[case])
        ]
    assert north["A6"][0]["request"] != north["A6"][1]["request"]
    assert all(
        label not in json.dumps([north, south])
        for label in ("SECRET", "control", "candidate", "input_sha256")
    )
    packets, key = s.blind({"baseline": arms["control"]})
    assert len(key) == 56 and all(len(p["A1"]) == 1 for p in packets)


def test_fixed_positions_through_blocked_arc(monkeypatch):
    draws = iter([0, 1] * 5)
    monkeypatch.setattr(s, "randbelow", lambda _: next(draws))
    packets, key = s.blind({"one": fixture("x", {"A2"}), "two": fixture("y")})
    for packet in packets:
        for group in s.PAIRS + s.ARCS:
            for column in (0, 1):
                assert len({key[packet[k][column]["token"]]["arm"] for k in group}) == 1
    assert packets[0]["A6"][0]["status"] == "blocked"
    assert packets[1]["A6"][1]["status"] == "blocked"
