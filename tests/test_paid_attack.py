import os
from contextlib import nullcontext
from types import SimpleNamespace as NS
from uuid import uuid4

import pytest

from apps.live_control_server.services import combat_cast as c
from apps.live_control_server.services import paid_slots
from contracts.character_interpretation import Widget
from tests.test_live_attack import UID, active, armed, fixture


def apply_restriction(draft, op, source="a", target="b"):
    from apps.live_control_server.services import cast_commit

    attack = next(
        row
        for row in c._attack_catalog()["rows"]
        if row.get("on_hit", {}).get("operation") == op
    )
    cast_commit._activate(
        draft,
        dict(
            effect_label=attack["name"],
            timed_effect=dict(
                source=source,
                target=target,
                action=attack["action"],
                change=attack["on_hit"],
                program=c.digest(attack["on_hit"]),
            ),
        ),
        uuid4(),
    )


def wizard(effects=()):
    saved, a, pair, sheet = fixture(False, effects)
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


def transaction(monkeypatch, saved, a, pair, sheet):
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

    return current, run, latest


@pytest.mark.skipif(not os.environ.get("BUDDY_ATTACK_WORKER"), reason="release worker")
@pytest.mark.parametrize("tier,hit_index", [(2, 0), (3, 0), (3, None), (3, 2)])
def test_paid_worker_transaction(monkeypatch, tier, hit_index):
    saved, a, pair, sheet = wizard()
    current, run, latest = transaction(monkeypatch, saved, a, pair, sheet)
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
    if tier == 3:
        a.targets.append("b")
        with pytest.raises(c.Conflict, match="Check targets"):
            run()
        a.targets.pop()
        a.roll_mode = "shared"
        with pytest.raises(c.Conflict, match="Check targets"):
            run()
        a.roll_mode = None
    worker = c.attack_worker.ask

    def without_allocation(data):
        result = worker(data)
        if result.get("status") == "proposal":
            result["events"][0].pop("allocation")
        return result

    for i in range(10):
        if hit_index == 0 and i == tier + 2:  # all ray rolls plus one damage roll
            with monkeypatch.context() as patch:
                patch.setattr(c.attack_worker, "ask", without_allocation)
                with pytest.raises(c.Conflict, match="Missing damage allocation"):
                    run()
                assert current[0].revision == 2
                assert latest(None, None, None, None, f"slot:{tier}") == (1, 4 - tier)
        r = run()
        if r["status"] == "saved":
            break
        assert r == run() and current[0].revision == 2
        q = r["decision"]
        value = (
            {"d20": [20 if q["index"] == hit_index else 1], "dice": {}}
            if q["kind"] == "attack"
            else {"faces": [2] * q["count"], "apply": False}
        )
        a.answers.append({"request": r["request"], "value": value})
    assert r["status"] == "saved" and run() == r and current[0].revision == 3
    after = current[0].draft
    assert after.entities[1].hp == (40 if hit_index is None else 32)
    assert after.last_cast.payment.remaining == 3 - tier
    assert after.last_cast.payment.spent_turn == next(r.window for r in after.expenditures if r.pool=="slot")
    assert [i.index for i in after.last_cast.impacts] == ([] if hit_index is None else [hit_index])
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
    assert run(other)["reason"] == "Spell slot spent this turn."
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


@pytest.mark.skipif(not os.environ.get("BUDDY_ATTACK_WORKER"), reason="release worker")
@pytest.mark.parametrize(
    "single,tier",
    [(True, 1), (True, 2), (False, 6), (False, 7), (False, 9), (False, 3), (True, 4)],
)
def test_paid_save(monkeypatch, single, tier):
    selected = tier == 9
    focus = tier in (3, 4, 7)
    saved, a, pair, sheet = wizard([active("focus", "b", ["b"])] if focus else [])
    cls, ability, name, page, levels = (
        ("Cleric", "WIS", "Inflict Wounds", 288, [1, 2])
        if single
        else ("Wizard", "INT", "Circle of Death", 250, [6, 7])
    )
    if tier == 3:
        name, page, levels = "Shatter", 316, [2, 3]
    if tier == 4:
        cls, ability, name, page, levels = "Wizard", "INT", "Blight", 247, [4]
    if selected:
        name, page, levels = "Chain Lightning", 249, [6, 9]
        other = saved.draft.entities[1]
        for i in range(5):
            saved.draft.entities.append(
                other.model_copy(
                    update={"id": f"t{i}", "name": f"T{i}", "order": i + 3}
                )
            )
    sheet.update(classes=cls + (" 17" if selected else " 13"), attacks="")
    spans = pair[1].evidence.spans
    spans[:] = [v for v in spans if "SlotHeader" not in v.id]
    for span in spans:
        span.text = {
            "spellName1": name,
            "spellCastingClass0": cls,
            "spellCastingAbility0": ability,
            "spellSource1": cls,
            "spellPage1": f"PHB-2024 {page}",
        }.get(span.id, span.text)
    for k, value in [
        ("spellSaveDC0", "15"),
        *((f"spellSlotHeader{n}", "1 Slot O") for n in levels),
    ]:
        spans.append(
            NS(id=k, page=5, text=value, locator=Widget(field=k, occurrence=1))
        )
    current, run, latest = transaction(monkeypatch, saved, a, pair, sheet)
    assert run()["reason"] == "slots"
    a.sequences = {str(n): 0 for n in levels}
    a.adjust = {str(n): 1 for n in levels}
    assert run()["status"] == "saved"
    a.revision = 2
    a.adjust = None
    a.sequences = {str(n): 1 for n in levels}
    assert run()["decision"]["options"] == levels
    a.slot = tier
    if selected:
        a.slot = 6
        assert run()["decision"]["count"] == 4
        a.targets = [e.id for e in saved.draft.entities]
        a.rulings = {
            k: c.Ruling(scope="character", modifier=0, cover="none") for k in a.targets
        }
        with pytest.raises(c.Conflict, match="recipient count"):
            run()
        a.targets, a.rulings, a.slot = [], {}, tier
    assert run()["decision"]["count"] == (7 if selected else 1 if single else 4)
    a.targets = ["a", "b"]
    a.rulings = {k: c.Ruling(scope="character", modifier=0) for k in a.targets}
    if selected:
        a.targets = [e.id for e in reversed(saved.draft.entities)]
        a.rulings = {
            k: c.Ruling(scope="character", modifier=0, cover="none") for k in a.targets
        }
    if focus:
        a.reviewed = {"focus": "neutral"}
        a.rulings["b"].modifier = 3
    with pytest.raises(
        c.Conflict, match="components" if not single else "one recipient"
    ):
        run()
    a.requirements_checked = True
    if single:
        with pytest.raises(c.Conflict, match="one recipient"):
            run()
        a.targets = ["b"]
        del a.rulings["a"]
    if tier in (3, 4):
        with pytest.raises(c.Conflict, match="creature type"):
            run()
        for key in a.targets:
            a.rulings[key].type_answer = c.TypeAnswer(
                tag="Construct" if tier == 3 else "Plant", matches=key == "b"
            )
        if tier == 4:
            a.rulings["b"].modifier = None
            a.rulings["b"].save = 3
    r = run()
    count = (
        4
        if tier == 3
        else 8
        if tier == 4
        else 10
        if selected
        else tier + 1
        if single
        else 8 + 2 * (tier - 6)
    )
    assert r["decision"]["count"] == count
    a.answers.append(
        {"request": r["request"], "value": {"faces": [2] + [1] * (count - 1)}}
    )
    for _ in [] if tier == 4 else a.targets:
        r = run()
        assert current[0].revision == 2 and r["decision"]["kind"] == "save"
        a.answers.append(
            {
                "request": r["request"],
                "value": {
                    "d20": ([20, 1] if r["decision"]["target"] == "b" else [20])
                    if tier == 3
                    else [20 if r["decision"]["target"] == "b" else 1],
                    "dice": {},
                },
            }
        )
    if focus:
        pending = run()
        assert pending["decision"]["kind"] == "concentration"
        if tier in (3, 4):
            assert pending["decision"]["mode"] == "normal"
        assert pending["decision"]["bonus"] == 3 and current[0].revision == 2
        a.answers.append(
            {"request": pending["request"], "value": {"d20": [1], "dice": {}}}
        )
    result = run()
    assert result["status"] == "saved" and result == run()
    after = current[0].draft
    assert after.last_cast.payment.remaining == 0
    assert [(i.index, i.source, i.target, i.taken) for i in after.last_cast.impacts] == [
        (j, a.actor, key, 40 - next(e.hp for e in after.entities if e.id == key))
        for j, key in enumerate(a.targets)
    ]
    assert [e.hp for e in after.entities] == [
        38 if tier == 3 else 40 if single else 39 - count,
        39 - count if tier in (3, 4) else 40 - (count + 1) // 2,
    ] + ([29] * 5 if selected else [])
    assert run(c.Undo(undo=a.cast, revision=3))["status"] == "saved"
    assert latest(None, None, None, None, f"slot:{tier}") == (3, 1)
    assert current[0].draft.entities == saved.draft.entities
    assert current[0].draft.effects == saved.draft.effects


def test_unused_higher_slot_header():
    _, a, pair, sheet = wizard()
    higher = next(s for s in pair[1].evidence.spans if s.id == "spellSlotHeader3")
    higher.text = " "
    assert c.bind(pair, sheet, a)[0]["caps"] == {2: 3}
    higher.text = "2 Slots O"
    with pytest.raises(c.Conflict):
        c.bind(pair, sheet, a)


@pytest.mark.skipif(not os.environ.get("BUDDY_ATTACK_WORKER"), reason="release worker")
@pytest.mark.parametrize(
    "name,page,shape,extent,dice",
    [
        ("Fireball", 131, "sphere", 20, 8),
        ("Burning Hands", 114, "cone", 15, 5),
        ("Lightning Bolt", 144, "line", 100, 8),
    ],
)
def test_area_consequence_after_all_success(
    monkeypatch, name, page, shape, extent, dice
):
    saved, a, pair, sheet = wizard()
    fields = pair[1].evidence.spans
    for item in fields:
        item.text = {"spellName1": name, "spellPage1": f"SRD 5.2.1 {page}"}.get(
            item.id, item.text
        )
    fields.append(
        NS(
            id="dc",
            page=5,
            text="15",
            locator=Widget(field="spellSaveDC0", occurrence=1),
        )
    )
    current, run, latest = transaction(monkeypatch, saved, a, pair, sheet)
    levels = [row["level"] for row in run()["pools"]]
    assert levels == ([3] if shape != "cone" else [2, 3])
    a.sequences = {str(n): 0 for n in levels}
    a.adjust = {str(n): 1 for n in levels}
    assert run()["status"] == "saved"
    a.adjust = None
    a.revision = 2
    a.sequences = {str(n): 1 for n in levels}
    a.slot = 3
    decision = run()["decision"]
    assert (decision["shape"], decision["extent"]) == (shape, extent)
    assert decision["width"] == (5 if shape == "line" else None)
    assert decision["area_effect"] == (
        None
        if shape == "line"
        else {
            "condition": "burning",
            "requires": ["flammable"],
            "exclude": ["worn", "carried"],
        }
    )
    a.requirements_checked = True
    a.targets = ["a", "b"]
    a.rulings = {key: c.Ruling(scope="character", modifier=2) for key in a.targets}
    roll = run()
    assert roll["decision"]["count"] == dice
    a.answers.append({"request": roll["request"], "value": {"faces": [3] * dice}})
    for _ in a.targets:
        save = run()
        assert save["decision"]["ability"] == "dexterity"
        a.answers.append(
            {"request": save["request"], "value": {"d20": [13], "dice": {}}}
        )
    assert run()["status"] == "saved"
    draft = current[0].draft
    assert all(e.hp == 40 - dice * 3 // 2 and not e.conditions for e in draft.entities)
    assert draft.last_cast.artifact == c.bind(pair, sheet, a)[0]["program"]
    assert latest(None, None, None, None, "slot:3") == (2, 0)
    assert run(c.Undo(undo=a.cast, revision=3))["status"] == "saved"
    assert latest(None, None, None, None, "slot:3") == (3, 1)


@pytest.mark.parametrize(
    "change",
    [{"width": None}, {"width": 10}, {"extent": 50}, {"shape": "cone"}, {"radius": 5}],
)
def test_reject_mismatched_line_before_targeting(monkeypatch, change):
    from apps.live_control_server.services import save_cast

    save = {"ability": "dexterity", "shape": "line", "extent": 100, "width": 5}
    quote = dict(save, status="quoted", program="same")
    quote.update(change)
    monkeypatch.setattr(save_cast.attack_worker, "ask", lambda _: quote)
    with pytest.raises(save_cast.Conflict, match="Mismatched"):
        save_cast.resolve(
            {},
            NS(targets=[], slot=3),
            {"save": save, "program": "same"},
            {"dc": 15},
            [],
        )


@pytest.mark.skipif(not os.environ.get("BUDDY_ATTACK_WORKER"), reason="release worker")
@pytest.mark.parametrize(
    "name,page,sides,visible,hp",
    [("Cure Wounds", 121, 8, False, 35), ("Healing Word", 139, 4, True, 8)],
)
def test_recovery_replay(monkeypatch, name, page, sides, visible, hp):
    saved, a, pair, sheet = wizard([armed()])
    sheet.update(classes="Cleric 5", abilities={"wis": 18}, attacks="")
    for span in pair[1].evidence.spans:
        span.text = {
            "spellName1": name,
            "spellCastingClass0": "Cleric",
            "spellCastingAbility0": "WIS",
            "spellSource1": "Cleric",
            "spellPage1": f"SRD 5.2.1 {page}",
        }.get(span.id, span.text)
    target = saved.draft.entities[1]
    target.hp = hp
    target.temp_hp = 6
    current, run, latest = transaction(monkeypatch, saved, a, pair, sheet)
    assert run()["reason"] == "slots"
    a.sequences = {"2": 0, "3": 0}
    a.adjust = {"2": 2, "3": 1}
    assert run()["status"] == "saved"
    a.revision = 2
    a.adjust = None
    a.sequences = {"2": 1, "3": 1}
    assert run()["decision"]["options"] == [2, 3]
    a.slot = 2
    decision = run()["decision"]
    assert decision["eligible"] == ["b"] and decision["visible"] is visible
    baseline = current[0]
    for operation, eligible in [("regain_hp", []), ("opportunity_attack", ["b"])]:
        raw = baseline.model_dump(mode="json", by_alias=True)
        apply_restriction(raw["draft"], operation)
        current[0] = c.CombatEncounterRecord.model_validate(raw)
        assert run()["decision"]["eligible"] == eligible
        if not eligible:
            a.targets = ["b"]
            a.rulings = {"b": c.Ruling(scope="character")}
            a.requirements_checked = True
            with pytest.raises(c.Conflict):
                run()
            assert latest(None, None, None, None, "slot:2") == (1, 2)
            a.targets = []
            a.rulings = {}
            a.requirements_checked = False
    current[0] = baseline
    assert decision["modifier"] == 4 and decision["sides"] == sides
    a.targets = ["b"]
    a.rulings = {"b": c.Ruling(scope="character")}
    with pytest.raises(c.Conflict):
        run()
    a.requirements_checked = True
    ask = run()
    assert ask["decision"]["kind"] == "healing" and ask["decision"]["count"] == 4
    a.answers = [{"request": ask["request"], "value": {"faces": [2] * 4}}]
    a.sequences["2"] = 0
    with pytest.raises(c.Conflict):
        run()
    a.sequences["2"] = 1
    current[0].draft.entities[1].hp = 0
    with pytest.raises(c.Conflict):
        run()
    current[0].draft.entities[1].hp = hp
    assert latest(None, None, None, None, "slot:2") == (1, 2)
    assert run()["status"] == run()["status"] == "saved"
    draft = current[0].draft
    assert draft.entities[1].hp == min(40, hp + 12) and draft.entities[1].temp_hp == 6
    assert draft.effects.active[0].next_attack
    assert draft.last_cast.hits == draft.last_cast.damage == 0
    assert latest(None, None, None, None, "slot:2") == (2, 1)
    assert run(c.Undo(undo=a.cast, revision=3))["status"] == "saved"
    assert current[0].draft.entities[1].hp == hp
    assert latest(None, None, None, None, "slot:2") == (3, 2)


def test_recovery_blocks_extra_recipients_and_active_effects():
    from apps.live_control_server.services import recovery_cast

    saved, a, _, _ = wizard([active("focus", "b", ["b"])])
    rows = {r.id: r for r in saved.draft.entities}
    for r in rows.values():
        r.hp = 7
    a.requirements_checked = True
    a.slot = 2
    a.targets = ["b"]
    with pytest.raises(c.Conflict, match="one injured"):
        recovery_cast.resolve(saved, a, {"caps": {}}, {}, rows, set())
    saved.draft.effects = None
    a.targets = ["a", "b"]
    with pytest.raises(c.Conflict, match="one injured"):
        recovery_cast.resolve(saved, a, {"caps": {}}, {}, rows, set())


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="release binary")
@pytest.mark.parametrize("mode", ["shared", "individual"])
def test_group_cast(monkeypatch, mode):
    name, page = "Mass Healing Word", 148
    saved, a, pair, sheet = wizard()
    sheet.update(classes="Cleric 5", abilities={"wis": 18}, attacks="")
    for span in pair[1].evidence.spans:
        span.text = {
            "spellName1": name,
            "spellCastingClass0": "Cleric",
            "spellCastingAbility0": "WIS",
            "spellSource1": "Cleric",
            "spellPage1": f"SRD 5.2.1 {page}",
        }.get(span.id, span.text)
    target = saved.draft.entities[1]

    target.hp = 35
    for n in range(5):
        saved.draft.entities.append(
            target.model_copy(
                update={"id": f"ally{n}", "order": 10 + n, "hp": 10, "temp_hp": 4}
            )
        )
    current, run, latest = transaction(monkeypatch, saved, a, pair, sheet)
    a.sequences = {"3": 0}
    a.adjust = {"3": 1}
    assert run()["status"] == "saved"
    a.revision = 2
    a.sequences = {"3": 1}
    a.adjust = None
    a.slot = 3
    q = run()["decision"]
    assert q["count"] == 6 and q["visible"]
    a.targets = ["b"] + [f"ally{n}" for n in range(5)]
    a.rulings = {key: c.Ruling(scope="character") for key in a.targets}
    a.requirements_checked = True
    with pytest.raises(c.Conflict):
        run()
    a.roll_mode = mode
    for n in range(1 if mode == "shared" else 6):
        ask = run()
        assert ask["decision"]["target"] == a.targets[n]
        a.answers.append(
            {"request": ask["request"], "value": {"faces": [2, 1 + n % 4]}}
        )
    assert run()["status"] == run()["status"] == "saved"
    rows = current[0].draft.entities
    assert rows[1].hp == 40 and rows[-1].hp == (17 if mode == "shared" else 18)
    assert rows[-1].temp_hp == 4
    assert latest(None, None, None, None, "slot:3") == (2, 0)
    assert run(c.Undo(undo=a.cast, revision=3))["status"] == "saved"
    assert latest(None, None, None, None, "slot:3") == (3, 1)
    assert (
        current[0].draft.entities[-1].hp == 10 and current[0].draft.entities[1].hp == 35
    )


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="release binary")
def test_group_one_recipient(monkeypatch):
    name, page = "Mass Cure Wounds", 147
    saved, a, pair, sheet = wizard()
    sheet.update(classes="Cleric 9", level=9, abilities={"wis": 18}, attacks="")
    for span in pair[1].evidence.spans:
        span.text = {
            "spellName1": name,
            "spellCastingClass0": "Cleric",
            "spellCastingAbility0": "WIS",
            "spellSource1": "Cleric",
            "spellPage1": f"SRD 5.2.1 {page}",
        }.get(span.id, span.text)
    target = saved.draft.entities[1]

    target.hp = 35

    pair[1].evidence.spans.append(
        NS(
            id="spellSlotHeader5",
            page=5,
            text="1 Slot O",
            locator=Widget(field="spellSlotHeader5", occurrence=1),
        )
    )
    current, run, _ = transaction(monkeypatch, saved, a, pair, sheet)
    a.sequences = {"5": 0}
    a.adjust = {"5": 1}
    assert run()["status"] == "saved"
    a.adjust = None
    a.revision = 2
    a.sequences = {"5": 1}
    a.slot = 5
    q = run()["decision"]
    assert q["radius"] == 30 and not q["visible"]
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        type(a).model_validate({**a.model_dump(), "targets": ["b"] * 10})
    a.targets = ["b"] * 8
    with pytest.raises(c.Conflict, match="Check targets"):
        run()
    a.requirements_checked = True
    a.rulings = {"b": c.Ruling(scope="character")}
    a.roll_mode = "shared"
    for targets in [["b", "b"], ["b"]]:
        a.targets = targets
        with pytest.raises(c.Conflict):
            run()
    a.roll_mode = None
    a.answers = [{"request": run()["request"], "value": {"faces": [2] * 5}}]
    assert run()["status"] == "saved" and current[0].draft.entities[1].hp == 40


@pytest.mark.skipif(not os.environ.get("BUDDY_ATTACK_WORKER"), reason="release worker")
@pytest.mark.parametrize("fail,immune", [(True, True), (True, False), (False, False)])
def test_independent_consequences(monkeypatch, fail, immune):
    name, page = "Thunderwave", 169
    saved, a, pair, sheet = wizard()
    fields = pair[1].evidence.spans
    for item in fields:
        item.text = {"spellName1": name, "spellPage1": f"SRD 5.2.1 {page}"}.get(
            item.id, item.text
        )
    fields.append(
        NS(
            id="dc",
            page=5,
            text="15",
            locator=Widget(field="spellSaveDC0", occurrence=1),
        )
    )
    current, run, latest = transaction(monkeypatch, saved, a, pair, sheet)
    levels = [row["level"] for row in run()["pools"]]
    assert levels == [2, 3]
    a.sequences = {str(n): 0 for n in levels}
    a.adjust = {str(n): 1 for n in levels}
    assert run()["status"] == "saved"
    a.adjust = None
    a.revision = 2
    a.sequences = {str(n): 1 for n in levels}
    a.slot = 3
    decision = run()["decision"]

    assert decision["shape"] == "cube" and decision["extent"] == 15
    assert len(decision["consequences"]) == 3
    a.targets = ["b", "a"]
    a.rulings = {key: c.Ruling(scope="character", modifier=2) for key in a.targets}
    if immune:
        a.rulings["b"].defense = "immunity"
    a.requirements_checked = True
    r = run()
    assert r["decision"]["count"] == 4
    a.answers.append({"request": r["request"], "value": {"faces": [2, 3, 3, 3]}})
    for _ in range(2):
        r = run()
        assert r["decision"]["ability"] == "constitution"
        assert current[0].revision == 2
        roll = 12 if fail and r["decision"]["target"] == "b" else 13
        a.answers.append(
            {"request": r["request"], "value": {"d20": [roll], "dice": {}}}
        )
    assert run()["status"] == run()["status"] == "saved"
    draft = current[0].draft
    assert [e.hp for e in draft.entities] == [35, 40 if immune else 29 if fail else 35]
    expected = [{"kind": "push_away", "target": "b", "feet": 10}] if fail else []
    expected.extend(
        [
            {"kind": "push_unsecured_inside_away", "feet": 10},
            {"kind": "audible", "feet": 300},
        ]
    )
    assert [x.model_dump() for x in draft.last_cast.consequences] == expected
    assert latest(None, None, None, None, "slot:3") == (2, 0)
    assert run(c.Undo(undo=a.cast, revision=3))["status"] == "saved"
    assert latest(None, None, None, None, "slot:3") == (3, 1)
    assert not current[0].draft.last_cast.consequences
    assert all(e.hp == 40 for e in current[0].draft.entities)


@pytest.mark.parametrize(
    "returned", [None, [{"kind": "audible", "when": "cast", "feet": 30}]]
)
def test_hold_missing_or_changed_consequence_before_targeting(monkeypatch, returned):
    from apps.live_control_server.services import save_cast

    save = {
        "ability": "constitution",
        "shape": "cube",
        "extent": 15,
        "consequences": [{"kind": "audible", "when": "cast", "feet": 300}],
    }
    quote = {**save, "status": "quoted", "program": "same", "consequences": returned}
    monkeypatch.setattr(save_cast.attack_worker, "ask", lambda _: quote)
    with pytest.raises(save_cast.Conflict, match="Mismatched"):
        save_cast.resolve(
            {},
            NS(targets=[], slot=1),
            {"save": save, "program": "same"},
            {"dc": 15},
            [],
        )


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="release binary")
@pytest.mark.parametrize("level", [7, 8, 9])
def test_linked_union_fixed_pool(monkeypatch, level):
    saved, a, pair, sheet = wizard()
    sheet.update(classes="Cleric 17", level=17, abilities={"wis": 18}, attacks="")
    fields = pair[1].evidence.spans
    for span in fields:
        span.text = {
            "spellName1": "Fire Storm",
            "spellCastingClass0": "Cleric",
            "spellCastingAbility0": "WIS",
            "spellSource1": "Cleric",
            "spellPage1": "SRD 5.2.1 132",
        }.get(span.id, span.text)
    slot = str(level)
    for field, text in [("spellSaveDC0", "18"), ("spellSlotHeader" + slot, "1 Slot O")]:
        fields.append(
            NS(id=field, page=5, text=text, locator=Widget(field=field, occurrence=1))
        )
    current, run, latest = transaction(monkeypatch, saved, a, pair, sheet)
    a.sequences = {slot: 0}
    a.adjust = {slot: 1}
    assert run()["status"] == "saved"
    a.adjust = None
    a.revision = 2
    a.sequences = {slot: 1}
    a.slot = level
    q = run()["decision"]
    assert (q["shape"], q["maximum_cubes"], q["extent"], q["range_feet"]) == (
        "adjacent_cubes",
        10,
        10,
        150,
    )
    assert q["area_effect"]["condition"] == "burning"
    a.targets = ["b", "a"]
    a.rulings = {key: c.Ruling(scope="character", modifier=2) for key in a.targets}
    a.requirements_checked = True
    a.targets = ["b", "a", "b"]
    with pytest.raises(c.Conflict, match="Select each affected creature once"):
        run()
    assert current[0].revision == 2
    assert latest(None, None, None, None, "slot:" + slot) == (1, 1)
    a.targets = ["b", "a"]
    r = run()
    assert r["decision"]["count"] == 7 and r["decision"]["sides"] == 10
    a.answers.append({"request": r["request"], "value": {"faces": [3] * 7}})
    for _ in range(2):
        r = run()
        assert current[0].revision == 2
        face = 16 if r["decision"]["target"] == "a" else 15
        a.answers.append(
            {"request": r["request"], "value": {"d20": [face], "dice": {}}}
        )
    assert run()["status"] == run()["status"] == "saved"
    assert [e.hp for e in current[0].draft.entities] == [30, 19]
    assert latest(None, None, None, None, "slot:" + slot) == (2, 0)
    assert run(c.Undo(undo=a.cast, revision=3))["status"] == "saved"
    assert latest(None, None, None, None, "slot:" + slot) == (3, 1)


@pytest.mark.parametrize("key", ["maximum_cubes", "range_feet"])
def test_hold_missing_union_dimensions(monkeypatch, key):
    from apps.live_control_server.services import save_cast

    save = {
        "ability": "dexterity",
        "shape": "adjacent_cubes",
        "extent": 5,
        "range_feet": 60,
        "maximum_cubes": 3,
    }
    quote = {**save, "status": "quoted", "program": "same"}
    del quote[key]
    monkeypatch.setattr(save_cast.attack_worker, "ask", lambda _: quote)
    with pytest.raises(save_cast.Conflict, match="Mismatched"):
        save_cast.resolve(
            {},
            NS(targets=[], slot=7),
            {"save": save, "program": "same"},
            {"dc": 18},
            [],
        )


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="release binary")
@pytest.mark.parametrize(
    "tier,failed,immune,mode",
    [
        (1, ["a"], False, "disadvantage"),
        (2, ["b"], False, "advantage"),
        (1, ["a", "b"], False, "normal"),
        (2, ["b"], True, "normal"),
        (1, [], False, "normal"),
    ],
)
def test_condition_save_payment_and_later_attack(
    monkeypatch, tier, failed, immune, mode
):
    from tests.test_graph_cast import caster

    saved, a, pair, sheet = wizard()
    spans = pair[1].evidence.spans
    for item in spans:
        item.text = {"spellName1": "Color Spray", "spellPage1": "SRD 5.2.1 116"}.get(
            item.id, item.text
        )
    for key, value in [("spellSaveDC0", "15"), ("spellSlotHeader1", "4 Slots OOOO")]:
        spans.append(
            NS(id=key, page=5, text=value, locator=Widget(field=key, occurrence=1))
        )
    current, run, latest = transaction(monkeypatch, saved, a, pair, sheet)
    levels = [row["level"] for row in run()["pools"]]
    assert levels == [1, 2, 3]
    a.sequences = {str(n): 0 for n in levels}
    a.adjust = {str(n): 1 for n in levels}
    assert run()["status"] == "saved"
    a.adjust = None
    a.revision = 2
    a.sequences = {str(n): 1 for n in levels}
    a.slot = tier
    assert run()["decision"]["on_failure"]["name"] == "Blinded"
    a.requirements_checked = True
    a.targets = ["b", "a"]
    a.rulings = {
        key: c.Ruling(
            scope="character",
            modifier=2,
            defense="immunity" if key == "b" and immune else "normal",
        )
        for key in a.targets
    }
    for _ in a.targets:
        answer = run()
        q = answer["decision"]
        assert q["kind"] == "save" and q["ability"] == "constitution"
        a.answers.append(
            {
                "request": answer["request"],
                "value": {"d20": [12 if q["target"] in failed else 13], "dice": {}},
            }
        )
        assert current[0].revision == 2
    if failed:
        original = c.attack_worker.ask

        def wrong_recipient(data):
            response = original(data)
            if "save_condition" in data and response.get("settled"):
                response["proposal"]["targets"] = ["b"] if immune else []
            return response

        with monkeypatch.context() as scoped:
            scoped.setattr(c.attack_worker, "ask", wrong_recipient)
            with pytest.raises(c.Conflict, match="condition outcome"):
                run()
        assert current[0].revision == 2
        assert latest(None, None, None, None, f"slot:{tier}") == (1, 1)
    assert run()["status"] == "saved"
    draft = current[0].draft
    assert all(e.hp == 40 for e in draft.entities)
    assert latest(None, None, None, None, f"slot:{tier}") == (2, 0)
    if failed and not immune:
        (effect,) = draft.effects.active
        assert effect.target_ids == failed and effect.condition.name == "Blinded"
        assert not effect.condition.source_turn_started
    else:
        assert not draft.effects or not draft.effects.active
    _, attack, spells, pc = caster("Wizard")
    attack.targets = ["b"]
    attack.rulings = {"b": c.Ruling(scope="character")}
    roll = c.evaluate(current[0], attack, c.bind(spells, pc, attack))
    assert roll["decision"]["mode"] == mode
    if failed and not immune:
        _, sight, _, _ = fixture(False, [])
        direct = next(r for r in c.save_cast.catalog() if r["name"] == "Sacred Flame")
        sight.targets = ["b"]
        sight.rulings = {"b": c.Ruling(scope="character", modifier=2, cover="none")}
        sight.requirements_checked = True
        binding = (
            direct,
            "Cleric",
            dict(
                action=direct["action"],
                printed_damage_bonus=0,
                level=6,
                dc=15,
                selections=[],
            ),
        )
        if "a" in failed:
            with pytest.raises(c.Conflict, match="cannot see"):
                c.evaluate(current[0], sight, binding)
            linked = next(
                r for r in c.save_cast.catalog() if r.get("save", {}).get("selection")
            )
            with pytest.raises(c.Conflict, match="cannot see"):
                c.evaluate(
                    current[0],
                    sight,
                    (linked, "Wizard", dict(binding[2], action=linked["action"])),
                )
        else:
            assert (
                c.evaluate(current[0], sight, binding)["decision"]["kind"] == "damage"
            )
    assert run(c.Undo(undo=a.cast, revision=3))["status"] == "saved"
    assert current[0].draft.effects == saved.draft.effects
    assert latest(None, None, None, None, f"slot:{tier}") == (3, 1)


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="release binary")
@pytest.mark.parametrize(
    "tier,face,immune,defense",
    [
        (1, 15, False, "immunity"),
        (2, 20, True, "normal"),
        (3, 1, False, "normal"),
        (3, 15, False, "normal"),
    ],
)
def test_timed_hit_transaction(monkeypatch, tier, face, immune, defense):
    from tests.test_graph_cast import caster

    saved, a, pair, sheet = wizard()
    sheet["attacks"] = "Ray of Sickness · +7 · 2d8 Poison"
    spans = pair[1].evidence.spans
    for item in spans:
        item.text = {
            "spellName1": "Ray of Sickness",
            "spellPage1": "SRD 5.2.1 158",
        }.get(item.id, item.text)
    k = "spellSlotHeader1"
    spans.append(
        NS(id=k, page=5, text="4 Slots OOOO", locator=Widget(field=k, occurrence=1))
    )
    current, run, latest = transaction(monkeypatch, saved, a, pair, sheet)
    levels = [r["level"] for r in run()["pools"]]
    assert levels == [1, 2, 3]
    a.sequences = {str(n): 0 for n in levels}
    a.adjust = {str(n): 1 for n in levels}
    assert run()["status"] == "saved"
    a.adjust = None
    a.revision = 2
    a.sequences = {str(n): 1 for n in levels}
    a.slot = tier
    assert run()["decision"]["on_hit"]["name"] == "Poisoned"
    a.requirements_checked = True
    a.targets = ["b"]
    a.rulings = {
        "b": c.Ruling(scope="character", condition_immune=immune, defense=defense)
    }
    q = run()
    a.answers.append(dict(request=q["request"], value=dict(d20=[face], dice={})))
    count = (tier + 1) * (2 if face == 20 else 1)
    if face != 1:
        q = run()
        assert q["decision"]["count"] == count
        a.answers.append(
            dict(request=q["request"], value=dict(faces=[1] * count, apply=False))
        )
    assert run()["status"] == "saved"
    assert latest(None, None, None, None, f"slot:{tier}") == (2, 0)
    draft = current[0].draft
    assert draft.entities[1].hp == 40 - (
        0 if face == 1 or defense == "immunity" else count
    )
    if face != 1 and not immune:
        (effect,) = draft.effects.active
        assert effect.condition.name == "Poisoned" and effect.target_ids == ["b"]
        assert "Ability checks" in effect.notes
        _, attack, spells, pc = caster("Wizard")
        attack.targets = ["b"]
        attack.rulings = {"b": c.Ruling(scope="character")}
        assert (
            c.evaluate(current[0], attack, c.bind(spells, pc, attack))["decision"][
                "mode"
            ]
            == "normal"
        )
        assert effect.name == "Ray of Sickness"
        attack.actor = "b"
        attack.targets = ["a"]
        attack.rulings = {"a": c.Ruling(scope="character")}
        assert (
            c.evaluate(current[0], attack, c.bind(spells, pc, attack))["decision"][
                "mode"
            ]
            == "disadvantage"
        )
    else:
        assert not draft.effects or not draft.effects.active
    run(c.Undo(undo=a.cast, revision=3))
    assert current[0].draft.effects == saved.draft.effects
    assert current[0].draft.entities[1].hp == 40
    assert latest(None, None, None, None, f"slot:{tier}") == (3, 1)


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="release binary")
@pytest.mark.parametrize(
    "tier,old,choice,expected",
    [
        (1, 0, None, 7),
        (2, 18, "keep_old", 18),
        (2, 18, "take_new", 12),
        (3, 1, "keep_old", 1),
    ],
)
def test_instant_buffer_transaction(monkeypatch, tier, old, choice, expected):
    saved, a, pair, sheet = wizard()
    sheet["attacks"] = ""
    saved.draft.entities[0].temp_hp = old
    if old:
        saved.draft.entities[0].temp_expires = "finish_long_rest"
    raw = saved.model_dump(mode="json", by_alias=True)
    apply_restriction(raw["draft"], "regain_hp", source="b", target="a")
    saved = c.CombatEncounterRecord.model_validate(raw)
    assert c._blocked_recovery(saved.draft.effects) == {"a"}
    spans = pair[1].evidence.spans
    for item in spans:
        item.text = {"spellName1": "False Life", "spellPage1": "SRD 5.2.1 129"}.get(
            item.id, item.text
        )
    k = "spellSlotHeader1"
    spans.append(
        NS(id=k, page=5, text="4 Slots OOOO", locator=Widget(field=k, occurrence=1))
    )
    current, run, latest = transaction(monkeypatch, saved, a, pair, sheet)
    levels = [r["level"] for r in run()["pools"]]
    assert levels == [1, 2, 3]
    a.sequences = {str(n): 0 for n in levels}
    a.adjust = {str(n): 1 for n in levels}
    assert run()["status"] == "saved"
    a.adjust = None
    a.revision = 2
    a.sequences = {str(n): 1 for n in levels}
    a.slot = tier
    a.targets = ["b"]
    a.rulings = {"b": c.Ruling(scope="character")}
    with pytest.raises(c.Conflict):
        run()
    a.targets = []
    a.rulings = {}
    d = run()
    assert d["decision"]["kind"] == "temporary"
    a.answers = [{"request": d["request"], "value": {"faces": [1, 2]}}]
    with pytest.raises(c.Conflict):
        run()
    a.requirements_checked = True
    if old:
        q = run()
        assert q["decision"]["offer"] == 7 + (tier - 1) * 5
        assert latest(None, None, None, None, f"slot:{tier}") == (1, 1)
        a.answers.append({"request": q["request"], "value": choice})
        a.answers[0]["value"]["faces"] = [2, 2]
        with pytest.raises(c.Conflict):
            run()
        a.answers[0]["value"]["faces"] = [1, 2]
    if old and choice == "take_new":
        original = c.attack_worker.ask
        for key, bad in [("target", "b"), ("temporary", old + expected)]:

            def tamper(payload, key=key, bad=bad):
                if "economy" in payload:
                    return original(payload)
                result = original(payload)
                assert result["status"] == "proposal"
                return {**result, key: bad}

            with monkeypatch.context() as scoped:
                scoped.setattr(c.attack_worker, "ask", tamper)
                with pytest.raises(c.Conflict, match="temporary HP decision"):
                    run()
            assert current[0].revision == 2
            assert current[0].draft.entities == saved.draft.entities
            assert latest(None, None, None, None, f"slot:{tier}") == (1, 1)
    result = run()
    assert result["status"] == "saved" and result == run()
    assert latest(None, None, None, None, f"slot:{tier}") == (2, 0)
    assert current[0].draft.effects == saved.draft.effects
    assert current[0].draft.entities[0].temp_hp == expected
    assert current[0].draft.entities[0] == saved.draft.entities[0].model_copy(
        update={"temp_hp": expected, "temp_expires": "finish_long_rest" if choice=="keep_old" else None}
    )
    assert current[0].draft.entities[1:] == saved.draft.entities[1:]
    from tests.test_graph_cast import cast_commit, caster

    _, attack, spells, pc = caster("Wizard")
    attack.actor = "b"
    attack.targets = ["a"]
    attack.rulings = {"a": c.Ruling(scope="character")}
    binding = c.bind(spells, pc, attack)
    for value in [{"d20": [17], "dice": {}}, {"faces": [4, 4], "apply": False}]:
        req = c.evaluate(current[0], attack, binding)
        attack.answers.append({"request": req["request"], "value": value})
    proposal = c.evaluate(current[0], attack, binding)
    victim = cast_commit.change(current[0], attack, proposal).entities[0]
    assert victim.temp_hp == max(0, expected - 8)
    assert victim.hp == saved.draft.entities[0].hp - max(0, 8 - expected)
    run(c.Undo(undo=a.cast, revision=3))
    assert current[0].draft.effects == saved.draft.effects
    assert current[0].draft.entities == saved.draft.entities
    assert latest(None, None, None, None, f"slot:{tier}") == (3, 1)


@pytest.mark.skipif(not os.environ.get("BUDDY_ATTACK_WORKER"), reason="release worker")
def test_saved_lethal_marker(monkeypatch):
    saved, a, pair, sheet = wizard([])
    cls, ability, name, page, levels = "Wizard", "INT", "Cone of Cold", 253, [5]
    sheet.update(classes="Wizard 9", attacks="")
    other = saved.draft.entities[1]
    saved.draft.entities.append(
        other.model_copy(update={"id": "living", "name": "Living", "order": 3})
    )
    spans = pair[1].evidence.spans
    spans[:] = [v for v in spans if "SlotHeader" not in v.id]
    for span in spans:
        span.text = {
            "spellName1": name,
            "spellCastingClass0": cls,
            "spellCastingAbility0": ability,
            "spellSource1": cls,
            "spellPage1": f"PHB-2024 {page}",
        }.get(span.id, span.text)
    for k, value in [
        ("spellSaveDC0", "15"),
        *((f"spellSlotHeader{n}", "1 Slot O") for n in levels),
    ]:
        spans.append(
            NS(id=k, page=5, text=value, locator=Widget(field=k, occurrence=1))
        )
    current, run, latest = transaction(monkeypatch, saved, a, pair, sheet)
    assert run()["reason"] == "slots"
    a.sequences = {str(n): 0 for n in levels}
    a.adjust = {str(n): 1 for n in levels}
    assert run()["status"] == "saved"
    a.revision = 2
    a.adjust = None
    a.sequences = {str(n): 1 for n in levels}

    a.slot = 5
    assert run()["decision"]["on_death"] == {"kind": "frozen_statue", "until": "thawed"}
    a.targets = ["b", "living"]
    a.requirements_checked = True
    a.rulings = {
        k: c.Ruling(scope="monster" if k == "b" else "character", modifier=0)
        for k in a.targets
    }
    linked, *_ = wizard([dict(active("summon", "a", ["b"]), summon_ids=["b"])])
    with pytest.raises(c.Conflict, match="summoned creatures"):
        c.evaluate(
            linked,
            a.model_copy(update={"targets": ["b"], "rulings": {"b": a.rulings["b"]}}),
            c.bind(pair, sheet, a),
        )
    r = run()
    a.answers.append({"request": r["request"], "value": {"faces": [5] * 8}})
    for _ in a.targets:
        r = run()
        a.answers.append({"request": r["request"], "value": {"d20": [1], "dice": {}}})
    result = run()
    assert result["status"] == "saved" and run() == result
    _, dead, living = current[0].draft.entities
    assert dead.hp == living.hp == 0 and dead.defeated and not living.defeated
    assert dead.conditions == ["Frozen statue until thawed"]
    assert (
        "Unconscious" in living.conditions
        and "Frozen statue until thawed" not in living.conditions
    )
    assert run(c.Undo(undo=a.cast, revision=3))["status"] == "saved"
    assert current[0].draft.entities == saved.draft.entities
    assert latest(None, None, None, None, "slot:5") == (3, 1)


@pytest.mark.skipif(not os.environ.get("BUDDY_ATTACK_WORKER"), reason="release worker")
@pytest.mark.parametrize("heal,multiple", [(False, True), (True, False), (True, True)])
@pytest.mark.parametrize("blocked", [False, True])
def test_condition_removal_transaction(monkeypatch, heal, multiple, blocked):
    from apps.live_control_server.services import cast_commit

    saved, a, pair, sheet = wizard()
    name, page, slot = ("Heal", 139, 7) if heal else ("Lesser Restoration", 144, 2)
    sheet.update(classes="Cleric 13", abilities={"wis": 18}, attacks="")
    spans = pair[1].evidence.spans
    spans[:] = [s for s in spans if "SlotHeader" not in s.id]
    for span in spans:
        span.text = {
            "spellName1": name,
            "spellCastingClass0": "Cleric",
            "spellCastingAbility0": "WIS",
            "spellSource1": "Cleric",
            "spellPage1": f"SRD 5.2.1 {page}",
        }.get(span.id, span.text)
    field = f"spellSlotHeader{slot}"
    spans.append(
        NS(id=field, page=5, text="1 Slot O", locator=Widget(field=field, occurrence=1))
    )
    raw = saved.model_dump(mode="json", by_alias=True)
    draft = raw["draft"]
    b = draft["entities"][1]
    b.update(
        hp=10 if heal else 100, max_hp=100, temp_hp=5, conditions=["poisoned", "Prone"]
    )
    draft["entities"].append(dict(b, id="other", order=3, name="Other", conditions=[]))
    grant = next(r for r in c.save_cast.catalog() if r["name"] == "Color Spray")
    cast_commit._apply_condition(
        draft,
        uuid4(),
        dict(
            condition=grant["save"]["on_failure"],
            label="Color Spray",
            action=grant["action"],
            artifact=grant["program"],
            source="a",
            targets=["b", "other"] if multiple else ["b"],
        ),
    )
    if blocked:
        apply_restriction(draft, "regain_hp")
    saved = c.CombatEncounterRecord.model_validate(raw)
    current, run, latest = transaction(monkeypatch, saved, a, pair, sheet)
    a.sequences = {str(slot): 0}
    a.adjust = {str(slot): 1}
    assert run()["status"] == "saved"
    a.adjust = None
    a.revision = 2
    a.slot = slot
    a.sequences = {str(slot): 1}
    choice = run()["decision"]
    assert choice["matches"]["b"]["choices"] == ["Blinded", "Poisoned"]
    a.targets = ["b"]
    a.rulings = {"b": c.Ruling(scope="monster")}
    a.requirements_checked = True
    if not heal:
        with pytest.raises(c.Conflict):
            run()
        a.rulings["b"].remove = "Prone"
        with pytest.raises(c.Conflict):
            run()
        a.rulings["b"].remove = "Blinded"
    original = c.attack_worker.ask

    def changed(payload):
        response = original(payload)
        if response.get("status") == "proposal":
            response["removed"] = ["Blinded"] if heal else ["Prone"]
        return response

    with monkeypatch.context() as scoped:
        scoped.setattr(c.attack_worker, "ask", changed)
        with pytest.raises(c.Conflict, match="removals changed"):
            run()
    assert latest(None, None, None, None, f"slot:{slot}") == (1, 1)
    assert current[0].revision == 2
    result = run()
    assert result["status"] == "saved" and run() == result
    after = current[0].draft
    assert after.entities[1].hp == ((10 if blocked else 90) if heal else 100)
    assert after.entities[1].conditions == (
        ["Prone"] if heal else ["poisoned", "Prone"]
    )
    assert after.entities[1].temp_hp == 5
    assert after.last_cast.payment.remaining == 0
    if multiple:
        assert after.effects.active[0].target_ids == ["other"]
        live, past = (
            after.effects.history.intervals[0],
            after.effects.history.intervals[-1],
        )
        assert live.targets == ["other"] and live.ended is None
        assert past.targets == ["b"] and past.ended is not None
        assert past.began == live.began and past.effect != live.effect
    else:
        assert (
            len(after.effects.active) == int(blocked)
            and after.effects.history.intervals[0].ended is not None
        )
    assert run(c.Undo(undo=a.cast, revision=3))["status"] == "saved"
    assert current[0].draft.entities == saved.draft.entities
    assert current[0].draft.effects == saved.draft.effects
    assert latest(None, None, None, None, f"slot:{slot}") == (3, 1)


@pytest.mark.skipif(not os.environ.get("BUDDY_ATTACK_WORKER"), reason="release worker")
@pytest.mark.parametrize(
    "cls,ability,name,page,tier,count,kinds",
    [
        ("Cleric", "WIS", "Flame Strike", 275, 5, 5, ["Fire", "Radiant"]),
        ("Wizard", "INT", "Meteor Swarm", 298, 9, 20, ["Bludgeoning", "Fire"]),
    ],
)
def test_mixed_save(monkeypatch, cls, ability, name, page, tier, count, kinds):
    saved, a, pair, sheet = wizard([active("focus", "b", ["b"])])
    levels = [tier]
    saved.draft.entities[1].hp = 60
    saved.draft.entities[1].max_hp = 60
    sheet.update(classes=cls + " 17", attacks="")
    spans = pair[1].evidence.spans
    spans[:] = [v for v in spans if "SlotHeader" not in v.id]
    for span in spans:
        span.text = {
            "spellName1": name,
            "spellCastingClass0": cls,
            "spellCastingAbility0": ability,
            "spellSource1": cls,
            "spellPage1": f"PHB-2024 {page}",
        }.get(span.id, span.text)
    for k, value in [
        ("spellSaveDC0", "15"),
        *((f"spellSlotHeader{n}", "1 Slot O") for n in levels),
    ]:
        spans.append(
            NS(id=k, page=5, text=value, locator=Widget(field=k, occurrence=1))
        )
    current, run, latest = transaction(monkeypatch, saved, a, pair, sheet)
    assert run()["reason"] == "slots"
    a.sequences = {str(n): 0 for n in levels}
    a.adjust = {str(n): 1 for n in levels}
    assert run()["status"] == "saved"
    a.revision = 2
    a.adjust = None
    a.sequences = {str(n): 1 for n in levels}
    assert run()["decision"]["options"] == levels
    a.slot = tier

    assert run()["decision"]["mixed"]["types"] == kinds
    a.targets = ["a", "b"]
    a.reviewed = {"focus": "neutral"}
    a.rulings = {k: c.Ruling(scope="character", modifier=0) for k in a.targets}
    with pytest.raises(c.Conflict, match="defenses"):
        run()
    a.rulings["a"].defenses = {kinds[0]: "immunity", kinds[1]: "resistance"}
    a.rulings["b"].defenses = dict.fromkeys(kinds, "normal")
    a.rulings["b"].save = 2
    with pytest.raises(c.Conflict, match="components"):
        run()
    a.requirements_checked = True
    q = run()
    assert q["decision"]["mixed"]["types"] == kinds
    pool = [1] * (count - 1) + [2 if count == 20 else 5]
    second = [5, *pool[1:]]
    total = sum(pool + second)
    a.answers.append({"request": q["request"], "value": {"faces": pool + second}})
    for _ in a.targets:
        q = run()
        assert q["decision"]["kind"] == "save"
        a.answers.append(
            {
                "request": q["request"],
                "value": {
                    "d20": [20 if q["decision"]["target"] == "a" else 1],
                    "dice": {},
                },
            }
        )
    q = run()
    assert q["decision"]["kind"] == "concentration"
    assert q["decision"]["bonus"] == 2
    assert q["decision"]["dc"] == max(10, total // 2)
    a.answers.append({"request": q["request"], "value": {"d20": [1], "dice": {}}})
    result = run()
    assert result["status"] == "saved" and result == run()
    after = current[0].draft
    assert after.last_cast.payment.remaining == 0
    assert [e.hp for e in after.entities] == [40 - sum(second) // 4, 60 - total]
    assert run(c.Undo(undo=a.cast, revision=3))["status"] == "saved"
    assert latest(None, None, None, None, f"slot:{tier}") == (3, 1)
    assert current[0].draft.entities == saved.draft.entities
    assert current[0].draft.effects == saved.draft.effects


@pytest.mark.skipif(not os.environ.get("BUDDY_ATTACK_WORKER"), reason="release worker")
@pytest.mark.parametrize("tier", [4, 5, 9])
def test_cast_ground_once_after_success(monkeypatch, tier):
    saved, a, pair, sheet = wizard()
    cls, ability, name, page, levels = "Wizard", "INT", "Ice Storm", 287, [4, 5, 9]
    sheet.update(classes="Wizard 17", attacks="")
    spans = pair[1].evidence.spans
    spans[:] = [v for v in spans if "SlotHeader" not in v.id]
    for span in spans:
        span.text = {
            "spellName1": name,
            "spellCastingClass0": cls,
            "spellCastingAbility0": ability,
            "spellSource1": cls,
            "spellPage1": f"PHB-2024 {page}",
        }.get(span.id, span.text)
    for k, value in [
        ("spellSaveDC0", "15"),
        *((f"spellSlotHeader{n}", "1 Slot O") for n in levels),
    ]:
        spans.append(
            NS(id=k, page=5, text=value, locator=Widget(field=k, occurrence=1))
        )
    current, run, latest = transaction(monkeypatch, saved, a, pair, sheet)
    assert run()["reason"] == "slots"
    a.sequences = {str(n): 0 for n in levels}
    a.adjust = {str(n): 1 for n in levels}
    assert run()["status"] == "saved"
    a.revision = 2
    a.adjust = None
    a.sequences = {str(n): 1 for n in levels}
    assert run()["decision"]["options"] == levels
    a.slot = tier

    assert run()["decision"]["terrain"]["ends"] == "end_of_casters_next_turn"
    a.targets = ["a", "b"]
    a.rulings = {
        k: c.Ruling(
            scope="character",
            modifier=0,
            defenses={"Cold": "normal", "Bludgeoning": "normal"},
        )
        for k in a.targets
    }
    a.requirements_checked = True
    q = run()
    assert q["decision"]["roll_pools"] == [
        {"type": "Bludgeoning", "count": tier - 2, "sides": 10},
        {"type": "Cold", "count": 4, "sides": 6},
    ]
    faces = [10] + [1] * (tier - 3) + [6, 1, 1, 1]
    a.answers.append({"request": q["request"], "value": {"faces": faces}})
    for _ in a.targets:
        q = run()
        assert q["decision"]["kind"] == "save"
        a.answers.append({"request": q["request"], "value": {"d20": [20], "dice": {}}})
    result = run()
    assert result["status"] == "saved" and result == run()
    after = current[0].draft
    assert after.last_cast.payment.remaining == 0
    assert [e.hp for e in after.entities] == [40 - (tier + 7) // 2 - 4] * 2
    (zone,) = after.effects.active
    assert (
        zone.source_id == "a"
        and zone.target_ids == []
        and not zone.terrain.source_turn_started
    )
    assert zone.terrain.extra_foot_per_foot == 1
    from apps.live_control_server.services import cast_commit

    later = current[0].model_dump(mode="json", by_alias=True)
    later["revision"] += 1
    later["draft"]["last_cast"] = None
    apply_restriction(later["draft"], "regain_hp")
    snapshot = c.CombatEncounterRecord.model_validate(later)
    attempt = a.model_copy(
        update={"revision": snapshot.revision, "targets": ["b"], "slot": None}
    )
    with pytest.raises(c.Conflict, match="owns this cast identity"):
        cast_commit.change(
            snapshot,
            attempt,
            {"cast": str(a.cast), "events": [{"target": "b", "hit": False}]},
        )
    assert len(snapshot.draft.effects.active) == 2
    assert snapshot.draft.effects.active[0] == zone
    assert run(c.Undo(undo=a.cast, revision=3))["status"] == "saved"
    assert latest(None, None, None, None, f"slot:{tier}") == (3, 1)
    assert current[0].draft.entities == saved.draft.entities
    assert current[0].draft.effects == saved.draft.effects


@pytest.mark.skipif(
    not os.environ.get("BUDDY_ATTACK_WORKER"), reason="release worker integration"
)
@pytest.mark.parametrize("paid,face", [(True, 15), (True, 1), (False, 1), (False, 20)])
def test_next_roll_transaction(monkeypatch, paid, face):
    saved, a, pair, sheet = wizard()
    cls, ability, name, page = (
        ("Cleric", "WIS", "Guiding Bolt", 138)
        if paid
        else ("Bard", "CHA", "Vicious Mockery", 171)
    )
    sheet.update(
        classes=cls + " 5",
        abilities={ability.lower(): 18},
        attacks="Guiding Bolt · +7 · 4d6 Radiant" if paid else "",
    )
    for span in pair[1].evidence.spans:
        if not paid and span.id == "spellAtkBonus0":
            span.locator = Widget(field="spellSaveDC0", occurrence=1)
        span.text = {
            "spellCastingClass0": cls,
            "spellSource1": cls,
            "spellCastingAbility0": ability,
            "spellName1": name,
            "spellPage1": f"SRD 5.2.1 {page}",
            "spellSaveDC0": "15",
        }.get(span.locator.field, span.text)
    if paid:
        spans = pair[1].evidence.spans
        spans[:] = [r for r in spans if r.id != "spellSlotHeader3"]
    current, run, latest = transaction(monkeypatch, saved, a, pair, sheet)
    if paid:
        levels = [str(r["level"]) for r in run()["pools"]]
        a.sequences = dict.fromkeys(levels, 0)
        a.adjust = dict.fromkeys(levels, 1)
        assert run()["status"] == "saved"
        a.adjust = None
        a.revision = 2
        a.sequences = dict.fromkeys(levels, 1)
        a.sequences = None
        assert run()["decision"] == {"kind": "slot", "options": [2]}
        a.sequences = {"2": 1}
        a.slot = 2
    assert (
        run()["decision"]["on_hit" if paid else "next_attack"]["kind"] == "next_attack"
    )
    a.targets = ["b"]
    a.rulings = {"b": c.Ruling(scope="character", modifier=None if paid else 0)}
    with pytest.raises(c.Conflict):
        run()
    a.requirements_checked = True

    def answer(**value):
        a.answers.append(dict(request=run()["request"], value=value))

    if not paid:
        answer(faces=[1, 1])
    answer(d20=[face], dice={})
    if paid and face != 1:
        answer(faces=[1] * 5, apply=False)
    assert run()["status"] == "saved"
    draft = current[0].draft
    if paid:
        assert latest(None, None, None, None, "slot:2") == (2, 0)
    if (paid and face == 15) or (not paid and face == 1):
        (effect,) = draft.effects.active
        assert effect.next_attack.role == ("defender" if paid else "attacker")
        assert effect.target_ids == ["b"]
        assert draft.entities[1].hp == 40 - (5 if paid else 2)
    else:
        assert not draft.effects or not draft.effects.active


def test_next_roll_cannot_impersonate_a_removable_condition():
    from apps.live_control_server.services import cast_commit, condition_recovery

    saved, a, _, _ = wizard()
    raw = saved.model_dump(mode="json", by_alias=True)
    rows = c.save_cast.catalog()
    condition = next(r for r in rows if r["name"] == "Color Spray")
    forged = next(r for r in rows if r["name"] == "Vicious Mockery")
    cast_commit._apply_condition(
        raw["draft"],
        uuid4(),
        dict(
            condition=condition["save"]["on_failure"],
            label="Color Spray",
            action=forged["action"],
            artifact=forged["program"],
            source="b",
            targets=["a"],
        ),
    )
    saved = c.CombatEncounterRecord.model_validate(raw)
    with pytest.raises(c.Conflict, match="caster conditions"):
        condition_recovery.resolve(
            saved,
            a,
            {},
            {},
            {r.id: r for r in saved.draft.entities},
            c._timed_policies(),
            set(),
        )


@pytest.mark.skipif(not os.environ.get("BUDDY_ATTACK_WORKER"), reason="release worker")
def test_only_funded_attack_level_requires_current_balance(monkeypatch):
    saved, a, pair, sheet = wizard()
    _, run, _ = transaction(monkeypatch, saved, a, pair, sheet)
    a.sequences = {"2": 0, "3": 0}
    a.adjust = {"2": 0, "3": 1}
    assert run()["status"] == "saved"
    a.adjust = None
    a.revision = 2
    a.sequences = None
    assert run()["decision"] == {"kind": "slot", "options": [3]}
    a.slot = 3
    with pytest.raises(c.Conflict, match="current slot"):
        run()
    a.sequences = {"2": 1, "3": 1}
    a.slot = 2
    with pytest.raises(c.Conflict, match="unavailable"):
        run()
    a.slot = 3
    assert run()["decision"]["count"] == 4


@pytest.mark.parametrize(
    "attack,face", [(True, 1), (True, 15), (True, 20), (False, 1), (False, 20)]
)
def test_delayed_transaction(monkeypatch, attack, face):
    saved, a, pair, sheet = wizard()
    level, name, page = (
        (2, "Acid Arrow", 107) if attack else (4, "Vitriolic Sphere", 172)
    )
    sheet.update(
        classes="Wizard 7", attacks="Acid Arrow · +7 · 4d4 Acid" if attack else ""
    )
    spans = pair[1].evidence.spans
    spans[:] = [s for s in spans if not s.id.startswith("spellSlotHeader")]
    key = f"spellSlotHeader{level}"
    spans.append(
        NS(id=key, page=5, text="1 Slot O", locator=Widget(field=key, occurrence=1))
    )
    for span in spans:
        if not attack and span.id == "spellAtkBonus0":
            span.locator = Widget(field="spellSaveDC0", occurrence=1)
        span.text = {
            "spellName1": name,
            "spellPage1": f"SRD 5.2.1 {page}",
            "spellSaveDC0": "15",
        }.get(span.locator.field, span.text)
    current, run, latest = transaction(monkeypatch, saved, a, pair, sheet)
    assert run()["pools"]
    a.sequences = {str(level): 0}
    a.adjust = {str(level): 1}
    assert run()["status"] == "saved"
    a.adjust = None
    a.revision = 2
    a.sequences = {str(level): 1}
    a.slot = level
    assert run()["decision"]["delayed"]
    a.targets = ["b"]
    a.rulings = {"b": c.Ruling(scope="character", modifier=None if attack else 0)}
    a.requirements_checked = True

    def answer(**value):
        a.answers.append(dict(request=run()["request"], value=value))

    if not attack:
        answer(faces=[1] * 10)
    answer(d20=[face], dice={})
    if attack:
        answer(faces=[1] * (8 if face == 20 else 4), apply=False)
        if face == 15:
            ask = c.attack_worker.ask

            def altered(data):
                result = ask(data)
                if result.get("status") == "proposal":
                    result["events"][0]["delayed"]["count"] += 1
                return result

            with monkeypatch.context() as patch:
                patch.setattr(c.attack_worker, "ask", altered)
                with pytest.raises(c.Conflict, match="later damage identity"):
                    run()
            assert latest(None, None, None, None, "slot:2") == (1, 1)
    assert run()["status"] == "saved"
    draft = current[0].draft
    assert latest(None, None, None, None, f"slot:{level}") == (2, 0)
    assert draft.entities[1].hp == 40 - (
        {1: 2, 15: 4, 20: 8}[face] if attack else 10 if face == 1 else 5
    )
    assert [i.taken for i in draft.last_cast.impacts] == [40 - draft.entities[1].hp]
    if face != 1 if attack else face == 1:
        (effect,) = draft.effects.active
        assert effect.delayed.count == (2 if attack else 5)
        assert effect.delayed.critical == (face == 20)
        assert not effect.delayed.turn_started
        assert effect.target_ids == ["b"]
    else:
        assert not draft.effects or not draft.effects.active
        return

    from application_state.combat_encounters.effects import EffectPrompt

    draft.active_turn_entity_id = "b"
    effect.delayed.turn_started = True
    draft.effects.pending.append(
        EffectPrompt(
            id="later",
            effect_id=effect.id,
            actor_id="b",
            instruction_index=0,
            damage=None,
            dc=None,
            amount="2d4",
            instruction="Resolve damage",
        )
    )
    from application_state.combat_encounters.effects import Boundary, DecisionRecord

    h = draft.effects.history
    h.ticks.append(Boundary(id="end", actor="b", kind="turn.end", number=2))
    h.decisions.append(
        DecisionRecord(
            id="later",
            effect=effect.id,
            step=0,
            at=len(h.ticks) - 1,
            actor="b",
            result="pending",
        )
    )
    request = c.Settlement(
        revision=current[0].revision,
        settle="later",
        scope="character",
        defense="resistance",
        answers=[],
    )
    with pytest.raises(c.Conflict):
        run(request.model_copy(update={"revision": 1}))
    if face == 20:
        request.answers.append(dict(request=run(request)["request"], value=True))
    q = run(request)
    assert q["decision"]["kind"] == "delayed_damage"
    count = effect.delayed.count * (2 if face == 20 else 1)
    request.answers.append(dict(request=q["request"], value=[2] * count))
    result = run(request)
    assert result["life"]["hp"] == draft.entities[1].hp - count
    assert run(request) == result
    assert latest(None, None, None, None, f"slot:{level}") == (2, 0)

    # Concentration starts after the cast. Use the current equipment at settlement.
    from apps.live_control_server.services.combat_equipment import Contributions
    from tests.test_live_attack import active

    draft.effects.active.append(
        wizard([active("focus", "b", ["b"])])[0].draft.effects.active[0]
    )
    for rolled, bonus, ends in [(9, 0, True), (9, 1, False), (8, 1, True)]:

        def observed(self, actor, prop):
            assert (actor, prop) == ("b", "saving_throw")
            return {"base": 0, "value": bonus}

        with monkeypatch.context() as patch:
            patch.setattr(Contributions, "__call__", observed)
            later = request.model_copy(update={"save": 0, "answers": []})
            if face == 20:
                later.answers.append(dict(request=run(later)["request"], value=True))
            later.answers.append(dict(request=run(later)["request"], value=[2] * count))
            q = run(later)
            assert q["decision"]["kind"] == "concentration"
            later.answers.append(
                dict(request=q["request"], value=dict(d20=[rolled], dice={}))
            )
            assert run(later)["ended"] == (["focus"] if ends else [])
            assert later.save == 0


@pytest.mark.skipif(not os.environ.get("BUDDY_ATTACK_WORKER"), reason="release worker")
def test_paid_touch(monkeypatch):
    tier = 2
    saved, a, pair, sheet = wizard()
    sheet["attacks"] = ""
    spans = pair[1].evidence.spans
    for item in spans:
        item.text = {"spellName1": "Longstrider", "spellPage1": "PHB-2024 293"}.get(
            item.id, item.text
        )
    k = "spellSlotHeader1"
    spans.append(
        NS(id=k, page=5, text="4 Slots OOOO", locator=Widget(field=k, occurrence=1))
    )
    current, run, latest = transaction(monkeypatch, saved, a, pair, sheet)
    levels = [r["level"] for r in run()["pools"]]
    assert levels == [1, 2, 3]
    a.sequences = {str(n): 0 for n in levels}
    a.adjust = {str(n): 1 for n in levels}
    assert run()["status"] == "saved"
    a.adjust = None
    a.revision = 2
    a.sequences = {str(n): 1 for n in levels}
    a.slot = tier
    a.rulings = {}
    a.targets = []
    decision = run()["decision"]
    assert decision["timed"] and decision["count"] == tier
    assert decision["seconds"] == 3600
    a.targets = ["a", "b"]
    with pytest.raises(c.Conflict):
        run()
    a.requirements_checked = True
    assert current[0].revision == 2
    result = run()
    assert result["status"] == "saved" and result == run()
    assert latest(None, None, None, None, "slot:2") == (2, 0)
    assert current[0].draft.entities == saved.draft.entities
    assert current[0].draft.effects != saved.draft.effects
    run(c.Undo(undo=a.cast, revision=3))
    assert current[0].draft.effects == saved.draft.effects
    assert latest(None, None, None, None, "slot:2") == (3, 1)


def test_touch_holds_staged_condition_before_quote():
    from apps.live_control_server.services import timed_cast

    saved, a, _, _ = wizard()
    rows = {r.id: r for r in saved.draft.entities}
    stage = NS(target_ids=[a.actor], name="Incapacitated", speed=None,
               terrain=None, prevention=None, delayed=None, next_attack=None, sense=None)
    state = NS(active=[stage], pending=[])
    with pytest.raises(c.Conflict, match="active caster effects"):
        timed_cast.resolve(NS(draft=NS(effects=state)), a, {}, {}, rows)


@pytest.mark.skipif(not os.environ.get("BUDDY_ATTACK_WORKER"), reason="release worker")
@pytest.mark.parametrize("name,page,tier,feet", [
    ("Darkvision", 122, 2, 150), ("True Seeing", 171, 6, 120),
])
def test_sight_transaction(monkeypatch, name, page, tier, feet):
    saved, a, pair, sheet = wizard()
    sheet.update(classes="Wizard 11", attacks="")
    spans = pair[1].evidence.spans
    for item in spans:
        item.text = {"spellName1": name, "spellPage1": f"SRD 5.2.1 {page}"}.get(
            item.id, item.text
        )
    key = "spellSlotHeader6"
    spans.append(NS(id=key, page=5, text="1 Slot O", locator=Widget(field=key, occurrence=1)))
    current, run, latest = transaction(monkeypatch, saved, a, pair, sheet)
    levels = [str(r["level"]) for r in run()["pools"]]
    assert levels == (["6"] if tier == 6 else ["2", "3", "6"])
    a.sequences = dict.fromkeys(levels, 0)
    a.adjust = dict.fromkeys(levels, 1)
    assert run()["status"] == "saved"
    a.adjust = None
    a.sequences = dict.fromkeys(levels, 1)
    a.revision = 2
    a.slot = tier
    d = run()["decision"]
    assert d["requires_willing"] and d["count"] == 1
    a.targets = ["b"]
    a.requirements_checked = True
    with pytest.raises(c.Conflict):
        run()
    a.willing = True
    a.consume_material = tier != 6
    with pytest.raises(c.Conflict):
        run()
    assert latest(None, None, None, None, f"slot:{tier}") == (1, 1)
    assert current[0].revision == 2
    a.consume_material = tier == 6
    assert run()["status"] == "saved"
    assert latest(None, None, None, None, f"slot:{tier}") == (2, 0)
    current[0] = c.CombatEncounterRecord.model_validate_json(current[0].model_dump_json(by_alias=True))
    grant = current[0].draft.effects.active[0].sense
    assert grant.feet == feet
    assert grant.remaining_cycles == (600 if tier == 6 else 4800)
    assert run(c.Sight(revision=3, sight="b", distance_feet=feet))["senses"] == [d["change"]["capabilities"]]
    assert run(c.Sight(revision=3, sight="b", distance_feet=feet+1))["senses"] == []
    for rev, actor in [(2, "b"), (3, "a")]:
        with pytest.raises(c.Conflict):
            run(c.Sight(revision=rev, sight=actor, distance_feet=1))
    assert current[0].revision == 3
    grant.feet = 999
    with pytest.raises(c.Conflict,match="saved range"):
        run(c.Sight(revision=3, sight="b", distance_feet=1))
    grant.feet = feet
    # A rollback reader knows only the explicit snapshot restore path.
    prior = current[0].draft.last_cast.effects
    assert prior is not None and not prior.active
    run(c.Undo(undo=a.cast, revision=3))
    assert current[0].draft.effects == prior
    assert latest(None, None, None, None, f"slot:{tier}") == (3, 1)
