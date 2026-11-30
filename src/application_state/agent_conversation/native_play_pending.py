"""Play Graph settlement after its admitted source-seeking opening."""
from typing import Literal
from uuid import UUID

from pydantic import Field

from .native_context import NativePlayGraphQueryPendingV1
from .native_plan_assertions import NativeGraphQueryV4
from .native_statement_input import Strict


class NativePlayGraphQueryStartedV1(Strict):
    kind: Literal["native_play_graph_query_started_v1"] = "native_play_graph_query_started_v1"
    event_id: UUID
    sequence: int = Field(ge=0, strict=True)
    intent_event_id: UUID


class NativePlayGraphQuerySettledV1(Strict):
    kind: Literal["native_play_graph_query_settled_v1"] = "native_play_graph_query_settled_v1"
    event_id: UUID
    sequence: int = Field(ge=0, strict=True)
    started_event_id: UUID
    query: NativeGraphQueryV4


PLAY_GRAPH_EVENTS = (NativePlayGraphQueryStartedV1, NativePlayGraphQuerySettledV1)


def play_source_intent(events):
    from .native_retrieval import NativePlayIntentSelectedV1

    return next((event for event in events if type(event) is NativePlayIntentSelectedV1
                 and event.requested_work == "read_source" and event.operation == "discover_more"), None)


def effective_play_query(context, execution):
    """Accept only the opening SDK and its authorized Graph transition while pending."""
    from . import types as t
    from .authored_graph_references import native_references
    from .native_execution import NATIVE_WRITER_TYPES, NativePlayActionV1
    from .native_retrieval import NativePlayIntentSelectedV1, NativeRetrievalAuthorizedV1
    from .surface_action_catalog import opening_action_menu
    from .native_plan_graph_need import NativePlanSeedReadAuthorizedV1, NativePlanSeedReadSettledV1, validate_seed_settlement

    query = context.native_query
    starts = [event for event in execution.events if type(event) is NativePlayGraphQueryStartedV1]
    outcomes = [event for event in execution.events if type(event) is NativePlayGraphQuerySettledV1]
    if type(query) is not NativePlayGraphQueryPendingV1:
        if starts or outcomes:
            raise ValueError("Play Graph transitions require a pending Play query")
        return query
    action = execution.policy.action
    if (type(action) is not NativePlayActionV1 or query.question != action.intent.message
            or action.intent.graph_request.revision_pin not in (None, query.authority.revision_id)
            or native_references(execution)):
        raise ValueError("Pending Play query differs from its ordinary source request")
    if len(starts) > 1 or len(outcomes) > 1:
        raise ValueError("Play Graph acquisition may settle once")
    start = starts[0] if starts else None
    settled = outcomes[0] if outcomes else None
    intent = next((event for event in execution.events if type(event) is NativePlayIntentSelectedV1), None)
    if intent is not None and (
        intent.requested_work not in opening_action_menu("play")
        or intent.operation != ("discover_more" if intent.requested_work == "read_source" else "finish_retrieval")
        or intent.selected_handles
    ):
        raise ValueError("Pending Play requires its exact opening action and operation")
    seed_grants = [event for event in execution.events if type(event) is NativePlanSeedReadAuthorizedV1]
    seed_reads = [event for event in execution.events if type(event) is NativePlanSeedReadSettledV1]
    if len(seed_grants) > 1 or len(seed_reads) > 1 or (seed_reads and not seed_grants):
        raise ValueError("Play ranked sources require one exact granted capture")
    if seed_grants:
        source_intent = play_source_intent(execution.events)
        grant = seed_grants[0]
        if (source_intent is None or grant.intent_event_id != source_intent.event_id
                or grant.sequence != source_intent.sequence + 1
                or grant.pending_query_sha256 != t.canonical_sha256(query)
                or grant.authority != context.source_authority):
            raise ValueError("Play ranked sources require the exact admitted source intent and pin")
        if not seed_reads and len(execution.events) != grant.sequence + 1:
            raise ValueError("Play cannot advance past an unsettled ranked source grant")
        if seed_reads:
            if start is not None:
                raise ValueError("Play ranked sources must reach Jev before Graph acquisition")
            validate_seed_settlement(grant, seed_reads[0], next_sequence=len(execution.events))
    if start is not None and (
        play_source_intent(execution.events) is None or start.intent_event_id != intent.event_id
        or start.sequence != intent.sequence + 1
    ):
        raise ValueError("Play Graph start requires its acknowledged source intent")
    if settled is not None and (
        start is None or settled.started_event_id != start.event_id or settled.sequence != start.sequence + 1
        or settled.query.authority != query.authority or settled.query.question != query.question
        or settled.query.authored_targets
    ):
        raise ValueError("Play Graph settlement differs from its exact pending query")
    before = execution.events if settled is None else execution.events[:settled.sequence]
    opening_attempts = {event.provider_attempt_id for event in before
                        if type(event) is NativeRetrievalAuthorizedV1 and event.play_intent_opening}
    source_free = intent is not None and intent.operation == "finish_retrieval"
    writer_attempts = {event.provider_attempt_id for event in before
                       if source_free and type(event) in NATIVE_WRITER_TYPES}
    for event in before:
        if (event is start or type(event) in (
                NativePlanSeedReadAuthorizedV1, NativePlanSeedReadSettledV1, NativePlayIntentSelectedV1)
                or type(event) is NativeRetrievalAuthorizedV1 and event.play_intent_opening
                or type(event) is t.ProviderOutcomeEventV1
                    and event.provider_attempt_id in (opening_attempts | writer_attempts)
                or source_free and type(event) in (*NATIVE_WRITER_TYPES, t.CompletionBindingEventV1)):
            continue
        raise ValueError("Pending Play cannot acquire or offer sources before Graph settlement")
    if settled is not None:
        return settled.query
    return None if intent is not None and intent.operation == "finish_retrieval" else query
