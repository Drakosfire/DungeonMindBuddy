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
    assert len(result.expenditures) == len(draft.expenditures)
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
