"""Read-only timeline facts from the durable, attempt-scoped execution ledger."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel


class TraceDecisionAction(BaseModel):
    provider_attempt_id: UUID
    action: Literal["opening_validated", "work_validated", "source_prepared", "graph_need_validated", "reply_completed"]


def trace_decision_actions(execution, *, start, stop):
    if not isinstance(execution, dict):
        return []
    actions = {}
    work = {}
    for event in execution.get("events", []):
        if event["sequence"] < start or (stop is not None and event["sequence"] >= stop):
            continue
        kind = event["kind"]
        attempt_id = event.get("controller_attempt_id")
        if kind in {"build_opening_intent_selected_v1", "native_play_intent_selected_v1"}:
            action = "opening_validated"
        elif kind in {"build_requested_work_resolved_v1", "plan_requested_work_selected_v3"}:
            action = "work_validated"
            work[event["event_id"]] = attempt_id
        elif kind == "native_build_source_settled_v1":
            attempt_id = work.get(event["work_event_id"])
            action = "source_prepared"
        elif kind == "native_plan_graph_need_observed_v1":
            action = "graph_need_validated"
        elif kind == "completion_binding":
            attempt_id = event.get("provider_attempt_id")
            action = "reply_completed"
        else:
            continue
        if attempt_id:
            actions[attempt_id] = TraceDecisionAction(provider_attempt_id=attempt_id, action=action)
    return list(actions.values())
