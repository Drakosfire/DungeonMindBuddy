"""Use the existing disposable APP clone. No Elderwyld data."""

import os
import pytest
from application_state.combat_encounters.service import create_encounter
from application_state.combat_encounters.types import CreateCombatEncounterRequest
from application_state.unit_of_work import checked_unit_of_work
from tests.test_funding import fixture, apply, Conflict, f


@pytest.mark.skipif(
    not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed worker replay"
)
def test_persistent_recovery(application_state_dsn):
    saved, stats, state = fixture(left=None)

    def encounter():
        base = create_encounter(
            world_id="grant-test", request=CreateCombatEncounterRequest(title="Trial")
        )
        return base.model_copy(
            update=dict(placement=saved.placement, draft=saved.draft)
        )

    first = encounter()
    second = encounter()

    def read(conn):
        return (
            *state[:2],
            {
                k: f.live_pool.latest_balance(conn, "grant-test", "n", "pc", k)
                for k in state[2]
            },
        )

    def save(conn, before, after):
        f.cast_commit.save(conn, before, after.draft, lambda: None)

    with checked_unit_of_work() as conn:
        initial = read(conn)
        rested = apply(first, stats, initial, occurrence="finish_long_rest")
        save(conn, first, rested)
    with checked_unit_of_work() as conn:
        full = read(conn)
        assert full[2] == {"slot:1": (1, 2), "gnome_forest": (1, 2)}
        cast = apply(second, stats, full, pool="slot:1")
        save(conn, second, cast)
    with checked_unit_of_work() as conn:
        assert read(conn)[2] == {"slot:1": (2, 1), "gnome_forest": (1, 2)}
        with pytest.raises(Conflict):
            f.undo(
                conn,
                rested,
                rested.draft.last_cast.cast,
                f.cast_commit.undo(rested, rested.draft.last_cast.cast),
            )
        identity = cast.draft.last_cast.cast
        draft = f.cast_commit.undo(cast, identity)
        f.undo(conn, cast, identity, draft)
        f.cast_commit.save(conn, cast, draft, lambda: None)
        assert read(conn)[2] == {"slot:1": (3, 2), "gnome_forest": (1, 2)}
