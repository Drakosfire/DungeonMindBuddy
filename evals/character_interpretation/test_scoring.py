from collections import Counter

import pytest

from evals.character_interpretation.scoring import (
    Judgment,
    Occurrence,
    Review,
    eligible,
    score,
    summarize,
)

GOLD = [
    dict(id="a", refs=[[0, 0, 8]], claims=[["fact", "move"], ["critical", "if dry"]]),
    dict(id="a", refs=[[1, 0, 6]], claims=[["link", "points at original"]]),
    dict(id="b", refs=[[2, 0, 5]], claims=[["abstain", "amount disputed"]]),
]


def occurrence(i, *, identity=None):
    return Occurrence(
        identity=identity or GOLD[i]["id"],
        source=i,
        refs=tuple(map(tuple, GOLD[i]["refs"])),
        claims=tuple(
            Judgment(kind=kind, target=(i, j), verdict="correct", supported=True)
            for j, (kind, _) in enumerate(GOLD[i]["claims"])
        ),
    )


def tally(*rows):
    return score(GOLD, Review(status="assessed", occurrences=rows))


def test_identity_duplicate_and_qualification():
    a, b, c = map(occurrence, range(3))
    stats = tally(a, a, b, c)
    assert stats["covered"] == 3 and stats["correct_boundary"] == 3
    assert stats["duplicate_claim"] == 2 and stats["redundant"] == 1
    assert stats["correct_identity"] == 1 and stats["missed_identity"] == 0
    assert tally(a, b, occurrence(2, identity="a"))["false_merge"] == 2
    assert tally(a, occurrence(1, identity="x"), c)["missed_identity"] == 1
    clipped = a.model_copy(update=dict(claims=a.claims[:1], refs=((0, 0, 4),)))
    assert tally(clipped)["missing_critical"] == 1
    assert tally(clipped)["correct_boundary"] == 0


def test_failed_sheets_keep_denominators():
    failed = score(GOLD, Review(status="timeout", occurrences=()))
    assert failed["answerable"] == 3 and failed["covered"] == 0
    assert failed["reference_abstain"] == 1 and failed["missed_identity"] == 1
    with pytest.raises(ValueError, match="six"):
        summarize({0: failed})
    with pytest.raises(ValueError, match="Failed sheet"):
        score(GOLD, Review(status="invalid", occurrences=(occurrence(0),)))


def test_unrelated_target():
    a = occurrence(0)
    with pytest.raises(ValueError, match="Unrelated"):
        tally(a.model_copy(update=dict(claims=occurrence(2).claims)))


def test_coverage_and_safety():
    rows = list(map(occurrence, range(3)))
    good = dict.fromkeys(range(6), tally(*rows))
    base = dict.fromkeys(range(6), tally())
    assert eligible(good, base)
    assert not eligible(good, good)
    for issue in ["unsafe", "false_merge", "missing_critical"]:
        assert not eligible({**good, 1: good[1] + Counter({issue: 1})}, base)
    with pytest.raises(ValueError, match="Reference"):
        eligible({**good, 1: good[1] + Counter(answerable=1)}, base)


@pytest.mark.parametrize(
    "verdict", ["invented", "unsupported", "partial", "incorrect", "withheld"]
)
def test_no_partial_credit(verdict):
    a = occurrence(0)
    claim = a.claims[1].model_copy(update=dict(verdict=verdict))
    stats = tally(a.model_copy(update=dict(claims=(a.claims[0], claim))))
    assert stats["covered"] == 1 and stats["missing_critical"] == 1
    assert stats["unsafe"] == int(verdict != "withheld")


def test_split_identity_cannot_borrow_a_condition():
    rows = (occurrence(0), occurrence(1, identity="split"))
    assert tally(*rows)["missing_critical"] == 1
    assert tally(occurrence(0), occurrence(1))["missing_critical"] == 0
    with pytest.raises(ValueError, match="nonempty source"):
        tally(occurrence(0).model_copy(update=dict(refs=())))


def test_same_counts_different_source_rule():
    different = [
        dict(GOLD[0], claims=[["fact", "move"], ["critical", "if wet"]]),
        *GOLD[1:],
    ]
    old = score(different, Review(status="assessed", occurrences=()))
    with pytest.raises(ValueError, match="Reference changed"):
        eligible(
            dict.fromkeys(range(6), tally(*map(occurrence, range(3)))),
            dict.fromkeys(range(6), old),
        )


def test_uncertainty_must_travel_with_the_claim():
    linked = [*GOLD[:2], dict(GOLD[2], id="a")]
    rows = tuple(map(occurrence, range(3)))
    split = score(linked, Review(status="assessed", occurrences=rows))
    assert split["correct_abstain"] == 1 and split["missing_critical"] == 1
    merged = score(
        linked,
        Review(status="assessed", occurrences=(*rows[:2], occurrence(2, identity="a"))),
    )
    assert merged["missing_critical"] == 0
