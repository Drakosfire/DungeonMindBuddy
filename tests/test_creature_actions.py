"""Behavioral parity for owned attacks in saved, standard Combat."""

import os
from uuid import uuid4
from types import SimpleNamespace
from contextlib import nullcontext

import pytest
from pydantic import ValidationError
from application_state.combat_encounters.rulesets import ruleset_digest
from apps.live_control_server.services import creature_actions as c
from tests.test_combat_actor_snapshot import record


def encounter(card, active=()):
    data = record(
        [
            dict(
                id="r",
                hp=card["hp"],
                max_hp=card["hp"],
                rule_actor=dict(
                    release=c.installed()[0], definition=card["definition"]
                ),
            ),
            dict(id="t", hp=200, max_hp=200, ac=10),
        ],
        active,
    )
    data.update(
        ruleset=c.DND5E_MANUAL_V1.model_dump(mode="json", by_alias=True),
        ruleset_digest=ruleset_digest(c.DND5E_MANUAL_V1),
    )
    data["draft"].update(active_turn_entity_id="r", round_start_entity_id="r")
    return c.CombatEncounterRecord.model_validate(data)


def attempt(action, mode):
    return c.Strike(
        actor="r",
        target="t",
        strike=action["key"],
        cast=uuid4(),
        revision=1,
        mode=mode,
        defense=(
            {part["kind"]: "normal" for part in action["damage"]["components"]}
            if "components" in action["damage"]
            else "normal"
        ),
        commit=True,
        answers=[],
    )


def answer(x, prompt, value):
    assert prompt["status"] == "ask"
    return x.model_copy(
        update=dict(
            answers=[*x.answers, c.Answer(request=prompt["request"], value=value)]
        )
    )


def test_only_installed_actors_and_typed_inputs():
    menu = c.menu()
    assert len(menu["actors"]) == 246
    card = menu["actors"][0]
    x = attempt(card["actions"][0], "melee")
    for field in ("program", "cost", "eligible", "actor_state", "revision_token"):
        with pytest.raises(ValidationError):
            c.Strike(**x.model_dump(), **{field: True})
    current = encounter(card)
    row = current.draft.entities[0]
    assert c.verify_pin(current, row) == row.rule_actor
    for key in ("definition", "release"):
        other = row.model_copy(
            update=dict(rule_actor=row.rule_actor.model_copy(update={key: "stale"}))
        )
        with pytest.raises(c.ApplicationStateValidationError):
            c.verify_pin(current, other)
    assert "programs" not in menu


worker = pytest.mark.skipif(
    not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed worker"
)


@worker
def test_all_installed_deliveries_commit_and_undo_without_a_sheet():
    modes = 0
    for card in c.menu()["actors"]:
        saved = encounter(card)
        for action in card["actions"]:
            if "repeat" in action or "on_hit" in action:
                continue
            for mode in action["distances"]:
                x = attempt(action, mode)
                ask = c.resolve(saved, x, None)
                assert ask["decision"]["modifier"] == action["bonus"]
                x = answer(x, ask, [18])
                outcome = c.resolve(saved, x, None)
                damage = action["damage"]
                expected = 0
                for part in damage.get("components", [damage]):
                    if "fixed" not in part:
                        assert outcome["decision"]["average"] == part["average"]
                        x = answer(x, outcome, "average")
                        outcome = c.resolve(saved, x, None)
                    expected += part.get("fixed", part.get("average"))
                assert (
                    outcome.last_cast.hits == 1 and outcome.last_cast.damage == expected
                )
                assert outcome.entities[1].hp == 200 - expected
                assert len(outcome.expenditures) == 1
                assert (
                    outcome.expenditures[0].actor == "r"
                    and outcome.expenditures[0].units == 1
                )
                after = saved.model_copy(update=dict(revision=2, draft=outcome))
                with pytest.raises(c.Conflict, match="spent"):
                    c.resolve(
                        after, x.model_copy(update=dict(cast=uuid4(), revision=2)), None
                    )
                undone = c.cast_commit.undo(after, x.cast)
                assert undone.entities == saved.draft.entities
                assert undone.expenditures[0].voided
                modes += 1
    assert modes == 277


@worker
def test_prompt_ownership_damage_and_retry(monkeypatch):
    from apps.live_control_server.services import combat_cast

    card = next(v for v in c.menu()["actors"] if v["title"] == "Skeleton")
    bow = next(a for a in card["actions"] if "ranged" in a["distances"])
    x = attempt(bow, "ranged")
    saved = encounter(card)
    saved.draft.entities[1].temp_hp = 2
    current = [saved]
    monkeypatch.setattr(c, "checked_unit_of_work", nullcontext)
    monkeypatch.setattr(combat_cast, "_standard", lambda *_: current[0])

    def write(conn, **kw):
        assert current[0].revision == kw["expected_revision"]
        current[0] = current[0].model_copy(
            update=dict(
                revision=2,
                draft=c.cast_commit.CombatEncounterDraft.model_validate(kw["draft"]),
            )
        )
        return current[0]

    monkeypatch.setattr(c.cast_commit.repo, "cas_replace_draft", write)
    calls = []

    def run(value):
        return c.handle(
            SimpleNamespace(world_id=saved.world_id),
            1,
            None,
            saved.encounter_id,
            value,
            lambda: calls.append(True),
        )

    assert run(c.Roster(roster=True)) == c.menu()
    for bad in (
        dict(target="r"),
        dict(strike="other"),
        dict(revision=9),
        dict(mode="melee"),
    ):
        with pytest.raises(c.Conflict):
            run(x.model_copy(update=bad))
    long = x.model_copy(update=dict(long_range=True))
    assert run(long)["decision"]["pools"][0]["dice"] == 2
    x = answer(x, run(x), [20])
    with pytest.raises(c.Conflict):
        run(x.model_copy(update=dict(cast=uuid4())))
    damage = run(x)
    assert damage["decision"]["critical"] and "average" not in damage["decision"]
    assert current[0] is saved
    x = answer(x, damage, [3, 4])
    result = run(x)
    assert current[0].draft.entities[1].hp == 192
    assert current[0].draft.entities[1].temp_hp == 0
    assert result == run(x) and calls and len(current[0].draft.expenditures) == 1
    with pytest.raises(c.Conflict):
        run(x.model_copy(update=dict(defense="immunity")))


@worker
def test_miss_resistance_and_ineligible_turn():
    card = next(v for v in c.menu()["actors"] if v["title"] == "Skeleton")
    weapon = next(a for a in card["actions"] if "melee" in a["distances"])
    saved = encounter(card)

    miss = attempt(weapon, "melee")
    result = c.resolve(saved, answer(miss, c.resolve(saved, miss, None), [1]), None)
    assert result.entities == saved.draft.entities
    assert result.last_cast.hits == 0 and result.last_cast.damage == 0
    assert [cost.units for cost in result.expenditures] == [1]

    resist = attempt(weapon, "melee").model_copy(update=dict(defense="resistance"))
    hit = answer(resist, c.resolve(saved, resist, None), [17])
    result = c.resolve(saved, answer(hit, c.resolve(saved, hit, None), "average"), None)
    assert result.last_cast.hits == 1 and result.last_cast.damage == 3
    assert result.entities[1].hp == 197

    saved.draft.active_turn_entity_id = "t"
    with pytest.raises(c.Conflict, match="turn"):
        c.resolve(saved, miss, None)
    saved.draft.active_turn_entity_id = "r"
    saved.draft.entities[0].conditions = ["Stunned"]
    with pytest.raises(c.Conflict, match="Stunned"):
        c.resolve(saved, miss, None)


def test_previous_release_requires_exact_reconstruction():
    from copy import deepcopy

    _, data = c.installed()
    altered = deepcopy(data)
    previous = altered["previous"][0]
    key = previous["actions"].pop()
    with pytest.raises(ValueError, match="release changed"):
        c.previous_actions(altered)
    previous["actions"].append(key)
    altered["programs"][key]["ports"]["offer"]["cost"]["amount"] = 0
    with pytest.raises(ValueError, match="release changed"):
        c.previous_actions(altered)


@worker
def test_previous_creature_keeps_its_grants_without_gaining_actions():
    menu = c.menu()
    card = next(a for a in menu["actors"] if a["title"] == "Priest Acolyte")
    saved = encounter(card)
    row = saved.draft.entities[0]
    prior, second, third, fourth, fifth = menu["previous"]
    assert len(menu["previous"][fifth]) == 345
    assert len(menu["previous"][fourth]) == 327
    assert len(menu["previous"][third]) == 313
    assert len(menu["previous"][second]) == 265
    row.rule_actor = row.rule_actor.model_copy(update={"release": prior})
    assert c.verify_pin(saved, row).release == prior
    with pytest.raises(c.ApplicationStateValidationError):
        c.verify_pin(saved, row, adding=True)
    old, new = card["actions"]
    assert (
        old["key"] in menu["previous"][prior]
        and new["key"] not in menu["previous"][prior]
    )
    with pytest.raises(c.Conflict, match="listed attack"):
        c.resolve(saved, attempt(new, "melee"), None)
    x = attempt(old, "ranged")
    result = c.resolve(saved, answer(x, c.resolve(saved, x, None), [1]), None)
    assert result.last_cast.hits == 0 and len(result.expenditures) == 1
    assert result.entities[0].rule_actor.release == prior


@worker
def test_component_choices_and_defenses_are_bound_before_commit():
    card = next(a for a in c.menu()["actors"] if a["title"] == "Assassin")
    saved = encounter(card)
    saved.draft.entities[1].temp_hp = 2
    x = attempt(card["actions"][0], "ranged")
    for bad in (
        "normal",
        {},
        {"Piercing": "normal"},
        {"Poison": "normal", "Fire": "normal"},
    ):
        with pytest.raises(c.Conflict, match="damage type"):
            c.resolve(saved, x.model_copy(update={"defense": bad}), None)
    x = x.model_copy(
        update={"defense": {"Piercing": "resistance", "Poison": "immunity"}}
    )
    x = answer(x, c.resolve(saved, x, None), [20])
    first = c.resolve(saved, x, None)
    assert (
        first["decision"]["damage_type"] == "Piercing"
        and "average" not in first["decision"]
    )
    x = answer(x, first, [3, 4])
    second = c.resolve(saved, x, None)
    assert second["decision"]["damage_type"] == "Poison" and second["decision"][
        "pools"
    ] == [{"dice": 12, "sides": 6}]
    assert not saved.draft.expenditures
    with pytest.raises(c.Conflict):
        c.resolve(saved, answer(x, first, [2] * 12), None)
    with pytest.raises(c.Conflict):
        c.resolve(
            saved,
            x.model_copy(
                update={"defense": {"Piercing": "normal", "Poison": "immunity"}}
            ),
            None,
        )
    result = c.resolve(saved, answer(x, second, [2] * 12), None)
    assert result.entities[1].hp == 197 and result.entities[1].temp_hp == 0
    assert len(result.expenditures) == 1
    assert (
        c.cast_commit.undo(
            saved.model_copy(update=dict(revision=2, draft=result)), x.cast
        ).entities
        == saved.draft.entities
    )


def following(x, **changes):
    use = c.Use.model_validate(x.model_dump(include=set(c.Use.model_fields)))
    return x.model_copy(update=dict(prior=[*x.prior, use], answers=[], **changes))


@worker
def test_every_repeated_action_one_debit_and_whole_undo():
    total = 0
    for card in c.menu()["actors"]:
        for action in card["actions"]:
            if "repeat" not in action:
                continue
            saved = encounter(card)
            count = action["repeat"]["count"]
            x = attempt(action, next(iter(action["distances"])))
            if "on_hit" in action:
                x = x.model_copy(update=dict(property_value="Medium", immune=False))
            for i in range(count):
                x = answer(x, c.resolve(saved, x, None), [1])
                result = c.resolve(saved, x, None)
                if i + 1 < count:
                    assert result["decision"]["remaining"] == count - i - 1
                    assert result["decision"]["results"][-1]["hit"] is False
                    assert not saved.draft.expenditures
                    x = following(x)
            assert len(result.expenditures) == 1 and not result.last_cast.hits
            after = saved.model_copy(update=dict(revision=2, draft=result))
            assert c.cast_commit.undo(after, x.cast).expenditures[0].voided
            total += 1
    assert total == 50


@worker
@pytest.mark.parametrize("split", [False, True])
def test_repeat_history_early_finish_terminal_and_split(split):
    menu = c.menu()
    card = next(a for a in menu["actors"] if a["title"] == "Animated Armor")
    action = next(a for a in card["actions"] if "repeat" in a)
    saved = encounter(card)
    target = saved.draft.entities[1]
    saved.draft.entities.append(target.model_copy(update=dict(id="u", order=3)))
    target.temp_hp = 1
    if split:
        target.hp = 1
    x = attempt(action, "melee")
    x = answer(x, c.resolve(saved, x, None), [18])
    x = answer(x, c.resolve(saved, x, None), "average")
    result = c.resolve(saved, x, None)
    amount = action["damage"]["average"]
    assert result["decision"]["results"] == [
        dict(hit=True, target="t", hp=0 if split else 201 - amount)
    ]
    assert target.temp_hp == 1 and not saved.draft.last_cast
    early = c.resolve(saved, x.model_copy(update={"finish": True}), None)
    assert early.last_cast.hits == 1 and len(early.expenditures) == 1
    with pytest.raises(c.Conflict):
        c.resolve(saved, following(x, defense="immunity"), None)
    if split:
        with pytest.raises(c.Conflict):
            c.resolve(saved, following(x), None)
    y = following(x, target="u" if split else "t")
    with pytest.raises(c.Conflict):
        c.resolve(saved, y.model_copy(update=dict(cast=uuid4())), None)
    y = answer(y, c.resolve(saved, y, None), [18])
    y = answer(y, c.resolve(saved, y, None), "average")
    result = c.resolve(saved, y, None)
    assert result.last_cast.hits == 2 and len(result.expenditures) == 1
    assert result.entities[1].hp == (0 if split else 201 - amount * 2)
    assert result.entities[2].hp == (200 - amount if split else 200)
    assert (
        c.cast_commit.undo(
            saved.model_copy(update=dict(revision=2, draft=result)), x.cast
        ).entities
        == saved.draft.entities
    )
    saved.draft.entities[0].rule_actor = saved.draft.entities[0].rule_actor.model_copy(
        update=dict(release=list(menu["previous"])[1])
    )
    with pytest.raises(c.Conflict, match="listed attack"):
        c.resolve(saved, x, None)


@worker
def test_zero_damage_does_not_restore_the_previous_strike():
    card = next(a for a in c.menu()["actors"] if a["title"] == "Violet Fungus")
    action = next(a for a in card["actions"] if "repeat" in a)
    saved = encounter(card)
    saved.draft.entities[1].temp_hp = 2
    x = attempt(action, "melee").model_copy(update=dict(defense="resistance"))
    for roll in (8, 1):
        x = answer(x, c.resolve(saved, x, None), [18])
        x = answer(x, c.resolve(saved, x, None), [roll])
        result = c.resolve(saved, x, None)
        if roll == 8:
            assert result["decision"]["results"][0]["hp"] == 198
            x = following(x)
    assert result.entities[1].hp == 198 and result.entities[1].temp_hp == 0
    assert result.last_cast.hits == 2 and result.last_cast.damage == 4
    assert len(result.expenditures) == 1
    after = saved.model_copy(update=dict(revision=2, draft=result))
    assert c.cast_commit.undo(after, x.cast).entities == saved.draft.entities


def options_for(card, parent):
    actions = {v["key"]: v for v in card["actions"]}
    children = [actions[k] for k in parent["options"]]
    defenses = {
        p["kind"]: "normal"
        for a in children
        for p in a["damage"].get("components", [a["damage"]])
    }
    return children, defenses


@worker
def test_each_order_replays_chosen_profiles_and_undo():
    from itertools import product

    total = 0
    for card in c.menu()["actors"]:
        saved = encounter(card)
        for parent in card.get("combinations", []):
            children, defenses = options_for(card, parent)
            for order in product(children, repeat=parent["count"]):
                expected = 0
                x = attempt(order[0], next(iter(order[0]["distances"]))).model_copy(
                    update=dict(strike=parent["key"], defense=defenses)
                )
                if any("on_hit" in child for child in children):
                    x = x.model_copy(update=dict(property_value="Medium", immune=False))
                down = False
                for i, action in enumerate(order):
                    if i:
                        x = following(x)
                    x = x.model_copy(
                        update=dict(
                            child=action["key"],
                            mode=next(iter(action["distances"])),
                            close=True
                            if down and next(iter(action["distances"].values()))[0] > 5
                            else None,
                        )
                    )
                    ask = c.resolve(saved, x, None)
                    assert ask["decision"]["modifier"] == action["bonus"]
                    assert ask["decision"]["pools"][0]["dice"] == (2 if down else 1)
                    x = answer(x, ask, [18, 18] if down else [18])
                    down = down or "on_hit" in action
                    result = c.resolve(saved, x, None)
                    damage = action["damage"]
                    for part in damage.get("components", [damage]):
                        if "fixed" not in part:
                            assert result["decision"]["average"] == part["average"]
                            x = answer(x, result, "average")
                            result = c.resolve(saved, x, None)
                        expected += part.get("fixed", part.get("average"))
                    if i + 1 < len(order):
                        assert result["decision"]["results"][-1]["hp"] == 200 - expected
                        assert not saved.draft.expenditures
                assert (
                    result.last_cast.damage == expected
                    and result.entities[1].hp == 200 - expected
                )
                assert (
                    len(result.expenditures) == 1 and result.expenditures[0].units == 1
                )
                after = saved.model_copy(update=dict(revision=2, draft=result))
                assert (
                    c.cast_commit.undo(after, x.cast).entities == saved.draft.entities
                )
                total += 1
    assert total == 88


@worker
def test_choice_requires_current_grant_and_consistent_defenses():
    menu = c.menu()
    card = next(a for a in menu["actors"] if a["title"] == "Bandit Captain")
    (parent,) = card["combinations"]
    children, defs = options_for(card, parent)
    first, second = children
    saved = encounter(card)
    base = attempt(first, next(iter(first["distances"])))
    assert "child" not in base.model_dump()
    x = base.model_copy(
        update=dict(child=first["key"], strike=parent["key"], defense=defs)
    )
    for invalid in [
        dict(child=None),
        dict(child="foreign"),
        dict(strike=first["key"]),
        dict(defense={}),
    ]:
        with pytest.raises(c.Conflict):
            c.resolve(saved, x.model_copy(update=invalid), None)
    defs[second["damage"]["kind"]] = "immunity"
    x = answer(x, c.resolve(saved, x, None), [1])
    assert c.resolve(saved, x, None)["decision"]["remaining"] == 1
    y = following(x, child=second["key"], mode=next(iter(second["distances"])))
    with pytest.raises(c.Conflict, match="same defenses"):
        c.resolve(
            saved,
            y.model_copy(update=dict(defense=dict.fromkeys(defs, "normal"))),
            None,
        )
    y = answer(y, c.resolve(saved, y, None), [18])
    r = c.resolve(saved, y, None)
    if isinstance(r, dict):
        r = c.resolve(saved, answer(y, r, "average"), None)
    assert r.entities[1].hp == 200 and len(r.expenditures) == 1
    row = saved.draft.entities[0]
    row.rule_actor = row.rule_actor.model_copy(
        update=dict(release=list(menu["previous"])[2])
    )
    with pytest.raises(c.Conflict, match="listed attack"):
        c.resolve(saved, x, None)


@worker
def test_equal_melee_profiles_cannot_exchange_rolls_and_ranged_still_works():
    card = next(a for a in c.menu()["actors"] if a["title"] == "Guard Captain")
    (parent,) = card["combinations"]
    children, defenses = options_for(card, parent)
    javelin, sword = sorted(children, key=lambda a: "ranged" not in a["distances"])
    assert javelin["bonus"] == sword["bonus"]
    assert javelin["distances"]["melee"] == sword["distances"]["melee"]
    saved = encounter(card)
    x = attempt(javelin, "melee").model_copy(
        update=dict(child=javelin["key"], strike=parent["key"], defense=defenses)
    )
    first = answer(x, c.resolve(saved, x, None), [1])
    changed = first.model_copy(update=dict(child=sword["key"]))
    with pytest.raises(c.Conflict):
        c.resolve(saved, changed, None)
    second = following(first, mode="ranged", long_range=True)
    with pytest.raises(c.Conflict):
        c.resolve(
            saved,
            following(changed, mode="ranged", child=javelin["key"], long_range=True),
            None,
        )
    assert not saved.draft.expenditures
    result = c.resolve(
        saved, answer(second, c.resolve(saved, second, None), [1, 1]), None
    )
    assert len(result.expenditures) == 1 and not result.last_cast.hits
