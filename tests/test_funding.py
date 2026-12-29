import os
from uuid import uuid4

import pytest
from application_state.combat_encounters.types import PlayerSheetPin
from application_state.combat_encounters.placement import Placement
from application_state.errors import ApplicationStateConflictError as Conflict
from apps.live_control_server.services import funding as f
from tests.test_item_actions import setup

pytestmark = pytest.mark.skipif(
    not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed worker replay"
)


def fixture(job="Druid", species="Forest Gnome", left=2):
    saved = setup()[0]
    placement = Placement(
        native_world_id="n",
        binding_version=1,
        graph_revision="g",
        campaign="c",
        session=2,
        relation="session",
        timeline="t",
    )
    saved = saved.model_copy(update=dict(placement=placement, encounter_id=uuid4()))
    row = saved.draft.entities[0]
    row.player_sheet = PlayerSheetPin(
        native_world_id="n",
        pc_id="pc",
        revision=1,
        operation_id=uuid4(),
        initiative_bonus=0,
    )
    stats = dict(classes=job + " 1", level=1, species=species)
    grants = f.sources(stats)
    state = (
        grants,
        "a" * 64,
        {k: (1, left) for v in grants.values() for k in v["accounts"]},
    )
    return saved, stats, state


def apply(saved, stats, state, *, pool=False, **opts):
    view = f.project(*state)
    if pool is not False:
        opts["choice"] = next(c["key"] for c in view["routes"] if c["pool"] == pool)
    token = opts.pop("token", view["token"])
    x = f.Use(
        actor="a",
        revision=saved.revision,
        cast=uuid4(),
        funding=token,
        commit=True,
        **opts,
    )
    turn = f.action_economy.Turn(saved, "a", stats, [], x.cast)
    draft = f.settle(saved, saved.draft.entities[0], x, turn, state)
    return saved.model_copy(update=dict(draft=draft, revision=saved.revision + 1))


def test_dual_grants_preserve_witnesses():
    saved, stats, state = fixture()
    routes = f.project(*state)["routes"]
    assert (
        len(routes) == 3
        and len(next(r for r in routes if r["pool"] == "slot:1")["sources"]) == 2
    )
    for p in ["slot:1", "gnome_forest", None]:
        after = apply(saved, stats, state, pool=p, elapsed=100 if not p else None)
        assert [(r.pool, r.remaining) for r in after.draft.pools] == (
            [(p, 1)] if p else []
        )
        (effect,) = after.draft.effects.active
        assert effect.rounds_left == 100 and "24 hours" in effect.notes
        assert {e.pool for e in after.draft.expenditures} == (
            {"action", "slot"} if p == "slot:1" else {"action"}
        )
    with pytest.raises(Conflict):
        apply(saved, stats, state, pool=None)
    assert {c["pool"] for c in f.project(*fixture("Fighter")[2])["routes"]} == {
        None,
        "gnome_forest",
        "fighter_second_wind_uses",
    }
    assert not f.sources(dict(classes="Druid 2", level=2, species="Forest Gnome"))


def test_recovery_stale_quote_and_undo(monkeypatch):
    saved, stats, state = fixture("Fighter", "Human")
    key = "fighter_second_wind_uses"
    with pytest.raises(Conflict):
        apply(saved, stats, state, pool=key, face=11)
    after = apply(saved, stats, state, pool=key, face=10)
    assert after.draft.entities[0].hp == 22 and after.draft.pools[0].remaining == 1
    with pytest.raises(Conflict):
        apply(after, stats, state, pool=key, face=5)

    class Connection:
        def execute(self, *_):
            pass

    conn = Connection()
    last = after.draft.last_cast
    draft = f.cast_commit.undo(after, last.cast)
    assert draft.entities[0].hp == 12 and all(e.voided for e in draft.expenditures)
    monkeypatch.setattr(f.paid_slots, "latest_balance", lambda *a: (3, 0))
    with pytest.raises(Conflict):
        f.undo(conn, after, last.cast, draft)
    monkeypatch.setattr(f.paid_slots, "latest_balance", lambda *a: (2, 1))
    f.undo(conn, after, last.cast, draft)
    assert draft.pools[0].remaining == 2 and draft.funding_history[-1].undone
    next_saved, _, empty = fixture("Fighter", "Human", 0)
    assert next_saved.encounter_id != saved.encounter_id
    with pytest.raises(Conflict):
        apply(
            next_saved, stats, empty, pool=key, face=1, token=f.project(*state)["token"]
        )
    for occ, n in [("finish_short_rest", 1), ("finish_long_rest", 2)]:
        rest = apply(next_saved, stats, empty, occurrence=occ)
        assert rest.draft.pools[0].remaining == n and not rest.draft.expenditures
    assert (
        apply(next_saved, stats, empty, correct=key, remaining=1)
        .draft.pools[0]
        .remaining
        == 1
    )
    with pytest.raises(Conflict):
        apply(next_saved, stats, empty, correct=key, remaining=3)


def test_unknown_and_transfer():
    s, stats, state = fixture(left=None)
    with pytest.raises(Conflict):
        apply(s, stats, state, pool="slot:1")
    rest = apply(s, stats, state, occurrence="finish_long_rest")
    assert len(rest.draft.pools) == 2 and all(
        p.remaining == 2 for p in rest.draft.pools
    )
    args = fixture("Barbarian", "Human")
    with pytest.raises(Conflict):
        apply(*args, pool="rage_uses")
    after = apply(*args, pool="rage_uses", clear=True)
    assert "manually" in after.draft.effects.active[0].notes
    assert after.draft.pools[0].remaining == 1
