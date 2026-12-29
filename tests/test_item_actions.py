import os
from types import SimpleNamespace as NS
from uuid import uuid4
import pytest
from application_state.combat_encounters.types import CombatEncounterRecord
from application_state.errors import ApplicationStateConflictError as Conflict
from apps.live_control_server.services import combat_items as c, cast_commit
from apps.live_control_server.services.player_inventory import stock
from tests.test_combat_actor_snapshot import record


def setup():
    saved = CombatEncounterRecord.model_validate(
        record([dict(id=k, team="pc", hp=12, max_hp=22, ac=14) for k in ("a", "b")])
    )
    saved.draft.active_turn_entity_id = "a"
    data = c.grants.options()
    weapon = next(k for k, v in data.items() if v["name"] == "Light Crossbow")
    potion = next(k for k, v in data.items() if v["name"] == "Potion of Healing")

    def item(k, code, **kw):
        observation = dict(binding=dict(definition=code, ready=True, **kw), session=2)
        return dict(
            key=k,
            name=k,
            basis="r",
            state="carried",
            quantity=2,
            available=True,
            reviews=[
                dict(version=2, sheet_revision=1, observation=observation, basis="r")
            ],
        )

    items = [
        item("bow", weapon, trained=True, ability="Dexterity", rider="d4"),
        item("stack", "ammo/" + weapon),
        item("dose", potion, grade="Common"),
    ]
    x = c.Use(
        revision=1,
        cast=uuid4(),
        item="bow",
        actor="a",
        target="b",
        stock_pin="7" * 64,
        ammunition="stack",
        mode="ranged",
        feet=10,
        hands=2,
        commit=True,
        answers=[],
    )
    sheet = NS(
        pc_id="pc",
        revision=1,
        digest="v",
        sheet=NS(classes="Sorcerer", level=6, abilities={"dex": 18}, proficiency=3),
    )
    return saved, sheet, x, items


@pytest.mark.skipif(
    not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed worker replay"
)
def test_live_item_worker():
    saved, sheet, x, items = setup()

    def run(op, *faces):
        op = op.model_copy(update={"answers": []})
        for rolls in faces:
            ask = c.resolve(saved, sheet, op, items, [])
            assert ask["status"] == "ask"
            op.answers.append(c.Answer(request=ask["request"], value=rolls))
        return c.resolve(saved, sheet, op, items, [])

    for mode, faces, expected in [
        ("normal", [[1]], 12),
        ("normal", [[16], [3, 2]], 3),
        ("resistance", [[16], [3, 2]], 8),
    ]:
        draft, row, n, activation = run(x.model_copy(update={"defense": mode}), *faces)
        assert row["key"] == "stack" and n == 1 and activation == "Action"
        assert draft.entities[1].hp == expected
        undo = cast_commit.undo(
            saved.model_copy(update=dict(draft=draft, revision=2)), x.cast
        )
        assert undo.entities[1].hp == 12
    drink = x.model_copy(
        update=dict(item="dose", mode="drink", target="a", feet=0, ammunition=None)
    )
    draft, row, n, activation = run(drink, [3, 4])
    assert draft.entities[0].hp == 21 and n == 1 and activation == "Bonus Action"
    saved.draft.entities[1].hp = 0
    saved.draft.entities[1].conditions = ["Unconscious", "Prone"]
    with pytest.raises(Conflict, match="unconsciousness"):
        run(drink.model_copy(update=dict(target="b", mode="administer", feet=5)))
    draft, *_ = run(
        drink.model_copy(update=dict(target="b", mode="administer", feet=5, wake="b")),
        [4, 4],
    )
    assert draft.entities[1].hp == 10 and draft.entities[1].conditions == ["Prone"]
    with pytest.raises(Conflict):
        run(
            drink.model_copy(
                update=dict(target="b", mode="administer", feet=6, wake="b")
            )
        )


def test_stock_safety():
    saved, sheet, x, items = setup()
    with pytest.raises(Conflict):
        c.resolve(saved, sheet, x.model_copy(update={"ammunition": "dose"}), items, [])
    rows = [
        dict(
            key="stack",
            basis="r",
            version=3,
            stock_event=dict(
                activation="Action",
                encounter=str(saved.encounter_id),
                turn=1,
                origin=2,
                units=1,
            ),
            observation=dict(session=3),
        )
    ]
    with pytest.raises(Conflict):
        c.resolve(saved, sheet, x, items, rows)
    assert stock.subtract(items, rows, 2)[1]["quantity"] == 2
    assert stock.subtract(items, rows, 3)[1]["quantity"] == 1
    assert not stock.available(rows, saved.encounter_id, 1, "Action")
    assert stock.available(rows, uuid4(), 1, "Action")


@pytest.mark.skipif(
    not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed worker replay"
)
@pytest.mark.parametrize("field,key", [("item", "bow"), ("ammunition", "stack")])
def test_quote_pins_stack(field, key):
    saved, sheet, x, items = setup()
    items.append(next(i for i in items if i["key"] == key) | dict(key="another"))
    ask = c.resolve(saved, sheet, x, items, [])
    x.answers.append(c.Answer(request=ask["request"], value=[1]))
    with pytest.raises(Conflict):
        c.resolve(saved, sheet, x.model_copy(update={field: "another"}), items, [])


def with_focus(saved, *, pending=None, **fields):
    from application_state.combat_encounters.effects import EncounterEffects

    focus = dict(
        id="focus", name="Concentration", source_id="a", concentration=True,
        target_ids=[], summon_ids=[], owner_id=None, rounds_left=None,
        notes="", instructions=[],
    )
    saved.draft.effects = EncounterEffects(
        active=[{**focus, **fields}], pending=pending or [], recent=[],
        review_summons=[], cursor=0, processed=0,
    )
    saved.draft.effects.check_roster({"a", "b"})
    return saved.draft.effects


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed worker replay")
@pytest.mark.parametrize("faces, hp", [([[1]], 12), ([[16], [3, 2]], 3)])
def test_outgoing_strike_keeps_plain_focus_through_undo(faces, hp):
    saved, sheet, x, items = setup()
    before = with_focus(saved).model_copy(deep=True)
    for values in faces:
        ask = c.resolve(saved, sheet, x, items, [])
        x.answers.append(c.Answer(request=ask["request"], value=values))
    draft, _, spent, _ = c.resolve(saved, sheet, x, items, [])
    assert draft.entities[1].hp == hp and spent == 1
    assert draft.effects == before
    restored = cast_commit.undo(saved.model_copy(update=dict(draft=draft, revision=2)), x.cast)
    assert restored.effects == before and restored.entities[1].hp == 12


@pytest.mark.parametrize("fields", [
    {}, {"source_id": "b"}, {"target_ids": ["b"]}, {"rounds_left": 3},
    {"notes": "changes damage"}, {"concentration": False}, {"summon_ids": ["b"]},
])
def test_item_hold_identifies_the_actor_and_linked_effect(fields):
    saved, sheet, x, items = setup()
    name = "Concentration" if fields else "Ward"
    with_focus(saved, name=name, **fields)
    saved.draft.entities[0].name = "Scout"
    saved.draft.entities[1].name = "Hybrid"
    who = "Hybrid" if fields.get("source_id") == "b" else "Scout"
    with pytest.raises(Conflict, match=f"{who} · {name}.*Effects"):
        c.resolve(saved, sheet, x, items, [])


def test_pending_decision_wins_over_plain_focus():
    saved, sheet, x, items = setup()
    saved.draft.entities[0].name = "Scout"
    with_focus(saved, pending=[dict(
        id="check", effect_id="focus", actor_id="a", instruction_index=None,
        damage=5, dc=10, amount="", instruction="Concentration",
    )])
    with pytest.raises(Conflict, match="Open Effects.*Scout.*Concentration"):
        c.resolve(saved, sheet, x, items, [])


def test_equipment_round_spends_even_without_a_stock_debit():
    saved, sheet, x, items = setup()
    encounter = saved.encounter_id
    saved.draft.round = 8
    saved.draft.entities[0].name = "Scout"

    def entry(version, activation, **extra):
        return dict(version=version, stock_event=dict(
            encounter=str(encounter), turn=8, activation=activation, units=0, **extra
        ))

    spent = [entry(1, "Action")]
    assert stock.item_turn(spent, encounter, 8)["attack"]["spent"]
    assert not stock.item_turn(spent, encounter, 8)["restore"]["spent"]
    assert not stock.item_turn(spent, encounter, 9)["attack"]["spent"]
    assert not stock.item_turn(spent, uuid4(), 8)["attack"]["spent"]
    with pytest.raises(Conflict, match="Scout spent their Action in round 8"):
        c.resolve(saved, sheet, x, items, spent)
    spent.append(entry(2, "Bonus Action"))
    assert stock.item_turn(spent, encounter, 8)["restore"]["spent"]
    spent.append(entry(3, "Bonus Action", refund=2))
    assert not stock.item_turn(spent, encounter, 8)["restore"]["spent"]
    assert stock.item_turn(spent, encounter, 8)["attack"]["spent"]
