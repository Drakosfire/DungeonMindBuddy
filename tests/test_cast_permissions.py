"""Pinned sheet to read-only offers and back through the release worker."""

import os
from types import SimpleNamespace as NS

import pytest

from apps.live_control_server.services import combat_cast as c
from contracts.character_interpretation import Widget
from tests.test_paid_attack import transaction, wizard

pytestmark = pytest.mark.skipif(
    not os.getenv("BUDDY_ATTACK_WORKER"), reason="release worker"
)


def actor(name, page, damage):
    saved, a, pair, sheet = wizard()
    sheet.update(
        classes="Sorcerer 6",
        level=6,
        abilities={"cha": 16},
        attacks=f"{name} · +6 · {damage}" if damage else "",
    )
    fields = pair[1].evidence.spans
    for span in fields:
        span.text = {
            "spellName1": name,
            "spellPage1": f"PHB-2024 {page}",
            "spellCastingClass0": "Sorcerer",
            "spellSource1": "Sorcerer",
            "spellCastingAbility0": "CHA",
            "spellAtkBonus0": "+6",
            "spellSaveHit1": "+6" if damage else "DEX 14",
        }.get(span.id, span.text)
    for key, text in [("spellSaveDC0", "14"), ("spellSlotHeader1", "4 Slots OOOO")]:
        fields.append(
            NS(id=key, page=5, text=text, locator=Widget(field=key, occurrence=1))
        )
    return saved, a, pair, sheet


def offers(a):
    return c.Offers(revision=a.revision, actor=a.actor, offers=a.version)


@pytest.mark.parametrize(
    "name,page,damage,tier",
    [
        ("Ray of Frost", 311, "2d8 Cold", 0),
        ("Shocking Grasp", 316, "2d8 Lightning", 0),
        ("Lightning Bolt", 292, None, 3),
        ("Thunderwave", 334, None, 1),
    ],
)
def test_transfer(monkeypatch, name, page, damage, tier):
    saved, a, pair, sheet = actor(name, page, damage)
    current, run, latest = transaction(monkeypatch, saved, a, pair, sheet)
    assert run(offers(a))["rows"] == [
        {"occurrence": a.occurrence, "name": name, "paid": bool(tier)}
    ]
    assert current[0] == saved
    if tier:
        levels = [str(r["level"]) for r in run()["pools"]]
        a.sequences = dict.fromkeys(levels, 0)
        a.adjust = dict.fromkeys(levels, 1)
        assert run()["status"] == "saved"
        a.adjust = None
        a.sequences = dict.fromkeys(levels, 1)
        a.revision = 2
        a.slot = tier
    assert run()["decision"]["kind"] == "targets"
    a.targets = ["b"]
    a.rulings = {"b": c.Ruling(scope="character", modifier=1 if tier else None)}
    a.requirements_checked = True
    for _ in range(5):
        result = run()
        if result["status"] == "saved":
            break
        q = result["decision"]
        if q["kind"] == "damage":
            answer = {"faces": [3] * q["count"]}
            if not tier:
                answer["apply"] = False
        else:
            assert q["kind"] == ("save" if tier else "attack")
            if tier:
                assert q["dc"] == 14
            answer = {"d20": [5 if tier else 14], "dice": {}}
        a.answers.append({"request": result["request"], "value": answer})
    assert result["status"] == "saved"
    assert current[0].draft.entities[1].hp < 40
    assert run() == result
    a.revision = current[0].revision
    assert len(run(offers(a))["rows"]) == 1
    if tier:
        assert latest(None, None, None, None, f"slot:{tier}") == (2, 0)
    assert run(c.Undo(undo=a.cast, revision=a.revision))["status"] == "saved"
    assert current[0].draft.entities[1].hp == 40
    if tier:
        assert latest(None, None, None, None, f"slot:{tier}") == (3, 1)


def test_recheck(monkeypatch):
    saved, a, pair, sheet = actor("Ray of Frost", 311, "2d8 Cold")
    _, run, _ = transaction(monkeypatch, saved, a, pair, sheet)
    assert run(offers(a))["rows"]
    spans = pair[1].evidence.spans
    next(x for x in spans if x.id == "spellSource1").text = "Other"
    assert not run(offers(a))["rows"]
    with pytest.raises(c.Conflict):
        run()
    pair[1].interpretation.review = "pending"
    with pytest.raises(c.Conflict):
        run(offers(a))


def ranger():
    saved, a, pair, sheet = actor("Fire Bolt", 274, "2d10 Fire")
    sheet.update(
        classes="Ranger 6",
        species="Tiefling",
        abilities={"wis": 14, "cha": 8, "int": 12},
        attacks="Fire Bolt · +5 · 2d10 Fire",
    )
    spans = pair[1].evidence.spans
    for s in spans:
        s.text = {
            "spellCastingClass0": "Ranger",
            "spellSource1": "Fiendish Legacy Spells",
            "spellCastingAbility0": "WIS",
            "spellAtkBonus0": "+5",
            "spellSaveHit1": "+5",
        }.get(s.id, s.text)
    for k, v in {
        "RACE": "Tiefling",
        "spellName2": "Cure Wounds",
        "spellSource2": "Ranger",
        "spellPage2": "PHB-2024 259",
        "spellName3": "Hellish Rebuke",
        "spellSource3": "Fiendish Legacy Spells",
        "spellPage3": "PHB-2024 284",
    }.items():
        spans.append(NS(id=k, page=5, text=v, locator=Widget(field=k, occurrence=1)))
    return saved, a, pair, sheet


def test_origin_and_class_on_one_page(monkeypatch):
    saved, a, pair, sheet = ranger()
    saved.draft.entities[1].hp = 15
    current, run, latest = transaction(monkeypatch, saved, a, pair, sheet)
    assert [(r["name"], r["paid"]) for r in run(offers(a))["rows"]] == [
        ("Fire Bolt", False),
        ("Cure Wounds", True),
    ]
    assert run()["decision"]["kind"] == "targets"
    a.targets = ["b"]
    a.rulings = {"b": c.Ruling(scope="character")}
    a.requirements_checked = True
    q = run()
    assert q["decision"]["bonus"] == 5
    a.answers = [{"request": q["request"], "value": {"d20": [14], "dice": {}}}]
    q = run()
    assert q["decision"]["count"] == 2
    a.answers.append(
        {"request": q["request"], "value": {"faces": [2, 3], "apply": False}}
    )
    assert run()["status"] == "saved"
    assert current[0].draft.entities[1].hp == 10 and not current[0].draft.pools
    assert run(c.Undo(undo=a.cast, revision=2))["status"] == "saved"
    a.occurrence = "spellName2"
    assert c.bind(pair, sheet, a)[2]["score"] == 14


def test_origin_uses_its_own_attack_and_unique_ability():
    _, a, pair, sheet = ranger()
    sheet["abilities"].update(cha=14)
    assert c.bind(pair, sheet, a)[2]["status"] == "choice"
    a.origin_ability = "Charisma"
    next(s for s in pair[1].evidence.spans if s.id == "spellAtkBonus0").text = "+7"
    assert c.bind(pair, sheet, a)[2]["ability"] == "Charisma"
    a.origin_ability = "Intelligence"
    with pytest.raises(c.Conflict):
        c.bind(pair, sheet, a)


@pytest.mark.parametrize("defect", ["duplicate", "unknown", "species", "source"])
def test_origin_conflicts(defect):
    _, a, pair, sheet = ranger()
    spans = {s.id: s for s in pair[1].evidence.spans}
    if defect == "duplicate":
        spans["spellName3"].text = "Fire Bolt"
        spans["spellPage3"].text = "PHB-2024 274"
    if defect == "unknown":
        spans["spellName3"].text = "Unknown"
    if defect == "species":
        spans["RACE"].text = sheet["species"] = "Human"
    if defect == "source":
        spans["spellSource1"].text = "Ranger"
    with pytest.raises(c.Conflict):
        c.bind(pair, sheet, a)


def check_healing(monkeypatch, setup, modifier):
    saved, a, pair, sheet = setup
    saved.draft.entities[1].hp = 15
    current, run, latest = transaction(monkeypatch, saved, a, pair, sheet)
    options = run()["pools"]
    a.sequences = {str(r["level"]): 0 for r in options}
    a.adjust = dict.fromkeys(a.sequences, 1)
    assert run()["status"] == "saved"
    a.adjust = None
    a.revision = 2
    a.sequences = dict.fromkeys(a.sequences, 1)
    a.slot = 1
    assert run()["decision"]["modifier"] == modifier
    a.targets = ["b"]
    a.rulings = {"b": c.Ruling(scope="character")}
    a.requirements_checked = True
    q = run()
    assert q["decision"]["kind"] == "healing"
    a.answers = [{"request": q["request"], "value": {"faces": [2, 3]}}]
    assert run()["status"] == run()["status"] == "saved"
    assert current[0].draft.entities[1].hp == 20 + modifier
    next_offer = next(
        row
        for row in run(offers(a).model_copy(update={"revision": 3}))["rows"]
        if row["occurrence"] == a.occurrence
    )
    assert next_offer["reason"] == "Spell slot spent this turn."
    current[0].draft.entities[0].conditions = ["Ward"]
    repeat = run(offers(a).model_copy(update={"revision": 3}))
    assert (
        next(row for row in repeat["rows"] if row["occurrence"] == a.occurrence)[
            "reason"
        ]
        == "Spell slot spent this turn."
    )
    current[0].draft.entities[0].conditions = []
    assert latest(None, None, None, None, "slot:1") == (2, 0)
    assert run(c.Undo(undo=a.cast, revision=3))["status"] == "saved"
    assert current[0].draft.entities[1].hp == 15
    assert latest(None, None, None, None, "slot:1") == (3, 1)


def test_ranger_heal(monkeypatch):
    setup = ranger()
    setup[1].occurrence = "spellName2"
    check_healing(monkeypatch, setup, 2)


@pytest.mark.parametrize("line", ["", "Fire Bolt · +5 · 1d10 Fire"])
def test_tied_origin_requires_valid_printed_attack(line):
    _, a, pair, sheet = ranger()
    sheet["abilities"]["cha"] = 14
    sheet["attacks"] = line
    with pytest.raises(c.Conflict):
        c.bind(pair, sheet, a)
    assert [r["name"] for r in c.available(pair, sheet, offers(a))["rows"]] == [
        "Cure Wounds"
    ]


def mixed():
    saved, a, pair, sheet = actor("Healing Word", 284, None)
    sheet.update(classes="Bard 5 / Fighter 1", abilities={"cha": 18})
    spans = pair[1].evidence.spans
    for span in spans:
        span.text = {
            "spellSource1": "Bard",
            "spellCastingClass0": "Bard",
            "spellSaveDC0": "15",
            "spellSaveHit1": "--",
            "spellAtkBonus0": "+7",
        }.get(span.id, span.text)
    spans.append(
        NS(
            id="classes",
            page=1,
            text=sheet["classes"],
            locator=Widget(field="CLASS  LEVEL", occurrence=1),
        )
    )
    return saved, a, pair, sheet


def test_mixed_healing(monkeypatch):
    setup = mixed()
    _, a, pair, sheet = setup
    assert c.available(pair, sheet, offers(a))["rows"] == [
        {"occurrence": a.occurrence, "name": "Healing Word", "paid": True}
    ]
    check_healing(monkeypatch, setup, 4)


@pytest.mark.parametrize(
    "classes",
    [
        "Bard 4 / Fighter 2",
        "Bard 5 / Bard 1",
        "Bard 5 / Wizard 1",
        "Bard 3 / Fighter 3",
        "Bard 5 / Fighter 0",
        "Bard 5 / Fighter 2",
    ],
)
def test_unverified_pool_or_class(classes):
    _, a, pair, sheet = mixed()
    sheet["classes"] = classes
    pair[1].evidence.spans[-1].text = classes
    with pytest.raises(c.Conflict):
        c.bind(pair, sheet, a)


def test_other_actor_sheet_only():
    _, a, pair, sheet = mixed()
    sheet["classes"] = "Fighter 2 / Bard 4"
    spans = pair[1].evidence.spans
    spans[-1].text = sheet["classes"]
    spans[:] = [s for s in spans if s.id != "spellSlotHeader3"]
    assert c.bind(pair, sheet, a)[0]["caps"] == {1: 4, 2: 3}
    next(s for s in spans if s.id == "ProfBonus").text = "+2"
    with pytest.raises(c.Conflict):
        c.bind(pair, sheet, a)


def test_single_class_summary_cannot_hide_mixed_evidence():
    _, a, pair, sheet = mixed()
    sheet["classes"] = "Bard 6"
    with pytest.raises(c.Conflict):
        c.bind(pair, sheet, a)


def test_review_labels_on_each_cast(monkeypatch):
    from uuid import uuid4

    saved, a, pair, sheet = mixed()
    saved.draft.entities[0].conditions = ["Res Cold", "Ward"]
    current, run, _ = transaction(monkeypatch, saved, a, pair, sheet)
    assert run(offers(a))["rows"][0]["state"] == "review"
    decision = run()
    assert decision["labels"] == ["Res Cold", "Ward"]
    a.label_review = decision["token"]
    assert run()["pools"]
    assert current[0] == saved
    a.cast = uuid4()
    with pytest.raises(c.Conflict):
        run()


def test_offers_explain_holds_and_recheck(monkeypatch):
    saved, a, pair, sheet = actor("Ray of Frost", 311, "2d8 Cold")
    saved.draft.entities[0].conditions = ["Unknown"]
    _, run, _ = transaction(monkeypatch, saved, a, pair, sheet)
    row = run(offers(a))["rows"][0]
    assert row["state"] == run()["status"] == "hold"
    next(s for s in pair[1].evidence.spans if s.id == "spellSource1").text = "Other"
    assert run(offers(a))["holds"][0]["state"] == "facts"


def test_exhausted_pools_keep_management(monkeypatch):
    saved, a, pair, sheet = mixed()
    _, run, _ = transaction(monkeypatch, saved, a, pair, sheet)
    a.sequences = {str(r["level"]): 0 for r in run()["pools"]}
    a.adjust = dict(a.sequences)
    assert run()["status"] == "saved"
    a.revision = 2
    a.adjust = None
    a.sequences = None
    assert run(offers(a))["rows"][0]["state"] == "empty"
    assert all(r["remaining"] == 0 for r in run()["pools"])


@pytest.mark.parametrize(
    "name,ref", [("False Life", "SRD 5.2.1 129"), ("Longstrider", "PHB-2024 293")]
)
def test_conditions_hold_specialized_offers(monkeypatch, name, ref):
    saved, a, pair, sheet = wizard()
    saved.draft.entities[0].conditions = ["Unknown"]
    sheet["attacks"] = ""
    for item in pair[1].evidence.spans:
        item.text = {"spellName1": name, "spellPage1": ref}.get(item.id, item.text)
    _, run, _ = transaction(monkeypatch, saved, a, pair, sheet)
    assert run(offers(a))["rows"][0]["state"] == run()["status"] == "hold"


@pytest.mark.parametrize(
    "source,name,page",
    [
        ("Druid", "Poison Spray", 153),
        ("Druid", "Cure Wounds", 121),
        ("Druid", "Healing Word", 139),
        ("Druid", "Longstrider", 145),
        ("Paladin", "Bless", 113),
        ("Paladin", "Cure Wounds", 121),
    ],
)
def test_first_level_transfer(monkeypatch, source, name, page):
    saved, a, pair, sheet = actor(name, page, None)
    stat = "wis" if source == "Druid" else "cha"
    attack = name == "Poison Spray"
    sheet.update(
        classes=source + " 1",
        level=1,
        proficiency=2,
        abilities={stat: 16},
        attacks="Poison Spray · +5 · 1d12 Poison" if attack else "",
    )
    fields = pair[1].evidence.spans
    fields[:] = [
        s for s in fields if s.id not in ("spellSlotHeader2", "spellSlotHeader3")
    ]
    for s in fields:
        s.text = {
            "ProfBonus": "2",
            "spellCastingClass0": source,
            "spellSource1": source,
            "spellCastingAbility0": stat.upper(),
            "spellAtkBonus0": "+5",
            "spellSaveHit1": "+5" if attack else "--",
            "spellPage1": f"SRD 5.2.1 {page}",
            "spellSaveDC0": "13",
            "spellSlotHeader1": "2 Slots OO",
        }.get(s.id, s.text)
    if not attack:
        fields.append(
            NS(
                id="prep",
                page=5,
                text="Yes",
                locator=Widget(field="spellPrepared1", occurrence=1),
            )
        )
    current, run, latest = transaction(monkeypatch, saved, a, pair, sheet)
    assert c.sheet_status(pair, sheet) == {a.occurrence: "bound"}
    prof = next(s for s in fields if s.id == "ProfBonus")
    sheet["proficiency"], prof.text = 8, "+8"
    with pytest.raises(c.Conflict):
        run()
    sheet["proficiency"], prof.text = 2, "2"
    if not attack:
        header = next(s for s in fields if s.id == "spellSlotHeader1")
        header.locator = Widget(field="spellSlotHeader9", occurrence=1)
        assert c.sheet_status(pair, sheet) == {a.occurrence: "inspection"}
        with pytest.raises(c.Conflict):
            run()
        header.locator = Widget(field=header.id, occurrence=1)
        header.text = "4 Slots OOOO"
        with pytest.raises(c.Conflict):
            run()
        header.text = "2 Slots OO"
        assert latest(None, None, None, None, "slot:9") == (0, None)
    assert run(offers(a))["rows"] == [
        dict(occurrence=a.occurrence, name=name, paid=not attack)
    ]
    if not attack:
        a.sequences = {"1": 0}
        a.adjust = {"1": 1}
        assert run()["status"] == "saved"
        a.revision = 2
        a.adjust = None
        a.sequences = {"1": 1}
        a.slot = 1
    current[0].draft.entities[1].hp = 15
    quote = run()
    assert quote["status"] == "ask", quote
    if not attack:
        fields[-1].text = "No"
        with pytest.raises(c.Conflict):
            run()
        assert latest(None, None, None, None, "slot:1") == (1, 1)
        fields[-1].text = "Yes"
    a.targets = ["b"]
    a.requirements_checked = True
    if attack or name in ("Healing Word", "Cure Wounds"):
        a.rulings = {"b": c.Ruling(scope="character")}
    for _ in range(4):
        out = run()
        if out["status"] == "saved":
            break
        kind = out["decision"]["kind"]
        answer = {
            "attack": {"d20": [16], "dice": {}},
            "damage": {"faces": [4], "apply": False},
            "healing": {"faces": [2, 3]},
        }[kind]
        a.answers.append(dict(request=out["request"], value=answer))
    assert out == run() and out["status"] == "saved"
    reloaded = c.CombatEncounterRecord.model_validate_json(
        current[0].model_dump_json(by_alias=True)
    )
    if attack or name in ("Healing Word", "Cure Wounds"):
        assert reloaded.draft.entities[1].hp == (11 if attack else 23)
    else:
        assert reloaded.draft.effects.active
    if not attack:
        assert latest(None, None, None, None, "slot:1") == (2, 0)
    assert run(c.Undo(undo=a.cast, revision=reloaded.revision))["status"] == "saved"
    if not attack:
        assert latest(None, None, None, None, "slot:1") == (3, 1)
    a.revision = current[0].revision
    from uuid import uuid4

    a.cast = uuid4()
    pair[1].interpretation.version = "d" * 64
    with pytest.raises(c.Conflict):
        run()


def test_players_inspects_current_accepted_revision_only(monkeypatch):
    from apps.live_control_server.routes import players
    from contextlib import nullcontext
    from fastapi import Response

    _, a, pair, sheet = actor("Thunderwave", 334, None)
    sheet.update(level=1)
    pair[0].original.base = "b" * 64
    pair[0].original.exceptions = []
    pair[0].decisions = []
    scope = players.store.Scope(world_id="m", native_world_id="w")
    current = NS(revision=1, sheet=NS(**sheet))
    monkeypatch.setattr(
        players, "authorized", lambda *_: nullcontext((NS(subject="owner"), scope, 1))
    )
    monkeypatch.setattr(players.store, "history", lambda *_: [current])
    monkeypatch.setattr(players.readings, "load", lambda *args, **kw: pair)

    def read():
        return players.reading(
            None, Response(), "m", "p", 1, "w", 1, inspect_class=True
        )

    assert read()["capabilities"] == {a.occurrence: "inspection"}
    current.revision = 2
    assert "capabilities" not in read()
    current.revision = 1
    pair[1].interpretation.review = "pending"
    assert "capabilities" not in read()
