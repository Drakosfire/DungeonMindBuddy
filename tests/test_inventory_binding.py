import pytest
from apps.live_control_server.services.player_inventory.capabilities import (
    options,
    prepared,
)
from apps.live_control_server.services.player_inventory.projection import Observation


def test_review_occurrence():
    table = options()
    assert sum(v["kind"] == "attack" for v in table.values()) == 38
    k = next(k for k, v in table.items() if v["name"] == "Light Crossbow")
    b = dict(definition=k, ready=True, trained=False, ability="Dexterity", rider="d4")
    obs = dict(state="carried", note="GM", session=3, quantity=1, binding=b)
    for bad in [
        dict(quantity=None),
        dict(state="possessed"),
        dict(binding=b | dict(grade="Common")),
        dict(binding=b | dict(ability="Strength")),
    ]:
        with pytest.raises(ValueError):
            Observation(**(obs | bad))
    row = dict(
        available=True,
        basis="a",
        state="carried",
        quantity=1,
        reviews=[
            dict(
                sheet_revision=3, basis="a", observation=Observation(**obs).model_dump()
            )
        ],
    )
    assert prepared(row, 3).definition == k
    assert not prepared(row, 4)
    for stale in [
        dict(stale=True),
        dict(uncertain=True),
        dict(basis="b"),
        dict(quantity=0),
    ]:
        assert not prepared(row | stale, 3)


def test_distinct_ammunition_and_cone_hold():
    table = options()
    ammo = [v["weapon"] for v in table.values() if v.get("unit") == "Bullet"]
    assert len(set(ammo)) == 3
    assert "ammo/Bullet" not in table
    cone = next(
        k for k, v in table.items() if v.get("light", {}).get("shape") == "cone"
    )
    with pytest.raises(ValueError, match="cone"):
        Observation(
            state="carried",
            note="review",
            session=3,
            quantity=1,
            binding=dict(definition=cone, ready=False),
            light=dict(band="bright", feet=60, exposure="exposed", magical=False),
        )
