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


def expanded(owner, rank, grant, offset=0):
    sheet = snapshot(f"{owner.title()} {rank}", rank).sheet
    sheet.feature_choices = grant
    data = spell_rosters.menu(sheet.classes, rank, sheet)
    source = data["sources"][owner]
    free = [o["id"] for o in source["options"] if not o["tier"]]
    paid = [o["id"] for o in source["options"] if o["tier"]]
    return SpellRoster(
        program=data["program"],
        rank=rank,
        cantrips=(free[offset:] + free[:offset])[: source["cantrips"]],
        prepared=paid[: source["prepared"]],
    )


def proposal(owner, before, after, grant):
    from apps.live_control_server.routes.players import SpellChangeRequest

    return SpellChangeRequest(
        native_world_id="test",
        binding_version=1,
        classes=f"{owner.title()} {after.rank}",
        level=after.rank,
        view="compare_spells",
        owner=owner,
        moment="advance" if after.rank > before.rank else "refresh",
        before=before,
        after=after,
        retained={"before": grant, "after": grant.model_copy(deep=True)},
    )


@pytest.mark.parametrize(
    "owner,group,key",
    [
        ("cleric", "cleric_divine_order", "cleric_thaumaturge"),
        ("druid", "druid_primal_order", "druid_magician"),
    ],
)
def test_retained_grant_at_every_boundary(owner, group, key):
    grant = selected(**{group: key})
    previous = None
    for rank in range(1, 21):
        current = expanded(owner, rank, grant)
        changed = expanded(owner, rank, grant, 1)
        for old in [current, previous]:
            if old is None:
                continue
            check = proposal(owner, old, changed, grant)
            saved = check.model_dump()
            answer = spell_rosters.compare_change(check)
            assert check.model_dump() == saved
            advance = old.rank != rank
            removed = len(set(old.cantrips) - set(changed.cantrips))
            assert answer["cantrips"] == {
                "removed": removed,
                "allowance": int(advance),
                "growth": len(changed.cantrips) - len(old.cantrips),
                "within_limit": removed <= int(advance),
            }
            assert answer["prepared"]["within_limit"]
        previous = current


@pytest.mark.parametrize("fault", ["foreign", "stale", "stale_after", "changed", "base", "duplicate", "group", "rank"])
def test_invalid_retained_grant_cannot_fall_back_to_base(fault):
    grant = selected(cleric_divine_order="cleric_thaumaturge")
    request = proposal("cleric", expanded("cleric", 3, grant), expanded("cleric", 4, grant, 1), grant)
    if fault == "foreign":
        request.retained.before = request.retained.after = selected(druid_primal_order="druid_magician")
    elif fault == "stale":
        request.retained.before.program = "0" * 64
    elif fault == "stale_after":
        request.retained.after.program = "0" * 64
    elif fault == "changed":
        request.retained.after = selected(cleric_divine_order="cleric_protector")
    elif fault == "base":
        request.before.cantrips.pop()
        request.after.cantrips.pop()
    elif fault == "duplicate":
        for record in (request.retained.before, request.retained.after):
            record.picks["cleric_divine_order"].append("cleric_thaumaturge")
    elif fault == "group":
        request.retained.before = request.retained.after = selected(druid_primal_order="cleric_thaumaturge")
    else:
        request.before.rank = 2
    with pytest.raises(ValueError):
        spell_rosters.compare_change(request)


def test_unchanged_previous_grant_uses_the_same_verified_selection(monkeypatch):
    record = snapshot("Cleric 1", 1)
    grant = selected(cleric_divine_order="cleric_thaumaturge")
    grant.program = feature_choices.PREVIOUS
    record.sheet.feature_choices = grant
    request = proposal("cleric", expanded("cleric", 1, grant), expanded("cleric", 2, grant, 1), grant)
    assert spell_rosters.compare_change(request)["cantrips"]["within_limit"]

    request.retained.after.program = feature_choices.PROGRAM
    assert spell_rosters.compare_change(request)["cantrips"]["within_limit"]

    def unavailable(*args):
        raise feature_choices.Unverified

    monkeypatch.setattr(feature_choices, "annotate", unavailable)
    view = progression.compare_progression([record])[0]["progression"]
    assert view["benefits_unverified"] is True


def test_class_values_are_revision_local():
    first = snapshot("Cleric 3 / Wizard 2", 5)
    first.sheet.abilities = {"int": 12, "wis": 16}
    second = first.model_copy(deep=True)
    second.revision += 1
    second.sheet.abilities = {"wis": 8}
    originals = [row.model_dump() for row in (first, second)]
    one, two = [
        row["progression"]["selection"]
        for row in progression.compare_progression([first, second])
    ]
    assert one["cleric"]["casting"] == {
        "axis": "wisdom", "values": {"attack": 6, "difficulty": 14}
    }
    assert one["wizard"]["casting"] == {
        "axis": "intelligence", "values": {"attack": 4, "difficulty": 12}
    }
    assert two["cleric"]["casting"]["values"] == {"attack": 2, "difficulty": 10}
    assert two["wizard"]["casting"] == {"axis": "intelligence", "values": None}
    assert [row.model_dump() for row in (first, second)] == originals
    assert all("casting" not in row for row in spell_rosters.menu(
        first.sheet.classes, 5
    )["sources"].values())


@pytest.mark.parametrize("fault", ["missing", "extra", "axis", "type", "invented", "absent"])
def test_incomplete_class_values_preserve_lists_without_partial_display(monkeypatch, fault):
    record = snapshot("Cleric 3 / Wizard 2", 5)
    record.sheet.abilities = {"wis": 16}
    real = attack_worker.ask

    def ask(data):
        reply = real(data)
        if "offsets" in data.get("rank_lookup", {}):
            if fault == "missing":
                del reply["wizard"]
            elif fault == "extra":
                reply["other"] = reply["wizard"]
            elif fault == "axis":
                reply["wizard"]["axis"] = "strength"
            elif fault == "type":
                reply["cleric"]["values"]["attack"] = True
            elif fault == "invented":
                reply["wizard"]["values"] = reply["cleric"]["values"]
            else:
                reply["cleric"]["values"] = None
        return reply

    monkeypatch.setattr(attack_worker, "ask", ask)
    choices = progression.compare_progression([record])[0]["progression"]["selection"]
    assert set(choices) == {"cleric", "wizard"}
    assert all(s["options"] and "casting" not in s for s in choices.values())


def test_casting_timeout_preserves_equipment_and_stops_retries(monkeypatch):
    from application_state.errors import ApplicationStateConflictError

    records = [snapshot("Cleric 1", 1), snapshot("Druid 1", 1)]
    expected = progression.compare_progression(records)
    for row in expected:
        assert row["progression"]["equipment_training"]
        for source in row["progression"]["selection"].values():
            source.pop("casting")
    calls = []
    real = attack_worker.ask

    def ask(data):
        if "offsets" in data.get("rank_lookup", {}):
            calls.append(data)
            raise ApplicationStateConflictError("timeout")
        return real(data)

    monkeypatch.setattr(attack_worker, "ask", ask)
    assert progression.compare_progression(records) == expected
    assert len(calls) == 1
