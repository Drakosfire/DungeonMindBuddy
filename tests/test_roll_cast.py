"""Regression at the paid encounter boundary using the actual release worker."""

import os
import pytest
from types import SimpleNamespace as NS
from contracts.character_interpretation import Widget
from tests.test_paid_attack import wizard, transaction, c
from tests.test_live_attack import fixture, active

pytestmark = pytest.mark.skipif(
    not os.environ.get("BUDDY_ATTACK_WORKER"), reason="release worker"
)


@pytest.mark.parametrize(
    "name,page,result",
    [("Bless", 113, ["a", "b"]), ("Bane", 112, ["a"]), ("Bane", 112, [])],
)
def test_grant(monkeypatch, name, page, result):
    saved, a, pair, sheet = wizard([active("old", "a", ["a"])])
    sheet.update(classes="Cleric 5", abilities={"wis": 18}, attacks="")
    spans = pair[1].evidence.spans
    for item in spans:
        item.text = {
            "spellName1": name,
            "spellPage1": f"SRD 5.2.1 {page}",
            "spellCastingClass0": "Cleric",
            "spellCastingAbility0": "WIS",
            "spellSource1": "Cleric",
        }.get(item.id, item.text)
    key = "spellSaveDC0"
    spans.append(NS(id=key, page=5, text="15", locator=Widget(field=key, occurrence=1)))
    current, run, latest = transaction(monkeypatch, saved, a, pair, sheet)
    assert run()["reason"] == "slots"
    a.sequences = {"2": 0, "3": 0}
    a.adjust = {"2": 1, "3": 1}
    assert run()["status"] == "saved"
    a.sequences = {"2": 1, "3": 1}
    a.adjust = None
    a.revision = 2
    a.slot = 2
    assert run()["decision"]["count"] == 4
    a.targets = ["a", "b"]
    a.requirements_checked = True
    if name == "Bane":
        a.rulings = {k: c.Ruling(scope="character", modifier=0) for k in a.targets}
        for k in a.targets:
            q = run()
            assert q["decision"]["target"] == k and q["decision"]["dice"] == {}
            assert latest(None, None, None, None, "slot:2") == (1, 1)
            a.answers.append(
                dict(
                    request=q["request"],
                    value=dict(d20=[1 if k in result else 20], dice={}),
                )
            )
    assert run()["status"] == "saved"
    assert run()["status"] == "saved"
    assert latest(None, None, None, None, "slot:2") == (2, 0)
    record = c.CombatEncounterRecord.model_validate_json(
        current[0].model_dump_json(by_alias=True)
    )
    if result:
        (e,) = record.draft.effects.active
        assert (
            e.target_ids == result
            and e.concentration
            and e.roll_grant.remaining_cycles == 10
        )
        _, attack, pair, sheet = fixture(True)
        attack.selected = True
        attack.targets = ["b", "b"]
        attack.rulings = {"b": c.Ruling(scope="character")}
        d = c.evaluate(record, attack, c.bind(pair, sheet, attack))["decision"]
        assert d["dice"] == {e.id: 4 if name == "Bless" else -4}
        check_saves(record, e, 4 if name == "Bless" else -4)
        e.roll_grant.program = "0" * 64
        with pytest.raises(c.Conflict):
            c.evaluate(record, attack, c.bind(pair, sheet, attack))
    else:
        assert not record.draft.effects.active
    run(c.Undo(undo=a.cast, revision=3))
    assert current[0].draft.effects == saved.draft.effects
    assert latest(None, None, None, None, "slot:2") == (3, 1)


def check_saves(record, e, die):
    _, a, pair, sheet = fixture(False)
    fields = dict(
        spellCastingClass0="Wizard",
        spellSource1="Wizard",
        spellCastingAbility0="INT",
        spellName1="Acid Splash",
        spellPage1="PHB-2024 239",
        spellSaveDC0="15",
    )
    for span in pair[1].evidence.spans:
        if span.id == "spellAtkBonus0":
            span.locator = Widget(field="spellSaveDC0", occurrence=1)
        span.text = fields.get(span.locator.field, span.text)
    sheet.update(classes="Wizard 6", abilities={"int": 18}, attacks="")
    a.targets = ["a"]
    a.rulings = {"a": c.Ruling(scope="character", modifier=0, save=0)}

    def run():
        return c.evaluate(record, a, c.bind(pair, sheet, a))

    a.answers.append(dict(request=run()["request"], value=dict(faces=[4, 4])))
    for kind in ("save", "concentration"):
        q = run()
        assert q["decision"]["kind"] == kind
        assert q["decision"]["dice"] == {e.id: die}
        a.answers.append(
            dict(request=q["request"], value=dict(d20=[1], dice={e.id: 1}))
        )
    assert run()["ended"] == [e.id]


@pytest.mark.parametrize("phase", ["repeat", "final"])
@pytest.mark.parametrize("target", ["a", "b"])
def test_staged_recipient_cannot_replace_own_focus(phase, target):
    from apps.live_control_server.services import roll_cast

    child = dict(
        active("child", "a", [target]),
        owner_id="focus",
        concentration=False,
        stages=dict(
            phase=phase,
            initial="Incapacitated",
            final="Unconscious",
            ends_on_damage=True,
        ),
        instructions=[
            dict(
                action="save",
                timing="end",
                whose="each",
                instruction="Save",
                amount="",
                dc=12,
                ends_on_success=True,
            )
        ],
    )
    saved, a, _, _ = wizard([active("focus", "a", []), child])
    spec = roll_cast.catalog()[0]
    grant = dict(action=spec["action"], dc=13, remaining={"9": 1}, turn_spends=0)
    a.slot = 9

    def quote():
        return roll_cast.resolve(
            saved,
            a,
            dict(spec, caps={"9": 1}),
            grant,
            {r.id: r for r in saved.draft.entities},
        )

    if target == "a":
        with pytest.raises(c.Conflict, match="caster conditions"):
            quote()
    else:
        assert quote()["decision"]["count"] == 11
