"""Real selections must survive both list comparison and the shared revision view."""

import os
from tests.test_rank_release import snapshot

import pytest

from application_state.player_sheets import FeatureChoices, SpellRoster
from apps.live_control_server.services import (
    attack_worker,
    feature_choices,
    option_benefits,
    progression,
    spell_rosters,
)

pytestmark = pytest.mark.skipif(
    not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release"
)


def selected(**picks):
    return FeatureChoices(
        program=feature_choices.PROGRAM, picks={k: [v] for k, v in picks.items()}
    )


@pytest.mark.parametrize(
    "owner,group,key",
    [
        ("cleric", "cleric_divine_order", "cleric_thaumaturge"),
        ("druid", "druid_primal_order", "druid_magician"),
    ],
)
def test_selected_list_at_every_rank(owner, group, key):
    for rank in range(1, 21):
        record = snapshot(f"{owner.title()} {rank}", rank)
        sheet = record.sheet
        sheet.feature_choices = selected(**{group: key})
        sheet.abilities = {"wis": 16}
        base = spell_rosters.menu(sheet.classes, rank)
        data = spell_rosters.menu(sheet.classes, rank, sheet)
        source = data["sources"][owner]
        assert source["cantrips"] == base["sources"][owner]["cantrips"] + 1
        assert source["benefits"][0]["check"]["bonus"] is None
        free = [o["id"] for o in source["options"] if not o["tier"]]
        paid = [o["id"] for o in source["options"] if o["tier"]]
        sheet.spell_rosters = {
            owner: SpellRoster(
                program=data["program"],
                rank=rank,
                cantrips=free[: source["cantrips"]],
                prepared=paid[: source["prepared"]],
            )
        }
        progression.validate_choices(sheet)
        spell_rosters.validate(sheet)
        projected = progression.compare_progression([record])[0]["progression"]
        view = projected["selection"][owner]
        assert view["benefits"][0]["check"]["bonus"] == 3
        assert (
            len(projected["spell_rosters"][owner]["cantrips"])
            == view["cantrips"]
            == source["cantrips"]
        )
        assert spell_rosters.menu(sheet.classes, rank) == base
        sheet.feature_choices = None
        with pytest.raises(ValueError):
            spell_rosters.validate(sheet)


@pytest.mark.parametrize("fault", ["owner", "limit", "missing", "axis", "type"])
def test_corrupt_contributions_never_publish_a_subset(monkeypatch, fault):
    sheet = snapshot("Cleric 1 / Druid 1", 2).sheet
    sheet.feature_choices = selected(
        cleric_divine_order="cleric_thaumaturge", druid_primal_order="druid_magician"
    )
    real = attack_worker.ask

    def ask(data):
        result = real(data)
        if "contributions" in data.get("rank_lookup", {}):
            effect = result["effects"]["druid_magician"]
            if fault == "owner":
                effect["track"] = "cleric"
            elif fault == "limit":
                result["limits"]["cleric"] += 1
            elif fault == "missing":
                del result["effects"]["cleric_thaumaturge"]
            elif fault == "axis":
                effect["check"]["axis"] = "wisdom"
            else:
                effect["amount"] = True
        return result

    monkeypatch.setattr(attack_worker, "ask", ask)
    with pytest.raises(option_benefits.Unavailable):
        spell_rosters.menu(sheet.classes, sheet.level, sheet)
    assert (
        spell_rosters.menu(sheet.classes, sheet.level)["sources"]["druid"]["cantrips"]
        == 2
    )


def test_pre_grant_list_retains_only_verified_base_picks():
    sheet = snapshot("Cleric 1", 1).sheet
    menu = spell_rosters.menu(sheet.classes, 1)
    source = menu["sources"]["cleric"]
    free = [o["id"] for o in source["options"] if not o["tier"]]
    paid = [o["id"] for o in source["options"] if o["tier"]]
    sheet.feature_choices = selected(cleric_divine_order="cleric_thaumaturge")
    pick = SpellRoster(
        program=menu["program"],
        rank=1,
        cantrips=free[: source["cantrips"]],
        prepared=paid[: source["prepared"]],
    )
    sheet.spell_rosters = {"cleric": pick}
    old = sheet.model_dump()
    spell_rosters.validate(sheet)
    observed = spell_rosters.comparison(sheet)["spell_rosters"]["cleric"]
    assert sheet.model_dump() == old
    assert observed["unfilled_cantrips"] == 1
    assert len(observed["cantrips"]) == source["cantrips"]
    pick.cantrips.pop()
    with pytest.raises(ValueError):
        spell_rosters.validate(sheet)
