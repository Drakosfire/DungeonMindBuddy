"""Reuse ranked source checkpoints after acknowledged Build coverage."""
from hashlib import sha256
from uuid import UUID

from . import types as t
from .build_source_free import pending_source_work
from .native_corpus import NativeCorpusAuthorityV1
from .native_plan_graph_need import (
    NativePlanGraphNeedInputV1, NativePlanGraphNeedObservedV1,
    NativePlanSeedReadAuthorizedV1, NativePlanSeedReadSettledV1,
    _decode_retained_graph_and_sources, canonical_wire, validate_input_binding, validate_seed_settlement, validate_wire,
)
from .native_retrieval import NativePlanGraphNeedAuthorizedV1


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
    from .native_execution import NativeBuildSourceSettledV1

    grants = [e for e in execution.events if type(e) is NativePlanSeedReadAuthorizedV1]
    settlements = [e for e in execution.events if type(e) is NativePlanSeedReadSettledV1]
    decisions = (NativePlanGraphNeedAuthorizedV1, NativePlanGraphNeedObservedV1)
    if not grants and not settlements:
        if any(type(event) in decisions for event in execution.events):
            raise ValueError('Ranked Build decisions require their granted source capture')
        if any(type(event) is NativeBuildSourceSettledV1 and event.native_query is None for event in execution.events):
            raise ValueError('Build source settlement without Graph requires a ranked decision')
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
    validate_seed_settlement(grant, settlement, next_sequence=settlement.sequence + 1)
    tail = execution.events[settlement.sequence + 1:]
    if not tail:
        return
    authorization = tail[0]
    if type(authorization) is not NativePlanGraphNeedAuthorizedV1:
        raise ValueError('Build ranked sources must reach Jev before Graph acquisition')
    parent = _validate_decision_authorization(receipt, execution, settlement, authorization)
    lifecycle = tail[1:]
    settlement_index = next((index for index, event in enumerate(lifecycle)
        if type(event) is NativeBuildSourceSettledV1), None)
    if settlement_index is not None:
        final_source = lifecycle[settlement_index]
        lifecycle = lifecycle[:settlement_index]
        if (not lifecycle or type(lifecycle[-1]) is not NativePlanGraphNeedObservedV1
                or lifecycle[-1].choice != 'no_graph' or final_source.native_query is not None
                or final_source.source_authority != grant.authority):
            raise ValueError('Ranked Build source closure requires the exact no-Graph decision and source')
    if lifecycle and type(lifecycle[-1]) is NativePlanGraphNeedObservedV1:
        observed, lifecycle = lifecycle[-1], lifecycle[:-1]
        if ([event.outcome for event in lifecycle if type(event) is t.ProviderOutcomeEventV1]
                    != ['sdk_entered', 'response_received']
                or observed.parent != parent or observed.controller_attempt_id != authorization.provider_attempt_id
                or observed.decision_request_id != authorization.decision_request_id
                or observed.context_receipt_sha256 != execution.context_receipt_sha256
                or observed.execution_policy_sha256 != execution.execution_policy_sha256
                or observed.envelope_sha256 != authorization.envelope_sha256
                or _decode_retained_graph_and_sources(parent, observed.result_json, observed.result_sha256,
                    expected_model=authorization.model) != (observed.choice, observed.kept_seed_aliases)
                or lifecycle[-1].response_sha256 not in (None, observed.result_sha256)):
            raise ValueError('Ranked Build result differs from its acknowledged SDK response')
    if any(type(event) is not t.ProviderOutcomeEventV1 or event.provider_attempt_id != authorization.provider_attempt_id
           for event in lifecycle):
        raise ValueError('Build ranked decision requires its exact SDK lifecycle')
    if tuple(event.outcome for event in lifecycle) not in (
        (), ('sdk_entered',), ('known_not_sent',), ('sdk_entered', 'response_received'),
        ('sdk_entered', 'outcome_unknown'),
    ):
        raise ValueError('Build ranked SDK lifecycle cannot reopen or repeat')


def _validate_decision_authorization(receipt, execution, settlement, authorization):
    from .build_decision_context import validate_prepared
    from .native_plan_opening import opening_dialogue_sha256
    from .plan_authoring import strict_json

    strict_json(authorization.parent_json)
    parent = NativePlanGraphNeedInputV1.model_validate_json(authorization.parent_json)
    admission = receipt.assembled_input
    validate_input_binding(parent, pending_sha256=receipt.context_receipt_sha256,
        admission_sha256=t.canonical_sha256(admission), question=execution.policy.action.intent.message,
        dialogue_sha256=opening_dialogue_sha256(()), work_sha256=sha256(b'').hexdigest(),
        ranked_passages=settlement.passages)
    raw = canonical_wire(parent, expected_model=authorization.model)
    validate_prepared(authorization, execution, raw.decode('utf-8'), host_phase='source_scope')
    if (authorization.sequence != settlement.sequence + 1
            or authorization.parent_json != parent.model_dump_json(by_alias=True)
            or (authorization.provider, authorization.model, authorization.api_mode)
                != execution.policy.provider_roles.controller.identity()
            or authorization.parent_request_sha256 != parent.digest
            or authorization.envelope_sha256 != sha256(raw).hexdigest()
            or authorization.input_tokens < execution.policy.controller_continuation_accounting.reserve
            or authorization.output_token_reserve != 0):
        raise ValueError('Ranked Build decision differs from its exact wire or configured request allowance')
    return parent


def advance_build_ranked_decision(turn, *, event=None, prepared_request=None, event_id=None, sdk_result=None,
                                  close_without_graph=False):
    from generationengine.types import DecisionResult
    from .native_plan_graph_need import decode_graph_and_sources

    receipt, execution = turn.graph_context_receipt, turn.graph_context_execution
    events = execution.events
    if close_without_graph:
        from .native_execution import NativeBuildSourceSettledV1

        if (event is not None or sdk_result is not None or prepared_request is not None or type(event_id) is not UUID
                or not events or type(events[-1]) is not NativePlanGraphNeedObservedV1
                or events[-1].choice != 'no_graph'):
            raise ValueError('Ranked Build closure requires its acknowledged no-Graph decision')
        grant, = [row for row in events if type(row) is NativePlanSeedReadAuthorizedV1]
        work = pending_source_work(execution)
        return NativeBuildSourceSettledV1(event_id=event_id, sequence=len(events),
            pending_context_receipt_sha256=receipt.context_receipt_sha256, work_event_id=work.event_id,
            admitted_from_revision=turn.revision, source_authority=grant.authority, native_query=None)
    if type(event) is NativePlanGraphNeedAuthorizedV1:
        if not events or type(events[-1]) is not NativePlanSeedReadSettledV1:
            raise ValueError('Ranked Build dispatch requires its exact settled capture')
        parent = _validate_decision_authorization(receipt, execution, events[-1], event)
        validate_wire(parent, prepared_request, expected_model=event.model)
        return event
    authorization = next((row for row in events if type(row) is NativePlanGraphNeedAuthorizedV1), None)
    if authorization is None:
        raise ValueError('Ranked Build lifecycle requires the actual admitted decision')
    if type(event) is t.ProviderOutcomeEventV1:
        if event.outcome == 'sdk_entered':
            parent = NativePlanGraphNeedInputV1.model_validate_json(authorization.parent_json)
            validate_wire(parent, prepared_request, expected_model=authorization.model)
        return event
    if type(sdk_result) is not DecisionResult or type(event_id) is not UUID:
        raise ValueError('Ranked Build outcome requires its typed SDK result')
    parent = NativePlanGraphNeedInputV1.model_validate_json(authorization.parent_json)
    choice, aliases = decode_graph_and_sources(parent, sdk_result, expected_model=authorization.model)
    raw = sdk_result.model_dump_json()
    return NativePlanGraphNeedObservedV1(event_id=event_id, sequence=len(events),
        controller_attempt_id=authorization.provider_attempt_id, decision_request_id=authorization.decision_request_id,
        context_receipt_sha256=receipt.context_receipt_sha256, execution_policy_sha256=execution.execution_policy_sha256,
        parent=parent, envelope_sha256=authorization.envelope_sha256, result_json=raw,
        result_sha256=sha256(raw.encode('utf-8')).hexdigest(), choice=choice, kept_seed_aliases=aliases)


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
