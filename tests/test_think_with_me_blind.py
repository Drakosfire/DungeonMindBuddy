from copy import deepcopy

import pytest

from evals.think_with_me.blind import pairs, ballot, compare, calibration


def setup_pair():
    left = dict(
        turn_id="private-turn",
        delivered=True,
        answer="first",
        message="Question",
        context=dict(card="Card", history=["Prior question"], sources=[]),
        trace="sensitive",
        model="production",
        scores={"fit": 1},
    )
    right = dict(left, turn_id="other", answer="second longer")
    return left, right


def issue():
    left, right = setup_pair()
    public, private = pairs({"hidden": left}, {"hidden": right})
    return private, list(public.values())


def vote(private, packet, reviewer, answer):
    choice = (
        answer
        if answer in ("tie", "neither")
        else "AB"[packet["replies"].index(answer)]
    )
    return ballot(private, packet, reviewer=reviewer, choice=choice, reason="Reason")


def test_blind_orders_and_binding():
    private, (a, b) = issue()
    assert set(a) == {"context", "message", "ticket", "replies"}
    assert a["replies"] == b["replies"][::-1] and a["ticket"] != b["ticket"]
    for fragment in ("hidden", "private-turn", "sensitive", "production", "scores"):
        assert fragment not in str(a)
    with pytest.raises(ValueError, match="unbound"):
        vote(private, dict(a, message="changed"), "one", "tie")


@pytest.mark.parametrize(
    "change",
    [
        {"message": "other"},
        {"turn_id": "private-turn"},
        {"answer": " "},
        {"delivered": False},
        {"context": {"card": "Card", "history": [], "sources": []}},
        {"context": {"card": "Card", "history": [], "sources": [], "gold": "secret"}},
    ],
)
def test_reject_unmatched(change):
    left, right = setup_pair()
    with pytest.raises(ValueError):
        pairs({"x": left}, {"x": dict(right, **change)})


def test_disagreement():
    private, (a, b) = issue()
    one = vote(private, a, "one", "first")
    two = vote(private, b, "two", "second longer")
    third = vote(private, a, "third", "neither")
    for votes in ([], [one], [one, two]):
        assert compare(private, votes)["totals"] == {"unknown": 1}
    assert compare(private, [one, two], [third])["totals"] == {"neither": 1}
    with pytest.raises(ValueError, match="independent"):
        compare(private, [one, two], [one])
    with pytest.raises(ValueError, match="differ"):
        compare(private, [one, dict(two, reviewer="one")])
    with pytest.raises(ValueError, match="duplicate"):
        compare(private, [one, one])
    agreed = vote(private, b, "two", "first")
    assert compare(private, [one, agreed])["outcomes"] == {"hidden": "control"}
    with pytest.raises(ValueError, match="split"):
        compare(private, [one, agreed], [third])


def test_calibration_normalizes_reversal_and_missing_evidence():
    private, (a, b) = issue()
    gm = vote(private, b, "GM", "second longer")
    judge = [vote(private, x, "judge", "second longer") for x in (a, b)]
    metrics = calibration(private, [gm], judge)["metrics"]
    for k in ("decisive", "order", "longer"):
        assert metrics[k] == dict(hits=1, total=1, missing=0, rate=1)
    assert metrics["neither"]["rate"] is None
    judge[1] = vote(private, b, "judge", "first")
    assert calibration(private, [gm], judge)["metrics"]["order"]["rate"] == 0
    assert calibration(private, [], judge)["metrics"]["decisive"]["rate"] is None
    with pytest.raises(ValueError, match="preferences"):
        calibration(private, [gm], [gm])
    with pytest.raises(ValueError, match="duplicate"):
        calibration(private, [gm, vote(private, a, "GM", "tie")], [])
    bad = deepcopy(judge)
    bad[1]["winner"] = "made-up"
    with pytest.raises(ValueError, match="invalid"):
        calibration(private, [gm], bad)


def test_turn_cannot_inflate_multiple_pairs():
    left, right = setup_pair()
    with pytest.raises(ValueError, match="reused turn"):
        pairs({"a": left, "b": right}, {"a": right, "b": dict(left, turn_id="new")})


def test_missing_primary_does_not_hide_eligible_preference():
    private, (a, b) = issue()
    reverse = vote(private, b, "judge", "tie")
    for choice, axis in [("first", "decisive"), ("neither", "neither")]:
        report = calibration(private, [vote(private, a, "GM", choice)], [reverse])
        assert report["missing_votes"] == dict(gm=0, primary=1, reverse=0)
        assert report["metrics"][axis]["missing"] == 1
        assert report["metrics"]["order"]["missing"] == 1
    report = calibration(private, [vote(private, a, "GM", "tie")], [])
    assert report["metrics"]["decisive"]["missing"] == 0
    assert report["missing_votes"]["reverse"] == 1
