import pytest
from apps.live_control_server.services.player_inventory.dependencies import (
    player_records,
    require_player_records,
)
from apps.live_control_server.services.player_inventory.continuity import (
    require_inventory_continuity,
)
from tests.test_player_inventory import assertion, world, linked, read


def test_dependencies_keep_conflicting_custody_and_exclude_unrelated_claims():
    rows = world() + [
        assertion("sale", "other", "holds", "i", 7, "a"),
        assertion("other-name", "other", "name", "Merchant"),
        assertion("offer", "pc", "possesses", "i", 9, "a", mode="plan"),
        assertion("similar", "duplicate", "name", "Lantern"),
        assertion("lore", "pc", "associated_with", "unrelated"),
        assertion("archive", "pc", "owns", "i", 3, "a", lifecycle="retracted"),
    ]
    result = player_records(rows)
    assert result.assertions == {
        "pc",
        "item",
        "n",
        "get",
        "sale",
        "other-name",
        "offer",
    }
    assert result.entities == {"pc", "i", "other"}
    assert result.evidence == {"source:" + k for k in result.assertions}
    retained = [r for r in reversed(rows) if r.assertion_id in result.assertions]
    assert require_player_records(rows, retained) == result
    assert require_inventory_continuity(
        rows, retained, characters={"pc"}, campaigns={"a"}
    ) == {"pc"}
    assert read(retained, 6)[0]["state"] == "possessed"
    assert read(retained, 7)[0]["state"] == "held elsewhere"
    with pytest.raises(ValueError, match="Missing"):
        require_player_records(rows, world())


def test_competing_character_proofs_must_not_be_dropped():
    other = linked(pc="different").model_copy(update={"assertion_id": "competing"})
    person = assertion("role", "recap", "classification", "character", scope="a")
    person.value.term = "dungeonbuddy:character"
    rows = world()[:3] + [
        person,
        linked(),
        assertion("claim", "recap", "holds", "i", 4, "a"),
    ]
    assert read(rows) and not read(rows + [other])
    with pytest.raises(ValueError, match="Missing"):
        require_player_records(rows + [other], rows)
    assert "different" in player_records(rows + [other]).entities


def test_equal_ids_cannot_disguise_changed_evidence_or_retractions():
    old = world()
    with pytest.raises(ValueError, match="Changed"):
        require_player_records(
            old, old[:-1] + [assertion("get", "pc", "possesses", "i", 6, "a")]
        )
    with pytest.raises(ValueError, match="Duplicate"):
        player_records(old + old[:1])
