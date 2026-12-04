from uuid import uuid4

from application_state.agent_conversation.trace_decision_projection import trace_decision_actions


def test_later_attempt_cannot_supply_source_preparation_for_earlier_decision():
    controller = str(uuid4())
    execution = {"events": [
        {"sequence": 0, "kind": "build_requested_work_resolved_v1",
         "controller_attempt_id": controller, "event_id": "work"},
        {"sequence": 1, "kind": "native_build_source_settled_v1", "work_event_id": "work"},
    ]}
    assert [row.action for row in trace_decision_actions(execution, start=0, stop=1)] == ["work_validated"]
    assert [row.action for row in trace_decision_actions(execution, start=0, stop=None)] == ["source_prepared"]
    assert trace_decision_actions(execution, start=1, stop=None) == []
