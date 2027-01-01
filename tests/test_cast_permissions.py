"""Pinned sheet to read-only offers and back through the release worker."""

import json
import os
from pathlib import Path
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


def check_healing(monkeypatch, setup, modifier, payer=None):
    saved, a, pair, sheet = setup
    saved.draft.entities[1].hp = 15
    current, run, latest = transaction(monkeypatch, saved, a, pair, sheet)
    options = run()["pools"]
    a.sequences = {r.get("payer", str(r["level"])): 0 for r in options}
    a.adjust = dict.fromkeys(a.sequences, 1)
    assert run()["status"] == "saved"
    a.adjust = None
    a.revision = 2
    a.sequences = dict.fromkeys(a.sequences, 1)
    a.slot = 1
    if payer:
        for wrong in (None, "unverified", "slot:2"):
            with pytest.raises(c.Conflict):
                run(a.model_copy(update={"payer": wrong}))
        a.payer = payer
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
    if payer:
        other = "pact" if payer == "slot:1" else "slot:1"
        assert latest(None, None, None, None, other) == (1, 1)
    assert latest(None, None, None, None, payer or "slot:1") == (2, 0)
    assert run(c.Undo(undo=a.cast, revision=3))["status"] == "saved"
    assert current[0].draft.entities[1].hp == 15
    assert latest(None, None, None, None, payer or "slot:1") == (3, 1)
    if payer:
        assert latest(None, None, None, None, other) == (1, 1)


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
@pytest.mark.parametrize("level", [1, 2])
def test_first_two_levels_transfer(monkeypatch, source, name, page, level):
    saved, a, pair, sheet = actor(name, page, None)
    stat = "wis" if source == "Druid" else "cha"
    attack = name == "Poison Spray"
    sheet.update(
        classes=f"{source} {level}",
        level=level,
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
            "spellSlotHeader1": "3 Slots OOO"
            if level == 2 and source == "Druid"
            else "2 Slots OO",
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
        header.text = (
            "3 Slots OOO" if level == 2 and source == "Druid" else "2 Slots OO"
        )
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


def ranked_druid():
    saved, a, pair, sheet = actor("Hold Person", 286, None)
    sheet.update(classes="Druid 3", level=3, proficiency=2, abilities={"wis": 16})
    fields = pair[1].evidence.spans
    fields[:] = [s for s in fields if s.id != "spellSlotHeader3"]
    for s in fields:
        s.text = {
            "ProfBonus": "+2",
            "spellCastingClass0": "Druid",
            "spellSource1": "Druid",
            "spellCastingAbility0": "WIS",
            "spellSaveDC0": "13",
            "spellSlotHeader2": "2 Slots OO",
            "spellSaveHit1": "WIS 13",
        }.get(s.id, s.text)
    key = "spellPrepared1"
    fields.append(
        NS(id=key, page=5, text="Yes", locator=Widget(field=key, occurrence=1))
    )
    return saved, a, pair, sheet


@pytest.mark.parametrize(
    "resource,mixed_payer",
    [("slot:2", False), ("pact", False), ("slot:2", True), ("pact", True)],
)
def test_ranked_repeating_save(monkeypatch, resource, mixed_payer):
    saved, a, pair, sheet = (
        ranked_druid()
        if resource == "slot:2" and not mixed_payer
        else independent_caster()
    )
    if mixed_payer:
        sheet.update(classes="Warlock 3 / Bard 3", level=6, proficiency=3)
        spans = pair[1].evidence.spans
        spans.insert(
            0,
            NS(
                id="classes",
                page=1,
                text=sheet["classes"],
                locator=Widget(field="CLASS  LEVEL", occurrence=1),
            ),
        )
        for s in spans:
            s.text = {
                "spellSaveDC0": "14",
                "spellSaveHit1": "WIS 14",
                "ProfBonus": "+3",
            }.get(s.id, s.text)
    current, run, latest = transaction(monkeypatch, saved, a, pair, sheet)
    assert c.sheet_status(pair, sheet) == {a.occurrence: "bound"}
    assert run(offers(a))["rows"] == [
        dict(occurrence=a.occurrence, name="Hold Person", paid=True)
    ]
    keys = ["slot:2", "pact"] if mixed_payer else ["2"]
    a.sequences, a.adjust = dict.fromkeys(keys, 0), dict.fromkeys(keys, 1)
    assert run()["status"] == "saved"
    a.revision, a.sequences, a.adjust, a.slot = 2, dict.fromkeys(keys, 1), None, 2
    if mixed_payer:
        a.payer = resource
        with pytest.raises(c.Conflict, match="Slots changed"):
            run(a.model_copy(update={"sequences": {"slot:2": 1, "pact": 0}}))
    assert run()["decision"]["count"] == 1
    a.targets = ["b"]
    a.requirements_checked = True
    a.rulings = {
        "b": c.Ruling(
            scope="character",
            modifier=1,
            type_answer=c.TypeAnswer(tag="Humanoid", matches=True),
        )
    }
    q = run()
    assert q["decision"]["target"] == "b"
    a.answers.append(dict(request=q["request"], value=dict(d20=[1], dice={})))
    if mixed_payer:
        other = "slot:2" if resource == "pact" else "pact"
        with pytest.raises(c.Conflict):
            run(a.model_copy(update={"payer": other}))
        assert latest(None, None, None, None, other) == (1, 1)
        assert latest(None, None, None, None, resource) == (1, 1)
        assert current[0].revision == 2
    marker = pair[1].evidence.spans[-1]
    marker.text = "No"
    with pytest.raises(c.Conflict):
        run()
    assert latest(None, None, None, None, resource) == (1, 1)
    marker.text = "Yes"
    result = run()
    assert result["status"] == "saved" and run() == result
    assert latest(None, None, None, None, resource) == (2, 0)
    record = c.CombatEncounterRecord.model_validate_json(
        current[0].model_dump_json(by_alias=True)
    )
    (effect,) = record.draft.effects.active
    assert effect.target_ids == ["b"] and effect.concentration
    assert (
        effect.roll_grant.retry.dc == (14 if mixed_payer else 13)
        and effect.roll_grant.retry.condition == "Paralyzed"
    )
    if resource == "pact":
        from apps.live_control_server.services import paid_slots, live_pool
        from application_state.combat_encounters.types import PoolReceipt

        # A subsequent rest on the older staged path advances the exact
        # same sequence, even when recorded in a different encounter.
        card = json.loads(
            Path(live_pool.__file__).with_name("staged_save.json").read_bytes()
        )
        assert card["pool"]["id"] == resource
        payment = record.draft.last_cast.payment
        rest = PoolReceipt.model_validate(
            dict(
                payment.model_dump(),
                spent_turn=None,
                sequence=3,
                starting=0,
                remaining=2,
                operation="rest",
            )
        )
        live_pool.validate_change(
            dict(card, sequence=2, remaining=0, version=payment.reading), rest
        )
        with monkeypatch.context() as patch:
            patch.setattr(
                paid_slots,
                "latest_balance",
                lambda *args: (3, 2) if args[-1] == resource else latest(*args),
            )
            with pytest.raises(c.Conflict, match="Slots changed"):
                run(c.Undo(undo=a.cast, revision=record.revision))
    assert run(c.Undo(undo=a.cast, revision=record.revision))["status"] == "saved"
    assert latest(None, None, None, None, resource) == (3, 1)

    if mixed_payer:
        other = "slot:2" if resource == "pact" else "pact"
        assert latest(None, None, None, None, other) == (1, 1)
    elif resource != "slot:2":
        assert latest(None, None, None, None, "slot:2") == (0, None)


@pytest.mark.parametrize(
    "key,value",
    [
        ("spellSaveDC0", "14"),
        ("spellSaveHit1", "WIS 14"),
        ("spellSaveHit1", "DEX 13"),
        ("spellSlotHeader2", "3"),
        ("spellPrepared1", "off"),
        ("spellSource1", "druid"),
        ("spellCastingAbility0", "INT"),
        ("ProfBonus", "3"),
    ],
)
def test_ranked_refuses_mismatched_evidence(key, value):
    _, a, pair, sheet = ranked_druid()
    next(s for s in pair[1].evidence.spans if s.id == key).text = value
    assert c.sheet_status(pair, sheet) == {a.occurrence: "inspection"}
    with pytest.raises(c.Conflict):
        c.bind(pair, sheet, a)


def test_existing_grant_respects_local_ceiling():
    _, a, pair, sheet = wizard()
    for s in pair[1].evidence.spans:
        s.text = {"spellName1": "Fireball", "spellPage1": "SRD 5.2.1 131"}.get(
            s.id, s.text
        )
    key = "spellSaveDC0"
    pair[1].evidence.spans.append(
        NS(id=key, page=5, text="15", locator=Widget(field=key, occurrence=1))
    )
    for level in range(1, 6):
        sheet.update(classes=f"Wizard {level}", level=level)
        assert c.sheet_status(pair, sheet) == {
            a.occurrence: "bound" if level == 5 else "inspection"
        }


@pytest.mark.parametrize("mixed_book", [False, True])
def test_verified_list_and_book_constrain_existing_grant(mixed_book):
    from apps.live_control_server.services import spell_rosters as rosters

    _, a, pair, sheet = wizard()
    sheet.update(name="Reader", extraction="widgets", level=5, proficiency=3)
    key = "spellSlotHeader1"
    fields = pair[1].evidence.spans
    fields.append(NS(id=key, page=5, text="4", locator=Widget(field=key, occurrence=1)))
    if mixed_book:
        sheet.update(classes="Wizard 5 / Cleric 1", level=6)
        fields.append(
            NS(
                id="classes",
                page=1,
                text=sheet["classes"],
                locator=Widget(field="CLASS  LEVEL", occurrence=1),
            )
        )
        next(f for f in fields if f.id == "spellSlotHeader3").text = "3"
    _, choices = rosters.sources(sheet["classes"], sheet["level"])
    menu = choices["wizard"]
    ordered = sorted(menu["identified"].items())
    free = [k for k, v in ordered if v[2] == "cantrip"][: menu["cantrips"]]
    option = "spell_scorching_ray"
    spells = [k for k, v in ordered if v[2] == "collection" and k != option]
    selected = [option] + spells[: menu["prepared"] - 1]
    roster = dict(
        program=rosters._PROGRAM,
        rank=5,
        cantrips=free,
        prepared=selected,
        collection=selected + [spells[-1]],
    )
    sheet["spell_rosters"] = {"wizard": roster}
    assert c.sheet_status(pair, sheet) == {a.occurrence: "bound"}
    for patch in (
        {"collection": None},
        {"collection": selected[1:]},
        {"rank": 4},
        {"prepared": selected[1:] + [spells[-1]]},
    ):
        sheet["spell_rosters"]["wizard"] = {**roster, **patch}
        with pytest.raises(c.Conflict):
            c.bind(pair, sheet, a)


def test_ranked_reply_must_match_occurrence(monkeypatch):
    _, a, pair, sheet = ranked_druid()
    ask = c.attack_worker.ask
    patch = {}

    def substitute(data):
        reply = ask(data)
        if "membership" in data.get("rank_lookup", {}):
            reply.update(patch)
        return reply

    monkeypatch.setattr(c.attack_worker, "ask", substitute)
    for patch in (
        dict(option="other"),
        dict(tier=True),
        dict(source="other"),
        dict(pools={}),
        dict(status="hold"),
        dict(basis="collection"),
    ):
        with pytest.raises(c.Conflict):
            c.bind(pair, sheet, a)


def test_missing_occurrence_save_uses_verified_page_dc():
    _, a, pair, sheet = ranked_druid()
    spans = pair[1].evidence.spans
    spans[:] = [s for s in spans if s.id != "spellSaveHit1"]
    assert c.bind(pair, sheet, a)[2]["dc"] == 13


def independent_caster():
    saved, a, pair, sheet = ranked_druid()
    sheet.update(classes="Warlock 3", abilities={"cha": 16})
    fields = pair[1].evidence.spans
    fields[:] = [s for s in fields if s.id != "spellSlotHeader1"]
    for s in fields:
        s.text = {
            "spellCastingClass0": "Warlock",
            "spellSource1": "Warlock",
            "spellCastingAbility0": "CHA",
            "spellSlotHeader2": "2 Pact OO",
        }.get(s.id, s.text)
    return saved, a, pair, sheet


@pytest.mark.parametrize(
    "key,value",
    [
        ("spellSlotHeader2", "3"),
        ("spellSlotHeader1", "1"),
        ("spellPrepared1", "No"),
        ("spellSaveDC0", "15"),
        ("spellCastingAbility0", "INT"),
    ],
)
def test_independent_evidence_must_match(key, value):
    _, a, pair, sheet = independent_caster()
    spans = pair[1].evidence.spans
    if key == "spellSlotHeader1":
        spans.append(
            NS(id=key, page=5, text=value, locator=Widget(field=key, occurrence=1))
        )
    else:
        next(s for s in spans if s.id == key).text = value
    with pytest.raises(c.Conflict):
        c.bind(pair, sheet, a)


def test_legacy_tier_balance_does_not_pay_independent_spell(monkeypatch):
    from apps.live_control_server.services import paid_slots

    saved, a, pair, sheet = independent_caster()
    current, run, latest = transaction(monkeypatch, saved, a, pair, sheet)
    monkeypatch.setattr(
        paid_slots,
        "latest_balance",
        lambda *args: (7, 2) if args[-1] == "slot:2" else latest(*args),
    )
    assert run()["pools"] == [
        dict(
            pool="pact",
            label="Pact Magic",
            level=2,
            capacity=2,
            sequence=0,
            remaining=None,
        )
    ]
    a.sequences, a.slot = {"2": 7}, 2
    with pytest.raises(c.Conflict, match="Slots changed"):
        run()
    assert current[0] == saved


def test_ranked_funding_and_paid_spell_use_one_account():
    from apps.live_control_server.services import funding

    _, a, pair, sheet = independent_caster()
    spec = c.bind(pair, sheet, a)[0]
    address = spec["payment_account"]
    assert funding.physical("pact_magic:1") == address
    assert funding.physical("slot:1") == "slot:1"
    assert funding.physical("slot:2") == "slot:2"
    with pytest.raises(c.Conflict):
        funding.physical("unverified:1")
    for rank in range(1, 21):
        account = funding.rank_account.lookup("warlock", rank)
        assert funding.rank_account.address("warlock", account.resource) == address


def test_real_independent_print_at_third_tier():
    _, a, pair, sheet = independent_caster()
    sheet.update(classes="Warlock 5", level=5, proficiency=3)
    for s in pair[1].evidence.spans:
        if s.id == "spellSlotHeader2":
            s.locator = Widget(field="spellSlotHeader3", occurrence=1)
        s.text = {
            "ProfBonus": "+3",
            "spellSaveDC0": "14",
            "spellSaveHit1": "WIS 14",
        }.get(s.id, s.text)
    spec = c.bind(pair, sheet, a)[0]
    assert spec["caps"] == {3: 2} and spec["payment_account"] == "pact"
    _, a, pair, sheet = ranked_druid()
    next(
        s for s in pair[1].evidence.spans if s.id == "spellSlotHeader2"
    ).text = "2 Pact OO"
    with pytest.raises(c.Conflict):
        c.bind(pair, sheet, a)


def test_missing_rank_account_artifact_holds_without_fallback(monkeypatch):
    from apps.live_control_server.services import rank_account as r

    _, a, pair, sheet = independent_caster()
    original = Path.read_bytes

    def unreadable(path):
        if path.name == "ranked_accounts.json":
            raise FileNotFoundError
        return original(path)

    monkeypatch.setattr(Path, "read_bytes", unreadable)
    r.lookup.cache_clear()
    r._terms.cache_clear()
    with pytest.raises(c.Conflict) as exc:
        c.bind(pair, sheet, a)
    assert "installed progression" in str(exc.value.__cause__)


def test_independent_rank_correction_preserves_prior_receipt(monkeypatch):
    from apps.live_control_server.services import funding, paid_slots

    saved, a, pair, sheet = independent_caster()
    current, run, latest = transaction(monkeypatch, saved, a, pair, sheet)
    monkeypatch.setattr(paid_slots, "latest_balance", lambda *args: (4, 3))
    account = funding._account(sheet)
    view = funding.project({}, a.version, {account.key: (4, 3)}, account)
    assert view["accounts"][account.key]["left"] is None
    (row,) = run()["pools"]
    assert row["remaining"] is None and row["sequence"] == 4 and row["capacity"] == 2
    a.sequences, a.adjust = {"2": 4}, {"2": 1}
    assert run()["status"] == "saved"
    (receipt,) = current[0].draft.pools
    assert (receipt.starting, receipt.remaining, receipt.sequence) == (3, 1, 5)


def shared(classes="Bard 1 / Cleric 4"):
    saved, a, pair, sheet = mixed()
    sheet.update(
        classes=classes, level=5, proficiency=3, abilities={"cha": 18, "wis": 14}
    )
    spans = pair[1].evidence.spans
    spans[-1].text = classes
    spans.append(
        NS(
            id="prepared",
            page=5,
            text="Yes",
            locator=Widget(field="spellPrepared1", occurrence=1),
        )
    )
    return saved, a, pair, sheet


@pytest.mark.parametrize(
    "classes", ["Bard 1 / Cleric 4", "Cleric 4 / Bard 1", "Bard 1 / Sorcerer 4"]
)
def test_shared_source_healing(monkeypatch, classes):
    setup = shared(classes)
    _, a, pair, sheet = setup
    assert c.sheet_status(pair, sheet) == {a.occurrence: "bound"}
    spec, source, _ = c.bind(pair, sheet, a)
    assert source == "Bard" and spec["caps"] == {1: 4, 2: 3, 3: 2}
    check_healing(monkeypatch, setup, 4)


def test_shared_higher_slots_do_not_grant_a_higher_spell():
    _, a, pair, sheet = shared()
    spell = next(r for r in c.save_cast.catalog() if r["name"] == "Mass Healing Word")
    fields = {s.id: s for s in pair[1].evidence.spans}
    fields["spellName1"].text = spell["name"]
    fields["spellPage1"].text = spell["references"][0]
    with pytest.raises(c.Conflict):
        c.bind(pair, sheet, a)
    # The same page and payment schedule work when the source earns it.
    sheet["classes"] = fields["classes"].text = "Bard 5 / Fighter 1"
    sheet["level"] = 6
    assert c.bind(pair, sheet, a)[0]["caps"] == {3: 2}


@pytest.mark.parametrize(
    "key,value",
    [
        ("spellCastingAbility0", "WIS"),
        ("spellSlotHeader2", "2"),
        ("spellSlotHeader3", ""),
        ("ProfBonus", "2"),
        ("prepared", "No"),
        ("prepared", None),
        ("spellSource1", "Cleric"),
    ],
)
def test_shared_source_rechecked_before_payment(monkeypatch, key, value):
    saved, a, pair, sheet = shared()
    current, run, latest = transaction(monkeypatch, saved, a, pair, sheet)
    a.sequences = {str(r["level"]): 0 for r in run()["pools"]}
    a.adjust = dict.fromkeys(a.sequences, 1)
    entries = pair[1].evidence.spans
    field = next(s for s in entries if s.id == key)
    if value is None:
        entries.remove(field)
    else:
        field.text = value
    with pytest.raises(c.Conflict):
        run()
    assert current[0] == saved
    assert latest(None, None, None, None, "slot:1") == (0, None)


@pytest.mark.parametrize("payer", ["pact", "slot:1"])
def test_separate_payment_with_matching_shared_capacity(monkeypatch, payer):
    setup = shared("Bard 5 / Warlock 1")
    _, a, pair, sheet = setup
    sheet["level"] = 6
    spec = c.bind(pair, sheet, a)[0]
    assert spec["payment_options"]["slot:1"] == (1, 4)
    assert spec["payment_options"]["pact"] == (1, 1)
    check_healing(monkeypatch, setup, 4, payer)


def test_mixed_cantrip_without_slot_headers():
    _, a, pair, sheet = shared("Sorcerer 1 / Fighter 4")
    sheet.update(attacks="Fire Bolt · +7 · 2d10 Fire")
    fields = pair[1].evidence.spans
    fields[:] = [
        s
        for s in fields
        if not s.id.startswith("spellSlotHeader") and s.id != "prepared"
    ]
    for s in fields:
        s.text = {
            "spellName1": "Fire Bolt",
            "spellPage1": "PHB-2024 274",
            "spellCastingClass0": "Sorcerer",
            "spellSource1": "Sorcerer",
            "spellSaveHit1": "+7",
        }.get(s.id, s.text)
    spec, _, facts = c.bind(pair, sheet, a)
    assert facts["class_level"] == 1 and facts["level"] == 5 and "caps" not in spec
    sheet["attacks"] = "Fire Bolt · +7 · 1d10 Fire"
    with pytest.raises(c.Conflict):
        c.bind(pair, sheet, a)


def test_shared_preparation_is_local_to_one_list():
    from apps.live_control_server.services import spell_rosters as rosters

    _, a, pair, sheet = shared()
    sheet.update(name="Reader", extraction="widgets")
    _, menus = rosters.sources(sheet["classes"], sheet["level"])
    option = "spell_healing_word"

    def roster(owner, rank, include):
        menu = menus[owner]
        keys = sorted(menu["identified"].items())
        free = [k for k, v in keys if v[2] == "cantrip"]
        options = [k for k, v in keys if v[2] == "ordinary" and k != option]
        return dict(
            program=rosters._PROGRAM,
            rank=rank,
            cantrips=free[: menu["cantrips"]],
            prepared=(([option] if include else []) + options)[: menu["prepared"]],
        )

    sheet["spell_rosters"] = {"cleric": roster("cleric", 4, True)}
    assert c.bind(pair, sheet, a)[1] == "Bard"
    marker = pair[1].evidence.spans.pop()
    with pytest.raises(c.Conflict):
        c.bind(pair, sheet, a)
    pair[1].evidence.spans.append(marker)
    sheet["spell_rosters"]["bard"] = roster("bard", 1, False)
    with pytest.raises(c.Conflict):
        c.bind(pair, sheet, a)
    sheet["spell_rosters"]["bard"] = roster("bard", 1, True)
    assert c.bind(pair, sheet, a)[1] == "Bard"
    sheet["spell_rosters"]["cleric"]["rank"] = 3
    with pytest.raises(c.Conflict):
        c.bind(pair, sheet, a)


def mixed_routes(printing="2 Slots OO", changed=None):
    from apps.live_control_server.services import progression, rank_payment

    _, _, pair, _ = shared("Bard 1 / Warlock 1")
    spans = pair[1].evidence.spans
    spans[:] = [
        s
        for s in spans
        if s.locator.field not in ("spellSlotHeader2", "spellSlotHeader3")
    ]
    next(s for s in spans if s.locator.field == "spellSlotHeader1").text = printing
    ranks = (("bard", 1), ("warlock", 1))
    request = dict(
        source="bard",
        option="spell_bane",
        selected=True,
        collected=False,
        scores={"charisma": 14},
    )
    answer = c.attack_worker.ask(
        dict(rank_lookup=dict(ranks=ranks, total=2, payment=request, tiers=[1]))
    )
    assert answer["status"] == "qualified"
    payments = answer["payments"]
    if changed is not None:
        payments = changed(payments)
    return rank_payment.options(
        c._Fields(*pair),
        5,
        dict(ranks),
        progression._capacity(ranks, 2),
        1,
        [1],
        payments,
    )


@pytest.mark.parametrize("page", ["2 Slots OO", "1 Pact O"])
def test_mixed_payment_schedules(page):
    assert mixed_routes(page) == {"slot:1": (1, 2), "pact": (1, 1)}
    assert mixed_routes(page, lambda rows: [r for r in rows if r["owner"] is None]) == {
        "slot:1": (1, 2)
    }


@pytest.mark.parametrize("page", ["2 Pact OO", "1 Slot O", "1 Pact OO", "", "3"])
def test_mixed_schedule_mismatch(page):
    with pytest.raises(c.Gap):
        mixed_routes(page)


@pytest.mark.parametrize(
    "change",
    [
        lambda rows: None,
        lambda rows: [],
        lambda rows: rows + rows,
        lambda rows: [dict(rows[0], tier=True)],
        lambda rows: [dict(rows[0], tier=2)],
        lambda rows: [dict(rows[0], capacity=4)],
        lambda rows: [dict(rows[0], owner="bard")],
        lambda rows: [dict(rows[0], remaining=0)],
    ],
)
def test_mixed_payment_mismatch(change):
    with pytest.raises(c.Gap):
        mixed_routes(changed=change)


def test_mixed_payment_distinct_headers():
    from apps.live_control_server.services import progression, rank_payment

    _, _, pair, _ = shared("Bard 1 / Warlock 3")
    spans = pair[1].evidence.spans
    spans[:] = [s for s in spans if s.locator.field != "spellSlotHeader3"]
    headers = {s.locator.field: s for s in spans}
    ranks = (("bard", 1), ("warlock", 3))
    request = dict(
        source="bard",
        option="spell_bane",
        selected=True,
        collected=False,
        scores={"charisma": 14},
    )
    answer = c.attack_worker.ask(
        dict(rank_lookup=dict(ranks=ranks, total=4, payment=request, tiers=[1, 2]))
    )

    def checked(first, second):
        headers["spellSlotHeader1"].text = first
        headers["spellSlotHeader2"].text = second
        return rank_payment.options(
            c._Fields(*pair),
            5,
            dict(ranks),
            progression._capacity(ranks, 4),
            1,
            [1, 2],
            answer["payments"],
        )

    assert checked("2 Slots OO", "2 Pact OO") == {"slot:1": (1, 2), "pact": (2, 2)}
    with pytest.raises(c.Gap):
        checked("3 Slots OOO", "2 Pact OO")
    with pytest.raises(c.Gap):
        checked("2 Pact OO", "2 Slots OO")


@pytest.mark.parametrize("missing", [None, 0])
@pytest.mark.parametrize("selected", ["pact", "slot:1"])
def test_unavailable_payer_never_borrows_sibling(monkeypatch, selected, missing):
    saved, a, pair, sheet = shared("Bard 5 / Warlock 1")
    sheet["level"] = 6
    saved.draft.entities[1].hp = 15
    current, run, _ = transaction(monkeypatch, saved, a, pair, sheet)
    funded = "pact" if selected == "slot:1" else "slot:1"
    monkeypatch.setattr(
        c.paid_slots,
        "latest_balance",
        lambda *args: (2, 1) if args[-1] == funded else (0, missing),
    )
    a.sequences = {r["payer"]: r["sequence"] for r in run()["pools"]}
    a.slot = 1
    a.payer = selected
    with pytest.raises(c.Conflict, match="this account"):
        run()
    assert current[0].revision == 1
    a.payer = funded
    assert run()["decision"]["kind"] == "targets"
