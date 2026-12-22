import pytest

from scripts.combat_attacks import attack_snapshot, digest, interaction_snapshot
from tests.test_combat_actor_snapshot import record, review
from tests.test_combat_interactions import context


def sample():
    saved = record([{"id": "a", "ac": 14}, {"id": "b", "ac": "unknown"}], [])
    facts = review(saved)
    facts["actors"]["a"] = {"features": ["f"]}
    extra = context(saved, facts)
    base = interaction_snapshot(saved, facts, extra)
    data = {
        "snapshot": digest(base),
        "actor": "a",
        "origin": base["base"]["actors"]["a"]["origin"],
        "save_bonuses": {},
        "grant": {
            "occurrence": "first",
            "action": "x",
            "source": "class",
            "level": 6,
            "class_level": 6,
            "ability": "ability",
            "modifier": 4,
            "proficiency": 3,
            "printed_attack": 7,
            "printed_damage_bonus": 4,
            "selections": {"f": ["x"]},
            "remaining": {},
            "turn_spends": 0,
        },
    }
    return saved, facts, extra, data


def test_preserves_unknown_ac_and_role():
    args = sample()
    result = attack_snapshot(*args)
    assert result["ac"] == {"a": 14, "b": None}
    assert result["review"]["grant"]["selections"] == {"f": ["x"]}


@pytest.mark.parametrize("change", ["origin", "roster", "selection", "bonus"])
def test_mismatches(change):
    saved, facts, extra, data = sample()
    if change == "origin":
        data["origin"] = "another"
    elif change == "roster":
        saved["draft"]["entities"][0]["ac"] = 20
        facts["record_digest"] = digest(saved)
        extra = context(saved, facts)
    elif change == "selection":
        data["grant"]["selections"] = {"foreign": ["x"]}
    else:
        data["save_bonuses"] = {"foreign": {}}
    with pytest.raises(ValueError):
        attack_snapshot(saved, facts, extra, data)
