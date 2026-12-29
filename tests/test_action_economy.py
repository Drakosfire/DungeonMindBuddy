import os
from uuid import uuid4

import pytest
from apps.live_control_server.services import action_economy as e
from tests.test_item_actions import setup

pytestmark = pytest.mark.skipif(
    not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed worker"
)


def test_shared_projection():
    saved, sheet, x, _ = setup()

    def quote():
        return e.Turn(saved, x.actor, vars(sheet.sheet), [], uuid4())

    t = quote()
    t.commit(saved.draft, "Magic")
    assert quote().equipment()["attack"]["spent"]
    assert quote().choices["bonus"]
    assert quote().reason("paid") == "Action spent this turn."


def test_attack_continuation():
    from apps.live_control_server.services import combat_items as c, cast_commit

    saved, sheet, x, items = setup()
    sheet.sheet.classes = "Fighter 6"

    def miss(x):
        nonlocal saved
        ask = c.resolve(saved, sheet, x, items, [])
        assert ask["status"] == "ask"
        x.answers.append(c.Answer(request=ask["request"], value=[1]))
        draft, *_ = c.resolve(saved, sheet, x, items, [])
        saved = saved.model_copy(
            update={"draft": draft, "revision": saved.revision + 1}
        )

    miss(x)

    def quote():
        return e.Turn(saved, x.actor, vars(sheet.sheet), [], uuid4())

    assert quote().summary()["locked"] == ["bow"]
    assert quote().summary()["attacks"] == 1
    assert quote().reason("Magic")
    second = x.model_copy(
        update=dict(answers=[], cast=uuid4(), revision=saved.revision)
    )
    with pytest.raises(e.Conflict, match="Loading"):
        miss(second)
    items.append(dict(items[0], key="other"))
    second = second.model_copy(update={"item": "other"})
    miss(second)
    assert quote().reason("Attack")
    assert [(r.sequence, r.units) for r in saved.draft.expenditures] == [(1, 1), (2, 0)]
    saved = saved.model_copy(update={"draft": cast_commit.undo(saved, second.cast)})
    assert quote().summary()["attacks"] == 1
    assert quote().reason("Magic")


def test_response_survives_interruption_and_replay():
    from application_state.combat_encounters.effects import (
        EncounterEffects,
        MechanicalHistory,
        TurnAnchor,
    )

    saved, sheet, x, _ = setup()
    state = saved.draft.effects = EncounterEffects(
        cursor=1, processed=1, active=[], recent=[], pending=[], review_summons=[]
    )

    def quote(event=None):
        return e.Turn(saved, "a", {}, [], event or uuid4())

    def start(actor, n):
        saved.draft.active_turn_entity_id = actor
        state.history = MechanicalHistory(
            version=1,
            stream="s",
            ticks=[dict(id=str(n), actor=actor, kind="turn.start", number=1)],
            decisions=[],
            intervals=[],
        )

    def decide(spend, pool="response"):
        d = e.Decision(
            actor="a",
            revision=1,
            cast=uuid4(),
            adjust=pool,
            spend=spend,
            reason="Table decision",
            commit=True,
        )
        saved.draft.expenditures = quote(d.cast).adjudicate(d).expenditures
        with pytest.raises(e.Conflict):
            quote(d.cast)

    start("a", 1)
    quote().commit(saved.draft, "Magic")
    state.anchors = [TurnAnchor(actor="a", stream="s", id="1")]
    state.history = None
    assert quote().reason("Attack")
    start("b", 2)
    decide(True)
    with pytest.raises(e.Conflict):
        decide(True)
    with pytest.raises(e.Conflict):
        decide(False, "action")
    start("b", 3)
    assert quote().balances["response"]["left"] == 0
    decide(False)
    decide(True)
    state.cursor = 0
    assert quote().replay
    with pytest.raises(e.Conflict):
        decide(False)
    state.cursor = 1
    assert quote().balances["response"]["left"] == 0
    start("a", 4)
    assert quote().balances["response"]["left"] == 1
    assert not quote().reason("Magic")
    decide(True, "action")
    assert quote().reason("Attack")
    decide(False, "action")
    assert not quote().reason("Attack")


def test_cannot_rewrite_or_invent_saved_start():
    from application_state.combat_encounters.effects import (
        EncounterEffects,
        TurnAnchor,
        preserve_starts,
    )

    saved, *_ = setup()
    before = saved.draft
    before.effects = EncounterEffects(
        cursor=1,
        processed=1,
        active=[],
        pending=[],
        review_summons=[],
        recent=[],
        history=dict(
            stream="log",
            version=1,
            ticks=[dict(id="one", actor="a", number=1, kind="turn.start")],
            decisions=[],
            intervals=[],
        ),
    )
    after = before.model_copy(deep=True)
    after.effects.history.stream = "replacement"
    with pytest.raises(e.Conflict):
        preserve_starts(before, after)
    after.effects.history = None
    with pytest.raises(e.Conflict):
        preserve_starts(before, after)
    after.effects.anchors = [TurnAnchor(actor="a", stream="log", id="one")]
    preserve_starts(before, after)
    for before_export in (True, False):
        batch = after.model_copy(deep=True)
        batch.effects.processed = batch.effects.cursor = 2
        if before_export:
            batch.effects.anchors.append(TurnAnchor(actor="b", stream="log", id="two"))
        else:
            batch.effects.history = before.effects.history.model_copy(deep=True)
            batch.effects.history.stream = "next"
            batch.effects.history.ticks[0].actor = "b"
        preserve_starts(before, batch)
    resumed = after.model_copy(deep=True)
    resumed.effects.processed = resumed.effects.cursor = 2
    resumed.effects.anchors.append(TurnAnchor(actor="b", stream="next", id="two"))
    preserve_starts(after, resumed)
    preserve_starts(before, resumed)  # Two exports with one intervening turn
    preserve_starts(before.model_copy(update={"effects": None}), after)
    edited = after.model_copy(deep=True)
    edited.effects.anchors = []
    with pytest.raises(e.Conflict):
        preserve_starts(after, edited)


@pytest.mark.parametrize("phase", ["repeat", "final"])
def test_staged_hold(phase):
    from types import SimpleNamespace as N

    saved, *_ = setup()
    saved.draft.effects = N(
        history=None,
        anchors=[],
        cursor=1,
        processed=1,
        active=[N(target_ids=["a"], roll_grant=None, stages=N(phase=phase))],
    )
    t = e.Turn(saved, "a", {}, [], uuid4())
    assert t.summary()["paid"] == "Incapacitated"
    with pytest.raises(e.Conflict):
        t.commit(saved.draft, "Magic")
    saved.draft.effects.active.clear()
    assert not e.Turn(saved, "a", {}, [], uuid4()).reason("Magic")


def replay_fixture():
    from application_state.combat_encounters.effects import EncounterEffects

    saved, sheet, x, items = setup()
    saved.draft.round = 8
    saved.draft.entities[0].name = "Caelynn"
    saved.draft.effects = EncounterEffects(
        active=[],
        recent=[],
        pending=[],
        review_summons=[],
        cursor=10,
        processed=13,
        history=dict(
            version=1,
            stream="bath",
            intervals=[],
            decisions=[],
            ticks=[
                dict(kind="turn.start", id="first", actor="a", number=8),
                dict(kind="effect.applied", id="apply", actor="a", number=8),
                dict(kind="turn.end", id="end", actor="a", number=8),
                dict(kind="turn.start", id="second", actor="b", number=8),
                dict(kind="round.end", id="wrap", actor=None, number=8),
                dict(kind="turn.start", id="later", actor="a", number=9),
                dict(kind="turn.start", id="last", actor="b", number=9),
            ],
        ),
    )
    return saved, sheet, x, items


def test_unlock_retroactive_crossbow_no_duplicate_or_later_refill():
    from apps.live_control_server.services import (
        combat_items as c,
        cast_commit,
        paid_slots,
    )

    saved, sheet, x, items = replay_fixture()
    state = saved.draft.effects

    def account():
        return e.Turn(saved, x.actor, vars(sheet.sheet), [], uuid4())

    state.cursor, state.retcon, saved.draft.round = 12, "later", 9
    account().commit(saved.draft, "paid")
    later = account().windows
    state.cursor, state.retcon, saved.draft.round = 10, None, 8
    assert paid_slots.turn(saved.draft, "a") is None
    with pytest.raises(e.Conflict, match="Unlock"):
        c.resolve(saved, sheet, x, items, [])
    state.retcon = "first"
    assert paid_slots.turn(saved.draft, "a")
    assert account().windows["turn"] != later["turn"]
    assert account().balances["slot"]["left"] == 1
    ask = c.resolve(saved, sheet, x, items, [])
    x.answers.append(c.Answer(request=ask["request"], value=[1]))
    change, _, count, _ = c.resolve(saved, sheet, x, items, [])
    assert count == 1
    assert change.effects.history == state.history
    reloaded = type(change).model_validate_json(change.model_dump_json(by_alias=True))
    saved = saved.model_copy(update={"draft": reloaded, "revision": saved.revision + 1})
    assert account().reason("Attack") == "Action spent this turn."
    with pytest.raises(e.Conflict, match="Already recorded"):
        c.resolve(saved, sheet, x, items, [])
    reversal = cast_commit.undo(saved, x.cast)
    assert reversal.effects.retcon == "first"
    assert reversal.expenditures[0].window == later["own"]
    adjusted = account().adjudicate(
        e.Decision(
            actor="a",
            revision=2,
            cast=uuid4(),
            adjust="action",
            spend=False,
            reason="Wrong attacker",
            commit=True,
        )
    )
    saved = saved.model_copy(update={"draft": adjusted})
    assert not account().reason("Attack")
    saved.draft.effects.cursor, saved.draft.effects.retcon, saved.draft.round = (
        12,
        "later",
        9,
    )
    assert account().reason("Attack") and not account().balances["slot"]["left"]


def test_unlock_cannot_redirect_actor_round_tick_or_stream():
    from application_state.combat_encounters.effects import preserve_starts

    saved, *_ = replay_fixture()
    old = saved.draft
    opened = old.model_copy(deep=True)
    opened.effects.retcon = "first"
    preserve_starts(old, opened)
    for field, value in [("active_turn_entity_id", "b"), ("round", 9)]:
        with pytest.raises(ValueError, match="recorded actor"):
            type(old).model_validate({**opened.model_dump(by_alias=True), field: value})
    for field, value in [("retcon", "later"), ("cursor", 13), ("cursor", 9)]:
        bad = opened.model_copy(deep=True)
        setattr(bad.effects, field, value)
        with pytest.raises(ValueError, match="recorded actor"):
            type(old).model_validate(bad.model_dump(by_alias=True))
    opened.effects.history.stream = "replaced"
    with pytest.raises(e.Conflict, match="before unlocking"):
        preserve_starts(old, opened)


def test_first_retcon_preserves_later_legacy_payment():
    saved, _, x, _ = replay_fixture()
    rows = [
        dict(
            version=1,
            stock_event=dict(
                encounter=str(saved.encounter_id), activation="Action", turn=9
            ),
        )
    ]
    saved.draft.effects.retcon = "first"
    e.Turn(saved, x.actor, {}, rows, uuid4()).commit(saved.draft, "bonus")
    saved.draft.effects.cursor, saved.draft.effects.retcon, saved.draft.round = (
        12,
        "later",
        9,
    )
    later = e.Turn(saved, x.actor, {}, rows, uuid4())
    assert later.reason("Attack") and not later.reason("bonus")


def test_opening_turn_does_not_reuse_future_receipts():
    saved, *_ = replay_fixture()
    saved.draft.effects.history.ticks[0].kind = "turn.end"
    saved.draft.effects.retcon = "first"
    selected = e.turns(saved, "a")
    saved.draft.effects = None
    assert e.turns(saved, "a") == selected


def test_same_round_legacy_hold_is_local_and_new_stock_is_not_reimported():
    saved, _, x, _ = replay_fixture()
    state = saved.draft.effects
    state.history.ticks[-2].number = 8
    state.retcon = "first"
    rows = [
        dict(
            version=1,
            operation="old",
            stock_event=dict(
                encounter=str(saved.encounter_id), activation="Action", turn=8
            ),
        )
    ]

    def quote():
        return e.Turn(saved, x.actor, {}, rows, uuid4())

    correction = e.Decision(
        actor=x.actor,
        revision=1,
        cast=uuid4(),
        adjust="action",
        spend=False,
        reason="Used on second turn",
        commit=True,
    )
    saved.draft.expenditures = quote().adjudicate(correction).expenditures
    assert not quote().reason("Attack")
    state.cursor, state.retcon = 12, "later"
    assert quote().reason("Attack")
    rows.clear()
    e.Turn(saved, x.actor, {}, [], "new").commit(saved.draft, "Attack")
    rows.append(
        dict(
            version=2,
            operation="new",
            stock_event=dict(
                encounter=str(saved.encounter_id), activation="Action", turn=8
            ),
        )
    )
    assert not quote().prior
    state.cursor, state.retcon = 10, "first"
    assert not quote().reason("Attack")


def test_draft_cast_must_not_travel_between_turns():
    from types import SimpleNamespace as N

    saved, *_ = replay_fixture()
    saved.draft.effects.cursor = 13
    after = saved.draft.model_copy(deep=True)
    after.pools.append(N(actor="a", operation="cast"))
    after.effects.cursor = 10
    with pytest.raises(e.Conflict, match="turn selection"):
        e.draft_activation(None, saved, after)
