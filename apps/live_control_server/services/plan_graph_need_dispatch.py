"""One request-owned Plan Graph-need decision through the actual SDK gate."""
from contextlib import nullcontext
from hashlib import sha256
from time import perf_counter
import logging
from uuid import UUID, uuid4

from application_state.agent_conversation import types as t
from application_state.agent_conversation.native_plan_graph_need import (
    NativePlanGraphNeedInputV1, NativePlanSeedReadAuthorizedV1, NativePlanSeedReadSettledV1,
    prepare_decision, validate_wire,
)
from application_state.agent_conversation.native_retrieval import NativePlanGraphNeedAuthorizedV1
from application_state.agent_conversation.native_writer import json_container_count
from application_state.agent_conversation.plan_authoring import strict_json
from .plan_jev_dispatch import decision_client


class PlanGraphNeedDispatch:
    """Dispatch once; actual SDK callbacks own authorization and result admission."""
    def __init__(self, adapter, *, dialogue):
        from application_state.agent_conversation.native_context import NativePlanGraphQueryPendingV1, NativePlayGraphQueryPendingV1
        from application_state.agent_conversation.native_execution import uses_build_source_observation
        self.adapter = adapter
        if adapter.fence is None:
            raise ValueError('Graph-need dispatch requires the actual claimed Plan turn')
        turn = adapter.fence.turn
        context = turn.graph_context_receipt
        execution = turn.graph_context_execution
        self.build = uses_build_source_observation(execution)
        query = getattr(context, 'native_query', None)
        play = type(query) is NativePlayGraphQueryPendingV1
        if not self.build and not play and type(query) is not NativePlanGraphQueryPendingV1:
            raise ValueError('Graph-need dispatch requires its exact pending receipt')
        last = execution.events[-1] if execution.events else None
        if type(last) is NativePlanSeedReadAuthorizedV1:
            from .agent_turn_service import AgentTurnServiceError
            raise AgentTurnServiceError('The earlier ranked source read has an uncertain outcome.',
                code='plan_ranked_source_outcome_uncertain', status_code=409, provider_dispatched=False)
        self.parent = NativePlanGraphNeedInputV1(
            pending_query_sha256=context.context_receipt_sha256 if self.build else t.canonical_sha256(query),
            admission_sha256=t.canonical_sha256(context.assembled_input),
            question=turn.graph_context_execution.policy.action.intent.message,
            dialogue=() if play or self.build else tuple(dialogue),
            current_work='' if play or self.build else adapter.work.plan_markdown,
            exclusion_guidance_version='v1',
            ranked_passages=last.passages if type(last) is NativePlanSeedReadSettledV1 else ())
        self.prepared = self.authorization = self.selection = None
        self.call = None

    async def authorize(self, prepared):
        from .agent_turn_service import _require_fresh_execution_append
        if self.prepared is not None or self.adapter.failure is not None:
            return False
        a = self.adapter
        validate_wire(self.parent, prepared.body)
        turn = a.fence.turn
        execution = turn.graph_context_execution
        role = execution.policy.provider_roles.controller
        body = strict_json(prepared.body.decode())
        if self.build:
            from application_state.agent_conversation.native_retrieval import RankedBuildDecisionContextV1
            from .build_jev_dispatch import prepared_view

            accounting = a._build_jev_accounting
            view = prepared_view(prepared, body['state'], accounting=accounting, host_phase='source_scope')
            accounting_fields = dict(input_accounting_kind='estimated_token_count',
                input_estimator=accounting.descriptor['policy'], input_tokens=accounting.estimate(body),
                output_token_reserve=0, build_context=RankedBuildDecisionContextV1(
                    context_mode=view['contextMode'], max_question_input_tokens=view['maxQuestionInputTokens'],
                    dispatch_identity_sha256=view['dispatchIdentitySha256']))
        else:
            accounting_fields = dict(input_accounting_kind='conservative_upper_bound',
                input_estimator=turn.graph_context_receipt.assembled_input.tokenizer_name,
                input_tokens=len(prepared.body) + 64 * (1 + json_container_count(body)),
                output_token_reserve=turn.graph_context_receipt.assembled_input.output_token_reserve)
        auth = NativePlanGraphNeedAuthorizedV1(event_id=uuid4(), sequence=len(execution.events),
            provider_attempt_id=UUID(prepared.attempt_id), decision_request_id=uuid4(),
            parent_request_sha256=self.parent.digest, parent_json=self.parent.model_dump_json(by_alias=True),
            envelope_sha256=prepared.body_sha256, serializer_version='typesafe-sdk-json-v1',
            provider=role.provider, model=role.model, api_mode=role.api_mode,
            tool_schema_sha256=sha256(b'[]').hexdigest(), **accounting_fields,
            included_assertion_ids=[], included_relationship_ids=[], included_evidence_ref_ids=[],
            included_graph_event_ids=[], included_source_read_event_ids=[])
        if self.build:
            appended = a.fence.append('_advance_pending_build_ranked_decision', 'event', auth,
                prepared_request=prepared.body, authorize_current_access=a.pending_build_access)
            a._prepared_ranked_build_decision = prepared
        else:
            appended = a.fence.append('_authorize_plan_graph_need', 'authorization', auth, prepared_request=prepared.body)
        a.turn = _require_fresh_execution_append(appended)
        a.last_provider_attempt_id = auth.provider_attempt_id
        a._capture_prepared_prompt({'provider': role.provider, 'model': role.model, 'apiMode': role.api_mode,
            'payloadJson': prepared.body.decode(), 'payloadSha256': prepared.body_sha256,
            'payloadUtf8Bytes': len(prepared.body)}, auth)
        self.prepared, self.authorization = prepared, auth
        return True

    async def record(self, event):
        if self.prepared is None or event.request != self.prepared:
            return False
        transition = {'sending': 'sdk_entered', 'known_not_sent': 'known_not_sent',
            'response_received': 'response_received', 'outcome_unknown': 'outcome_unknown'}.get(event.outcome)
        if transition is None:
            return False
        acknowledged = self.adapter.record_lifecycle({'transition': transition, 'statusCode': event.http_status,
            'runtimeApiRequestId': f'generationengine:{self.prepared.attempt_id}'},
            **({'opening_authorization': self.authorization} if transition == 'sdk_entered' else {}))
        if acknowledged and transition == 'sdk_entered':
            self.call = {'provider': self.authorization.provider, 'requested_model': self.authorization.model,
                'runtime_api_request_id': f'generationengine:{self.prepared.attempt_id}',
                'status': 'error', 'usage': {'status': 'unavailable'}}
        return acknowledged

    def acknowledge(self, result):
        from .agent_turn_service import _require_fresh_execution_append
        if self.prepared is None or self.authorization is None or self.selection is not None:
            raise ValueError('Graph-need result requires one actual authorized SDK dispatch')
        a = self.adapter
        if self.build:
            appended = a.fence.append('_advance_pending_build_ranked_decision', 'sdk_result', result,
                event_id=uuid4(), authorize_current_access=a.pending_build_access)
        else:
            appended = a.fence.append('_record_plan_graph_need_result', 'sdk_result', result, event_id=uuid4())
        a.turn = _require_fresh_execution_append(appended)
        self.selection = a.turn.graph_context_execution.events[-1]
        return self.selection

    async def run(self, *, transport=None, api_key=None):
        trace = getattr(self.adapter, 'trace', None)
        client = decision_client(authorize=self.authorize, record=self.record, transport=transport, api_key=api_key,
            on_dispatch=getattr(trace, 'mark_first_jev_dispatch', None))
        started = perf_counter()
        try:
            result = await client.decide(prepare_decision(self.parent))
            if self.call is not None:
                counts = {'input_tokens': result.observation.input_tokens, 'output_tokens': result.observation.output_tokens}
                usage = {'status': 'reported' if any(v is not None for v in counts.values()) else 'unavailable', **counts}
                if all(v is not None for v in counts.values()):
                    usage['total_tokens'] = sum(counts.values())
                self.call.update(status='ok', response_model=result.observation.response_model, usage=usage)
            return self.acknowledge(result)
        finally:
            if self.call is not None:
                self.call['duration_ms'] = (perf_counter() - started) * 1000
                if self.adapter.context_capture is not None:
                    self.adapter.context_capture.provider_usage([self.call])
            await client.aclose()


def prepare_plan_ranked_sources(adapter, intent, *, prepare_graph):
    """Settle exact ranked passages before the ordinary Plan Graph decision."""
    from application_state.agent_conversation.native_context import NativePlanSourcePendingV1
    from application_state.agent_conversation.native_corpus import NativeCorpusAuthorityV1
    from .agent_turn_service import AgentTurnServiceError
    from .native_hybrid_seeds import configured_hybrid_models

    execution = adapter.fence.turn.graph_context_execution
    events = execution.events
    last = events[-1] if events else None
    if type(last) is NativePlanSeedReadSettledV1:
        grant = events[-2]
        prepare_graph(grant.authority)
        return
    if (type(last) is NativePlanSeedReadAuthorizedV1
            or intent.scope_observation.source_use != 'source_needed'
            or type(adapter.native_source_authority) is not NativePlanSourcePendingV1):
        return
    paths = configured_hybrid_models()
    if paths is None:
        return
    source, authority = prepare_graph(source_only=True)
    if type(authority) is not NativeCorpusAuthorityV1:
        raise AgentTurnServiceError('No eligible native corpus is available for ranked retrieval.',
            code='native_hybrid_source_unavailable', status_code=503, provider_dispatched=False)
    capture_ranked_sources(adapter, source, authority, paths)


def capture_ranked_sources(adapter, source, authority, paths):
    """Use the same claim, capture, ranking and settlement across surfaces."""
    from application_state.agent_conversation.native_execution import uses_build_source_observation
    from ..integrations.dungeonmind.native_corpus_source import capture_native_sources
    from .agent_turn_service import _require_fresh_execution_append
    from .native_hybrid_seeds import native_hybrid_runtime

    execution = adapter.fence.turn.graph_context_execution
    trace = getattr(adapter, 'trace', None)
    measure = trace.phase if trace is not None else lambda *_args, **_kwargs: nullcontext()
    pending_build = uses_build_source_observation(execution)
    with measure('native_hybrid_source_grant'):
        if pending_build:
            granted = adapter.fence.commit('_authorize_pending_build_ranked_sources', event_id=uuid4(),
                authority=authority, authorize_current_access=adapter.pending_build_access)
        else:
            granted = adapter.fence.commit('_transition_plan_graph_need', action='authorize_seed_read',
                event_id=uuid4(), source_authority=authority)
        adapter.turn = _require_fresh_execution_append(granted)
    with measure('native_hybrid_source_capture'):
        capture = capture_native_sources(managed_world_id=authority.managed_world_id,
            principal=source.principal, revision_id=authority.revision_id, prepared=source)
    ranking = native_hybrid_runtime.rank(capture, execution.policy.action.intent.message,
        model_paths=paths, trace=trace)
    passages = ranking.passages()
    with measure('native_hybrid_source_settlement'):
        if pending_build:
            receipt = adapter.fence.commit('_settle_pending_build_ranked_sources', event_id=uuid4(),
                capture=capture, passages=passages, authorize_current_access=adapter.pending_build_access)
        else:
            receipt = adapter.fence.commit('_transition_plan_graph_need', action='settle_seed_read',
                event_id=uuid4(), seed_capture=capture, ranked_passages=passages)
        adapter.turn = _require_fresh_execution_append(receipt)


async def run_play_ranked_graph(adapter, *, transport=None, api_key=None, calls):
    """Use the settled Play opening and the ordinary seeded Graph SDK request."""
    from application_state.agent_conversation.native_plan_graph_need import NativePlanGraphNeedObservedV1
    from application_state.agent_conversation.native_play_pending import play_source_intent
    from .agent_turn_service import AgentTurnServiceError
    from .native_hybrid_seeds import configured_hybrid_models

    prepare = adapter.prepare_deferred_play_query
    events = adapter.fence.turn.graph_context_execution.events
    if play_source_intent(events) is None:
        return
    observed = next((e for e in events if type(e) is NativePlanGraphNeedObservedV1), None)
    if observed is None:
        if any(type(e) is NativePlanGraphNeedAuthorizedV1 for e in events):
            raise AgentTurnServiceError('The earlier Play Graph decision has an uncertain outcome.',
                code='play_graph_scope_uncertain', status_code=409, provider_dispatched=False)
        if events and type(events[-1]) is NativePlanSeedReadSettledV1:
            prepare(events[-2].authority)
        elif not events or type(events[-1]) is not NativePlanSeedReadAuthorizedV1:
            paths = configured_hybrid_models()
            if paths is None:
                raise AgentTurnServiceError('The configured ranked retrieval models are unavailable.',
                    code='native_hybrid_models_unavailable', status_code=503, provider_dispatched=False)
            authority = adapter.native_source_authority
            capture_ranked_sources(adapter, prepare(authority), authority, paths)
        decision = PlanGraphNeedDispatch(adapter, dialogue=())
        try:
            observed = await decision.run(transport=transport, api_key=api_key)
        finally:
            if decision.call is not None:
                calls.append(decision.call)
    settle_graph_need(adapter, observed, prepare_graph=prepare, graph_resolver_available=True)


def settle_graph_need(adapter, observed, *, prepare_graph, graph_resolver_available, prepare_corpus=False):
    """Close or run one pinned query after its actual decision has settled.

    The supplied Graph owner must refresh current access before acquisition.
    Once a start is durable, an uncertain result is never silently repeated.
    """
    from .agent_turn_service import AgentTurnServiceError, _require_fresh_execution_append
    from application_state.agent_conversation.native_context import NativePlayGraphQueryPendingV1
    play = type(adapter.fence.turn.graph_context_receipt.native_query) is NativePlayGraphQueryPendingV1
    if observed.choice == 'uncertain':
        if play:
            raise AgentTurnServiceError('The saved context decision needs clarification before opening the Graph.',
                code='play_graph_scope_uncertain', status_code=409, provider_dispatched=False)
        adapter.turn = _require_fresh_execution_append(adapter.fence.commit(
            '_complete_plan_graph_need_clarification', event_id=uuid4()))
        return adapter.turn
    from application_state.agent_conversation.native_plan_graph_need import (
        NativePlanGraphQueryAuthorizedV1, NativePlanGraphQueryStartedV1,
        NativePlanGraphQuerySettledV1, NativePlanGraphQueryClosedV1, NativePlanGraphQueryFailedV1,
    )
    events = adapter.fence.turn.graph_context_execution.events
    closed = [event for event in events if type(event) is NativePlanGraphQueryClosedV1]
    settled = [event for event in events if type(event) is NativePlanGraphQuerySettledV1]
    grants = [event for event in events if type(event) is NativePlanGraphQueryAuthorizedV1]
    starts = [event for event in events if type(event) is NativePlanGraphQueryStartedV1]
    failures = [event for event in events if type(event) is NativePlanGraphQueryFailedV1]
    seed_authority = next((event.authority for event in events if type(event) is NativePlanSeedReadAuthorizedV1), None)
    if observed.choice == 'no_graph':
        source = authority = None
        if closed:
            authority = closed[0].source_authority
            if authority is not None:
                source = prepare_graph(authority)
        else:
            if seed_authority is not None and not play:
                authority = seed_authority
                source = prepare_graph(authority)
            elif prepare_corpus:
                source, authority = prepare_graph(source_only=True)
            adapter.turn = _require_fresh_execution_append(adapter.fence.commit('_transition_plan_graph_need',
                action='close', event_id=uuid4(), source_authority=authority))
        if authority is not None:
            adapter.native_corpus_context = source
            adapter.native_source_authority = authority
        adapter.native_query_context = adapter.native_query = None
        return
    if observed.choice != 'require_graph' or not callable(prepare_graph):
        raise ValueError('Graph acquisition requires the exact authorized decision and owner')
    if settled:
        query = settled[0].query
        if settled[0].source_authority is not None:
            source = prepare_graph(settled[0].source_authority)
            adapter.native_corpus_context = source
            adapter.native_source_authority = settled[0].source_authority
        from application_state.agent_conversation.native_plan_statements import NativePlanQueryUnavailableV1
        if type(query) is NativePlanQueryUnavailableV1:
            context = None
        else:
            from .native_graph_reads import reopen_context
            context = reopen_context(query, adapter.native_principal)
        adapter.native_query_context, adapter.native_query = context, query
        return
    if starts or failures:
        raise AgentTurnServiceError('The earlier Graph acquisition has an uncertain outcome and cannot be repeated.',
            code='plan_graph_query_outcome_uncertain', status_code=409, provider_dispatched=False)
    if not graph_resolver_available:
        raise AgentTurnServiceError('The selected reviewed Graph reader is unavailable.',
            code='native_graph_query_unavailable', status_code=503, provider_dispatched=False)
    if not grants:
        adapter.turn = _require_fresh_execution_append(adapter.fence.commit('_transition_plan_graph_need',
            action='authorize', event_id=uuid4()))
    adapter.turn = _require_fresh_execution_append(adapter.fence.commit('_transition_plan_graph_need',
        action='start', event_id=uuid4()))
    try:
        from application_state.agent_conversation.native_context import NativePlanSourcePendingV1

        if type(adapter.native_source_authority) is NativePlanSourcePendingV1:
            if seed_authority is None:
                context, query, source, authority = prepare_graph()
            else:
                context, query, source, authority = prepare_graph(seed_authority, resolve_graph=True)
        else:
            if play:
                context, query, _, _ = prepare_graph(seed_authority, resolve_graph=True)
            else:
                context, query = prepare_graph()
            source = authority = None
        if context is not None and context.query != query:
            raise ValueError('Graph owner returned a different context and query')
    except Exception:
        # The owner may have entered Core before it failed. Retain uncertainty;
        # never silently repeat a potentially completed acquisition. If the
        # failure append also fails, preserve the original acquisition exception.
        try:
            adapter.turn = _require_fresh_execution_append(adapter.fence.commit('_transition_plan_graph_need',
                action='fail', event_id=uuid4(), reason='uncertain_owner_result'))
        except Exception:
            logging.getLogger(__name__).exception('Could not retain uncertain Plan Graph failure')
        raise
    adapter.turn = _require_fresh_execution_append(adapter.fence.commit('_transition_plan_graph_need',
        action='settle', event_id=uuid4(), query=query, source_authority=authority))
    if authority is not None:
        adapter.native_corpus_context = source
        adapter.native_source_authority = authority
    adapter.native_query_context, adapter.native_query = context, query
