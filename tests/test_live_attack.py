import os
from types import SimpleNamespace as NS

import pytest

from application_state.combat_encounters.types import CombatEncounterRecord
from application_state.errors import ApplicationStateConflictError
from apps.live_control_server.services import combat_cast as c
from contracts.character_interpretation import Widget
from tests.test_combat_actor_snapshot import UID, active, record


def fixture(blast=True, effects=()):
    saved = CombatEncounterRecord.model_validate(
        record(
            [{"id": i, "ac": 15, "hp": 40, "max_hp": 40} for i in ("a", "b")], effects
        )
    )
    name = "Eldritch Blast" if blast else "Fire Bolt"
    source = "Warlock" if blast else "Eldritch Invocations"
    fields = {
        "ProfBonus": "+3",
        "spellName1": name,
        "spellCastingClass0": "Warlock",
        "spellCastingAbility0": "CHA",
        "spellSource1": source,
        "spellPage1": "PHB-2024 " + ("267" if blast else "274"),
        "spellSaveHit1": "+7",
        "spellAtkBonus0": "+7",
    }
    spans = [
        NS(id=k, page=5, text=v, locator=Widget(field=k, occurrence=1))
        for k, v in fields.items()
    ]
    reading = NS(
        evidence=NS(spans=spans),
        interpretation=NS(
            entries=[], unresolved=[], review="accepted", version="a" * 64
        ),
    )
    pair = NS(original=NS(reading=reading)), reading
    sheet = {
        "classes": "Warlock 6",
        "abilities": {"cha": 18},
        "attacks": name + " · +7 · " + ("1d10+4 Force" if blast else "2d10 Fire"),
    }
    a = c.Attempt(
        revision=1,
        actor="a",
        cast=UID,
        occurrence="spellName1",
        version="a" * 64,
        sequential_srd=True,
    )
    return saved, a, pair, sheet


def test_reading():
    _, a, pair, sheet = fixture()
    assert c.bind(pair, sheet, a)[2]["printed_damage_bonus"] == 4
    a.version = "b" * 64
    with pytest.raises(ApplicationStateConflictError):
        c.bind(pair, sheet, a)


@pytest.mark.skipif(
    not os.environ.get("BUDDY_ATTACK_WORKER"), reason="release worker integration"
)
@pytest.mark.parametrize("blast", [True, False])
def test_worker(blast):
    saved, a, pair, sheet = fixture(blast, [active("focus", "b", ["b"])])

    def run():
        return c.evaluate(saved, a, c.bind(pair, sheet, a))

    if blast:
        assert run()["status"] == "feature"
        a.selected = True
    assert run()["decision"]["count"] == (2 if blast else 1)
    a.targets = ["b"] * (2 if blast else 1)
    a.rulings = {"b": c.Ruling(scope="character", save=1)}
    a.reviewed = {"focus": "neutral"}
    for _ in range(8):
        r = run()
        if r["status"] != "ask":
            break
        q = r["decision"]
        reply = (
            {"faces": [3] * q["count"], "apply": blast}
            if q["kind"] == "damage"
            else {"d20": [10 if q["kind"] == "attack" else 2], "dice": {}}
        )
        a.answers.append({"request": r["request"], "value": reply})
    assert r["status"] == "proposal" and r["ended"] == ["focus"]
    assert r["events"][-1]["life"]["hp"] == (26 if blast else 34)
    assert run() == r


def test_dice_conflict():
    _, a, pair, sheet = fixture(False)
    sheet["attacks"] = sheet["attacks"].replace("2d10", "2d6")
    with pytest.raises(ApplicationStateConflictError):
        c.bind(pair, sheet, a)


def test_authority(monkeypatch):
    saved, a, pair, sheet = fixture(False)
    a.sequential_srd = False
    with pytest.raises(ApplicationStateConflictError):
        c.evaluate(saved, a, c.bind(pair, sheet, a))
    a.sequential_srd = True
    with pytest.raises(ApplicationStateConflictError):
        c.evaluate(
            saved,
            a.model_copy(
                update={
                    "reviewed": {"other": "neutral"},
                    "targets": ["b"],
                    "rulings": {"b": c.Ruling(scope="monster")},
                }
            ),
            c.bind(pair, sheet, a),
        )
    monkeypatch.setenv("BUDDY_ATTACK_WORKER", "/invalid/missing-attack-worker")
    c.attack_worker.stop()
    with pytest.raises(ApplicationStateConflictError):
        c.attack_worker.ask({})


@pytest.mark.skipif(
    not os.environ.get("BUDDY_ATTACK_WORKER"), reason="release worker integration"
)
def test_changed_state():
    saved, a, pair, sheet = fixture(True, [active("focus", "b", ["a"])])
    a.selected = True
    a.targets = ["b", "b"]
    a.rulings = {"b": c.Ruling(scope="character", save=1)}
    a.reviewed = {"focus": "spell_bless"}

    def run():
        return c.evaluate(saved, a, c.bind(pair, sheet, a))

    first = run()
    assert first["decision"]["dice"] == {"focus": 4}
    for value in [
        {"d20": [7], "dice": {"focus": 2}},
        {"faces": [5], "apply": True},
        {"d20": [2], "dice": {}},
    ]:
        a.answers.append({"request": run()["request"], "value": value})
    assert run()["decision"]["dice"] == {}
    pair[1].interpretation.version = a.version = "b" * 64
    assert run()["status"] == "invalid"
