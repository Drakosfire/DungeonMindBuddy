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
