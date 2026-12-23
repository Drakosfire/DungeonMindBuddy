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


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="release binary")
@pytest.mark.parametrize(
    "roll,defense,hp",
    [(1, "normal", 40), (12, "normal", 34), (20, "normal", 28), (12, "immunity", 40)],
)
@pytest.mark.parametrize("clock", [False, True, "active"])
@pytest.mark.parametrize(
    "name,page,damage,op",
    [
        ("Ray of Frost", 157, "2d8 Cold", None),
        ("Chill Touch", 115, "2d10 Necrotic", "regain_hp"),
        ("Shocking Grasp", 162, "2d8 Lightning", "opportunity_attack"),
    ],
)
def test_timed_attack(monkeypatch, roll, defense, hp, clock, name, page, damage, op):
    from application_state.combat_encounters.effects import MechanicalHistory

    prior = [active("prior", "a", [])] if clock == "active" else []
    saved, a, pair, sheet = caster("Wizard", prior)
    if prior:
        saved.draft.effects.history = MechanicalHistory.model_validate(
            dict(
                version=1,
                stream="existing",
                ticks=[dict(id="old", kind="effect.applied", actor="a", number=1)],
                intervals=[
                    dict(
                        effect="prior",
                        name="Unknown",
                        source="a",
                        targets=[],
                        applied=0,
                        began=0,
                        ended=None,
                    )
                ],
                decisions=[],
            )
        )
    if not clock:
        saved.draft.effects = None
    sheet["attacks"] = f"{name} · +7 · {damage}"
    for span in pair[1].evidence.spans:
        span.text = {"spellName1": name, "spellPage1": f"SRD 5.2.1 {page}"}.get(
            span.id, span.text
        )
    binding = c.bind(pair, sheet, a)

    def run():
        return c.evaluate(saved, a, binding)

    q = run()["decision"]
    if op:
        assert q["range"] == "Touch" and q["on_hit"]["operation"] == op
    else:
        assert q["on_hit"]["feet"] == 10
    a.targets = ["b"]
    a.rulings = {"b": c.Ruling(scope="character", defense=defense)}
    with pytest.raises(c.Conflict, match="Confirm casting"):
        run()
    a.requirements_checked = True
    for _ in range(4):
        result = run()
        if result["status"] != "ask":
            break
        q = result["decision"]
        if q["kind"] == "damage":
            assert q["count"] == (4 if roll == 20 else 2)
            value = {"faces": [3] * q["count"], "apply": False}
        else:
            value = {"d20": [roll], "dice": {}}
        a.answers.append({"request": result["request"], "value": value})
    assert result["status"] == "proposal"
    draft = cast_commit.change(saved, a, result)
    assert draft.entities[1].hp == hp
    if roll == 1:
        assert draft.effects == saved.draft.effects
        ask = c.attack_worker.ask

        def null_effect(data):
            reply = ask(data)
            if reply.get("status") == "proposal":
                reply["events"][0]["timed_effect"] = None
            return reply

        monkeypatch.setattr(c.attack_worker, "ask", null_effect)
        with pytest.raises(c.Conflict, match="Mismatched hit effect"):
            run()
    else:
        if prior:
            assert draft.effects.active[:-1] == saved.draft.effects.active
            assert (
                draft.effects.history.intervals[:-1]
                == saved.draft.effects.history.intervals
            )
            assert draft.effects.history.ticks[:-1] == saved.draft.effects.history.ticks
            assert draft.effects.history.stream == "existing"
        effect = draft.effects.active[-1]
        assert effect.source_id == "a" and effect.target_ids == ["b"]
        if op:
            assert effect.prevention.operation == op
            assert c._blocked_recovery(draft.effects) == (
                {"b"} if op == "regain_hp" else set()
            )
            altered = draft.effects.model_copy(deep=True)
            altered.active[-1].prevention.program = "a" * 64
            with pytest.raises(c.Conflict, match="restriction program"):
                c._blocked_recovery(altered)
        else:
            assert effect.speed.feet == 10
        with pytest.raises(c.Conflict, match="previous hit"):
            cast_commit.change(saved.model_copy(update={"draft": draft}), a, result)
        assert draft.effects.history.ticks[-1].kind == "effect.applied"
        assert draft.effects.history.intervals[-1].effect == effect.id
        assert (
            type(draft).model_validate_json(draft.model_dump_json(by_alias=True))
            == draft
        )
        ask = c.attack_worker.ask

        def lose_effect(data):
            r = ask(data)
            if r.get("status") == "proposal":
                r["events"][0].pop("timed_effect")
            return r

        monkeypatch.setattr(c.attack_worker, "ask", lose_effect)
        with pytest.raises(c.Conflict, match="Mismatched hit effect"):
            run()
    restored = cast_commit.undo(
        saved.model_copy(update={"revision": 2, "draft": draft}), a.cast
    )
    assert (
        restored.entities == saved.draft.entities
        and restored.effects == saved.draft.effects
    )
