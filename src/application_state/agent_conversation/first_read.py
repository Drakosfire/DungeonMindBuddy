"""A single, receipt-bound transition from World discussion to authorized research."""
from hashlib import sha256
from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from .native_statement_input import Strict

# GE requires a positive limit when offering tools. Respect any smaller APP reserve.
MAX_OUTPUT = 4096
READ = dict(name="read_source", description=(
    "Request a missing campaign fact from authorized saved World records. "
    "Use only when the answer depends on a fact absent from the conversation. "
    "Respect source limits. For invention, advice or chat alone answer directly."),
    parameters=dict(type="object", additionalProperties=False, required=["detail"],
                    properties=dict(detail=dict(type="string", minLength=1, maxLength=320))))


CREATIVE_DESCRIPTION = (
    "Look up a missing fact the user needs from authorized World records. If they ask about an existing "
    "identity, relationship or history, check it before building on a tentative idea. Otherwise use the "
    "premises they gave you. Invent what comes next directly, even for named characters. Follow the "
    "conversation’s scope. A rehearsal or a summary of this conversation uses its own events. An open "
    "page alone is never a reason to look up more."
)


def creative_offer(parent, step, optional):
    """Only the linked Make ballot can opt an eligible discussion into this wording."""
    from .domain_link import DomainLinkV1
    if optional is not True or not isinstance(step, DomainLinkV1) or step.selected != "make":
        return None
    return {"creative_scope_v3": "creative_v1", "creative_scope_v4": "creative_v2"}.get(
        getattr(parent, "make_action_wording", None))


def creative_version(execution):
    from .native_retrieval import NativeRetrievalSelectedV1
    opening = next((e for e in execution.events if type(e) is NativeRetrievalSelectedV1), None)
    return opening.creative_offer if opening is not None else None


def creative_discussion(execution):
    return creative_version(execution) is not None


def definition(execution):
    if execution is not None and creative_discussion(execution):
        return dict(READ, description=CREATIVE_DESCRIPTION)
    return READ


def tools(execution=None):
    return [dict(type="function", strict=True, **definition(execution))]


class FirstRead(Strict):
    provider_attempt_id: UUID
    name: Literal["read_source"]
    call_id: str = Field(min_length=1, max_length=512, strict=True)
    arguments: str = Field(min_length=1, max_length=4096, strict=True)

    @property
    def detail(self):
        from .source_writer_output import strict_json
        parsed = strict_json(self.arguments)
        if not isinstance(parsed, dict) or set(parsed) != {"detail"}:
            raise ValueError("Expected one research question")
        value = parsed["detail"]
        if not isinstance(value, str) or not value.strip() or "\x00" in value or len(value) > 320:
            raise ValueError("Invalid research question")
        return value

    @model_validator(mode="after")
    def exact(self):
        if self.call_id.strip() != self.call_id or self.call_id.isdecimal():
            raise ValueError("Invalid native request identity")
        self.detail
        return self

    def wire(self):
        return self.model_dump(exclude={"provider_attempt_id"})

    def raw(self):
        import json
        return json.dumps(self.wire(), ensure_ascii=False, separators=(",", ":"))


def eligible(execution):
    from .native_retrieval import NativeRetrievalSelectedV1
    if (execution.policy.action.surface_id != "world" or not execution.events
            or execution.policy.action.intent.reference_kinds):
        return False
    e = execution.events[-1]
    return (type(e) is NativeRetrievalSelectedV1 and e.optional_research is True
            and e.operation == "finish_retrieval" and not e.selected_handles
            and not any((e.saved_origin, e.draft_origin, e.revision_response, e.world_action,
                         e.graph_guidance, e.preview_capability, e.revision_destination))
            and not any(isinstance(x, NativeRetrievalSelectedV1) for x in execution.events[:-1]))


def witness(execution):
    """An accepted native request cannot be used as a terminal writer or replayed."""
    from .native_execution import NativeWriterAuthorizedV1
    from .native_play_source_settlement import NativePlaySourceStartedV1
    from .types import ProviderOutcomeEventV1, canonical_sha256
    starts = [e for e in execution.events if type(e) is NativePlaySourceStartedV1 and e.first_read]
    if not starts:
        return None
    start, = starts
    call = start.first_read
    prefix = execution.events[:start.sequence]
    if len(prefix) < 4 or not eligible(execution.model_copy(update={"events": prefix[:-3]})):
        raise ValueError("A first read requires the original World scope")
    opening, writer, sent, received = prefix[-4:]
    if (start.intent_event_id != opening.event_id
            or type(writer) is not NativeWriterAuthorizedV1 or not writer.first_read_offer
            or not writer.pi_direct or writer.tool_schema_sha256 != canonical_sha256(tools(execution))
            or type(sent) is not ProviderOutcomeEventV1 or type(received) is not ProviderOutcomeEventV1
            or not (call.provider_attempt_id == writer.provider_attempt_id ==
                    sent.provider_attempt_id == received.provider_attempt_id)
            or (sent.outcome, received.outcome) != ("sdk_entered", "response_received")
            or received.request_id != f"generationengine:{call.provider_attempt_id}"
            or not 200 <= (received.status_code or 0) < 300
            or received.response_sha256 != sha256(call.raw().encode()).hexdigest()):
        raise ValueError("Missing or mismatched native first-read receipt")
    return call



def verify_provider_outcome(execution, rules):
    """Both durable ledgers must acknowledge the same non-terminal provider call."""
    from .rules_authority_events import RulesProviderAuthorizedV1, RulesProviderOutcomeV1
    call = witness(execution)
    if call is None:
        return
    writer, = (e for e in execution.events if getattr(e, "first_read_offer", False))
    pair = [e for e in rules.events
            if isinstance(e, (RulesProviderAuthorizedV1, RulesProviderOutcomeV1))
            and e.provider_attempt_id == call.provider_attempt_id]
    if (len(pair) != 2 or type(pair[0]) is not RulesProviderAuthorizedV1
            or type(pair[1]) is not RulesProviderOutcomeV1 or pair[1].status != "tool_calls"
            or any(e.request_envelope_sha256 != writer.envelope_sha256 for e in pair)):
        raise ValueError("Rules did not acknowledge the first research call")
