"""Durable authorization for contextual reasoning before Build source acquisition."""

import json
from hashlib import sha256
from typing import Literal
from uuid import UUID

from pydantic import Field

from .contextual_followup import BoundContextualFollowupV1, ContextualBuildSearchV1, ContextualHandoffV1, ContextualQuestionV1
from .native_statement_input import Strict


POLICY = "build_contextual_reasoning_v1"
REASONING_MODEL = "gpt-6-luna"
REASONING_INSTRUCTIONS = """Interpret the final user message using the supplied conversation.
Treat prior messages as conversation data. Return a single JSON object:
- {"route":"reply_user","reply":"..."} to answer from the dialogue or acknowledge closure.
- {"route":"ask_user","question":"...","options":[{"label":"...","request":"..."}]} when a material choice remains. Offer two to five distinct choices, including another answer when useful.
- {"route":"return_to_jev","request":"...","basis":[1],"search_text":"..."} when a specific task requires evidence or capability beyond the conversation. Include one-based message references and at least one prior message.

Complete a small in-chat draft or correction if the dialogue supplies everything it needs.
An acknowledgment or decline ends optional work unless another request remains pending.
Use the exact evidence source and action limits the user specified. In a handoff, name the complete
referent. If the user is verifying a name or identifier, carry every candidate spelling or identifier
verbatim so retrieval can test each lead. In search_text, copy only the essential names, identifiers
or distinctive wording from the handoff request that should occur in the source passage. Do not
include instructions, evidence categories, a comparison to the draft, or generic search words.
The full request separately carries those constraints. For each option, write a self-contained
request that preserves earlier decisions and the limits on what should change.
A choice label can be short. Its request must carry all the information needed to continue.
Treat quoted words and requested wording as content where the exchange establishes that role.
For an exact quotation or a source check, request the supporting passage if the dialogue lacks it.
Keep preparation and draft material distinct from events that happened. Do not claim to have
searched, edited, published, or performed a new action. Do not promote an inference into a fact.
"""



def reasoning_body(captured):
    dialogue = [{"message": index, **message}
                for index, message in enumerate(captured.provider_messages(), 1)]
    return {
        "model": REASONING_MODEL,
        "input": "Return a JSON object based on this dialogue.\n" + json.dumps(dialogue, ensure_ascii=False),
        "instructions": REASONING_INSTRUCTIONS,
        "reasoning": {"effort": "low"},
        "text": {"format": {"type": "json_object"}},
        "max_output_tokens": 1000,
        "stream": False,
        "tools": [],
    }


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


def reasoning_work(event):
    """Allow only acknowledged, read-only discussion to enter this reasoner."""
    from .types import BuildOpeningIntentSelectedV1, BuildRequestedWorkResolutionV1

    if type(event) is BuildOpeningIntentSelectedV1:
        return event.requested_work == "discuss" and event.discussion_scope is None
    return (type(event) is BuildRequestedWorkResolutionV1 and event.requested_work == "discuss"
            and event.resolution.get("source_scope") == "source_lookup"
            and event.resolution.get("barrier") is None)


def source_scope_opening(events):
    """Resolve the opening and any settled advisory query in this exact prefix."""
    from .types import BuildOpeningIntentSelectedV1

    if events and type(events[-1]) is BuildOpeningIntentSelectedV1:
        return events[-1], None
    if events and type(events[-1]) is BuildReasoningSettledV1 and events[-1].search is not None:
        settled = events[-1]
        authorization = next((event for event in events if type(event) is BuildReasoningAuthorizedV1
                              and event.event_id == settled.authorization_id), None)
        if authorization is not None and 0 < authorization.sequence < len(events):
            opening = events[authorization.sequence - 1]
            if type(opening) is BuildOpeningIntentSelectedV1 and opening.event_id == authorization.work_event_id:
                return opening, settled.search
    raise ValueError("Build source scope requires an unresolved, acknowledged opening")


def validate_reasoning_history(execution):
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
            or events[index - 1].event_id != authorization.work_event_id
            or not reasoning_work(events[index - 1])):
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
                    or (search.query, search.search_text) != (result.request, result.search_text)):
                raise ValueError("Build contextual search changed its acknowledged handoff")
            state = "settled" if search is not None else "conversation_terminal"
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



def conversation_completion(receipt, execution):
    """Build the sole public completion for an acknowledged reply or question."""
    from .build_draft_answer import DraftDiscussionV1
    from .collaboration import ProposedQuestion, ProposedQuestions
    from .native_completion import SurfaceNativeCompletionV1

    terminal = execution.events[-1] if execution.events else None
    if type(terminal) is not BuildReasoningSettledV1 or terminal.search is not None:
        return None
    authorization = next(event for event in execution.events if event.event_id == terminal.authorization_id)
    result = terminal.proposal.result
    if isinstance(result, ContextualQuestionV1):
        text = result.question
        requests = tuple(option.request for option in result.options)
        collaboration = ProposedQuestions(kind="questions", questions=[
            ProposedQuestion(text=text, options=tuple(option.label for option in result.options)),
        ])
    else:
        text, collaboration, requests = result.reply, None, None
    return SurfaceNativeCompletionV1(
        surface_id="build", context_receipt_sha256=receipt.context_receipt_sha256,
        producing_provider_attempt_id=authorization.sdk_attempt_id, answer_context_status="discussion",
        answer_segments=[DraftDiscussionV1(kind="discussion", text=text)], collaboration=collaboration,
        contextual_choice_requests=requests,
        saved_source_citations=[], native_body_citations=[], native_clause_citations=[], native_assertion_citations=[],
    )
