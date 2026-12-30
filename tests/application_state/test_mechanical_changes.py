"""Isolated App records only. A transition cannot be supplied by a draft save."""

import pytest
from application_state.combat_encounters.service import create_encounter
from application_state.combat_encounters.types import CreateCombatEncounterRequest
from application_state.unit_of_work import checked_unit_of_work
from apps.live_control_server.services import mechanical_change as m
from tests.test_item_actions import setup


def encounter():
    saved = create_encounter(
        world_id="shared-test", request=CreateCombatEncounterRequest(title="Control")
    )
    with checked_unit_of_work() as conn:
        return m.CombatEncounterRecord.model_validate(
            m.save(conn, saved, setup()[0].draft, lambda: None)["record"]
        )


def test_server_only_transition(application_state_dsn):
    saved = encounter()

    def run(s, amount=5, actor="a", key="t1", allow=lambda: None):
        with checked_unit_of_work() as conn:
            return m.settle(
                conn,
                s,
                actor=actor,
                subject="b",
                source="k",
                occurrence=key,
                operation="adjust",
                facts={"n": amount},
                pin="p",
                authorize=allow,
                resolve=lambda current, prior: dict(
                    proof="b" * 64,
                    fields={"hp": current.draft.entities[1].hp - amount},
                    result={"count": prior.get("count", 0) + 1},
                ),
            )

    with pytest.raises(m.Conflict):
        run(saved, actor="x")

    def denied():
        raise PermissionError

    with pytest.raises(PermissionError):
        run(saved, allow=denied)
    after = run(saved)
    assert after.draft.entities[1].hp == 7
    assert run(saved) == after
    with pytest.raises(m.Conflict):
        run(saved, 3)
    with pytest.raises(m.Conflict):
        run(saved, key="t2")
    second = run(after, 2, key="t2")
    assert m.active(second.draft, "b", "k") == {"count": 2}
    with checked_unit_of_work() as conn:
        with pytest.raises(m.Conflict):
            m.undo(conn, after, "t1", lambda: None)
        restored = m.undo(conn, second, "t2", lambda: None)
    assert m.active(restored.draft, "b", "k") == {"count": 1}
    assert restored.draft.entities[1].hp == 7
    with pytest.raises(m.Conflict):
        run(after, 2, key="t2")


def test_protect_mechanical_changes(application_state_dsn):
    from application_state.combat_encounters.service import save_encounter
    from application_state.combat_encounters.types import SaveCombatEncounterRequest
    from application_state.errors import ApplicationStateValidationError

    saved = encounter()

    def write(value):
        with checked_unit_of_work() as conn:
            return m.settle(
                conn,
                saved,
                actor="a",
                subject="b",
                source="x",
                operation="order",
                pin="q",
                occurrence="turn1",
                facts={"value": value},
                authorize=lambda: None,
                resolve=lambda *_: dict(
                    fields={"init": value}, result={"count": 1}, proof="a" * 64
                ),
            )

    with pytest.raises(m.Conflict):
        write("1")
    current = write(1)
    for delete in (True, False):
        draft = current.draft.model_copy(deep=True)
        if delete:
            draft.mechanical_changes.clear()
        else:
            draft.mechanical_changes[0].result["count"] = True
        with pytest.raises(
            ApplicationStateValidationError, match="mechanical receipts"
        ):
            save_encounter(
                world_id=current.world_id,
                encounter_id=current.encounter_id,
                request=SaveCombatEncounterRequest(
                    expected_revision=current.revision, draft=draft
                ),
            )
    with checked_unit_of_work() as conn:
        restored = m.undo(conn, current, "turn1", lambda: None)
        assert restored.draft.entities[1].init == saved.draft.entities[1].init


def test_expiring_buffer(application_state_dsn):
    saved = encounter()
    with checked_unit_of_work() as conn:
        draft = saved.draft.model_copy(deep=True)
        row = draft.entities[1]
        row.temp_hp = 5
        row.temp_expires = "finish_long_rest"
        start = m.CombatEncounterRecord.model_validate(
            m.save(conn, saved, draft, lambda: None)["record"]
        )

    def update(s, **fields):
        with checked_unit_of_work() as conn:
            return m.settle(
                conn,
                s,
                actor="a",
                subject="b",
                source="effect",
                occurrence=str(s.revision),
                operation="test",
                facts=fields,
                pin="p",
                authorize=lambda: None,
                resolve=lambda *_: dict(proof="a" * 64, fields=fields, result={}),
            )

    with pytest.raises(m.Conflict):
        update(start, temp_expires=None)
    with pytest.raises(m.Conflict):
        update(start, temp_hp=3, temp_expires=None)
    partial = update(start, temp_hp=3)
    assert partial.draft.entities[1].temp_expires == "finish_long_rest"
    exhausted = update(partial, temp_hp=0)
    assert exhausted.draft.entities[1].temp_expires is None
    with checked_unit_of_work() as conn:
        restored = m.undo(conn, exhausted, str(partial.revision), lambda: None)
        assert restored.draft.entities[1].temp_expires == "finish_long_rest"
        assert restored.draft.entities[1].temp_hp == 3
