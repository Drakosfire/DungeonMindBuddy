"""Build a portable inspection record from an authorized trace, never client handles."""
from hashlib import sha256

from application_state.agent_conversation.context_trace import (
    TraceContextSnapshot, TracePromptReference, TraceProviderCall,
)
from application_state.errors import ApplicationStateError

from apps.live_control_server.config import ArtifactDataRootError
from .agent_prompt_evidence import read_prompt
from .provider_transcript import read_transcript


def export_attempt(trace, service):
    gaps = []
    prompts = {}
    references = {}
    try:
        calls = read_transcript(trace)["calls"]
    except (ArtifactDataRootError, OSError, ValueError, KeyError, TypeError):
        gaps.append("Provider transcript unavailable for this attempt.")
        calls = []
    indexed = {call["provider_attempt_id"]: call for call in calls}
    missing = set()
    for call in calls:
        key = call["provider_attempt_id"]
        if call.get("response_format") == "native_provider_reply":
            gaps.append(f"{key} · native SDK reply only, raw HTTP and usage unavailable")
        if call.get("phase") != "complete" or "response" not in call or call.get("omission"):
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
                except (ArtifactDataRootError, ValueError, OSError):
                    gaps.append(f"{key} · prepared request unavailable")
        if isinstance(event, TraceContextSnapshot):
            for item in event.materials:
                for ref in item.historical_source_reads:
                    if (ref.world_id, ref.conversation_id) != (trace.world_id, trace.conversation_id):
                        gaps.append("Historical passage scope mismatch.")
                        continue
                    references.setdefault(ref.turn_id, {})[ref.model_dump_json()] = ref
    passages = _resolve_passages(trace, service, references, gaps)
    gaps.extend(f"{key} · no transport record" for key in sorted(missing))
    if trace.capture_status != "complete":
        gaps.append(f"Trace capture {trace.capture_status}")
    data = trace.model_dump(mode="json", by_alias=True)
    if trace.terminal_status != "completed" and data.get("exchange"):
        data["exchange"]["assistant_text"] = None
    return dict(schema="buddy_trace_export_v1", trace=data, calls=calls, prompts=prompts,
                historical_passages=passages, gaps=gaps)


def _resolve_passages(trace, service, references, gaps):
    from application_state.agent_conversation.context_trace import TraceSourcePassage
    passages = []
    for turn_id, refs in references.items():
        try:
            attempts = service.list_context_trace_attempts(world_id=trace.world_id, turn_id=turn_id)
        except ApplicationStateError:
            attempts = []
        index = {}
        for attempt in attempts:
            if (attempt.world_id, attempt.conversation_id, attempt.turn_id) != (
                    trace.world_id, trace.conversation_id, turn_id):
                continue
            for event in attempt.observations:
                if isinstance(event, TraceSourcePassage) and event.world_id == trace.world_id:
                    key = (attempt.trace_id, attempt.attempt, event.source_read_event_id,
                           event.source_read_id, event.content_sha256)
                    index[key] = event if key not in index else None
        for ref in refs.values():
            item = index.get((ref.trace_id, ref.attempt, ref.source_read_event_id,
                              ref.source_read_id, ref.content_sha256))
            if item is None:
                gaps.append(f"{ref.source_read_id} · historical passage unavailable")
            else:
                passages.append(dict(reference=ref.model_dump(mode="json", by_alias=True),
                                     passage=item.model_dump(mode="json", by_alias=True)))
    return passages
