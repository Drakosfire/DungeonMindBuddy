from uuid import uuid4
from apps.live_control_server.services import standard_actions as actions, cast_commit
import os
import pytest
from application_state.errors import ApplicationStateConflictError as Conflict
from apps.live_control_server.services import (
    standard_program as standard,
    action_economy,
    activations,
)
from tests.test_item_actions import setup

worker = pytest.mark.skipif(
    not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed worker replay"
)


@worker
def test_installed_menu():
    program = standard.program()
    assert len(program["roots"]) == 12
    assert {
        entry["label"]
        for entry in program["forms"].values()
        if entry["root"] in program["roots"]
    } == set(
        "Attack Dash Disengage Dodge Help Hide Influence Magic Ready Search Study Utilize".split()
    )
    for owner in ("Fighter 1", "Wizard 1"):
        saved, sheet, *_ = setup()
        t = action_economy.Turn(
            saved, "a", vars(sheet.sheet) | dict(classes=owner, level=1), [], "q"
        )
        assert t.summary()["attacks"] == 1
        assert not t.reason("ordinary")
        assert standard.project("extend", dict(speed=30))[0]["value"] == 30


@worker
def test_disengage_identity_and_other_costs():
    (granted,) = [k for k, g in activations.profiles().items() if not g.get("payment")]
    normal, cost = standard.project("ward", {})
    assert cost == "Disengage"
    assert standard.project("ward", {}, grant=granted, verified=[granted]) == (
        normal,
        granted,
    )
    for f in ("extend", "conceal"):
        assert (
            standard.program()["forms"][f]["root"]
            in standard.alternatives([granted])[granted]
        )
    with pytest.raises(Conflict):
        standard.project("ward", {}, grant=granted)
    with pytest.raises(Conflict):
        standard.project(
            "evade",
            dict(speed=30, incapacitated=False),
            grant=granted,
            verified=[granted],
        )
    for k in set(standard.program()["alternatives"]) - {granted}:
        with pytest.raises(Conflict):
            standard.project("ward", {}, grant=k, verified=[k])


@worker
def test_round_trip_impact():
    from apps.live_control_server.services.combat_items import actor

    saved, *_ = setup()
    dest = saved.draft.entities[1]
    target = actor(dest)
    roll = dict(faces=[20], advantage=False, disadvantage=False)
    result, cost = standard.project(
        "strike",
        dict(
            roll=roll,
            ac=15,
            target=dest.id,
            defender=target,
            distance=5,
            strength=3,
            proficiency=2,
        ),
    )
    assert cost == "Attack" and result["impact"]["allocation"]["taken"] == 4
    assert result["impact"]["life"]["hp"] == dest.hp - 4


@worker
def test_conceal_and_find():
    roll = dict(faces=[13], advantage=False, disadvantage=False, modifier=3)
    result, cost = standard.project(
        "conceal", dict(roll=roll, cover="total", unseen=True)
    )
    assert result["value"] == 16 and cost == "Hide"
    outcome, op = standard.project(
        "discover", dict(roll=roll, target="a", hidden_dc=16, skill="Perception")
    )
    assert outcome["kind"] == "found" and op == "ordinary"


@worker
def test_held_and_free_forms(monkeypatch):
    held = dict(choice="ward", triggered=True, active=True)
    assert standard.project("ward", {}, held=held)[1] == "respond"
    with pytest.raises(Conflict):
        standard.project("ward", {}, held=held | dict(triggered=False))
    assert standard.project("release", dict(owns=True))[1] is None
    ok = dict(
        status="projected",
        proof=standard.PIN,
        root=standard.program()["forms"]["release"]["root"],
    )
    for partial in (dict(operation=None), dict(result={})):
        monkeypatch.setattr(standard.attack_worker, "ask", lambda *_: ok | partial)
        with pytest.raises(Conflict):
            standard.project("release", dict(owns=True))


def test_timed_proof_rejects_malformed_lifetimes():
    from application_state.combat_encounters.effects import StandardTerm

    held = dict(
        kind="held", choice="cast", trigger="door opens", until="next_start", spell="a"
    )
    assert StandardTerm(**held).spell == "a"
    for edit in [
        dict(until="removed"),
        dict(choice="ward"),
        dict(spell=None),
        dict(value=2),
    ]:
        with pytest.raises(ValueError):
            StandardTerm(**(held | edit))


FIGHTER = dict(
    abilities={"str": 16},
    proficiency=2,
    speed="30 ft. (Walking)",
    level=1,
    classes="Fighter 1",
    skills={"Stealth": 2},
)
WIZARD = FIGHTER | dict(classes="Wizard 1", abilities={"str": 8})
BONOGO = FIGHTER | dict(classes="Rogue 5 / Fighter 1", level=6)


def act(
    saved,
    form,
    actor="a",
    target=None,
    stats=FIGHTER,
    grant=None,
    triggered=None,
    opportunity=False,
    equipment=None,
    **facts,
):
    x = actions.Use(
        actor=actor,
        target=target,
        revision=saved.revision,
        form=form,
        grant=grant,
        cast=uuid4(),
        facts=facts,
        commit=True,
        triggered=triggered,
        opportunity=opportunity,
    )
    draft = actions.settle(
        saved, x, stats, [], [grant] if grant else [], equipment=equipment
    )
    return type(saved).model_validate(
        saved.model_dump(mode="json", by_alias=True)
        | dict(
            draft=draft.model_dump(mode="json", by_alias=True),
            revision=saved.revision + 1,
        )
    )


def die(*faces):
    return dict(faces=faces, modifier=0)


@worker
@pytest.mark.parametrize("stats", [FIGHTER, WIZARD])
def test_level_one_movement_and_undo(stats):
    s = setup()[0]
    moved = act(s, "travel", stats=stats, feet=30)
    with pytest.raises(Conflict):
        act(moved, "travel", stats=stats, feet=1)
    dash = act(moved, "extend", stats=stats)
    assert dash.draft.effects.active[0].standard.value == 30
    with pytest.raises(Conflict):
        act(dash, "ward", stats=stats)
    after = act(dash, "travel", stats=stats, feet=12, surcharge=3)
    assert "15 ft left" in after.draft.last_cast.ability
    undone = cast_commit.undo(after, after.draft.last_cast.cast)
    assert undone.expenditures[-1].voided


@worker
def test_help_then_search_against_hidden_dc():
    s = act(
        setup()[0],
        "assist_roll",
        target="b",
        eligible=True,
        skill="Perception",
        proficient=True,
    )
    s.draft.active_turn_entity_id = "b"
    with pytest.raises(Conflict):
        act(s, "discover", "b", skill="Perception", roll=die(16), dc=15)
    found = act(s, "discover", "b", skill="Perception", roll=die(2, 16), dc=15)
    assert not found.draft.effects.active
    assert "Success" in found.draft.last_cast.ability
    s = act(setup()[0], "conceal", roll=die(14), cover="total", unseen=True)
    assert s.draft.effects.active[0].standard.value == 16
    s.draft.active_turn_entity_id = "b"
    found = act(s, "discover", "b", "a", skill="Perception", roll=die(16))
    assert not found.draft.effects.active
    assert (
        cast_commit.undo(found, found.draft.last_cast.cast)
        .effects.active[0]
        .standard.value
        == 16
    )


@worker
def test_reactions():
    s = act(setup()[0], "reserve", choice="strike", trigger="Door opens")
    s.draft.active_turn_entity_id = "b"
    with pytest.raises(Conflict):
        act(s, "ward", triggered=s.draft.effects.active[0].id)
    used = act(
        s,
        "strike",
        target="b",
        triggered=s.draft.effects.active[0].id,
        roll=die(20),
        distance=5,
    )
    assert used.draft.entities[1].hp == 8 and not used.draft.effects.active
    with pytest.raises(Conflict):
        act(
            used,
            "strike",
            target="b",
            opportunity=True,
            cause="movement",
            roll=die(20),
            distance=5,
        )
    safe = act(setup()[0], "ward")
    with pytest.raises(Conflict, match="provoke"):
        act(
            safe,
            "strike",
            "b",
            "a",
            opportunity=True,
            cause="movement",
            roll=die(20),
            distance=5,
        )


@worker
def test_checks_and_choices():
    s = setup()[0]
    held = act(
        s,
        "seize",
        target="b",
        free_hand=True,
        ability="strength",
        size_delta=0,
        distance=5,
        roll=die(12),
    )
    assert held.draft.effects.active[0].standard.value == 13
    held.draft.active_turn_entity_id = "b"
    with pytest.raises(Conflict):
        act(held, "travel", "b", feet=5, speed=30)
    assert not act(
        held, "escape", "b", "a", skill="Athletics", roll=die(13)
    ).draft.effects.active
    assert not act(held, "release", target="b").draft.effects.active
    assert (
        "push"
        in act(
            s,
            "displace",
            target="b",
            choice="push_5_feet",
            ability="strength",
            size_delta=0,
            distance=5,
            roll=die(10),
        ).draft.last_cast.ability.lower()
    )
    assert act(s, "recall", roll=die(8), skill="Nature", dc=17).draft.expenditures
    assert act(
        s, "request", target="b", intent="surrender", disposition="willing"
    ).draft.expenditures
    moved = act(s, "interact", object="Door", during="move", requires_action=False)
    with pytest.raises(Conflict):
        act(moved, "interact", object="Chest", during="action", requires_action=False)
    assert act(
        moved, "object", object="Door", test=False, outcome="Opens"
    ).draft.expenditures
    assert act(
        s, "ruling", intent="swing", test=True, skill="Acrobatics", roll=die(17), dc=15
    ).draft.expenditures


@worker
def test_grant_reuses_term():
    (grant,) = [k for k, g in activations.profiles().items() if not g.get("payment")]
    for key, facts in [
        ("extend", {}),
        ("ward", {}),
        ("conceal", dict(roll=die(19), unseen=True, cover="total")),
    ]:
        s = setup()[0]
        first = act(s, key, stats=BONOGO, grant=grant, **facts)
        assert first.draft.expenditures[0].pool == "bonus"
        t = action_economy.Turn(first, "a", BONOGO, [], "inspect", granted=[grant])
        view = actions.inspect(t, first.draft.entities[0], BONOGO, [grant])
        assert view["grants"][0]["hold"] == "Bonus Action spent this turn."
        normal = act(s, key, stats=BONOGO, **facts)
        assert (
            normal.draft.effects.active[0].standard
            == first.draft.effects.active[0].standard
        )
        assert act(first, "evade", stats=BONOGO).draft.expenditures[-1].pool == "action"


@worker
def test_wizard_zero_hit_and_dodge_loss():
    s = setup()[0]
    hit = act(s, "strike", target="b", stats=WIZARD, distance=5, roll=die(20))
    assert hit.draft.entities == s.draft.entities and hit.draft.last_cast.hits == 1
    assert (
        hit.draft.expenditures
        and cast_commit.undo(hit, hit.draft.last_cast.cast).expenditures[-1].voided
    )
    evade = act(s, "evade")
    a, b = evade.draft.entities
    assert actions.dodging(evade.draft, a)
    a.conditions = ["Grappled"]
    assert not actions.dodging(evade.draft, a)
    evade.draft.active_turn_entity_id = "b"
    assert act(
        evade,
        "displace",
        "b",
        "a",
        choice="prone",
        ability="dexterity",
        distance=5,
        size_delta=0,
        roll=die(11),
    )


@worker
def test_free_decision_cannot_consume_help():
    s = act(
        setup()[0],
        "assist_roll",
        target="b",
        eligible=True,
        skill="Arcana",
        proficient=True,
    )
    s.draft.active_turn_entity_id = "b"
    with pytest.raises(Conflict, match="unused roll"):
        act(
            s,
            "object",
            "b",
            object="Stone",
            test=False,
            outcome="glows",
            skill="Arcana",
            roll=die(1),
        )
    assert act(
        s, "object", "b", object="Stone", test=False, outcome="glows"
    ).draft.effects.active


@worker
def test_held_weapon_response_and_dodge():
    from apps.live_control_server.services import combat_items as c

    saved, sheet, x, items = setup()
    saved = act(saved, "reserve", choice="weapon", trigger="door opens")
    trigger = saved.draft.effects.active[0].id
    saved.draft.active_turn_entity_id = "b"
    saved = act(saved, "evade", "b")
    x = x.model_copy(
        update=dict(revision=saved.revision, triggered=trigger, visible=True)
    )
    q = c.resolve(saved, sheet, x, items, [])
    assert q["decision"]["pools"][0]["dice"] == 2
    x.answers.append(c.Answer(request=q["request"], value=[1, 1]))
    draft, _, units, label = c.resolve(saved, sheet, x, items, [])
    assert units == 1 and label == "Reaction" and draft.active_turn_entity_id == "b"
    assert [e.name for e in draft.effects.active] == ["Dodge"]
    assert draft.expenditures[-1].pool == "response"


@worker
def test_hidden_attacker_first_beam_only():
    from tests.test_live_attack import fixture, c

    saved, a, pair, sheet = fixture()
    saved.draft.active_turn_entity_id = "a"
    saved = act(saved, "conceal", cover="total", unseen=True, roll=die(18))
    a.selected = True
    a.revision = saved.revision
    a.targets = ["b", "b"]
    a.rulings = {"b": c.Ruling(scope="character")}
    binding = c.bind(pair, sheet, a)
    for count in (2, 1):
        q = c.evaluate(saved, a, binding)
        assert q["decision"]["kind"] == "attack"
        assert (q["decision"]["mode"] == "advantage") == (count == 2)
        a.answers.append(
            dict(request=q["request"], value=dict(d20=[1] * count, dice={}))
        )
    r = c.evaluate(saved, a, binding)
    assert "consumed" in r["events"][0] and "consumed" not in r["events"][1]
    assert not cast_commit.change(saved, a, r).effects.active


@worker
def test_dodge_applies_to_only_one_recipient_in_area():
    from tests.test_live_attack import fixture, c, Widget

    saved, a, pair, sheet = fixture(False)
    saved.draft.active_turn_entity_id = "b"
    saved = act(saved, "evade", "b")
    saved.draft.active_turn_entity_id = "a"
    fields = {
        "spellCastingClass0": "Wizard",
        "spellSource1": "Wizard",
        "spellCastingAbility0": "INT",
        "spellName1": "Acid Splash",
        "spellPage1": "PHB-2024 239",
        "spellSaveDC0": "15",
    }
    for span in pair[1].evidence.spans:
        if span.id == "spellAtkBonus0":
            span.locator = Widget(field="spellSaveDC0", occurrence=1)
        span.text = fields.get(span.locator.field, span.text)
    sheet.update(classes="Wizard 6", abilities={"int": 18}, attacks="")
    a.revision = saved.revision
    a.targets = ["a", "b"]
    a.rulings = {id: c.Ruling(scope="character", modifier=0) for id in a.targets}
    binding = c.bind(pair, sheet, a)
    r = c.evaluate(saved, a, binding)
    a.answers.append(dict(request=r["request"], value={"faces": [1, 1]}))
    for _ in range(2):
        r = c.evaluate(saved, a, binding)
        q = r["decision"]
        assert (q["mode"] == "advantage") == (q["target"] == "b")
        a.answers.append(
            dict(
                request=r["request"],
                value=dict(d20=[1, 20] if q["target"] == "b" else [1], dice={}),
            )
        )
    assert c.evaluate(saved, a, binding)["status"] == "proposal"


@worker
def test_verbal_spell_ends_hidden_even_without_an_attack():
    from apps.live_control_server.services import combat_cast as c, save_cast

    s = act(setup()[0], "conceal", unseen=True, cover="total", roll=die(15))
    x = c.Attempt(actor="a", cast=uuid4(), revision=2, version="a" * 64, occurrence="a")
    r = dict(ended=[], events=[], cast=str(x.cast), receipt="f" * 64, artifact="e" * 64)
    actions.finish_cast(s.draft, "a", dict(components="S"), r)
    assert r["ended"] == []
    spec = next(spec for spec in save_cast.catalog() if spec["name"] == "Acid Splash")
    actions.finish_cast(s.draft, "a", spec, r)
    draft = cast_commit.change(s, x, r)
    assert not draft.effects.active
    assert (
        cast_commit.undo(
            s.model_copy(update=dict(draft=draft, revision=3)), x.cast
        ).effects
        == s.draft.effects
    )


@worker
def test_dodge_requires_remaining_speed():
    from application_state.combat_encounters.effects import SpeedChange

    s = act(setup()[0], "evade")
    d = s.draft
    current = d.effects.active[0]
    reduced = current.model_copy(
        update=dict(
            id="slow",
            standard=None,
            speed=SpeedChange(
                action="slow",
                kind="reduce_speed",
                feet=30,
                include_special=True,
                expires="source_next_start",
            ),
        )
    )
    d.effects.active.append(reduced)
    assert not actions.dodging(d, d.entities[0])


@worker
def test_check_sight_only_for_designated_visible_targets():
    from apps.live_control_server.services import save_cast

    spells = {s["name"]: s["save"] for s in save_cast.catalog() if "save" in s}
    d = act(setup()[0], "conceal", unseen=True, cover="total", roll=die(15)).draft
    with pytest.raises(Conflict, match="hidden target"):
        actions.check_sight(d, spells["Chain Lightning"], ["a", "b"])
    actions.check_sight(d, spells["Chain Lightning"], ["b", "a"])
    actions.check_sight(d, spells["Meteor Swarm"], ["a", "b"])


@worker
@pytest.mark.parametrize("mixed", [False, True])
def test_held_spell_prepaid_at_ready_only(monkeypatch, mixed):
    from tests.test_paid_attack import wizard, transaction, c

    saved, a, pair, sheet = wizard()
    if mixed:
        from apps.live_control_server.services import spell_rosters
        from contracts.character_interpretation import Widget
        from types import SimpleNamespace
        from tests.test_class_occurrences import _book

        sheet.update(
            name="Reader",
            extraction="widgets",
            level=8,
            proficiency=3,
            classes="Wizard 5 / Warlock 3",
        )
        for key, text in [
            ("CLASS  LEVEL", sheet["classes"]),
            ("spellSlotHeader1", "4"),
        ]:
            pair[1].evidence.spans.append(
                SimpleNamespace(
                    id=key, page=5, text=text, locator=Widget(field=key, occurrence=1)
                )
            )
        _, menus = spell_rosters.sources(sheet["classes"], sheet["level"])
        sheet["spell_rosters"] = {
            "wizard": _book(menus["wizard"], 5, "spell_scorching_ray")
        }
    current, run, latest = transaction(monkeypatch, saved, a, pair, sheet)
    cost = "pact" if mixed else "slot:2"
    a.adjust = {"slot:2": 1, "slot:3": 0, "pact": 1} if mixed else {"2": 1, "3": 0}
    a.sequences = dict.fromkeys(a.adjust, 0)
    assert run()["status"] == "saved"
    a.adjust = None
    a.cast = uuid4()
    a.slot = 2
    a.revision = 2
    a.sequences = dict.fromkeys(a.sequences, 1)
    if mixed:
        a.payer = cost
    assert run()["decision"]["can_ready"]
    a.ready = "Opens the door"
    assert run() == run()
    s = current[0]
    (held,) = s.draft.effects.active
    assert held.concentration and latest(None, None, None, None, cost) == (2, 0)
    s.draft.active_turn_entity_id = "b"
    if mixed:
        assert latest(None, None, None, None, "slot:2") == (1, 1)
        a.payer = None
    a.triggered = held.id
    a.ready = None
    a.revision = s.revision
    a.cast = uuid4()
    a.sequences = None
    a.slot = 3
    with pytest.raises(Conflict):
        run()
    a.slot = 2
    offers = c.Offers(actor=a.actor, revision=a.revision, offers=a.version)
    assert run(offers)["rows"][0]["held"]["link"] == held.id
    state = s.draft.effects
    state.processed += 1
    state.retcon = "prior"
    assert "held" not in run(offers)["rows"][0]
    with pytest.raises(Conflict):
        run()
    assert current[0] is s and latest(None, None, None, None, cost) == (2, 0)
    state.processed -= 1
    state.retcon = None
    assert run()["decision"]["count"] == 3
    a.targets = ["b"] * 3
    a.rulings = {"b": c.Ruling(scope="character")}
    for i in range(3):
        r = run()
        assert r["decision"]["kind"] == "attack"
        a.answers.append(dict(request=r["request"], value={"d20": [1], "dice": {}}))
    assert run()["status"] == "saved"
    assert not current[0].draft.effects.active
    assert current[0].draft.expenditures[-1].pool == "response"
    assert latest(None, None, None, None, cost) == (2, 0)
    assert run(c.Undo(revision=current[0].revision, undo=a.cast))["status"] == "saved"
    assert current[0].draft.effects.active == [held]
    assert latest(None, None, None, None, cost) == (2, 0)


@worker
def test_level_one_attack_and_magic_providers():
    from tests.test_live_attack import fixture, c
    from tests.test_item_actions import c as items

    saved, fighter, op, equipment = setup()
    vars(fighter.sheet).update(FIGHTER | dict(abilities={"str": 16, "dex": 16}))
    del equipment[0]["reviews"][0]["observation"]["binding"]["rider"]
    for values in [[9], [4]]:
        ask = items.resolve(saved, fighter, op, equipment, [])
        op.answers.append(items.Answer(request=ask["request"], value=values))
    draft, stack, remaining, cost = items.resolve(saved, fighter, op, equipment, [])
    assert draft.entities[1].hp == 5 and cost == "Action"
    assert stack["key"] == "stack" and remaining == 1

    saved, attempt, pair, sheet = fixture(False)
    sheet.update(WIZARD | dict(abilities={"int": 16}, attacks="Fire Bolt · +5 · 1d10 Fire"))
    for span in pair[1].evidence.spans:
        span.text = {
            "ProfBonus": "+2", "spellCastingClass0": "Wizard",
            "spellCastingAbility0": "INT", "spellSource1": "Wizard",
            "spellSaveHit1": "+5", "spellAtkBonus0": "+5",
        }.get(span.id, span.text)
    with pytest.raises(Conflict):
        c.bind(pair, vars(fighter.sheet), attempt)
    binding = c.bind(pair, sheet, attempt)
    assert c.evaluate(saved, attempt, binding)["decision"]["count"] == 1
    attempt.targets = ["b"]
    attempt.rulings = {"b": c.Ruling(scope="character")}
    for value in [dict(d20=[10], dice={}), dict(faces=[4], apply=False)]:
        result = c.evaluate(saved, attempt, binding)
        attempt.answers.append(dict(request=result["request"], value=value))
    result = c.evaluate(saved, attempt, binding)
    assert result["events"][0]["life"]["hp"] == 36


@worker
@pytest.mark.parametrize("rolled,bonus,ends", [(9, 0, True), (9, 1, False), (8, 1, True)])
def test_damage_can_break_readied_spell_without_manual_modifier_review(rolled, bonus, ends):
    from application_state.combat_encounters.effects import StandardTerm
    from tests.test_live_attack import fixture, active, c

    saved, attempt, pair, sheet = fixture(False, [active("focus", "b", ["b"])])
    saved.draft.effects.active[0].standard = StandardTerm(
        kind="held", choice="cast", trigger="door opens", until="next_start", spell="a"
    )
    attempt.targets = ["b"]
    attempt.rulings = {"b": c.Ruling(scope="character", save=0)}
    binding = c.bind(pair, sheet, attempt)

    def equipment(actor, prop):
        assert actor == "b"
        if prop == "saving_throw":
            return {"base": 0, "value": bonus}

    def run():
        return c.evaluate(saved, attempt, binding, equipment=equipment if bonus else None)

    for response in [
        dict(d20=[10], dice={}),
        dict(faces=[2, 3], apply=False),
        dict(d20=[rolled], dice={}),
    ]:
        result = run()
        attempt.answers.append(dict(request=result["request"], value=response))
    result = run()
    assert result["status"] == "proposal"
    assert result["ended"] == (["focus"] if ends else [])
    assert bool(cast_commit.change(saved, attempt, result).effects.active) != ends
    assert attempt.rulings["b"].save == 0


@worker
def test_equipment_follows_the_roller():
    saved = setup()[0]
    calls = []

    def bonus(actor, prop):
        calls.append((actor, prop))
        return {"base": 2, "value": 3}

    facts = dict(roll=die(12), cover="total", unseen=True)
    hidden = act(saved, "conceal", equipment=bonus, **facts)
    assert hidden.draft.effects.active[0].standard.value == 15
    assert calls == [("a", "ability_check")]
    assert facts["roll"]["modifier"] == 0
    free = act(
        saved,
        "seize",
        target="b",
        free_hand=True,
        ability="strength",
        size_delta=0,
        distance=5,
        roll=die(12),
        equipment=bonus,
    )
    assert not (free.draft.effects and free.draft.effects.active)
    assert calls[1:] == [("b", "saving_throw")]


def test_no_synthetic_modifier_or_double_credit():
    from apps.live_control_server.services.combat_equipment import roll_modifier

    def included(actor, prop):
        return {"base": 4, "value": 4}

    assert roll_modifier(included, "b", "saving_throw", None) is None
    assert roll_modifier(included, "b", "saving_throw", -1) == -1
