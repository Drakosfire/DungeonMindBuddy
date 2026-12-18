from datetime import datetime, timezone

import pytest

from apps.live_control_server.services.character_review import (
    Correction,
    History,
    Original,
    Relation,
    Remove,
    Rename,
    accept,
    replay,
)
from tests.test_character_structure import draft


def example():
    return History(
        original=Original(
            reading=draft("Dash - Spend 2 fuel.", "Fuel • 4 / Day", "Spare", ""),
            exceptions=(),
        )
    )


def apply(history, *edits, expected=None):
    return accept(
        history,
        author="owner",
        when=datetime(2026, 12, 18, tzinfo=timezone.utc),
        base=history.original.base,
        expected=expected,
        changes=edits,
    )


def spend(target):
    return Correction(
        change=Relation(
            kind="relation",
            target="owner-cost",
            origin="e0",
            destination=target,
            relationship="spends",
            amount="2",
        ),
        support=(("0", 7, 19),),
    )


def test_replay_and_retarget_keep_original():
    before = example()
    first, one = apply(
        before, Correction(change=spend("e2").change, assertion="Owner assigns spare")
    )
    rename = Correction(
        change=Rename(kind="label", target="e0", replacement="Sprint"),
        assertion="Owner wording",
    )
    second, two = apply(first, spend("e1"), rename, expected=one.interpretation.version)
    assert two.interpretation.review == "accepted"
    assert two.interpretation.entries[0].label == "Sprint"
    assert two.interpretation.links[0].to == "e1"
    assert two.interpretation.links[0].facts[0].printed == "Spend 2 fuel"
    assert replay(History.model_validate_json(second.model_dump_json())) == two
    assert two.evidence == one.evidence == before.original.reading.evidence
    assert replay(first).interpretation.links[0].to == "e2"
    assert not replay(before).interpretation.links
    assert second.decisions[-1].previous == one.interpretation.version
    assert second.decisions[-1].author == "owner"
    final, three = apply(
        second,
        Correction(
            change=Remove(kind="remove", target="owner-cost"), assertion="Retire"
        ),
        expected=two.interpretation.version,
    )
    assert (
        not replay(final).interpretation.links
        and three.interpretation.version != two.interpretation.version
    )


def test_stale_and_changed_reading():
    history, _ = apply(example(), spend("e1"))
    with pytest.raises(ValueError, match="stale"):
        apply(history, spend("e2"))
    other = Original(reading=draft("Other", "Fuel", "Spare"), exceptions=())
    with pytest.raises(ValueError, match="stale"):
        replay(History(original=other, decisions=history.decisions))
    raw = history.original.model_dump_json().replace("Spend 2 fuel", "Spend 3 fuel")
    with pytest.raises(ValueError, match="evidence changed"):
        Original.model_validate_json(raw)


@pytest.mark.parametrize("support", [(("foreign", 0, 2),), (("0", 4, 999),), ("3",)])
def test_invalid_evidence(support):
    with pytest.raises(ValueError):
        apply(example(), Correction(change=spend("e1").change, support=support))


def test_incomplete_or_unrelated_edits():
    with pytest.raises(ValueError):
        Correction(change=spend("e1").change)
    with pytest.raises(ValueError):
        apply(example(), spend("foreign"))
    with pytest.raises(ValueError):
        apply(example(), spend("e1"), spend("e2"))
    with pytest.raises(ValueError):
        Relation(
            kind="relation",
            target="owner-return",
            origin="e1",
            destination="e1",
            relationship="restores",
            amount="all",
        )


def test_list_correction_updates_view():
    history = History(
        original=Original(reading=draft("Options: Go, Stay, Hide"), exceptions=())
    )
    _, reading = apply(
        history,
        Correction(
            change=Remove(kind="remove", target="l0"), assertion="Wrong membership"
        ),
        Correction(
            change=Rename(kind="label", target="e0", replacement="Choices"),
            assertion="Owner title",
        ),
    )
    group, detached = reading.view.groups
    assert group.label == "Choices" and group.entries == ("e2", "e3")
    assert detached.entries == ("e1",)


def test_claim_must_be_printed_or_owner_asserted():
    change = spend("e1").change.model_copy(update={"amount": "900"})
    for support in [(("0", 7, 19),), (("2", 0, 5),)]:
        with pytest.raises(ValueError):
            apply(example(), Correction(change=change, support=support))
    with pytest.raises(ValueError):
        apply(example(), spend("e2"))
    history, reading = apply(
        example(), Correction(change=change, assertion="Explicit owner override")
    )
    assert reading.interpretation.links[0].facts[0].printed == ""
    assert history.decisions[-1].changes[0].assertion == "Explicit owner override"


def test_invalid_owner_text():
    with pytest.raises(ValueError):
        Correction(change=spend("e1").change, assertion="bad\0text")


def test_citation_cannot_clip_a_larger_number():
    initial = History(
        original=Original(
            reading=draft("Dash - Spend 12 fuel.", "Fuel • 4 / Day"), exceptions=()
        )
    )
    with pytest.raises(ValueError, match="printed terms"):
        apply(initial, Correction(change=spend("e1").change, support=(("0", 14, 20),)))
