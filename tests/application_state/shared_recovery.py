"""Prove that the saved occurrence reaches the existing funding ledger."""

from uuid import uuid4
from application_state.combat_encounters.service import create_encounter
from application_state.combat_encounters.types import CreateCombatEncounterRequest
from application_state.unit_of_work import checked_unit_of_work
from tests.test_funding import fixture, apply, f
from apps.live_control_server.services import mechanical_change as m


def stock(saved, state):
    pc = saved.draft.entities[0].player_sheet.pc_id
    with checked_unit_of_work() as conn:
        return {
            k: f.live_pool.latest_balance(conn, saved.world_id, "n", pc, k)
            for k in state[2]
        }


def start(facts):
    base, stats, state = fixture("Fighter", "Human", left=None)
    row = base.draft.entities[0]
    row.hp, row.max_hp, row.temp_hp = facts["hp"], facts["maximum"], facts["temp"]
    row.player_sheet = row.player_sheet.model_copy(update=dict(pc_id=str(uuid4())))
    saved = create_encounter(
        world_id="grant-test",
        placement=base.placement,
        request=CreateCombatEncounterRequest(title="Rest control"),
    )
    saved = saved.model_copy(update=dict(draft=base.draft))
    (pool,) = state[2]
    seed = apply(
        saved, stats, (*state[:2], stock(saved, state)), correct=pool, remaining=0
    )
    with checked_unit_of_work() as conn:
        f.cast_commit.save(conn, saved, seed.draft, lambda: None)
    with checked_unit_of_work() as conn:
        loaded = m.read(conn, saved)
    return loaded, stats, state, stock(loaded, state)


def recover(saved, stats, state, prior):
    assert stock(saved, state) == prior
    (pool,) = prior
    assert prior[pool][1] == 0
    occurrence = saved.draft.mechanical_changes[-1].result["occurrence"]
    if occurrence == "none":
        return 0
    rested = apply(saved, stats, (*state[:2], prior), occurrence=occurrence)
    with checked_unit_of_work() as conn:
        f.cast_commit.save(conn, saved, rested.draft, lambda: None)
    with checked_unit_of_work() as conn:
        loaded = m.read(conn, saved)
    version, left = stock(loaded, state)[pool]
    assert version == prior[pool][0] + 1 and loaded.draft.pools[0].remaining == left
    with checked_unit_of_work() as conn:
        cast = loaded.draft.last_cast.cast
        draft = f.cast_commit.undo(loaded, cast)
        f.undo(conn, loaded, cast, draft)
        f.cast_commit.save(conn, loaded, draft, lambda: None)
    assert stock(loaded, state)[pool] == (version + 1, 0)
    return left
