"""Replay the separate sheet reference through the deployed item boundary."""

import json
import os
from pathlib import Path
import re

import pytest
from application_state.errors import ApplicationStateConflictError as Conflict
from apps.live_control_server.services import combat_items as c
from apps.live_control_server.services.player_inventory import recognition as rec
from tests.test_item_actions import setup

REFERENCE = (
    Path(__file__).parents[1] / "apps/live-control-ui/src/players/equipment.json"
)
WEAPONS = json.loads(REFERENCE.read_text())["items"]


def printed(
    inventory="Crossbow, Light\nCrossbow Bolts",
    attacks="Crossbow, Light · +5 · 1d8+2 Piercing",
):
    saved, sheet, x, _ = setup()
    sheet.sheet.abilities = dict(dex=14, str=8)
    sheet.sheet.attacks = attacks
    sheet.sheet.inventory = inventory
    items = [
        dict(
            key=f"sheet:1:{i}",
            name=name,
            source="sheet",
            reviews=[],
            quantity=None,
            stale=False,
            available=False,
        )
        for i, name in enumerate(inventory.splitlines(), 1)
    ]
    x = x.model_copy(
        update=dict(
            item=items[0]["key"], ammunition=items[1]["key"] if len(items) > 1 else None
        )
    )
    return saved, sheet, x, items


def resolve(case, *faces):
    saved, sheet, x, items = case
    for rolls in faces:
        ask = c.resolve(saved, sheet, x, items, [])
        assert ask["status"] == "ask"
        x.answers.append(c.Answer(request=ask["request"], value=rolls))
    return c.resolve(saved, sheet, x, items, [])


@pytest.mark.skipif(
    not os.environ.get("BUDDY_ATTACK_WORKER"), reason="needs item worker"
)
@pytest.mark.parametrize("ref", WEAPONS, ids=lambda r: r["name"])
@pytest.mark.parametrize("ordinary", [True, False])
def test_transfer(ref, ordinary):
    assert len({w["name"] for w in WEAPONS}) == 38
    name = ref["name"]
    base, kind = ref["damage"].split()
    props = ref["properties"]
    ammo = re.search(r"; (\w+)\)", props)
    ranged = "Ranged" in ref["category"]
    dex = ranged or "Finesse" in props
    mod = 4 if dex else 3
    fixed = base.isdecimal()
    damage = base if fixed else base + f"+{mod}"
    attack = f"{name} · +{mod + 3} · {damage} {kind}"
    case = printed(
        name + " (2)" + ("\n" + name + " " + ammo[1] + "s (12)" if ammo else ""), attack
    )
    saved, sheet, x, items = case
    sheet.sheet.abilities = dict(str=16, dex=18)
    mode = "ranged" if ammo else "thrown" if ranged else "melee"
    case = (
        saved,
        sheet,
        c.Use.model_validate(dict(
            x.model_dump(exclude={"hands", "feet"} if ordinary else set()),
            mode=mode, **({} if ordinary else {"feet": 10 if ranged else 5}),
        )),
        items,
    )
    rec.recognize(items, sheet, [])
    assert items[0]["recognition"]["binding"]["ability"] == (
        "Dexterity" if dex else "Strength"
    )
    dice = 0 if fixed else int(base.split("d")[0])
    draft, paid, n, _ = resolve(case, [16], *([[2] * dice] if dice else []))
    assert paid["key"] == items[-1]["key"] and n == int(ranged)
    assert draft.entities[1].hp == 12 - (int(base) if fixed else mod + dice * 2)


def test_caelynn_shape(monkeypatch):
    case = printed()
    saved, sheet, x, items = case
    text = "  NAME                QTY     WEIGHT\n  Crossbow, Light     1       5 lb.\n  Crossbow Bolts      20      1.5 lb."
    monkeypatch.setattr(rec, "source_counts", lambda *args: rec.counts(text))
    rec.recognize(items, sheet, [])
    assert items[0]["weapon"] == "Light Crossbow"
    assert items[0]["recognition"]["attack"] == "+5 · 1d8+2 Piercing"
    assert (
        items[0]["recognition"]["binding"]["definition"]
        in items[1]["recognition"]["for_weapons"]
    )
    assert [i["quantity"] for i in items] == [1, 20]
    assert not rec.counts(text + "\n" + text)
    assert "crossbow bolts" not in rec.counts(
        text + "\n  Crossbow Bolts               --"
    )
    assert not rec.counts("  Crossbow Bolts  20  1.5 lb.")
    case = saved, sheet, x.model_copy(update=dict(opening=100)), items
    with pytest.raises(Conflict, match="Stock changed"):
        resolve(case)


@pytest.mark.parametrize(
    "attack",
    [
        "+6 · 1d8+2 Piercing",
        "+5 · 1d6+2 Piercing",
        "+5 · 1d8+2 Fire",
        "+5 · 1d8+2 Piercing\nLight Crossbow · +6 · 1d8+2 Piercing",
        "",
    ],
)
def test_contradictions(attack):
    _, sheet, _, items = printed(attacks="Light Crossbow · " + attack)
    rec.recognize(items, sheet, [])
    assert "recognition" not in items[0] and items[0]["hold"]


def test_never_guess_or_overwrite():
    _, sheet, _, items = printed(
        "Dagger\nDagger\nDagger +1", "Dagger · +5 · 1d4+2 Piercing"
    )
    sheet.sheet.abilities["str"] = 14
    rec.recognize(items, sheet, [])
    assert all("recognition" not in i for i in items)
    case = printed()
    _, sheet, _, items = case
    for change in [
        dict(source="gm"),
        dict(source="graph"),
        dict(stale=True),
        dict(reviews=[{}]),
        dict(key="sheet:2:1"),
    ]:
        row = items[0] | change
        rec.recognize([row], sheet, [])
        assert "recognition" not in row
    rec.recognize(items, sheet, [], valid=False)
    assert all("recognition" not in i for i in items)
    rec.recognize(items, sheet, [dict(key="sheet:1:1", observation=dict(session=33))])
    assert "recognition" not in items[0]


@pytest.mark.skipif(
    not os.environ.get("BUDDY_ATTACK_WORKER"), reason="needs item worker"
)
def test_miss_unknown_stock_and_replay():
    case = printed()
    saved, sheet, x, items = case
    rec.recognize(items, sheet, [])
    with pytest.raises(Conflict, match="remaining count"):
        resolve(case)
    case = saved, sheet, x.model_copy(update=dict(opening=3)), items
    draft, paid, n, _ = resolve(case, [1])
    assert draft.entities[1].hp == 12 and paid["quantity"] == 3 and n == 1
    event = dict(
        key=x.ammunition,
        basis=paid["basis"],
        observation=dict(session=20),
        stock_event=dict(origin=0, units=1, before=3),
    )
    refund = event | dict(stock_event=event["stock_event"] | dict(units=-1, refund=1))
    for rows, remaining in [([event], 2), ([event, refund], 3)]:
        fresh = printed()[-1]
        rec.recognize(fresh, sheet, rows)
        assert fresh[1]["quantity"] == remaining
        fresh = printed()[-1]
        rec.recognize(fresh, sheet, [], prior=rows)
        assert fresh[1]["quantity"] == remaining
    fresh = printed()[-1]
    rec.recognize(fresh, sheet, [event], through=19)
    assert "recognition" not in fresh[1]


def test_revision_change_cannot_refresh_a_tracked_stack():
    _, sheet, _, items = printed()
    rec.recognize(items, sheet, [dict(key="sheet:0:2", name="Crossbow Bolts (20)")])
    assert "recognition" not in items[1] and "earlier sheet" in items[1]["hold"]


def test_only_compatible_ammo_and_aliases_cannot_refill():
    _, sheet, _, items = printed("Crossbow, Light\nBolts (20)\nBullets\nSling Bullets")
    rec.recognize(items, sheet, [dict(key="sheet:0:2", name="Crossbow Bolts")])
    assert "recognition" not in items[1] and items[1]["hold"]
    assert "recognition" not in items[2] and items[2]["hold"]
    (weapon,) = items[3]["recognition"]["for_weapons"]
    assert rec.options()[weapon]["name"] == "Sling"


def test_no_opening_offer_over_existing_or_previously_tracked_ammo():
    for row in [
        dict(name="Crossbow Bolts (0)"),
        dict(name="Bolt", stale=True),
        dict(name="Bolts", observation=dict(state="stored")),
    ]:
        _, sheet, _, items = printed("Crossbow, Light")
        rec.recognize(items, sheet, [])
        rec.offer_missing_ammo(items, [row])
        assert "can_count_ammo" not in items[0]["recognition"]


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="needs item worker")
def test_second_profile_counts_missing_ammunition_at_use():
    case = printed("Crossbow, Light", "Crossbow, Light · +4 · 1d8+1 Piercing")
    saved, sheet, x, items = case
    sheet.sheet.abilities["dex"] = 12
    rec.recognize(items, sheet, [])
    x = x.model_copy(update=dict(record_ammo=True, opening=7))
    case = saved, sheet, x, items
    with pytest.raises(Conflict, match="existing ammunition"):
        resolve(case)
    rec.offer_missing_ammo(items, [])
    with pytest.raises(Conflict, match="existing ammunition"):
        resolve((saved, sheet, x.model_copy(update=dict(opening=None)), items))
    draft, paid, n, _ = resolve(case, [16], [4])
    assert paid["key"] == "gm:" + str(x.cast)
    assert paid["quantity"] - n == 6 and draft.entities[1].hp == 7
    items[0]["recognition"].pop("can_count_ammo")
    decision = dict(observation=dict(binding=dict(definition=paid["definition"])))
    rec.offer_missing_ammo(items, [decision])
    assert "can_count_ammo" not in items[0]["recognition"]


@pytest.mark.parametrize("prior", [True, False])
def test_new_printed_stack_cannot_replenish_gm_count(prior):
    _, sheet, _, items = printed("Crossbow, Light\nCrossbow Bolts (20)")
    weapon = rec.catalog()[0]["light crossbow"]
    record = dict(key="gm:example", counted_in="test", sheet_revision=0,
                  observation=dict(binding=dict(definition="ammo/" + weapon)))
    rec.recognize(items, sheet, [] if prior else [record], prior=[record] if prior else [])
    assert "recognition" not in items[1] and "earlier sheet" in items[1]["hold"]


def test_reuse_successful_printed_counts_only_for_same_pinned_source(monkeypatch):
    from hashlib import sha256
    from types import SimpleNamespace
    from uuid import uuid4

    calls = []
    def read(scope, pc, revision):
        calls.append(scope.world_id)
        return b"pdf" if len(calls) > 1 else None

    table = b"NAME               QTY   WEIGHT\nCrossbow Bolts     12    1 lb."
    scope = rec.player_sheets.Scope(world_id="one", native_world_id="n")
    sheet = SimpleNamespace(pc_id="pc", revision=1, operation_id=uuid4(),
                            digest=sha256(b"pdf").hexdigest())
    monkeypatch.setattr(rec.player_sheets, "source", read)
    monkeypatch.setattr(rec.subprocess, "run", lambda *a, **kw: SimpleNamespace(stdout=table))
    assert rec.source_counts(scope, sheet) == {}
    rec.source_counts(scope, sheet).clear()
    assert rec.source_counts(scope, sheet) == {"crossbow bolts": 12}
    sheet.operation_id = uuid4()
    rec.source_counts(scope, sheet)
    rec.source_counts(scope.model_copy(update={"world_id": "two"}), sheet)
    assert calls == ["one", "one", "one", "two"]


@pytest.mark.skipif(not os.environ.get("BUDDY_ATTACK_WORKER"), reason="needs item worker")
@pytest.mark.parametrize("mode", ["melee", "thrown"])
def test_selected_copy_only(mode):
    saved, sheet, x, items = printed("Dagger\nDagger", "Dagger · +5 · 1d4+2 Piercing")
    rec.recognize(items, sheet, [])
    op = c.Use.model_validate(dict(
        x.model_dump(exclude={"hands", "feet", "ammunition"}),
        mode=mode, item=items[1]["key"], opening=1 if mode == "thrown" else None,
    ))
    draft, paid, units, _ = resolve((saved, sheet, op, items), [1])
    assert draft.entities[1].hp == 12
    assert paid["key"] == items[1]["key"] and units == int(mode == "thrown")
    assert items[0]["quantity"] is None


@pytest.mark.skipif(not os.environ.get("BUDDY_ATTACK_WORKER"), reason="needs item worker")
def test_table_range_and_critical():
    saved, sheet, x, items = printed("Crossbow, Light\nCrossbow Bolts (20)")
    rec.recognize(items, sheet, [])
    op = c.Use.model_validate(x.model_dump(exclude={"hands", "feet"}))
    assert "feet" not in op.model_dump() and "hands" not in op.model_dump()
    long = op.model_copy(update={"feet": 120})
    assert c.resolve(saved, sheet, long, items, [])["decision"]["pools"][0]["dice"] == 2
    for change in ({"feet": 321}, {"hands": 1}, {"mode": "melee"}):
        with pytest.raises(Conflict):
            c.resolve(saved, sheet, op.model_copy(update=change), items, [])
    draft, _, units, _ = resolve((saved, sheet, op, items), [20], [8, 8])
    assert units == 1 and draft.last_cast.damage == 18
    assert draft.last_cast.item_pc == sheet.pc_id
