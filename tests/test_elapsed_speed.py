import pytest
from pydantic import ValidationError

from application_state.combat_encounters.effects import OngoingEffect


def effect(**changes):
    data = dict(
        id="fast", name="Quick", source_id="a", target_ids=["b", "c"],
        owner_id=None, concentration=False, summon_ids=[], instructions=[],
        notes="", rounds_left=None,
        speed=dict(action="opaque", kind="increase_speed", feet=10,
                   include_special=True, expires="elapsed",
                   remaining_cycles=600, awaiting_source=False),
    )
    return OngoingEffect.model_validate({**data, **changes})


def test_elapsed_round_trip():
    original = effect()
    assert OngoingEffect.model_validate_json(original.model_dump_json()) == original


@pytest.mark.parametrize("change", [
    dict(remaining_cycles=0), dict(remaining_cycles=True), dict(awaiting_source=1),
    dict(feet=-10), dict(expires="source_next_start"), dict(kind="reduce_speed"),
])
def test_bad_clock(change):
    with pytest.raises(ValidationError):
        effect(speed={**effect().speed.model_dump(), **change})


@pytest.mark.parametrize("change", [
    dict(rounds_left=1), dict(round_queued=True), dict(target_ids=[]),
    dict(concentration=True), dict(end_queued_for="a"),
])
def test_exclusive_clock(change):
    with pytest.raises(ValidationError):
        effect(**change)


def test_sense_uses_an_exclusive_single_recipient_clock():
    grant = dict(action="opaque", program="b"*64, feet=150,
                 remaining_cycles=4800, awaiting_source=False)
    row = effect(speed=None, sense=grant, target_ids=["b"])
    assert OngoingEffect.model_validate_json(row.model_dump_json()) == row
    for change in [dict(speed=effect().speed), dict(target_ids=[]),
                   dict(target_ids=["a", "b"]), dict(concentration=True),
                   dict(rounds_left=2), dict(round_queued=True),
                   dict(sense=dict(grant, program="bad")),
                   dict(sense=dict(grant, remaining_cycles=0))]:
        with pytest.raises(ValidationError):
            OngoingEffect.model_validate({**row.model_dump(), **change})
