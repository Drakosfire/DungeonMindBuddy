from copy import deepcopy
import os
from uuid import uuid4

import pytest
from application_state.errors import ApplicationStateConflictError as Conflict
from apps.live_control_server.services import immediate as i, combat_items as c
from tests.test_item_actions import setup

worker = pytest.mark.skipif(
    not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed worker replay"
)


def situation(officer=False):
    saved, sheet, x, items = setup()
    saved = saved.model_copy(update=dict(revision=x.revision))
    a, b = saved.draft.entities
    owner = a.model_copy(update=dict(id="owner", name="Leader", order=4))
    saved.draft.entities.append(owner)
    saved.draft.active_turn_entity_id = owner.id
    b.team = "enemy"
    b.hp = b.max_hp = 100
    sheet.sheet.classes = "Rogue 5 / Fighter 1"
    sheet.sheet.abilities["str"] = 10
    sheet.sheet.level = 6
    grant = next(
        k
        for k, g in i.release()["grants"].items()
        if ("markdown" in g["source"]) == officer
    )
    choice = i.Selection(
        owner=owner.id,
        grant=grant,
        signal=None if officer else "hear",
        remaining=None if officer else 3,
    )
    dagger = next(k for k, d in c.grants.options().items() if d["name"] == "Dagger")
    binding = items[0]["reviews"][0]["observation"]["binding"]
    binding.update(definition=dagger, rider=None)
    x = x.model_copy(
        update=dict(direction=choice, mode="melee", ammunition=None, feet=5, hands=1)
    )
    from application_state.combat_encounters.types import PlayerSheetPin

    saved.draft.entities[0].player_sheet = PlayerSheetPin(
        native_world_id="n",
        pc_id="pc",
        revision=1,
        operation_id=uuid4(),
        initiative_bonus=2,
    )
    return saved, sheet, x, items


def prepare(saved, x):
    owner = saved.draft.entities[-1]
    grant = x.direction.grant
    o = i.Direction(
        saved, owner, ([grant], dict(classes="Fighter 6", level=6), []), grant, x.cast
    )
    o.select(saved, saved.draft.entities[0], x.direction)
    return o


def run(saved, sheet, x, items, *rolls):
    x = x.model_copy(deep=True)
    for faces in (*rolls, None):
        result = c.resolve(
            saved,
            sheet,
            x,
            deepcopy(items),
            [],
            offer=prepare(saved, x),
            rider=i.release()["riders"][0],
        )
        if faces is None:
            return result
        assert result["status"] == "ask"
        x.answers.append(c.Answer(request=result["request"], value=faces))


@worker
@pytest.mark.parametrize(
    "officer,roll,damage,amount",
    [
        (False, [12], [3, 6], 13),
        (True, [5, 12], [3], 7),
        (False, [20], [2, 3, 6, 7], 22),
        (False, [1], None, 0),
    ],
)
def test_live_grants(officer, roll, damage, amount):
    saved, sheet, x, items = situation(officer)
    draft, row, units, activation = run(
        saved, sheet, x, items, roll, *([damage] if damage else [])
    )
    assert draft.last_cast.damage == amount and draft.active_turn_entity_id == "owner"
    assert units == 0 and activation == "Reaction"
    assert {e.pool for e in draft.expenditures} == (
        {"bonus", "response"} if officer else {"action", "response", "dice"}
    )
    after = saved.model_copy(update=dict(draft=draft, revision=x.revision + 1))
    assert i.economy.Turn(
        after, "owner", dict(classes="Fighter 6"), [], "later"
    ).summary()["attacks"] == (2 if officer else 1)
    assert not i.economy.Turn(after, "a", {}, [], "next", trigger="other").choices[
        "respond"
    ]
    undo = c.cast_commit.undo(after, x.cast)
    assert undo.entities[1].hp == 100 and all(e.voided for e in undo.expenditures)


@worker
def test_optional_cost_and_replay():
    saved, sheet, x, items = situation()
    x = x.model_copy(
        update=dict(direction=x.direction.model_copy(update=dict(optional=True)))
    )
    x = x.model_copy(
        update=dict(direction=x.direction.model_copy(update=dict(nearby="owner")))
    )
    first = run(saved, sheet, x, items, [12])
    assert first["decision"]["pools"][-1] == dict(key="optional", dice=3, sides=6)
    draft, *_ = run(saved, sheet, x, items, [12], [3, 6, 3, 4, 5])
    assert draft.last_cast.damage == 25
    later = saved.model_copy(update=dict(draft=draft, revision=2))
    x = x.model_copy(update=dict(cast=uuid4()))
    x = x.model_copy(
        update=dict(direction=x.direction.model_copy(update=dict(remaining=None)))
    )
    offer = prepare(later, x)
    assert offer.left == 2
    with pytest.raises(Conflict, match="Reaction"):
        run(later, sheet, x, items)
    with pytest.raises(Conflict, match="changed"):
        x = x.model_copy(
            update=dict(direction=x.direction.model_copy(update=dict(remaining=4)))
        )
        prepare(later, x)
    x = x.model_copy(
        update=dict(direction=x.direction.model_copy(update=dict(remaining=0)))
    )
    with pytest.raises(Conflict, match="remaining"):
        prepare(saved, x)
    x = x.model_copy(
        update=dict(direction=x.direction.model_copy(update=dict(remaining=4)))
    )
    x = x.model_copy(
        update=dict(direction=x.direction.model_copy(update=dict(signal=None)))
    )
    with pytest.raises(Conflict, match="sees or hears"):
        prepare(saved, x)


@worker
def test_second_replacement_and_decline():
    saved, sheet, x, items = situation()
    owner = saved.draft.entities[-1]
    i.economy.Turn(saved, owner.id, dict(classes="Fighter 6"), [], "start").commit(
        saved.draft, "Attack"
    )
    offer = prepare(saved, x)
    data = dict(
        answers=[],
        snapshot=dict(
            turn=1,
            expected=x.revision,
            revision=x.revision,
            cursor=1,
            recipient=x.actor,
            actors={x.actor: c.actor(saved.draft.entities[0])},
            event=str(x.cast),
            sources=[],
            ledger=dict(turn=1, cursor=1, revision=x.revision, resolved=[]),
        ),
    )
    acc = i.economy.Turn(saved, x.actor, {}, [], x.cast, trigger="offer")
    offer.bind(data, saved.draft.entities[0], acc)
    result = i.attack_worker.ask(dict(item=data))
    assert result["accepted"] is False
    offer.commit(saved.draft, result, x.actor)
    assert saved.draft.expenditures[-2].sequence == 2
    assert not any(r.actor == x.actor for r in saved.draft.expenditures)
    assert not i.economy.Turn(
        saved, owner.id, dict(classes="Fighter 6"), [], "new"
    ).choices["Attack"]


@worker
def test_installed_context(monkeypatch, tmp_path):
    import shutil, json

    saved, sheet, x, items = situation()
    prompt = run(saved, sheet, x, items)
    x.answers.append(c.Answer(request=prompt["request"], value=[1]))
    worker = i.attack_worker
    shutil.copytree(worker.BUNDLE, tmp_path / "bundle")
    f = tmp_path / "bundle/immediate.json"
    altered = json.loads(f.read_bytes())
    altered["version"] = "changed"
    f.write_text(json.dumps(altered))
    worker.stop()
    try:
        monkeypatch.setattr(worker, "BUNDLE", f.parent)
        with pytest.raises(Conflict, match="Check the extra"):
            run(saved, sheet, x, items)
    finally:
        worker.stop()


def test_source_binding():
    from hashlib import sha256

    s = dict(
        page=1,
        columns=[[0, 6], [6, 12]],
        passages=[[2, sha256(b"a b").hexdigest()]],
        **{"class": "example"},
    )
    assert i.match(s, ["      a b"], {"example": 2})
    assert not i.match(s, ["a b   a b"], {"example": 2})
    assert not i.match(s, ["a b"], {"another": 1})
    assert not i.match(s, ["a c"], {"example": 1})


@pytest.mark.parametrize("changed", ["pc", "leader"])
def test_current_sheet_checked_for_both_payers(changed):
    from unittest.mock import Mock

    saved, sheet, x, items = situation()
    pin = saved.draft.entities[0].player_sheet
    saved.draft.entities[-1].player_sheet = pin.model_copy(update={"pc_id": "leader"})
    conn = Mock()

    def execute(sql, params):
        result = Mock()
        result.fetchone.return_value = (
            2 if params[-1] == changed else 1,
            pin.operation_id,
        )
        return result

    conn.execute.side_effect = execute
    with pytest.raises(Conflict, match="sheet changed"):
        i.confirm_pins(
            conn, i.player_sheets.Scope(world_id="world", native_world_id="n"), saved, x
        )
    assert "pg_advisory_xact_lock" in conn.execute.call_args_list[0].args[0]


@worker
def test_inspect_eligibility(monkeypatch):
    saved, _, x, _ = situation()
    saved = saved.model_copy(update=dict(placement=True))
    monkeypatch.setattr(
        i, "owner_data", lambda *_: ([x.direction.grant], {"classes": "Fighter 6"}, [])
    )

    def read():
        return i.inspect(None, None, saved, "owner")[0]

    saved.draft.entities[-1].conditions = ["Stunned"]
    assert "Stunned" in read()["hold"]
    saved.draft.entities[-1].conditions = []
    saved.draft.entities[0].conditions = ["Dazed"]
    assert "Dazed" in read()["choices"][0]["hold"]
    saved.draft.entities[0].hp = "unknown"
    assert not read()["choices"]
    with pytest.raises(Conflict, match="HP"):
        i.member(saved.draft, saved.draft.entities[0].id)
    saved.draft.active_turn_entity_id = saved.draft.entities[0].id
    assert read()["hold"] == "Available on their turn" and not read()["choices"]
    with pytest.raises(Conflict, match="directing character"):
        i.prepare(None, None, saved, x)


@worker
def test_off_turn_receipt_replay_and_rider():
    from application_state.combat_encounters.effects import EncounterEffects

    saved, sheet, x, items = situation()
    saved.draft.effects = EncounterEffects(
        active=[],
        pending=[],
        recent=[],
        review_summons=[],
        cursor=2,
        processed=4,
        history=dict(
            stream="demo",
            version=1,
            intervals=[],
            decisions=[],
            ticks=[
                dict(actor=a, id=str(j), kind="turn.start", number=1)
                for j, a in enumerate(["a", "owner", "b", "a"], 1)
            ],
        ),
    )
    x = x.model_copy(
        update=dict(
            direction=x.direction.model_copy(
                update={"optional": True, "nearby": "owner"}
            )
        )
    )
    with pytest.raises(Conflict, match="Unlock"):
        run(saved, sheet, x, items)
    saved.draft.effects.retcon = "2"
    draft, *_ = run(saved, sheet, x, items, [12], [3, 6, 3, 4, 5])
    later = saved.model_copy(update=dict(draft=draft, revision=2))

    def reaction():
        return i.economy.Turn(later, "a", {}, [], uuid4(), trigger="offer")

    assert not reaction().choices["respond"]
    corrected = reaction().adjudicate(
        i.economy.Decision(
            revision=2,
            actor="a",
            cast=uuid4(),
            adjust="response",
            spend=False,
            reason="Test",
            commit=True,
        )
    )
    with pytest.raises(Conflict, match="extra damage"):
        run(
            later.model_copy(update=dict(draft=corrected)),
            sheet,
            x.model_copy(
                update=dict(
                    cast=uuid4(),
                    direction=x.direction.model_copy(update={"remaining": None}),
                )
            ),
            items,
        )
    draft.effects.retcon = None
    draft.effects.cursor = 3
    draft.active_turn_entity_id = "b"
    assert not reaction().choices["respond"]
    draft.effects.cursor = 4
    draft.active_turn_entity_id = "a"
    assert reaction().choices["respond"]


@worker
def test_order_at_long_range_can_still_use_the_adjacent_ally():
    saved, sheet, x, items = situation(True)
    x = x.model_copy(update=dict(
        direction=x.direction.model_copy(update=dict(optional=True, nearby="owner")),
        mode="thrown", feet=30
    ))
    # Long range cancels the granted advantage. One d20, no leader's die.
    draft, _, units, _ = run(saved, sheet, x, items, [12], [3, 3, 4, 5])
    assert draft.last_cast.damage == 19 and units == 1
