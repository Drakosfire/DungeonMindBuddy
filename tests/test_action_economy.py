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
