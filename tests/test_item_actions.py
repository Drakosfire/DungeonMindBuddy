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
