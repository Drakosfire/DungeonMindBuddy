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
        defense="normal",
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
    assert len(menu["actors"]) == 152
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
            for mode in action["distances"]:
                x = attempt(action, mode)
                ask = c.resolve(saved, x, None)
                assert ask["decision"]["modifier"] == action["bonus"]
                x = answer(x, ask, [18])
                outcome = c.resolve(saved, x, None)
                damage = action["damage"]
                if "fixed" not in damage:
                    assert outcome["decision"]["average"] == damage["average"]
                    outcome = c.resolve(saved, answer(x, outcome, "average"), None)
                expected = damage.get("fixed", damage.get("average"))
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
    assert modes == 181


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
