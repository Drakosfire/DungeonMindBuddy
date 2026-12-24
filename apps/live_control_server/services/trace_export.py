"""Build a portable inspection record from an authorized trace, never client handles."""
from hashlib import sha256

from application_state.agent_conversation.context_trace import (
    TraceContextSnapshot, TracePromptReference, TraceProviderCall,
)
from application_state.errors import ApplicationStateError

from .agent_prompt_evidence import read_prompt
from .provider_transcript import read_transcript


def export_attempt(trace, service):
    gaps = []
    prompts = {}
    passages = []
    try:
        calls = read_transcript(trace)["calls"]
    except (OSError, ValueError, KeyError, TypeError):
        gaps.append("Provider transcript unavailable for this attempt.")
        calls = []
    indexed = {call["provider_attempt_id"]: call for call in calls}
    missing = set()
    for call in calls:
        key = call["provider_attempt_id"]
        if call.get("phase") != "complete" or "response" not in call:
            gaps.append(f"{key} · {call.get('omission', call['phase'])}")
    for event in trace.observations:
        if isinstance(event, (TracePromptReference, TraceProviderCall)):
            key = str(event.provider_attempt_id)
            if key not in indexed:
                missing.add(key)
        if isinstance(event, TracePromptReference):
            call = indexed.get(key)
            if call and sha256(call["request"].encode()).hexdigest() == event.payload_sha256:
                prompts[key] = call["request"]
            else:
                if call:
                    gaps.append(f"{key} · prepared request differs from transport")
                try:
                    prompts[key] = read_prompt(event)
                except (ValueError, OSError):
                    gaps.append(f"{key} · prepared request unavailable")
        if isinstance(event, TraceContextSnapshot):
            for item in event.materials:
                for ref in item.historical_source_reads:
                    if (ref.world_id, ref.conversation_id) != (trace.world_id, trace.conversation_id):
                        gaps.append("Historical passage scope mismatch.")
                        continue
                    try:
                        passage = service.read_historical_source_passage(ref)
                    except ApplicationStateError:
                        gaps.append(f"{ref.source_read_id} · historical passage unavailable")
                        continue
                    passages.append(dict(reference=ref.model_dump(mode="json", by_alias=True),
                                         passage=passage.model_dump(mode="json", by_alias=True)))
    gaps.extend(f"{key} · no transport record" for key in sorted(missing))
    if trace.capture_status != "complete":
        gaps.append(f"Trace capture {trace.capture_status}")
    data = trace.model_dump(mode="json", by_alias=True)
    if trace.terminal_status != "completed" and data.get("exchange"):
        data["exchange"]["assistant_text"] = None
    return dict(schema="buddy_trace_export_v1", trace=data, calls=calls, prompts=prompts,
                historical_passages=passages, gaps=gaps)
