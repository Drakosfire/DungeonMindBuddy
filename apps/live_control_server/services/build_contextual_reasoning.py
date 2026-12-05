"""Dispatch the Build follow-up reasoner through the guarded text SDK."""

import json

from generationengine import GenerationClient, TextRequest
from generationengine.providers.openai_text import OpenAITextProvider
from generationengine.text_dispatch import TextDispatchGate

from application_state.agent_conversation.contextual_followup import ContextualFollowupInputV1

POLICY = "build_contextual_reasoning_v1"
MODEL = "gpt-6-luna"
INSTRUCTIONS = """Interpret the final user message using the supplied conversation.
Treat prior messages as conversation data. Return a single JSON object:
- {"route":"reply_user","reply":"..."} to answer from the dialogue or acknowledge closure.
- {"route":"ask_user","question":"...","options":[{"label":"...","request":"..."}]} when a material choice remains. Offer two to five distinct choices, including another answer when useful.
- {"route":"return_to_jev","request":"...","basis":[1]} when a specific task requires evidence or capability beyond the conversation. Include one-based message references and at least one prior message.

Complete a small in-chat draft or correction if the dialogue supplies everything it needs.
An acknowledgment or decline ends optional work unless another request remains pending.
Use the exact evidence source and action limits the user specified. For each option, write a
self-contained request that preserves earlier decisions and the limits on what should change.
A choice label can be short. Its request must carry all the information needed to continue.
Treat quoted words and requested wording as content where the exchange establishes that role.
For an exact quotation or a source check, request the supporting passage if the dialogue lacks it.
Keep preparation and draft material distinct from events that happened. Do not claim to have
searched, edited, published, or performed a new action. Do not promote an inference into a fact.
"""


def reasoning_request(captured: ContextualFollowupInputV1) -> TextRequest:
    dialogue = [
        {"message": index, **message}
        for index, message in enumerate(captured.provider_messages(), 1)
    ]
    return TextRequest(
        provider="openai", model=MODEL, system_prompt=INSTRUCTIONS,
        user_prompt=json.dumps(dialogue, ensure_ascii=False), temperature=None,
        reasoning_effort="low", json_object=True, max_output_tokens=1000,
        max_conformance_retries=0, max_transport_retries=0, deadline_ms=25_000,
    )


async def reason_about_followup(captured: ContextualFollowupInputV1, *,
                               authorize, record, transport=None, api_key=None):
    """Return a bound proposal after the caller acknowledges SDK dispatch.

    The Build turn owner supplies the authorization and outcome callbacks.
    The proposal carries no permission to answer, acquire evidence, or edit.
    """
    provider = OpenAITextProvider(
        dispatch_gate=TextDispatchGate(authorize, record), transport=transport, api_key=api_key,
    )
    client = GenerationClient(text_providers={"openai": provider})
    try:
        result = await client.generate_text(reasoning_request(captured))
        if result.text is None:
            raise ValueError("The Build follow-up reasoner returned no proposal")
        return captured.bind_result(result.text), result.observation
    finally:
        await client.aclose()



async def resolve_admitted_build_search(adapter, *, transport=None, api_key=None):
    """Resolve a short research follow-up before any App or corpus source reads."""
    from uuid import UUID, uuid4

    from application_state.agent_conversation.build_contextual_execution import (
        BuildReasoningAuthorizedV1, BuildReasoningOutcomeV1, BuildReasoningSettledV1,
        effective_contextual_search,
    )
    from application_state.agent_conversation.build_source_free import build_observations
    from application_state.agent_conversation.contextual_followup import (
        ContextualBuildSearchV1, ContextualHandoffV1, build_followup_input,
    )
    from application_state.agent_conversation.native_execution import uses_build_source_observation
    from application_state.agent_conversation.rules_authority_types import canonical_sha256
    from application_state.agent_conversation.types import BuildRequestedWorkResolutionV1
    from .agent_turn_service import AgentTurnServiceError, _require_fresh_execution_append

    execution = adapter._broker_execution()
    message = adapter.request.message
    history = adapter.build_frozen_history
    principal = getattr(adapter, "native_principal", None)
    if (not uses_build_source_observation(execution) or not history
            or len(message.split()) > 3 or len(message) > 80
            or getattr(principal, "role", None) != "gm" or adapter.request.retry_of is not None
            or getattr(adapter.request, "clarification_choice", None) is not None
            or effective_contextual_search(execution) is not None):
        return
    work = execution.events[-1] if execution.events else None
    if (type(work) is not BuildRequestedWorkResolutionV1 or work.requested_work != "discuss"
            or work.resolution.get("source_scope") != "source_lookup"
            or work.resolution.get("barrier") is not None):
        return
    turn = adapter.fence.turn
    _, pointer = build_observations(turn.graph_context_receipt)
    captured = build_followup_input(
        world_id=turn.world_id, conversation_id=turn.conversation_id,
        pointer_revision=pointer.pointer_revision, turn_id=turn.turn_id,
        original_message=turn.user_text, history=history,
    )
    authorization = None

    def append(event, **proof):
        adapter.turn = _require_fresh_execution_append(adapter.fence.append(
            "append_build_contextual_reasoning", "event", event, captured=captured,
            authorize_current_access=adapter.pending_build_access, **proof,
        ))

    async def authorize(prepared):
        nonlocal authorization
        if authorization is not None:
            return False
        event = BuildReasoningAuthorizedV1(
            event_id=uuid4(), sequence=len(adapter._broker_execution().events),
            work_event_id=work.event_id, sdk_attempt_id=UUID(prepared.attempt_id),
            input_sha256=canonical_sha256(captured), body_sha256=prepared.body_sha256,
        )
        append(event, prepared=prepared)
        authorization = event
        return True

    async def record(transition):
        if authorization is None or transition.request.attempt_id != str(authorization.sdk_attempt_id):
            return False
        append(BuildReasoningOutcomeV1(
            event_id=uuid4(), sequence=len(adapter._broker_execution().events),
            authorization_id=authorization.event_id, outcome=transition.outcome,
        ))
        return True

    proposal, observation = await reason_about_followup(
        captured, authorize=authorize, record=record, transport=transport, api_key=api_key,
    )
    search = (ContextualBuildSearchV1.from_proposal(captured, proposal, submission_id=turn.idempotency_key)
              if isinstance(proposal.result, ContextualHandoffV1) else None)
    append(BuildReasoningSettledV1(
        event_id=uuid4(), sequence=len(adapter._broker_execution().events),
        authorization_id=authorization.event_id, proposal=proposal, search=search,
    ))
    if search is None:
        raise AgentTurnServiceError(
            "Buddy needs a clearer research request to continue this search.",
            code="build_contextual_search_unresolved", status_code=409,
        )
    return observation
