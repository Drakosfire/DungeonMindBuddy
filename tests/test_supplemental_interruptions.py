"""No dispatch. Verify null positions without changing the frozen schedule."""

import pytest

from evals.conversation_first import journey_review as review
from evals.think_with_me import journey_replay, supplemental_worlds


def test_null_review_is_only_a_terminal_prefix():
    pi = {"reviews": [{"response": '{"move":"finish"}'}, {}]}
    assert journey_replay.review_moves(pi, failed=True) == ["finish", None]
    with pytest.raises(KeyError):
        journey_replay.review_moves(pi)
    pi["reviews"].reverse()
    with pytest.raises(KeyError):
        journey_replay.review_moves(pi, failed=True)


def test_only_later_answer_is_read(tmp_path, monkeypatch):
    steps = list(supplemental_worlds.schedule("node")[0].values())[1]
    rows = [dict(key=s["key"], title=s["group"], prompt=s["message"],
                 answer=None if n == 0 else "reply", hard=["delivery_failure"] if n == 0 else [])
            for n, s in enumerate(steps[:2])]

    def consult(root, name, task, packet, schema, replay):
        assert list(packet) == ["1"]
        assert packet["1"]["dialogue"] == [[rows[0]["prompt"], None], [rows[1]["prompt"], "reply"]]
        return {"1": {"names": []}}, name

    monkeypatch.setattr(review, "consult", consult)
    grades, _, times = review.recall_read(tmp_path, rows)
    assert list(grades) == ["1"] and len(times) == 2
    rows[0]["hard"] = []
    with pytest.raises(ValueError, match="null answer"):
        review.recall_read(tmp_path, rows)


def test_interrupted_schedule_has_no_reader_credit(tmp_path, monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("No answer to grade")

    monkeypatch.setattr(review, "consult", unexpected)
    groups, _ = supplemental_worlds.schedule("node")
    rows, evidence = [], {}
    for group, steps in groups.items():
        for seq, s in enumerate(steps, 1):
            key, question = s["key"], s["message"]
            rows.append(dict(key=key, title=group, id=s["id"], prompt=question,
                             answer=None, hard=["delivery_failure"], assisted=False,
                             effectok=True, reads=[]))
            saved = dict(status="interrupted", conversation_id=group, turn_id=key,
                         user_text=question, assistant_text=None, sequence=seq,
                         client_turn_id=key, world_id="world")
            req = dict(turn_id=key, message=question, owner_scope=dict(world_id="world"))
            evidence[key] = dict(interrupted=True, origin=s["page"], reloadedBefore=s["reload"],
                                 review=dict(readAudit=True, stayedOnPage=True),
                                 capture=dict(request=req, saved=saved))

    assert len(rows) == 59
    checks = review.browser(evidence)
    assert all(not x["delivery"] and not x["verified"] for x in checks.values())
    grades, _, times = review.recall_read(tmp_path, rows[:52])
    assert not grades and not times
    report = review.recall_result(rows[:52], evidence, checks, grades)
    assert len(report["rows"]) == 52
    assert all(x["status"] == "fail" and x["reason"] == "delivery_failure" for x in report["rows"])
    readers, times = review.creative(tmp_path, rows[52:])
    assert not any(readers) and not times
    attribution, bridge = review.creative_result(rows[52:], evidence, checks, readers)
    assert len(attribution) == 4 and all(x["verdict"] == "fail" for x in attribution.values())
    assert len(bridge) == 3 and all(not x["pass_both"] for x in bridge.values())
