"""Dispatch the Build follow-up reasoner through the guarded text SDK."""

from generationengine import GenerationClient, TextRequest
from generationengine.providers.openai_text import OpenAITextProvider
from generationengine.text_dispatch import TextDispatchGate

from application_state.agent_conversation.contextual_followup import ContextualFollowupInputV1

from application_state.agent_conversation.build_contextual_execution import reasoning_body



def reasoning_request(captured: ContextualFollowupInputV1) -> TextRequest:
    body = reasoning_body(captured)
    return TextRequest(
        provider="openai", model=body["model"], system_prompt=body["instructions"],
        user_prompt=body["input"], temperature=None, reasoning_effort=body["reasoning"]["effort"],
        json_object=True, max_output_tokens=body["max_output_tokens"],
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



def contextual_opening_eligible(request, history):
    """Allow transcript-only follow-ups on the same boundary as the reasoner."""
    write = getattr(request, "build_write_capability", None)
    current_context = any(getattr(request, field, None) is not None for field in (
        "build_authored_references", "selected_knowledge", "graph_selection", "build_image_move_capture",
    )) or (write is not None and write.basis.selection is not None)
    return (
        1 <= len(request.message.split()) <= 3
        and len(request.message) <= 80
        and bool(history)
        and getattr(request, "retry_of", None) is None
        and getattr(request, "clarification_choice", None) is None
        and not current_context
    )


async def resolve_admitted_build_search(adapter, *, transport=None, api_key=None):
    """Resolve a short research follow-up before any App or corpus source reads."""
    from uuid import UUID, uuid4

    from application_state.agent_conversation.build_contextual_execution import (
        BuildReasoningAuthorizedV1, BuildReasoningOutcomeV1, BuildReasoningSettledV1,
        effective_contextual_search, reasoning_work,
    )
    from application_state.agent_conversation.build_source_free import build_observations
    from application_state.agent_conversation.contextual_followup import (
        ContextualBuildSearchV1, ContextualHandoffV1, build_followup_input,
    )
    from application_state.agent_conversation.native_execution import uses_build_source_observation
    from application_state.agent_conversation.rules_authority_types import canonical_sha256
    from .agent_turn_service import AgentTurnServiceError, _require_fresh_execution_append

    execution = adapter._broker_execution()
    history = adapter.build_frozen_history
    if (not uses_build_source_observation(execution) or not contextual_opening_eligible(adapter.request, history)
            or getattr(getattr(adapter, "native_principal", None), "role", None) != "gm"
            or effective_contextual_search(execution) is not None):
        return
    work = execution.events[-1] if execution.events else None
    if not reasoning_work(work):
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
    if isinstance(proposal.result, ContextualHandoffV1) and proposal.result.search_text is None:
        raise AgentTurnServiceError(
            "Which source should Buddy check, and what should it verify? No sources were searched.",
            code="build_contextual_query_uncertain", status_code=409,
        )
    search = (ContextualBuildSearchV1.from_proposal(captured, proposal, submission_id=turn.idempotency_key)
              if isinstance(proposal.result, ContextualHandoffV1) else None)
    append(BuildReasoningSettledV1(
        event_id=uuid4(), sequence=len(adapter._broker_execution().events),
        authorization_id=authorization.event_id, proposal=proposal, search=search,
    ))
    return observation
