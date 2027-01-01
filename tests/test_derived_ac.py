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


from apps.live_control_server.services.roll_cast import project_armor


@pytest.mark.parametrize(
    "name,page,cls,maintained,rounds",
    [
        ("Shield of Faith", 162, "Cleric", True, 100),
        ("Barkskin", 112, "Druid", False, 600),
    ],
)
def test_armor(monkeypatch, name, page, cls, maintained, rounds):
    saved, a, pair, sheet = wizard([active("old", "a", ["a"])])
    sheet.update(classes=cls + " 5", abilities={"wis": 18}, attacks="")
    spans = pair[1].evidence.spans
    for item in spans:
        item.text = {
            "spellName1": name,
            "spellPage1": f"SRD 5.2.1 {page}",
            "spellCastingClass0": cls,
            "spellCastingAbility0": "WIS",
            "spellSource1": cls,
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

    assert run()["decision"]["count"] == 1
    a.targets = ["b"]
    a.requirements_checked = True
    if not maintained:
        with pytest.raises(c.Conflict):
            run()
        a.willing = True
    assert run()["status"] == "saved"
    assert run()["status"] == "saved"
    record = c.CombatEncounterRecord.model_validate_json(
        current[0].model_dump_json(by_alias=True)
    )
    e = record.draft.effects.active[-1]
    assert e.concentration == maintained and e.roll_grant.remaining_cycles == rounds
    assert len(record.draft.effects.active) == (1 if maintained else 2)
    row = record.draft.entities[1]
    row.ac = 12
    assert project_armor(record)["projections"]["b"]["effective"] == (
        14 if maintained else 17
    )
    assert row.ac == 12
    row.ac = 15
    _, attack, pair, sheet = fixture(True)
    attack.selected = True
    attack.targets = ["b", "b"]
    attack.rulings = {"b": c.Ruling(scope="character")}
    if not maintained:
        attack.reviewed = {"old": "neutral"}
    d = c.evaluate(record, attack, c.bind(pair, sheet, attack))["decision"]
    assert d["dc"] == 17
    for _ in range(2):
        ask = c.evaluate(record, attack, c.bind(pair, sheet, attack))
        assert ask["decision"]["kind"] == "attack"
        attack.answers.append(
            dict(request=ask["request"], value=dict(d20=[9], dice={}))
        )
    settled = c.evaluate(record, attack, c.bind(pair, sheet, attack))
    assert settled["status"] == "proposal" and not any(
        event["hit"] for event in settled["events"]
    )
    attack.answers = []
    row.ac = 16
    assert c.evaluate(record, attack, c.bind(pair, sheet, attack))["decision"][
        "dc"
    ] == (18 if maintained else 17)
    e.roll_grant.program = "0" * 64
    with pytest.raises(c.Conflict):
        project_armor(record)
    run(c.Undo(undo=a.cast, revision=3))
    assert current[0].draft.effects == saved.draft.effects
    assert latest(None, None, None, None, "slot:2") == (3, 1)


def _worn(actor, prop):
    assert actor == "b"
    if prop == "armor_class":
        return dict(base=14, value=15, included=[], sources={"a" * 64: 1})


def test_placed_armor_shared_by_weapon_unarmed_and_spell():
    from uuid import uuid4
    from apps.live_control_server.services import standard_actions
    from tests.test_item_actions import setup, c as items_port
    from tests.test_standard_actions import FIGHTER, die

    saved, sheet, use, items = setup()
    assert (
        project_armor(saved, equipment=_worn, target="b")["projections"]["b"][
            "effective"
        ]
        == 15
    )

    def fire(gear):
        roll = use.model_copy(deep=True)
        opening = items_port.resolve(saved, sheet, roll, items, [], equipment=gear)
        roll.answers.append(items_port.Answer(request=opening["request"], value=[7]))
        return items_port.resolve(saved, sheet, roll, items, [], equipment=gear)

    assert fire(None)["status"] == "ask"
    draft, _, spent, _ = fire(_worn)
    assert draft.entities[1].hp == 12 and spent == 1 and draft.last_cast.hits == 0

    strike = standard_actions.Use(
        actor="a",
        target="b",
        form="strike",
        revision=saved.revision,
        cast=uuid4(),
        facts=dict(distance=5, roll=die(9)),
        commit=True,
    )
    assert standard_actions.settle(saved, strike, FIGHTER, []).last_cast.hits == 1
    assert (
        standard_actions.settle(
            saved, strike, FIGHTER, [], equipment=_worn
        ).last_cast.hits
        == 0
    )

    other, attack, pair, stats = fixture(True)
    other.draft.entities[1].ac = 14
    attack.selected = True
    attack.targets = ["b", "b"]
    attack.rulings = {"b": c.Ruling(scope="character")}
    binding = c.bind(pair, stats, attack)
    assert c.evaluate(other, attack, binding, equipment=_worn)["decision"]["dc"] == 15
    assert other.draft.entities[1].ac == saved.draft.entities[1].ac == 14


def test_printed_source_and_alternative_base_compose_once():
    from apps.live_control_server.services.roll_cast import armor_input

    state = NS(
        active=[
            NS(
                id="stance",
                capability=NS(kind="armor", value=15),
                target_ids=["b"],
                rounds_left=1,
                activation=None,
            )
        ]
    )

    def gear(actor, prop):
        return dict(
            base=14, value=15, included=["left"], sources={"left": 1, "right": 1}
        )

    assert armor_input(None, "b", 14, gear)[0] == 15
    assert armor_input(state, "b", 14, gear)[0] == 17
    with pytest.raises(c.Conflict):
        armor_input(state, "b", 16, gear)
