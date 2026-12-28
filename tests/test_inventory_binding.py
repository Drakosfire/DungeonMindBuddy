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
