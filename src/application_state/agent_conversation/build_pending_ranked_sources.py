"""Reuse ranked source checkpoints after acknowledged Build coverage."""
from uuid import UUID

from . import types as t
from .build_source_free import pending_source_work
from .native_corpus import NativeCorpusAuthorityV1
from .native_plan_graph_need import (
    NativePlanSeedReadAuthorizedV1, NativePlanSeedReadSettledV1, validate_seed_settlement,
)


def _validate_grant(receipt, execution, observation, grant):
    work = pending_source_work(execution.model_copy(update={'events': execution.events[:grant.sequence]}))
    binding = observation.binding
    if (work.resolution.get('source_scope') != 'source_lookup'
            or work.resolution.get('barrier') is not None
            or grant.intent_event_id != work.event_id
            or grant.pending_query_sha256 != receipt.context_receipt_sha256
            or binding is None or observation.requested_or_observed_revision is None
            or grant.authority.revision_id != observation.requested_or_observed_revision
            or any(getattr(grant.authority, field) != getattr(binding, field) for field in (
                'managed_world_id', 'native_world_id', 'binding_version', 'provisioning_id'))):
        raise ValueError('Build ranked capture requires its exact source-seeking work and observed revision')


def validate_build_ranked_source_prefix(receipt, execution, observation):
    grants = [e for e in execution.events if type(e) is NativePlanSeedReadAuthorizedV1]
    settlements = [e for e in execution.events if type(e) is NativePlanSeedReadSettledV1]
    if not grants and not settlements:
        return
    if len(grants) != 1 or len(settlements) > 1:
        raise ValueError('Build ranked capture requires one exact source grant')
    grant = grants[0]
    _validate_grant(receipt, execution, observation, grant)
    if not settlements:
        if len(execution.events) != grant.sequence + 1:
            raise ValueError('Build cannot advance past an unsettled ranked source grant')
        return
    settlement = settlements[0]
    if len(execution.events) != settlement.sequence + 1:
        raise ValueError('Build ranked sources must reach Jev before Graph acquisition')
    validate_seed_settlement(grant, settlement, next_sequence=len(execution.events))


def authorize_build_ranked_sources(turn, *, event_id, authority):
    from .build_source_free import build_observations

    if type(event_id) is not UUID or type(authority) is not NativeCorpusAuthorityV1:
        raise ValueError('Build ranked capture requires its verified source preparation')
    receipt, execution = turn.graph_context_receipt, turn.graph_context_execution
    observation, _ = build_observations(receipt)
    work = pending_source_work(execution)
    grant = NativePlanSeedReadAuthorizedV1(event_id=event_id, sequence=len(execution.events),
        intent_event_id=work.event_id, pending_query_sha256=receipt.context_receipt_sha256, authority=authority)
    _validate_grant(receipt, execution, observation, grant)
    return grant


def settle_build_ranked_sources(turn, *, event_id, capture, passages):
    from .native_plan_graph_producer import settle_ranked_source_capture

    events = turn.graph_context_execution.events
    return settle_ranked_source_capture(events, event_id=event_id, capture=capture, passages=passages)
