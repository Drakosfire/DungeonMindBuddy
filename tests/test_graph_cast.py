import os

import pytest

from application_state.errors import ApplicationStateConflictError
from apps.live_control_server.services import cast_commit, combat_cast as c
from tests.test_live_attack import active, fixture


def caster(cls, effects=()):
    saved, a, pair, sheet = fixture(False, effects)
    ability = "INT" if cls == "Wizard" else "CHA"
    sheet.update(
        classes=cls + " 5",
        abilities={ability.lower(): 18},
        attacks="Poison Spray · +7 · 2d12 Poison",
    )
    for span in pair[1].evidence.spans:
        span.text = {
            "spellName1": "Poison Spray",
            "spellCastingClass0": cls,
            "spellCastingAbility0": ability,
            "spellSource1": cls,
            "spellPage1": "PHB-2024 306" if cls == "Wizard" else "SRD 5.2.1 153",
        }.get(span.id, span.text)
    return saved, a, pair, sheet


@pytest.mark.parametrize(
    "field,value",
    [
        ("spellSource1", "Warlock"),
        ("spellCastingAbility0", "CHA"),
        ("spellPage1", "PHB-2024 267"),
        ("spellSaveHit1", "+8"),
    ],
)
def test_wrong_grant(field, value):
    _, a, pair, sheet = caster("Wizard")
    next(s for s in pair[1].evidence.spans if s.id == field).text = value
    with pytest.raises(ApplicationStateConflictError):
        c.bind(pair, sheet, a)


def test_feature_scope():
    for cls in ["Wizard", "Warlock"]:
        _, a, pair, sheet = caster(cls)
        sheet["attacks"] = sheet["attacks"].replace("d12", "d12+4")
        a.selected = True
        if cls == "Wizard":
            with pytest.raises(ApplicationStateConflictError):
                c.bind(pair, sheet, a)
        else:
            assert c.bind(pair, sheet, a)[2]["selections"] == {
                "invocation_agonizing_blast": ["spell_poison_spray"]
            }


@pytest.mark.skipif(
    not os.getenv("BUDDY_ATTACK_WORKER"), reason="release worker integration"
)
@pytest.mark.parametrize("cls", ["Wizard", "Warlock"])
@pytest.mark.parametrize(
    "roll,defense,hp",
    [
        (1, "normal", 40),
        (12, "normal", 18),
        (12, "immunity", 40),
        (12, "resistance", 29),
        (20, "normal", 0),
    ],
)
def test_cast(cls, roll, defense, hp):
    saved, a, pair, sheet = caster(cls, [active("focus", "b", ["b"])])
    binding = c.bind(pair, sheet, a)
    assert binding[2]["ability"] == ("Intelligence" if cls == "Wizard" else "Charisma")

    def run():
        return c.evaluate(saved, a, binding)

    assert run()["decision"]["kind"] == "targets"
    a.targets = ["b"]
    a.rulings = {"b": c.Ruling(scope="character", save=1, defense=defense)}
    a.reviewed = {"focus": "neutral"}
    for _ in range(5):
        r = run()
        if r["status"] != "ask":
            break
        q = r["decision"]
        if q["kind"] == "damage":
            assert q["sides"] == 12 and q["count"] == (4 if roll == 20 else 2)
            value = {"faces": [11] * q["count"], "apply": False}
        else:
            value = {"d20": [roll if q["kind"] == "attack" else 2], "dice": {}}
        a.answers.append({"request": r["request"], "value": value})
    assert r["status"] == "proposal" and run() == r
    draft = cast_commit.change(saved, a, r)
    assert next(row for row in draft.entities if row.id == "b").hp == hp
    assert bool(draft.effects.active) == (hp == 40)
    restored = cast_commit.undo(
        saved.model_copy(update={"revision": 2, "draft": draft}), a.cast
    )
    assert (
        restored.entities == saved.draft.entities
        and restored.effects == saved.draft.effects
    )


@pytest.mark.skipif(
    not os.getenv("BUDDY_ATTACK_WORKER"), reason="release worker integration"
)
def test_canonical_selected_class():
    saved, a, pair, sheet = caster("Warlock")
    next(
        s for s in pair[1].evidence.spans if s.id == "spellCastingClass0"
    ).text = "WARLOCK"
    sheet["attacks"] = sheet["attacks"].replace("d12", "d12+4")
    a.selected = True
    binding = c.bind(pair, sheet, a)
    assert binding[2]["source"] == "warlock"
    assert c.evaluate(saved, a, binding)["decision"]["kind"] == "targets"
