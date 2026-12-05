"""Durable authorization for contextual reasoning before Build source acquisition."""

from hashlib import sha256
from typing import Literal
from uuid import UUID

from pydantic import Field

from .contextual_followup import BoundContextualFollowupV1, ContextualBuildSearchV1, ContextualHandoffV1
from .native_statement_input import Strict


class BuildReasoningAuthorizedV1(Strict):
    kind: Literal["build_reasoning_authorized_v1"] = "build_reasoning_authorized_v1"
    event_id: UUID
    sequence: int = Field(ge=0, strict=True)
    work_event_id: UUID
    sdk_attempt_id: UUID
    input_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    body_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class BuildReasoningOutcomeV1(Strict):
    kind: Literal["build_reasoning_outcome_v1"] = "build_reasoning_outcome_v1"
    event_id: UUID
    sequence: int = Field(ge=0, strict=True)
    authorization_id: UUID
    outcome: Literal["sending", "known_not_sent", "response_received", "outcome_unknown"]


class BuildReasoningSettledV1(Strict):
    kind: Literal["build_reasoning_settled_v1"] = "build_reasoning_settled_v1"
    event_id: UUID
    sequence: int = Field(ge=0, strict=True)
    authorization_id: UUID
    proposal: BoundContextualFollowupV1
    search: ContextualBuildSearchV1 | None = None


REASONING_EVENTS = (BuildReasoningAuthorizedV1, BuildReasoningOutcomeV1, BuildReasoningSettledV1)


def validate_reasoning_history(execution):
    from .types import BuildRequestedWorkResolutionV1

    events = execution.events
    authorization = next((event for event in events if type(event) is BuildReasoningAuthorizedV1), None)
    if authorization is None:
        if any(isinstance(event, REASONING_EVENTS) for event in events):
            raise ValueError("Build reasoning requires its original authorization")
        return
    if execution.policy.action.contextual_source_search is not None:
        raise ValueError("A Build turn can carry only one contextual search")
    index = authorization.sequence
    if (index <= 0 or index >= len(events) or events[index] is not authorization
            or type(events[index - 1]) is not BuildRequestedWorkResolutionV1
            or events[index - 1].event_id != authorization.work_event_id
            or events[index - 1].requested_work != "discuss"
            or events[index - 1].resolution.get("source_scope") != "source_lookup"
            or events[index - 1].resolution.get("barrier") is not None):
        raise ValueError("Build reasoning requires acknowledged research work before acquisition")
    state = "authorized"
    for offset, event in enumerate(events[index + 1:], index + 1):
        if type(event) is BuildReasoningOutcomeV1:
            allowed = {
                "authorized": {"sending", "known_not_sent"},
                "sending": {"response_received", "known_not_sent", "outcome_unknown"},
            }
            if (event.sequence != offset or event.authorization_id != authorization.event_id
                    or event.outcome not in allowed.get(state, ())):
                raise ValueError("Build reasoning outcome changed its authorization or lifecycle")
            state = event.outcome
        elif type(event) is BuildReasoningSettledV1:
            if (state != "response_received" or event.sequence != offset
                    or event.authorization_id != authorization.event_id
                    or event.proposal.input_sha256 != authorization.input_sha256):
                raise ValueError("Build reasoning proposal requires its acknowledged response")
            result, search = event.proposal.result, event.search
            if isinstance(result, ContextualHandoffV1) != (search is not None):
                raise ValueError("Only a contextual handoff carries a query")
            if search is not None and (search.input_sha256 != authorization.input_sha256
                    or search.query != result.request):
                raise ValueError("Build contextual search changed its acknowledged handoff")
            state = "settled"
        elif type(event) is BuildReasoningAuthorizedV1 or state != "settled":
            raise ValueError("Build work cannot proceed past unfinished contextual reasoning")


def effective_contextual_search(execution):
    action = getattr(getattr(execution, "policy", None), "action", None)
    frozen = getattr(action, "contextual_source_search", None)
    if frozen is not None:
        return frozen
    return next((event.search for event in getattr(execution, "events", ())
                 if type(event) is BuildReasoningSettledV1), None)


def require_search_receipt(execution, observed):
    search = effective_contextual_search(execution)
    if search is not None and (search.conversation_id, search.pointer_revision) != (
        observed.conversation_id, observed.pointer_revision,
    ):
        raise ValueError("Contextual query differs from the captured Build conversation")


def request_hash(prepared):
    digest = sha256(prepared.body).hexdigest()
    if digest != prepared.body_sha256:
        raise ValueError("The prepared reasoning request changed")
    return digest
