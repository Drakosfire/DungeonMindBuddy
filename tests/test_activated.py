from uuid import uuid4
import os, pytest
from apps.live_control_server.services import activations as a, roll_cast, cast_commit
from application_state.errors import ApplicationStateConflictError as Conflict
from tests.test_item_actions import setup
from tests.test_action_economy import replay_fixture

pytestmark = pytest.mark.skipif(
    not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed worker replay"
)


def fixture(f=setup):
    saved, sheet, *_ = f()
    saved.draft.entities[0].ac = 19
    stats = vars(sheet.sheet) | dict(classes="Fighter 6", level=6)
    (key,) = a.profiles()
    x = a.Use(
        actor="a",
        cast=uuid4(),
        activate=key,
        commit=True,
        face=5,
        revision=saved.revision,
    )
    return saved, x, stats


def test_shared_spend_and_undo():
    saved, x, stats = fixture()
    draft = a.settle(saved, x, stats, [])
    assert draft.expenditures == a.settle(saved, x, stats, []).expenditures
    updated = saved.model_copy(update=dict(draft=draft, revision=saved.revision + 1))
    acct, offer = a.quote(updated, "a", x.activate, stats, [], "next")
    assert offer["remaining"] == 3 and "spent" in offer["hold"]
    assert acct.summary()["attacks"] == 2
    assert acct.balances["response"]["left"] == 1
    assert [e.name for e in draft.effects.active] == ["Disengaged", "AC +5"]
    assert (
        roll_cast.project_armor(updated)["projections"]["a"]["effective"] == 24
        and draft.entities[0].ac == 19
    )
    with pytest.raises(Conflict):
        a.settle(updated, x, stats, [])
    undone = cast_commit.undo(updated, x.cast)
    assert all(r.voided for r in undone.expenditures) and not undone.effects.active
    assert (
        a.quote(
            updated.model_copy(update=dict(draft=undone)),
            "a",
            x.activate,
            stats,
            [],
            "next",
        )[1]["hold"]
        is None
    )


@pytest.mark.parametrize("change", [dict(face=9), dict(face=None)])
def test_bad_inputs(change):
    saved, x, stats = fixture()
    with pytest.raises(Conflict):
        a.settle(saved, x.model_copy(update=change), stats, [])
    assert not saved.draft.expenditures


def test_past_debits_and_exhaustion():
    from application_state.combat_encounters.types import Expenditure
    from pydantic import ValidationError

    saved, x, stats = fixture()
    with pytest.raises(ValidationError):
        a.Use(**x.model_dump(), remaining=4)
    t, offer = a.quote(saved, x.actor, x.activate, stats, [], "inspect")
    assert offer["remaining"] == offer["resource"]["capacity"] == 4
    saved.draft.expenditures.append(
        Expenditure(
            actor=x.actor,
            event="previous",
            own=t.windows["own"],
            turn=t.windows["turn"],
            pool="dice",
            window=t.windows["rest"],
            units=3,
            operation="opening",
        )
    )
    assert (
        a.quote(saved, x.actor, x.activate, stats, [], "inspect")[1]["remaining"] == 1
    )
    draft = a.settle(saved, x, stats, [])
    assert [e.units for e in draft.expenditures if e.pool == "dice"] == [3, 1]
    saved.draft.expenditures[0].units = 4
    with pytest.raises(Conflict, match="No dice"):
        a.settle(saved, x, stats, [])


def test_retcon():
    saved, x, stats = fixture(replay_fixture)
    with pytest.raises(Conflict):
        a.settle(saved, x, stats, [])
    saved.draft.effects.retcon = "first"
    draft = a.settle(saved, x, stats, [])
    assert not draft.effects.active and draft.expenditures


def test_incoming_item_and_spell_use_saved_bonus():
    from apps.live_control_server.services import (
        combat_items as items,
        combat_cast as spells,
    )
    from tests.test_live_attack import fixture as blast

    saved, x, stats = fixture()
    saved.draft.active_turn_entity_id = "b"
    saved.draft.entities[1].ac = 19
    x = x.model_copy(update={"actor": "b"})
    saved = saved.model_copy(update=dict(draft=a.settle(saved, x, stats, [])))
    saved.draft.active_turn_entity_id = "a"
    _, sheet, bow, gear = setup()
    prompt = items.resolve(saved, sheet, bow, gear, [])
    bow.answers.append(items.Answer(request=prompt["request"], value=[15]))
    draft, *_ = items.resolve(saved, sheet, bow, gear, [])
    assert draft.entities[1].hp == 12
    record, attack, pair, sheet = blast()
    record.draft.entities[1].ac = 19
    record.draft.effects = saved.draft.effects
    attack.selected = True
    attack.targets = ["b", "b"]
    attack.rulings = {"b": spells.Ruling(scope="character")}
    decision = spells.evaluate(record, attack, spells.bind(pair, sheet, attack))[
        "decision"
    ]
    assert decision["dc"] == 24


def test_retcon_same_round_keeps_only_armor():
    saved, x, stats = fixture(replay_fixture)
    state = saved.draft.effects
    state.history.ticks = state.history.ticks[:4]
    state.processed = state.cursor + 1
    state.retcon = "first"
    draft = a.settle(saved, x, stats, [])
    assert [e.name for e in draft.effects.active] == ["AC +5"]


def test_no_class_only_binding():
    from apps.live_control_server.services import immediate

    source = next(iter(a.profiles().values()))["source"]
    assert not immediate.match(source, ["", "Evasive Footwork"], dict(fighter=6))
