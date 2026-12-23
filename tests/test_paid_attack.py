import os
from contextlib import nullcontext
from types import SimpleNamespace as NS
from uuid import uuid4

import pytest

from apps.live_control_server.services import combat_cast as c
from apps.live_control_server.services import paid_slots
from contracts.character_interpretation import Widget
from tests.test_live_attack import UID, fixture


def wizard():
    saved, a, pair, sheet = fixture(False)
    sheet.update(
        classes="Wizard 5",
        abilities={"int": 18},
        attacks="Scorching Ray · +7 · 2d6 Fire",
    )
    spans = pair[1].evidence.spans
    for span in spans:
        span.text = {
            "spellName1": "Scorching Ray",
            "spellCastingClass0": "Wizard",
            "spellCastingAbility0": "INT",
            "spellSource1": "Wizard",
            "spellPage1": "SRD 5.2.1 159",
        }.get(span.id, span.text)
    for key, text in [
        ("spellSlotHeader2", "3 Slots OOO"),
        ("spellSlotHeader3", "2 Slots OO"),
    ]:
        spans.append(
            NS(id=key, page=5, text=text, locator=Widget(field=key, occurrence=1))
        )
    raw = saved.model_dump(mode="json", by_alias=True)
    raw["draft"]["active_turn_entity_id"] = "a"
    raw["draft"]["entities"][0]["player_sheet"] = {
        "pc_id": "hero",
        "native_world_id": "native",
        "revision": 1,
        "operation_id": UID,
        "initiative_bonus": None,
    }
    a.commit = True
    return c.CombatEncounterRecord.model_validate(raw), a, pair, sheet


def test_grant():
    _, a, pair, sheet = wizard()
    assert c.bind(pair, sheet, a)[0]["caps"] == {2: 3, 3: 2}
    next(s for s in pair[1].evidence.spans if s.id == "spellSource1").text = "Other"
    with pytest.raises(c.Conflict):
        c.bind(pair, sheet, a)


@pytest.mark.skipif(not os.environ.get("BUDDY_ATTACK_WORKER"), reason="release worker")
@pytest.mark.parametrize("tier,miss", [(2, False), (3, False), (3, True)])
def test_paid_worker_transaction(monkeypatch, tier, miss):
    saved, a, pair, sheet = wizard()
    current = [saved]
    scope = NS(
        world_id="test",
        native_world_id="native",
        model_dump=lambda: {"world_id": "test", "native_world_id": "native"},
    )

    def execute(sql, params):
        return NS(fetchone=lambda: (sheet,) if "SELECT sheet" in sql else None)

    def write(conn, **kw):
        assert current[0].revision == kw["expected_revision"]
        current[0] = c.CombatEncounterRecord.model_validate(
            {
                **current[0].model_dump(mode="json", by_alias=True),
                "draft": kw["draft"],
                "revision": current[0].revision + 1,
            }
        )
        return current[0]

    def latest(conn, world, native, pc, pool):
        return next(
            (
                (r.sequence, r.remaining)
                for r in current[0].draft.pools
                if r.pool == pool
            ),
            (0, None),
        )

    monkeypatch.setattr(paid_slots, "latest_balance", latest)
    monkeypatch.setattr(
        c, "checked_unit_of_work", lambda: nullcontext(NS(execute=execute))
    )
    monkeypatch.setattr(c.access, "guard", lambda *a, **k: None)
    monkeypatch.setattr(c.repo, "get_encounter", lambda *a, **k: current[0])
    monkeypatch.setattr(c.repo, "cas_replace_draft", write)
    monkeypatch.setattr(c.storage, "_history", lambda *a: pair)

    def run(body=a):
        return c.handle(scope, "owner", saved.encounter_id, body, lambda: None)

    assert run()["status"] == "hold"
    a.sequences = {"2": 0, "3": 0}
    a.adjust = {"2": 2, "3": 1}
    assert run()["status"] == "saved"
    a.adjust = None
    a.revision = 2
    with pytest.raises(c.Conflict):
        run()
    a.sequences = {"2": 1, "3": 1}
    assert run()["decision"]["options"] == [2, 3]
    a.slot = tier
    assert run()["decision"]["count"] == tier + 1
    a.targets = ["b"] * (tier + 1)
    a.targets[-1] = "a"
    a.rulings = {key: c.Ruling(scope="character") for key in a.targets}
    for i in range(10):
        r = run()
        if r["status"] == "saved":
            break
        assert r == run() and current[0].revision == 2
        q = r["decision"]
        value = (
            {"d20": [1 if miss or i else 20], "dice": {}}
            if q["kind"] == "attack"
            else {"faces": [2] * q["count"], "apply": False}
        )
        a.answers.append({"request": r["request"], "value": value})
    assert r["status"] == "saved" and run() == r and current[0].revision == 3
    after = current[0].draft
    assert after.entities[1].hp == (40 if miss else 32)
    assert after.last_cast.payment.remaining == 3 - tier
    other = a.model_copy(
        update={
            "cast": uuid4(),
            "revision": 3,
            "targets": [],
            "rulings": {},
            "slot": None,
            "sequences": None,
            "answers": [],
        }
    )
    assert run(other)["reason"] == "turn limit"
    undo = c.Undo(undo=a.cast, revision=3)
    monkeypatch.setattr(paid_slots, "latest_balance", lambda *a: (3, 0))
    with pytest.raises(c.Conflict):
        run(undo)
    assert current[0].revision == 3
    monkeypatch.setattr(paid_slots, "latest_balance", latest)
    assert run(undo) == run(undo) and current[0].revision == 4
    assert current[0].draft.entities[1].hp == 40
    assert latest(None, None, None, None, f"slot:{tier}") == (3, 4 - tier)


def test_turn_identity_survives_checkpoint():
    saved, _, _, _ = wizard()
    draft = saved.draft
    draft.effects.history = NS(
        ticks=[NS(id="tick", actor="a", kind="turn.start", number=1)]
    )
    tick = paid_slots.turn(draft, "a")
    draft.effects.history = None
    assert tick and paid_slots.turn(draft, "a") == tick
    draft.effects.cursor -= 1
    assert paid_slots.turn(draft, "a") is None
    draft.effects.cursor = draft.effects.processed = draft.effects.processed + 1
    assert paid_slots.turn(draft, "a") == tick
    draft.round += 1
    assert paid_slots.turn(draft, "a") != tick


def test_two_encounters_same_count_after_other_spend_and_refund(monkeypatch):
    saved, a, pair, sheet = wizard()
    pin = saved.draft.entities[0].player_sheet
    scope = NS(
        world_id=saved.world_id, native_world_id=pin.native_world_id, pc_id=pin.pc_id
    )
    spec, _, grant = c.bind(pair, sheet, a)
    other = saved.model_copy(deep=True, update={"encounter_id": uuid4()})

    def latest(conn, world, native, pc, pool):
        return max(
            (
                (r.sequence, r.remaining)
                for record in [saved, other]
                for r in record.draft.pools
                if r.key() == (native, pc, pool)
            ),
            default=(0, None),
        )

    monkeypatch.setattr(paid_slots, "latest_balance", latest)

    def read():
        return paid_slots.balances(None, scope, spec["caps"])

    a.sequences = {"2": 0, "3": 0}
    a.adjust = {"2": 2, "3": 1}
    other.draft.pools = paid_slots.apply(other, scope, a, read(), grant).pools
    a.adjust = None
    a.sequences = {"2": 1, "3": 1}
    a.slot = 2
    rows = read()
    paid_slots.apply(saved, scope, a, rows, grant)
    spend = paid_slots.charge(
        other, scope, a, rows, {"payment": {"slot": 2, "spent": 1, "remaining": 1}}
    )
    paid_slots.replace(other.draft, spend)
    with pytest.raises(c.Conflict):
        paid_slots.apply(saved, scope, a, read(), grant)
    paid_slots.replace(
        other.draft, paid_slots.refund(NS(execute=lambda *args: None), other, spend)
    )
    fresh = c.bind(pair, sheet, a)[2]
    a.sequences["2"] = 3
    paid_slots.apply(saved, scope, a, read(), fresh)
    assert fresh["remaining"] == grant["remaining"]
    assert fresh["occurrence"] != grant["occurrence"]
