"""Read-only timeline facts from the durable, attempt-scoped execution ledger."""

import re
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field


TRACE_CODE_PATTERN = r"^[a-z][a-z0-9_]{0,63}$"
SafeTraceCode = Annotated[str, Field(pattern=TRACE_CODE_PATTERN)]


class TraceDecisionAction(BaseModel):
    provider_attempt_id: UUID
    choice: SafeTraceCode | None = None
    action: Literal["opening_validated", "work_validated", "source_prepared", "graph_need_validated", "scope_recorded", "reply_completed"]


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
        choice = None
        if kind in {"build_opening_intent_selected_v1", "native_play_intent_selected_v1"}:
            action = "opening_validated"
            choice = event.get("requested_work")
        elif kind == "native_retrieval_selected_v1" and event.get("world_action"):
            action = "opening_validated"
            choice = event["world_action"]
        elif kind in {"build_requested_work_resolved_v1", "plan_requested_work_selected_v1",
                      "plan_requested_work_selected_v2", "plan_requested_work_selected_v3",
                      "native_plan_opening_selected_v1", "native_plan_opening_selected_v2",
                      "native_plan_opening_selected_v3"}:
            action = "work_validated"
            choice = event.get("resolution", {}).get("source_scope") or event.get("requested_work")
            work[event["event_id"]] = (attempt_id, choice)
        elif kind == "native_build_source_settled_v1":
            attempt_id, choice = work.get(event["work_event_id"], (None, None))
            action = "source_prepared"
        elif kind == "native_plan_author_scope_observed_v1":
            action = "scope_recorded"
            choice = event.get("scope_observation", {}).get("requested_work")
        elif kind == "native_plan_graph_need_observed_v1":
            action = "graph_need_validated"
            choice = event.get("choice")
        elif kind in {"completion_binding", "build_graph_reference_completion_binding_v1",
                      "build_image_move_completion_binding_v1", "build_generated_image_completion_binding_v1"}:
            attempt_id = event.get("provider_attempt_id")
            action = "reply_completed"
        else:
            continue
        if attempt_id:
            if not isinstance(choice, str) or not re.fullmatch(TRACE_CODE_PATTERN, choice):
                choice = None
            if action == "reply_completed" and attempt_id in actions:
                choice = actions[attempt_id].choice
            actions[attempt_id] = TraceDecisionAction(provider_attempt_id=attempt_id, action=action, choice=choice)
    return list(actions.values())
