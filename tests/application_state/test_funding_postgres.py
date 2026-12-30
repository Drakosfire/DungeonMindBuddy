"""Use the existing disposable APP clone. No Elderwyld data."""

import os
import shutil
import pytest
from application_state.combat_encounters.service import create_encounter
from application_state.combat_encounters.types import CreateCombatEncounterRequest
from application_state.unit_of_work import checked_unit_of_work
from tests.test_funding import fixture, ranked, apply, Conflict, f


@pytest.mark.parametrize("scaled", [False, True])
def test_persistent_recovery(application_state_dsn, monkeypatch, scaled):
    worker = os.getenv("BUDDY_ATTACK_WORKER") or shutil.which("buddy-attacks")
    if not worker:
        pytest.skip("installed worker replay")
    monkeypatch.setenv("BUDDY_ATTACK_WORKER", worker)
    if scaled:
        saved, stats, state = ranked("Fighter 4 / Wizard 10", 14, "Orc", left=None)
        pool, limit, other, capacity = (
            "fighter_second_wind_uses",
            3,
            "orc_adrenaline_rush",
            5,
        )
    else:
        saved, stats, state = fixture(left=None)
        pool, limit, other, capacity = "slot:1", 2, "gnome_forest", 2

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
        assert full[2] == {pool: (1, limit), other: (1, capacity)}
        cast = apply(second, stats, full, pool=pool, face=2 if scaled else None)
        save(conn, second, cast)
    with checked_unit_of_work() as conn:
        assert read(conn)[2] == {pool: (2, limit - 1), other: (1, capacity)}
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
        assert read(conn)[2] == {pool: (3, limit), other: (1, capacity)}
