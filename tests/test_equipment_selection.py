"""Accepted weapon identity through stock, attack, consequences and Undo."""

import os
from types import SimpleNamespace as NS
from uuid import uuid4
import pytest
from contracts.character_interpretation import Widget
from apps.live_control_server.services import (
    equipment_selection as m,
    combat_items as c,
    cast_commit,
)
from tests.test_equipment_recognition import printed, rec, resolve

pytestmark = pytest.mark.skipif(
    not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release"
)


def selected(sheet, weapons):
    fields = {"CLASS  LEVEL": sheet.classes, "ProfBonus": str(sheet.proficiency)}
    for i, k in enumerate(weapons):
        fields[f"weaponMastery{i}"] = k
    spans = [
        NS(id=k, page=1, text=v, locator=Widget(field=k, occurrence=1))
        for k, v in fields.items()
    ]
    r = NS(
        interpretation=NS(entries=[], unresolved=[], review="accepted"),
        evidence=NS(spans=spans),
    )
    return m.selection((NS(original=NS(reading=r)), r), vars(sheet))


def turn():
    saved, sheet, x, items = printed(
        "Dagger\nDagger\nMace\nHandaxe",
        "Dagger · +5 · 1d4+3 Piercing\nMace · +5 · 1d6+3 Bludgeoning\nHandaxe · +5 · 1d6+3 Slashing",
    )
    s = sheet.sheet
    s.classes = "Fighter 1"
    s.level = 1
    s.proficiency = 2
    s.abilities = dict(str=17, dex=14)
    rec.recognize(items, sheet, [])
    choices = selected(s, ["Mace", "Handaxe", "Dagger"])
    m.apply(items, choices)
    assert [i["recognition"]["mastery"] for i in items] == [
        "Nick",
        "Nick",
        "Sap",
        "Vex",
    ]
    x = x.model_copy(update=dict(mode="melee", feet=5, ammunition=None))
    return saved, sheet, x, items


def test_refuse_conflicts():
    _, sheet, _, items = turn()
    for keys in [["Mace"], ["Mace", "Handaxe", "Mace"], ["Dagger", "Other", "Mace"]]:
        assert not selected(sheet.sheet, keys)
    sheet.sheet.proficiency = 8
    assert not selected(sheet.sheet, ["Dagger", "Handaxe", "Mace"])


def advance(saved, draft):
    return type(saved).model_validate_json(
        saved.model_copy(
            update=dict(draft=draft, revision=saved.revision + 1)
        ).model_dump_json(by_alias=True)
    )


def test_distinct_light_strike():
    saved, sheet, x, items = turn()
    draft, *_ = resolve((saved, sheet, x, items), [2])
    updated = advance(saved, draft)
    assert draft.effects.active[0].standard.kind == "light"

    def next_attack(item):
        return x.model_copy(
            update=dict(
                item=items[item]["key"],
                cast=uuid4(),
                revision=updated.revision,
                answers=[],
            )
        )

    with pytest.raises(c.Conflict):
        c.resolve(updated, sheet, next_attack(0), items, [])
    op = next_attack(1)
    result, _, _, linkage = resolve((updated, sheet, op, items), [15], [2])
    assert result.entities[1].hp == 10
    assert result.expenditures[:-1] == draft.expenditures
    assert result.expenditures[-1].units == 0
    assert not result.effects.active
    final = advance(updated, result)
    with pytest.raises(c.Conflict):
        c.resolve(final, sheet, next_attack(0), items, [])
    assert linkage == "followup:light:" + str(x.cast)
    rows = [
        dict(
            version=n,
            operation=str(cast),
            stock_event=dict(
                encounter=str(saved.encounter_id),
                activation=activation,
                turn=final.draft.round,
                units=0,
            ),
        )
        for n, (cast, activation) in enumerate(
            [(x.cast, "Action"), (op.cast, linkage)], 1
        )
    ]
    windows = dict(turn="new", own="new")
    assert c.economy.legacy(final, "a", rows, windows) == []
    undone = cast_commit.undo(final, op.cast)
    assert undone.effects == draft.effects
    assert (
        c.economy.legacy(
            final.model_copy(update=dict(draft=undone)), "a", rows, windows
        )
        == []
    )


@pytest.mark.parametrize("i,kind", [(2, "outgoing"), (3, "against")])
def test_roll_window(i, kind):
    saved, sheet, x, items = turn()
    x = x.model_copy(update=dict(item=items[i]["key"]))
    draft, *_ = resolve((saved, sheet, x, items), [15], [2])
    updated = advance(saved, draft)
    from apps.live_control_server.services.standard_actions import attack_modifiers

    src, dst = draft.entities
    e = next(e for e in draft.effects.active if e.standard.kind == kind)
    assert attack_modifiers(draft, src, dst, None, True) == (
        (True, False, [e.id]) if i == 3 else (False, False, [])
    )
    assert attack_modifiers(draft, dst, src, None, True) == (
        (False, True, [e.id]) if i == 2 else (False, False, [])
    )
    undo = cast_commit.undo(updated, x.cast)
    assert undo.entities[1].hp == 12 and not undo.effects.active


def test_accepted_form_and_distinct_training():
    from tests.test_character_binding import accepted, sheet, widget, NameObject, b

    saved, snapshot, _, items = turn()
    fields = {
        "CLASS  LEVEL": "Fighter 1",
        "ProfBonus": "+2",
        "weaponMastery1": "Dagger",
        "weaponMastery2": "Handaxe",
        "weaponMastery3": "Mace",
    }
    pdf, _ = sheet([widget(k, v, FT=NameObject("/Tx")) for k, v in fields.items()])
    h, _, _ = accepted(pdf)
    choices = m.selection((h, b.replay(h)), vars(snapshot.sheet))
    assert len(choices) == 3
    for item in items:
        item["recognition"].pop("mastery")
    items[0]["recognition"]["binding"]["trained"] = False
    items[1]["stale"] = True
    items[2]["quantity"] = 0
    items[3]["recognition"]["binding"]["ready"] = False
    m.apply(items, choices)
    assert not any("mastery" in i["recognition"] for i in items)


def test_spend_arrow_and_persist_advantage():
    saved, sheet, x, items = printed(
        "Shortbow\nArrows (4)", "Shortbow · +5 · 1d6+3 Piercing"
    )
    s = sheet.sheet
    s.classes = "Rogue 1"
    s.level = 1
    s.proficiency = 2
    s.abilities = dict(str=10, dex=17)
    rec.recognize(items, sheet, [])
    m.apply(items, selected(s, ["Dagger", "Shortbow"]))
    draft, debit, units, _ = resolve((saved, sheet, x, items), [18], [1])
    assert units == 1 and debit["key"] == items[1]["key"]
    assert advance(saved, draft).draft.effects.active[0].standard.kind == "against"
    items[1]["quantity"] = 0
    with pytest.raises(c.Conflict):
        c.resolve(saved, sheet, x, items, [])


def test_next_then_back_still_uses_processed_start():
    saved, sheet, x, items = turn()
    op = x.model_copy(update={"item": items[3]["key"]})
    draft, *_ = resolve((saved, sheet, op, items), [14], [1])
    state = draft.effects
    t = state.history.ticks[0]
    state.history.ticks.extend(
        [
            t.model_copy(update=dict(id=k, actor=k, kind="turn.start"))
            for k in ["b", "a"]
        ]
    )
    state.processed += 2
    state.cursor += 1
    draft.active_turn_entity_id = "b"
    assert state.latest_actor() == "a"
    assert state.last_start("a") == "start:a"
    state.history.ticks.append(
        t.model_copy(update=dict(id="third", actor="b", kind="turn.start"))
    )
    assert state.latest_actor() == "b"


@pytest.mark.parametrize("level", [5, 11, 20])
def test_one_light_followup_across_all_regular_attacks(level):
    from apps.live_control_server.services.standard_actions import terms

    saved, sheet, x, items = turn()
    s = sheet.sheet
    s.classes = f"Fighter {level}"
    s.level = level
    s.proficiency = {5: 3, 11: 4, 20: 6}[level]
    s.attacks = s.attacks.replace("+5 ·", f"+{s.proficiency + 3} ·")
    for item in items:
        item.pop("recognition")
    rec.recognize(items, sheet, [])
    options = ["Mace", "Handaxe", "Dagger", "Longsword", "Club", "Longbow"]
    n = {5: 4, 11: 5, 20: 6}[level]
    choices = selected(s, options[:n])
    assert len(choices) == n
    m.apply(items, choices)
    assert items[0]["recognition"]["mastery"] == "Nick"

    def strike(now, index):
        return x.model_copy(
            update=dict(
                item=items[index]["key"],
                cast=uuid4(),
                revision=now.revision,
                answers=[],
            )
        )

    count = {5: 2, 11: 3, 20: 4}[level]
    for i in range(count):
        draft, _, _, linkage = resolve((saved, sheet, strike(saved, i % 2), items), [1])
        assert linkage == "Action"
        saved = advance(saved, draft)
        turn_view = c.economy.Turn(saved, x.actor, vars(s), [], "inspect")
        assert len(m.openings(turn_view)) == i + 1
        assert bool(m.follow(turn_view, items[1])) == (i + 1 == count)
    op = strike(saved, 1)
    extra, _, _, linkage = resolve((saved, sheet, op, items), [17], [3])
    assert linkage.startswith("followup:light:")
    assert extra.entities[1].hp == 9
    assert not terms(extra, x.actor, "light")
    assert extra.expenditures[:-1] == saved.draft.expenditures
    assert extra.expenditures[-1].units == 0
    final = advance(saved, extra)
    with pytest.raises(c.Conflict):
        c.resolve(final, sheet, strike(final, 0), items, [])
    prior = cast_commit.undo(final, op.cast)
    assert prior.effects == saved.draft.effects
    assert prior.expenditures[:-1] == saved.draft.expenditures
    assert prior.expenditures[-1].voided
    assert prior.entities == saved.draft.entities


def test_ranked_form_matches_only_complete_single_source(monkeypatch):
    from apps.live_control_server.services import attack_worker

    s = NS(classes="Rogue 12", level=12, proficiency=4)
    assert not selected(s, ["Shortbow", "Greatsword"])
    assert not selected(s, ["Shortbow"])
    assert not selected(s, ["Shortbow", "Dagger", "Mace"])
    assert not selected(s, ["Shortbow", "Shortbow"])
    assert len(selected(s, ["Shortbow", "Dagger"])) == 2
    s.classes = "Fighter 10 / Rogue 2"
    assert not selected(s, ["Shortbow", "Dagger"])
    s.classes = "Rogue 12"
    s.proficiency = 3
    assert not selected(s, ["Shortbow", "Dagger"])
    s.proficiency = 4
    s.level = 13
    assert not selected(s, ["Shortbow", "Dagger"])
    s.level = 12
    ask = attack_worker.ask
    for fault in (
        "extra",
        "property",
        "source",
        "count",
        "selected",
        "expanded",
        "event",
        "maximum",
        "window",
    ):

        def corrupt(data):
            reply = ask(data)
            if "ranked_selection" in data.get("rank_lookup", {}):
                row = next(iter(reply["groups"].values()))
                item = reply["grants"]["equipment_weapon_dagger"]
                if fault == "expanded":
                    row["eligible"] = sorted(
                        [*row["eligible"], "equipment_weapon_longsword"]
                    )
                if fault in ("event", "maximum"):
                    row[fault] = 9 if fault == "maximum" else "other"
                if fault == "window":
                    row["source"] = "other"
                if fault == "extra":
                    reply["grants"]["foreign"] = item
                if fault == "property":
                    item["definition"]["property"] = "Other"
                if fault == "source":
                    item["sources"] = ["other"]
                if fault == "count":
                    row["limit"] = True
                if fault == "selected":
                    row["selected"] = None
            return reply

        monkeypatch.setattr(attack_worker, "ask", corrupt)
        assert not selected(s, ["Shortbow", "Dagger"])


def test_revision_pins_higher_rank_accepted_fields_and_holds_missing_sources(
    monkeypatch,
):
    from tests.test_character_binding import accepted, sheet, widget, NameObject, b
    from tests.test_rank_release import snapshot

    _, _, _, items = turn()
    for item in items:
        item["recognition"].pop("mastery")
    record = snapshot("Fighter 4", 4)
    fields = {
        "CLASS  LEVEL": "Fighter 4",
        "ProfBonus": "+2",
        "weaponMastery1": "Dagger",
        "weaponMastery2": "Handaxe",
        "weaponMastery3": "Mace",
        "weaponMastery4": "Light Crossbow",
    }
    pdf, _ = sheet([widget(k, v, FT=NameObject("/Tx")) for k, v in fields.items()])
    history, _, _ = accepted(pdf)
    pair = history, b.replay(history)
    scope = NS(model_dump=lambda: dict(world_id="w", native_world_id="native"))
    user = NS(subject="reader")
    seen = []

    def load(pin):
        seen.append(pin)
        return pair

    monkeypatch.setattr(m.character_storage, "load", load)
    monkeypatch.setattr(m.character_storage, "_history", lambda conn, pin: load(pin))
    token = m.read(scope, user, record, items)
    assert token and token == m.read(scope, user, record, [], conn=object())
    assert (
        seen[0]
        == seen[1]
        == m.character_storage.Pin(
            world_id="w",
            native_world_id="native",
            owner_id="reader",
            pc_id=record.pc_id,
            revision=record.revision,
        )
    )
    assert [i["recognition"]["mastery"] for i in items] == [
        "Nick",
        "Nick",
        "Sap",
        "Vex",
    ]
    assert m.read(scope, user, snapshot("Wizard 4", 4), []) is None
    assert m.read(scope, user, snapshot("Fighter 2 / Rogue 2", 4), []) is None
    assert len(seen) == 2
    assert m.read(scope, user, snapshot("Fighter 3", 3), []) != token
    assert not m.selection(pair, vars(snapshot("Fighter 3", 3).sheet))


def test_loading_cannot_be_bypassed_by_another_light_strike():
    saved, sheet, x, items = printed(
        "Hand Crossbow\nCrossbow Bolts (3)\nDagger",
        "Hand Crossbow · +6 · 1d6+3 Piercing\nDagger · +6 · 1d4+3 Piercing",
    )
    s = sheet.sheet
    s.classes, s.level, s.proficiency = "Fighter 5", 5, 3
    s.abilities = dict(str=14, dex=17)
    rec.recognize(items, sheet, [])
    m.apply(items, selected(s, ["Dagger", "Hand Crossbow", "Mace", "Handaxe"]))
    first, *_ = resolve((saved, sheet, x, items), [1])
    saved = advance(saved, first)

    def op():
        return x.model_copy(
            update=dict(cast=uuid4(), revision=saved.revision, answers=[])
        )

    dagger = op().model_copy(
        update=dict(item=items[2]["key"], mode="melee", ammunition=None, feet=5)
    )
    second, *_ = resolve((saved, sheet, dagger, items), [1])
    saved = advance(saved, second)
    view = c.economy.Turn(saved, x.actor, vars(s), [], "inspect")
    assert m.follow(view, items[2])
    assert not m.follow(view, items[0])
    with pytest.raises(c.Conflict):
        c.resolve(saved, sheet, op(), items, [])


def test_single_class_rotation_against_previous_independent_item_domains():
    # Domain membership stays fixed for a starting class. Only the size changes.
    import json
    from apps.live_control_server.services import attack_worker

    old = json.loads((attack_worker.BUNDLE / "binding.json").read_bytes())["selection"]
    trials = 0
    projected = set()
    for track, prior in old.items():
        gains = {"fighter": (4, 10, 16), "barbarian": (4, 10)}.get(track, ())
        options = prior["allowed"]
        ring = sorted(options)
        for level in range(1, 21):
            sheet = NS(
                classes=f"{track.capitalize()} {level}",
                level=level,
                proficiency=2 + (level - 1) // 4,
            )
            n = prior["limit"] + sum(level >= gain for gain in gains)
            for i in range(len(ring)):
                keys = (ring[i:] + ring[:i])[:n]
                answer = selected(sheet, [options[k]["name"] for k in keys])
                assert answer == {k: options[k] for k in keys}
                item = dict(
                    recognition=dict(
                        binding=dict(definition=keys[0], ready=True, trained=True)
                    )
                )
                m.apply([item], answer)
                if "mastery" in item["recognition"]:
                    projected.add(keys[0])
                    assert (
                        item["recognition"]["mastery"] == options[keys[0]]["property"]
                    )
                trials += 1
    assert trials == 3220
    assert len(projected) == 18


def test_an_ordinary_continuation_can_consume_and_replace_a_roll_window():
    saved, sheet, x, items = printed(
        "Handaxe\nMace", "Handaxe · +6 · 1d6+3 Slashing\nMace · +6 · 1d6+3 Bludgeoning"
    )
    s = sheet.sheet
    s.classes, s.level, s.proficiency = "Fighter 5", 5, 3
    s.abilities = dict(str=17, dex=14)
    rec.recognize(items, sheet, [])
    m.apply(items, selected(s, ["Dagger", "Handaxe", "Mace", "Longsword"]))
    x = x.model_copy(update=dict(mode="melee", ammunition=None, feet=5))
    first, *_ = resolve((saved, sheet, x, items), [17], [1])
    saved = advance(saved, first)
    assert [e.standard.kind for e in first.effects.active] == ["against"]
    second = x.model_copy(
        update=dict(
            item=items[1]["key"], revision=saved.revision, answers=[], cast=uuid4()
        )
    )
    after, *_ = resolve((saved, sheet, second, items), [4, 18], [1])
    assert after.entities[1].hp == 4
    assert [e.standard.kind for e in after.effects.active] == ["outgoing"]
    assert cast_commit.undo(advance(saved, after), second.cast).effects == first.effects


def test_followup_spends_independent_die_and_cannot_reopen_on_restore():
    from apps.live_control_server.services import interventions

    saved, sheet, x, items = turn()
    s = sheet.sheet
    s.classes, s.level, s.proficiency = "Fighter 6", 6, 3
    s.attacks = s.attacks.replace("+5 ·", "+6 ·")
    for item in items:
        item.pop("recognition")
    rec.recognize(items, sheet, [])
    m.apply(items, selected(s, ["Mace", "Dagger", "Handaxe", "Club"]))

    def op(index):
        return x.model_copy(
            update=dict(
                item=items[index]["key"],
                cast=uuid4(),
                revision=saved.revision,
                answers=[],
            )
        )

    def ordinary():
        return advance(saved, resolve((saved, sheet, op(0), items), [1])[0])

    (key,) = interventions.profiles()

    def inspect(now):
        return c.economy.Turn(now, x.actor, vars(s), [], uuid4(), granted=["maneuver"])

    saved = ordinary()
    saved = ordinary()
    extra = op(1)

    def decide():
        return c.resolve(saved, sheet, extra, items, [], adjustment=key)

    for value in ([4], [1, 5], [2]):
        reply = decide()
        extra.answers.append(c.Answer(request=reply["request"], value=value))
    final = advance(saved, decide()[0])
    assert final.draft.entities[1].hp == 10
    assert interventions.quote(inspect(final), key)["remaining"] == 3
    assert m.used(inspect(final))
    undone = advance(final, cast_commit.undo(final, extra.cast))
    assert interventions.quote(inspect(undone), key)["remaining"] == 4
    assert m.follow(inspect(undone), items[1])
    assert not m.used(inspect(undone))

    account = inspect(final)
    decision = c.economy.Decision(
        actor=x.actor,
        revision=final.revision,
        cast=account.event,
        adjust="action",
        spend=False,
        reason="Correction",
        commit=True,
    )
    saved = advance(final, account.adjudicate(decision))
    assert m.used(inspect(saved))
    saved = ordinary()
    saved = ordinary()
    assert not m.openings(inspect(saved))
    with pytest.raises(c.Conflict):
        c.resolve(saved, sheet, op(1), items, [])
    ticks = saved.draft.effects.history.ticks
    ticks.append(
        ticks[-1].model_copy(update=dict(kind="turn.start", actor=x.actor, id="later"))
    )
    assert not m.used(inspect(saved))
    saved = ordinary()
    saved = ordinary()
    assert m.follow(inspect(saved), items[1])


def test_recorded_mixed_owners_share_one_tactical_result(monkeypatch):
    from application_state.player_sheets import FeatureChoices
    from tests.test_rank_release import snapshot

    saved, source, x, items = turn()
    for item in items:
        item["recognition"].pop("mastery")
    record = snapshot("Rogue 1 / Fighter 1", 2)
    sheet = record.sheet
    sheet.abilities = source.sheet.abilities
    sheet.starting_class = "fighter"
    scope = NS(model_dump=lambda: dict(world_id="w", native_world_id="native"))
    user = NS(subject="reader")
    monkeypatch.setattr(m.character_storage, "load", lambda pin: None)
    monkeypatch.setattr(m.character_storage, "_history", lambda conn, pin: None)
    a, b = "fighter_weapon_mastery", "rogue_weapon_mastery"
    dagger, mace, axe = ("equipment_weapon_" + k for k in ("dagger", "mace", "handaxe"))

    def pick(values):
        sheet.equipment_choices = FeatureChoices(
            program=m.ranked_selection.PROGRAM,
            picks={a: [mace, dagger, axe], b: values},
        )

    pick([dagger, axe])
    pin = m.read(scope, user, record, items)
    assert pin and pin == m.read(scope, user, record, [], conn=object())
    assert [i["recognition"]["mastery"] for i in items] == ["Nick", "Nick", "Sap", "Vex"]
    x = x.model_copy(update=dict(item=items[3]["key"]))
    draft, *_ = resolve((saved, record, x, items), [15], [2])
    assert sum(e.standard.kind == "against" for e in draft.effects.active) == 1
    undo = cast_commit.undo(advance(saved, draft), x.cast)
    assert undo.entities[1].hp == 12 and not undo.effects.active
    # Same union, different granting source. A stale stock check must fail.
    pick([mace, axe])
    other = m.read(scope, user, record, [])
    assert other and other != pin
    sheet.proficiency = 3
    assert m.read(scope, user, record, []) is None
    sheet.proficiency = 2
    sheet.equipment_choices.program = "1"*64
    assert m.read(scope, user, record, []) is None
    pick([axe, axe])
    assert m.read(scope, user, record, []) is None
    sheet.classes = "Fighter 1 / Wizard 1"
    sheet.starting_class = None
    sheet.equipment_choices = FeatureChoices(
        program=m.ranked_selection.PROGRAM, picks={a: [dagger, mace, axe]}
    )
    from apps.live_control_server.services import progression
    progression.validate_choices(sheet)
    assert m.read(scope, user, record, []) is None
    sheet.starting_class = "fighter"
    assert m.read(scope, user, record, [])
    sheet.extraction = "widgets"
    assert m.read(scope, user, record, []) is None


def test_explicit_owners_check_accepted_printed_fields(monkeypatch):
    from application_state.player_sheets import FeatureChoices
    from tests.test_character_binding import accepted, sheet, widget, NameObject, b
    from tests.test_rank_release import snapshot

    record = snapshot("Rogue 1 / Fighter 1", 2)
    record.sheet.starting_class = "fighter"
    record.sheet.extraction = "widgets"
    dagger, axe, mace = ("equipment_weapon_" + k for k in ("dagger", "handaxe", "mace"))
    record.sheet.equipment_choices = FeatureChoices(
        program=m.ranked_selection.PROGRAM,
        picks=dict(fighter_weapon_mastery=[dagger, axe, mace], rogue_weapon_mastery=[axe, dagger]),
    )
    scope = NS(model_dump=lambda: dict(world_id="w", native_world_id="native"))
    user = NS(subject="reader")
    for weapons, ok in [
        ([], True), (["Handaxe", "Dagger", "Mace"], True),
        (["Mace", "Dagger", "Handaxe", "Handaxe", "Dagger"], True),
        (["Mace", "Dagger", "Handaxe", "Mace"], False),
        (["Dagger", "Club", "Mace"], False), (["Dagger"], False),
    ]:
        fields = {"CLASS  LEVEL": record.sheet.classes, "ProfBonus": "+2"}
        fields.update({f"weaponMastery{i}": v for i, v in enumerate(weapons)})
        pdf, _ = sheet([widget(k, v, FT=NameObject("/Tx")) for k, v in fields.items()])
        history, _, _ = accepted(pdf)
        pair = history, b.replay(history)
        monkeypatch.setattr(m.character_storage, "load", lambda pin: pair)
        assert bool(m.read(scope, user, record, [])) == ok
        assert not m.selection(pair, vars(record.sheet))
