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
