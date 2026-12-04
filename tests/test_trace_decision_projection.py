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


def test_project_real_opening_and_graph_reference_completion_for_exact_calls():
    from application_state.agent_conversation.types import (
        BuildGraphReferenceCompletionBindingV1, BuildOpeningIntentSelectedV1,
    )

    opening = BuildOpeningIntentSelectedV1(
        kind="build_opening_intent_selected_v1", sequence=2, event_id=uuid4(),
        controller_attempt_id=uuid4(), controller_envelope_sha256="1" * 64,
        controller_response_sha256="2" * 64, requested_work="other_creation",
    )
    completion = BuildGraphReferenceCompletionBindingV1(
        kind="build_graph_reference_completion_binding_v1", sequence=3, event_id=uuid4(),
        provider_attempt_id=uuid4(), completion_sha256="3" * 64, claim_graph_event_ids={},
        opening_event_id=opening.event_id, decision_response_sha256="4" * 64,
    )
    rows = trace_decision_actions(
        {"events": [event.model_dump(mode="json") for event in (opening, completion)]}, start=2, stop=None,
    )
    assert [(row.provider_attempt_id, row.action, row.choice) for row in rows] == [
        (opening.controller_attempt_id, "opening_validated", "other_creation"),
        (completion.provider_attempt_id, "reply_completed", None),
    ]


def test_project_recorded_plan_scope_as_separate_from_work_selection():
    controller = str(uuid4())
    rows = trace_decision_actions({"events": [
        {"sequence": 0, "kind": "native_plan_author_scope_observed_v1", "controller_attempt_id": controller},
    ]}, start=0, stop=None)
    assert [(str(row.provider_attempt_id), row.action) for row in rows] == [(controller, "scope_recorded")]
