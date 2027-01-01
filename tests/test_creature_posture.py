"""Exercise real installed programs through the Combat service."""

from uuid import uuid4
import pytest
from tests.test_creature_actions import attempt, answer, encounter, worker, c
from apps.live_control_server.services import creature_posture, standard_actions

pytestmark = worker


def setup(title="Wolf", recipient="Skeleton"):
    menu = c.menu()
    cards = {a["title"]: a for a in menu["actors"]}
    card = cards[title]
    action = next(a for a in card["actions"] if "on_hit" in a)
    saved = encounter(card)
    if recipient:
        saved.draft.entities[1].rule_actor = saved.draft.entities[
            0
        ].rule_actor.model_copy(update=dict(definition=cards[recipient]["definition"]))
    return saved, attempt(action, next(iter(action["distances"])))


def perform(saved, x, face=18):
    x = answer(x, c.resolve(saved, x, None), [face])
    r = c.resolve(saved, x, None)
    if isinstance(r, dict):
        x = answer(x, r, "average")
        r = c.resolve(saved, x, None)
    return saved.model_copy(update=dict(revision=saved.revision + 1, draft=r))


def move(saved, form="posture", **facts):
    x = standard_actions.Use(
        actor="t",
        revision=saved.revision,
        form=form,
        facts=facts,
        cast=uuid4(),
        commit=True,
    )
    return x, creature_posture.movement(saved, x)


def test_qualifying_hit_then_stand_and_undo():
    saved, x = setup()
    after = perform(saved, x)
    target = after.draft.entities[1]
    assert target.hp < 200 and not target.conditions
    (effect,) = after.draft.effects.active
    assert effect.standard.kind == "prone" and effect.standard.origin_action == x.strike
    assert effect.target_ids == ["t"] and effect.source_id == "r"
    assert not standard_actions.terms(after.draft, "r", "prone")
    restored = c.cast_commit.undo(after, x.cast)
    assert (
        restored.entities == saved.draft.entities
        and restored.effects == saved.draft.effects
    )
    with pytest.raises(c.Conflict):
        move(after)
    after.draft.active_turn_entity_id = "t"
    with pytest.raises(c.Conflict):
        move(after, speed=60)
    _, crawl = move(after, "travel", feet=5)
    assert crawl.expenditures[-1].sequence == 10
    after = after.model_copy(update=dict(revision=3, draft=crawl))
    stand, upright = move(after)
    assert upright.expenditures[-1].sequence == 15 and not upright.effects.active
    back = c.cast_commit.undo(
        after.model_copy(update=dict(revision=4, draft=upright)), stand.cast
    )
    assert back.effects.active == [effect] and back.expenditures[-1].voided
    _, far = move(after, "travel", feet=5)
    with pytest.raises(c.Conflict):
        move(after.model_copy(update=dict(revision=4, draft=far)))


@pytest.mark.parametrize(
    "recipient,down",
    [("Assassin", True), ("Water Elemental", False), ("Stone Giant", False)],
)
def test_base_facts_are_bound_and_cannot_be_overridden(recipient, down):
    saved, x = setup(recipient=recipient)
    with pytest.raises(c.Conflict):
        c.resolve(
            saved, x.model_copy(update=dict(property_value="Tiny", immune=False)), None
        )
    after = perform(saved, x)
    assert bool(standard_actions.terms(after.draft, "t", "prone")) == down
    assert after.draft.entities[1].hp < 200


def test_observed_target_binds_even_equivalent_values_and_immunities():
    saved, x = setup(recipient=None)
    for args in [
        {},
        {"property_value": "Medium"},
        {"immune": False},
        {"immune": False, "property_value": "undefined"},
    ]:
        with pytest.raises(c.Conflict):
            c.resolve(saved, x.model_copy(update=args), None)
    known = x.model_copy(update=dict(immune=False, property_value="Medium"))
    pending = answer(known, c.resolve(saved, known, None), [18])
    for args in [dict(immune=True), dict(property_value="Small")]:
        with pytest.raises(c.Conflict):
            c.resolve(saved, pending.model_copy(update=args), None)
    for args, down in [
        (dict(immune=True), False),
        (dict(property_value="Large"), False),
        (dict(defense="immunity"), True),
    ]:
        after = perform(saved, known.model_copy(update=args))
        assert bool(standard_actions.terms(after.draft, "t", "prone")) == down
        assert (after.draft.entities[1].hp == 200) == down
    assert not standard_actions.terms(perform(saved, known, 1).draft, "t", "prone")


def test_posture_changes_future_rolls_without_reapplication():
    saved, x = setup("Stone Giant")
    after = perform(saved, x)
    # A different, fresh action window with the same two actors.
    after.draft.expenditures = []
    later = x.model_copy(update=dict(cast=uuid4(), revision=2))
    with pytest.raises(c.Conflict, match="within"):
        c.resolve(after, later, None)
    for close, hit in [(True, True), (False, False)]:
        test = later.model_copy(update=dict(close=close))
        prompt = c.resolve(after, test, None)
        assert prompt["decision"]["pools"][0]["dice"] == 2
        test = answer(test, prompt, [18, 1])
        r = c.resolve(after, test, None)
        if hit:
            test = answer(test, r, "average")
            r = c.resolve(after, test, None)
        assert (
            r.last_cast.hits == int(hit)
            and r.effects.active == after.draft.effects.active
        )
    after.draft.active_turn_entity_id = "t"
    skeleton = next(a for a in c.menu()["actors"] if a["title"] == "Skeleton")
    action = skeleton["actions"][0]
    use = attempt(action, next(iter(action["distances"]))).model_copy(
        update=dict(actor="t", target="r", revision=2)
    )
    after.draft.entities[0].ac = 12
    assert c.resolve(after, use, None)["decision"]["pools"][0]["dice"] == 2


def test_every_conditional_profile_across_entire_roster():
    # Keep HP and AC constant to isolate the printed predicate even on frail targets.
    menu = c.menu()
    count = 0
    for source in menu["actors"]:
        for action in source["actions"]:
            if "repeat" in action or not (rule := action.get("on_hit")):
                continue
            test = rule["when"]
            saved = encounter(source)
            for recipient in menu["actors"]:
                dst = saved.draft.entities[1]
                dst.rule_actor = saved.draft.entities[0].rule_actor.model_copy(
                    update=dict(definition=recipient["definition"])
                )
                facts = recipient["subject"]
                eligible = {
                    v in test["accept"] for v in facts["properties"][test["property"]]
                }
                assert len(eligible) == 1
                down = (
                    eligible.pop() and not facts["immunities"][rule["grant"]["label"]]
                )
                x = attempt(action, next(iter(action["distances"])))
                after = perform(saved, x)
                assert after.draft.entities[1].hp == 200 - action["damage"]["average"]
                assert bool(standard_actions.terms(after.draft, "t", "prone")) == down
                assert len(after.draft.expenditures) == 1
                count += 1
    assert count == 18 * 246


@pytest.mark.parametrize("team", ["pc", "enemy"])
def test_zero_hp_replaces_managed_posture_and_undo_restores_it_once(team):
    saved, x = setup(recipient=None)
    saved.draft.entities[1].team = team
    x = x.model_copy(update=dict(property_value="Medium", immune=False))
    after = perform(saved, x)
    after.draft.entities[1].hp = 1
    after.draft.expenditures = []
    down = after.draft.effects.active[0]
    attack = x.model_copy(update=dict(cast=uuid4(), revision=2))
    attack = answer(attack, c.resolve(after, attack, None), [18, 18])
    attack = answer(attack, c.resolve(after, attack, None), "average")
    updated = c.resolve(after, attack, None)
    target = updated.entities[1]
    assert target.hp == 0 and target.defeated == (team == "enemy")
    assert target.conditions == (["Unconscious", "Prone"] if team == "pc" else [])
    assert not updated.effects.active
    back = c.cast_commit.undo(
        after.model_copy(update=dict(revision=3, draft=updated)), attack.cast
    )
    assert back.effects.active == [down] and back.entities == after.draft.entities


def repeated():
    card = next(a for a in c.menu()["actors"] if a["title"] == "Ankylosaurus")
    parent = next(a for a in card["actions"] if "repeat" in a)
    child = next(a for a in card["actions"] if a["title"] == parent["repeat"]["title"])
    saved = encounter(card)
    x = attempt(parent, "melee").model_copy(
        update=dict(property_value="Medium", immune=False)
    )
    return saved, x, child


def hit(saved, x, faces):
    prompt = c.resolve(saved, x, None)
    assert prompt["decision"]["pools"] == [dict(dice=len(faces), sides=20)]
    x = answer(x, prompt, faces)
    return answer(x, c.resolve(saved, x, None), "average")


@pytest.mark.parametrize("case", ["same", "split", "terminal", "far"])
def test_provisional_grant_and_atomic_undo(case):
    from tests.test_creature_actions import following

    saved, x, child = repeated()
    target = saved.draft.entities[1]
    saved.draft.entities.append(target.model_copy(update=dict(id="u", order=3)))
    if case == "terminal":
        target.hp = 10
    initial = saved.draft.model_dump()
    first = hit(saved, x, [18])
    interim = c.resolve(saved, first, None)
    assert interim["decision"]["results"][0]["posture"] == child["key"]
    assert saved.draft.model_dump() == initial
    early = c.resolve(saved, first.model_copy(update={"finish": True}), None)
    assert early.effects.active[0].standard.origin_action == child["key"]
    assert saved.draft.model_dump() == initial
    with pytest.raises(c.Conflict):
        c.resolve(saved, following(first), None)
    split = case == "split"
    second = following(
        first, target="u" if split else "t", close=None if split else case != "far"
    )
    second = hit(saved, second, [18] if split else [18, 17])
    result = c.resolve(saved, second, None)
    assert len(result.expenditures) == 1
    effects = result.effects.active if result.effects else []
    assert [e.target_ids for e in effects] == (
        [] if case == "terminal" else [["t"], ["u"]] if split else [["t"]]
    )
    assert all(e.standard.origin_action == child["key"] for e in effects)
    assert len({e.id for e in effects}) == len(effects)
    after = saved.model_copy(update=dict(revision=2, draft=result))
    restored = c.cast_commit.undo(after, x.cast)
    assert restored.entities == saved.draft.entities
    assert restored.effects == saved.draft.effects
    assert restored.expenditures[0].voided


def test_missed_attack_does_not_authorize_proximity_or_a_new_historical_grant():
    from tests.test_creature_actions import following

    saved, x, _ = repeated()
    first = answer(x, c.resolve(saved, x, None), [1])
    assert "posture" not in c.resolve(saved, first, None)["decision"]["results"][0]
    with pytest.raises(c.Conflict):
        c.resolve(saved, following(first, close=True), None)
    assert c.resolve(saved, following(first), None)["decision"]["pools"][0]["dice"] == 1
    src = saved.draft.entities[0]
    src.rule_actor = src.rule_actor.model_copy(
        update=dict(release=list(c.menu()["previous"])[-1])
    )
    with pytest.raises(c.Conflict):
        c.resolve(saved, x, None)


def test_three_strikes_return_to_first_recipient_preserves_both_grants():
    from tests.test_creature_actions import following, options_for

    card = next(a for a in c.menu()["actors"] if a["title"] == "Djinni")
    (parent,) = card["combinations"]
    options, defenses = options_for(card, parent)
    bolt = next(a for a in options if "on_hit" in a)
    saved = encounter(card)
    saved.draft.entities.append(
        saved.draft.entities[1].model_copy(update=dict(id="u", order=3))
    )
    x = attempt(bolt, "ranged").model_copy(
        update=dict(
            child=bolt["key"],
            strike=parent["key"],
            defense=defenses,
            property_value="Medium",
            immune=False,
        )
    )
    first = hit(saved, x, [18])
    second = hit(saved, following(first, target="u"), [18])
    progress = c.resolve(saved, second, None)["decision"]
    assert [(r["target"], r["posture"]) for r in progress["results"]] == [
        ("t", bolt["key"]),
        ("u", bolt["key"]),
    ]
    with pytest.raises(c.Conflict, match="within"):
        c.resolve(saved, following(second, target="t"), None)
    third = hit(saved, following(second, target="t", close=True), [18, 1])
    final = c.resolve(saved, third, None)
    amount = bolt["damage"]["average"]
    assert [r.hp for r in final.entities[1:]] == [200 - 2 * amount, 200 - amount]
    assert [e.target_ids for e in final.effects.active] == [["t"], ["u"]]
    assert len(final.expenditures) == 1
    undo = c.cast_commit.undo(
        saved.model_copy(update=dict(revision=2, draft=final)), x.cast
    )
    assert undo.entities == saved.draft.entities and undo.effects == saved.draft.effects
