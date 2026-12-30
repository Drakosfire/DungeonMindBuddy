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
