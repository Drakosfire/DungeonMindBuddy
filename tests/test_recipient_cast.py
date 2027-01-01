"""All published recurring programs exercise the real worker and encounter CAS."""

import os
from types import SimpleNamespace as NS
import pytest
from contracts.character_interpretation import Widget
from tests.test_paid_attack import wizard, transaction, c
from apps.live_control_server.services import roll_cast
from tests.test_live_attack import active

pytestmark = pytest.mark.skipif(
    not os.getenv("BUDDY_ATTACK_WORKER"), reason="requires release worker"
)


@pytest.mark.parametrize(
    "spec",
    [s for s in roll_cast.catalog() if s.get("recurring")],
    ids=lambda s: s["name"],
)
def test_recipient(monkeypatch, spec):
    saved, a, pair, sheet = wizard([active("old", "b", ["a"])])
    sheet.update(classes="Wizard 13", attacks="")
    spans = pair[1].evidence.spans
    for item in spans:
        item.text = {
            "spellName1": spec["name"],
            "spellPage1": spec["references"][0],
        }.get(item.id, item.text)
    for key, text in [("spellSaveDC0", "16"), ("spellSlotHeader6", "1 Slot O")]:
        spans.append(
            NS(id=key, page=5, text=text, locator=Widget(field=key, occurrence=1))
        )
    current, run, latest = transaction(monkeypatch, saved, a, pair, sheet)
    assert run()["reason"] == "slots"
    a.sequences = {str(k): 0 for k in (2, 3, 6) if k in spec["slots"]}
    a.adjust = {k: 1 for k in a.sequences}
    assert run()["status"] == "saved"
    a.sequences = a.adjust
    a.adjust = None
    a.revision = 2
    a.slot = 6
    q = run()["decision"]
    assert q["count"] == 1 + 6 - min(spec["slots"])
    a.targets = ["b"]
    a.requirements_checked = True
    a.rulings = {"b": c.Ruling(scope="character", modifier=2)}
    if tag := q["roll_grant"]["creature_type"]:
        with pytest.raises(c.Conflict):
            run()
        a.rulings["b"].type_answer = c.TypeAnswer(tag=tag, matches=True)
    from apps.live_control_server.services.combat_equipment import Contributions

    seen = []

    def observed(self, actor, prop):
        seen.append((actor, prop))
        return {"base": 0, "value": 1}

    with monkeypatch.context() as patch:
        patch.setattr(Contributions, "__call__", observed)
        q = run()
        a.answers.append(dict(request=q["request"], value=dict(d20=[2], dice={})))
        assert run()["status"] == "saved"
    assert seen == [("b", "saving_throw")] * 2
    assert a.rulings["b"].modifier == 2
    assert latest(None, None, None, None, "slot:6") == (2, 0)
    record = c.CombatEncounterRecord.model_validate_json(
        current[0].model_dump_json(by_alias=True)
    )
    (e,) = record.draft.effects.active
    assert e.target_ids == ["b"] and e.roll_grant.retry.dc == 16
    assert e.instructions[0].ends_on_success == "recipient"
    e.end_queued_for = "b"
    prompt = NS(id="turn-1", actor_id="b", dc=16)
    assert e.roll_grant.retry.bonuses["b"] == 2

    def bonus(actor, prop):
        assert (actor, prop) == ("b", "saving_throw")
        return {"base": 0, "value": 1}

    for die, expected in [(3, "retain"), (13, "retain"), (19, "release_recipient")]:
        request = c.Settlement(
            revision=record.revision,
            settle=prompt.id,
            scope="character",
            defense="normal",
            save=2,
            answers=[],
        )
        q = roll_cast.retry_save(record, request, e, prompt)
        request.answers.append(
            dict(request=q["request"], value=dict(d20=[die], dice={}))
        )
        assert roll_cast.retry_save(record, request, e, prompt)["outcome"] == expected
        if die == 13:
            request.answers.clear()
            q = roll_cast.retry_save(record, request, e, prompt, equipment=bonus)
            request.answers.append(
                dict(request=q["request"], value=dict(d20=[die], dice={}))
            )
            assert (
                roll_cast.retry_save(record, request, e, prompt, equipment=bonus)[
                    "outcome"
                ]
                == "release_recipient"
            )
            assert request.save == e.roll_grant.retry.bonuses["b"] == 2
        prompt.id += "x"
        with pytest.raises(c.Conflict):
            roll_cast.retry_save(record, request, e, prompt)
    check_attacks(record)
    check_save(record)


def check_attacks(record):
    from tests.test_live_attack import fixture

    for distance, dice in [(5, 4), (6, 2)]:
        _, a, pair, sheet = fixture(False)
        a.targets = ["b"]
        a.rulings = {"b": c.Ruling(scope="character", distance_ft=distance)}

        def run():
            return c.evaluate(record, a, c.bind(pair, sheet, a))

        r = run()
        assert r["decision"]["mode"] == "advantage"
        a.answers.append(dict(request=r["request"], value=dict(d20=[12, 11], dice={})))
        assert run()["decision"]["count"] == dice


def check_save(record):
    from tests.test_live_attack import fixture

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
    a.targets = ["b"]
    a.rulings = {"b": c.Ruling(scope="character", modifier=50)}

    def run():
        return c.evaluate(record, a, c.bind(pair, sheet, a))

    a.answers.append(dict(request=run()["request"], value=dict(faces=[4, 4])))
    assert run()["events"][0]["life"]["hp"] == 32


@pytest.mark.parametrize(
    "spec",
    [s for s in roll_cast.catalog() if s.get("recurring")],
    ids=lambda s: s["name"],
)
def test_independent_acquisition_and_current_dice(spec):
    from apps.live_control_server.services.attack_worker import ask

    step = roll_cast.timed_cast._terms(spec)
    slot = min(spec["slots"]) + 2
    targets = ["first", "second", "immune"]
    facts = {
        t: dict(
            modifier=1,
            advantage=False,
            disadvantage=False,
            effects=[],
            creature_type=step["creature_type"],
            immune=t == "immune",
        )
        for t in targets
    }
    data = dict(
        action=spec["action"],
        slot=slot,
        dc=14,
        caps={str(slot): 1},
        remaining={str(slot): 1},
        turn_spends=0,
        eligible=targets,
        targets=targets,
        confirmed=True,
        facts=facts,
        answers=[],
    )
    for target, face in zip(targets, [19, 3]):
        q = ask(dict(roll_cast=data))
        assert q["decision"]["target"] == target
        data["answers"].append(
            dict(request=q["request"], value=dict(d20=[face], dice={}))
        )
    settled = ask(dict(roll_cast=data))
    assert settled["payment"]["remaining"] == 0 and settled["recipients"] == ["second"]
    fact = dict(
        modifier=1,
        advantage=False,
        disadvantage=False,
        effects=[
            dict(id="added", spell="spell_bless", potency=4, cast_order=1, start=1)
        ],
    )
    retry = dict(
        boundary=dict(event="turn_end", recipient="second", decision="turn"),
        program=spec["program"],
        dc=14,
        targets=["second"],
        eligible=["second"],
        confirmed=True,
        facts={"second": fact},
        answers=[],
    )
    q = ask(dict(roll_cast=retry))
    assert q["decision"]["dice"] == {"added": 4}
    retry["answers"].append(
        dict(request=q["request"], value=dict(d20=[10], dice={"added": 3}))
    )
    assert ask(dict(roll_cast=retry))["outcome"] == "release_recipient"
