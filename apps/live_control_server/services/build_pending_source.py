"""Host-only pending Build source preparation and retained-query reopening."""
from __future__ import annotations

import asyncio
import logging
from contextlib import nullcontext
from uuid import uuid4
from application_state.agent_conversation import types as ledger
from application_state.agent_conversation.build_source_free import build_observations, pending_source_work
from application_state.agent_conversation.build_pending_native import observed_build_source
from application_state.agent_conversation.native_execution import uses_build_source_observation
from application_state.agent_conversation.native_plan_assertions import NativeGraphQueryV4
from application_state.agent_conversation.native_plan_statements import NativePlanQueryUnavailableV1


class PendingBuildSourcePreparation:
    def __init__(self, *, world_id, principal, app_access, prepare_source, resolve_query,
                 resolve_identity=None, reopen_query=None):
        if (not world_id or principal is None or principal.role != 'gm'
                or getattr(principal, 'managed_world_id', world_id) != world_id or not callable(app_access)
                or not callable(prepare_source) or not callable(resolve_query)):
            raise ValueError('Pending source preparation requires its authenticated host owners')
        if resolve_identity is None:
            from .managed_world_graph_projection import resolve_managed_source_identity
            resolve_identity = resolve_managed_source_identity
        if reopen_query is None:
            from .native_graph_reads import reopen_context
            reopen_query = reopen_context
        self.world_id, self.principal, self.app_access = world_id, principal, app_access
        self.prepare_source, self.resolve_query = prepare_source, resolve_query
        self.resolve_identity, self.reopen_query = resolve_identity, reopen_query

    def _captured_identity(self, turn, world_id):
        observed, _ = build_observations(turn.graph_context_receipt)
        binding = observed.binding
        if world_id != self.world_id or binding is None:
            raise ValueError('Pending source identity differs from its captured World')
        current = self.resolve_identity(world_id)
        if any(getattr(current, field) != getattr(binding, field) for field in (
                'managed_world_id', 'native_world_id', 'binding_version', 'provisioning_id')):
            raise ValueError('Pending source ownership changed before preparation')
        return current

    def _authorize(self, conn, turn, prepared):
        if (not uses_build_source_observation(turn.graph_context_execution)
                or turn.world_id != self.world_id or self.principal.role != 'gm'
                or getattr(self.principal, 'managed_world_id', self.world_id) != self.world_id
                or self.app_access(conn, turn, None) is not True):
            return False
        observed, _ = build_observations(turn.graph_context_receipt)
        binding = observed.binding
        if binding is None or observed.requested_or_observed_revision is None:
            return False
        current = self.resolve_identity(self.world_id)
        fields = ('managed_world_id', 'native_world_id', 'binding_version', 'provisioning_id')
        if any(getattr(current, field) != getattr(binding, field) for field in fields):
            return False
        if prepared is not None:
            if (type(prepared) is not tuple or len(prepared) != 2
                    or type(prepared[0]) is not ledger.NativeCorpusAuthorityV1
                    or prepared[0].revision_id != observed.requested_or_observed_revision
                    or any(getattr(prepared[0], field) != getattr(binding, field) for field in fields)):
                return False
        return True

    def _source(self, turn, stored=None):
        observed, _ = build_observations(turn.graph_context_receipt)
        revision = observed.requested_or_observed_revision
        if observed.binding is None or revision is None:
            raise ValueError('Pending source has no captured scope to prepare')
        context, authority = self.prepare_source(self.world_id, self.principal, revision_id=revision,
            resolve_identity=lambda world_id: self._captured_identity(turn, world_id))
        if (context is None or type(authority) is not ledger.NativeCorpusAuthorityV1
                or context.authority != authority or authority.revision_id != revision
                or any(getattr(authority, field) != getattr(observed.binding, field) for field in (
                    'managed_world_id', 'native_world_id', 'binding_version', 'provisioning_id'))):
            raise ValueError('Pending source preparation did not verify the captured revision')
        if stored is not None:
            original = stored[0]
            if (authority.model_dump(mode='json', exclude={'acquisition_epoch'})
                    != original.model_dump(mode='json', exclude={'acquisition_epoch'})
                    or authority.acquisition_epoch < original.acquisition_epoch):
                raise ValueError('Pending reopening changed its original source authority')
        return context, authority

    def _prepare_ranked(self, adapter, paths):
        from application_state.agent_conversation.native_plan_graph_need import (
            NativePlanGraphNeedObservedV1, NativePlanGraphQueryAuthorizedV1, NativePlanGraphQueryFailedV1,
            NativePlanGraphQueryStartedV1, NativePlanSeedReadAuthorizedV1, NativePlanSeedReadSettledV1,
        )
        from .agent_turn_service import AgentTurnServiceError, _require_fresh_execution_append
        from .plan_graph_need_dispatch import PlanGraphNeedDispatch, capture_ranked_sources

        trace = getattr(adapter, 'trace', None)

        def transition(action, **fields):
            with trace.phase(f'build_ranked_graph_{action}') if trace is not None else nullcontext():
                adapter.turn = _require_fresh_execution_append(adapter.fence.commit('_advance_pending_build_ranked_decision',
                    graph_transition=action, event_id=uuid4(), authorize_current_access=adapter.pending_build_access,
                    **fields))

        events = adapter._broker_execution().events
        last = events[-1]
        if type(last) in (NativePlanGraphQueryStartedV1, NativePlanGraphQueryFailedV1):
            raise AgentTurnServiceError('The earlier Graph acquisition has an uncertain outcome.',
                code='build_graph_query_outcome_uncertain', status_code=409, provider_dispatched=False)
        if last.kind in {'native_plan_graph_need_authorized_v1', 'provider_outcome'} and any(
                event.kind == 'native_plan_graph_need_authorized_v1' for event in events):
            raise AgentTurnServiceError('The earlier ranked decision has an uncertain outcome.',
                code='build_graph_scope_uncertain', status_code=409, provider_dispatched=False)
        if type(last) is NativePlanSeedReadAuthorizedV1:
            raise AgentTurnServiceError('The earlier ranked source capture has an uncertain outcome.',
                code='build_ranked_source_outcome_uncertain', status_code=409, provider_dispatched=False)
        seed = next((event for event in events if type(event) is NativePlanSeedReadAuthorizedV1), None)
        context, authority = self._source(adapter.turn, (seed.authority, None) if seed is not None else None)
        if seed is None:
            capture_ranked_sources(adapter, context, authority, paths)
        elif authority != seed.authority:
            raise AgentTurnServiceError('The ranked source authority changed before Graph preparation.',
                code='native_hybrid_source_unavailable', status_code=409, provider_dispatched=False)
        events = adapter._broker_execution().events
        last = events[-1]
        if type(last) is NativePlanSeedReadSettledV1:
            decision = PlanGraphNeedDispatch(adapter, dialogue=())
            observed = asyncio.run(decision.run())
        else:
            observed = next(event for event in events if type(event) is NativePlanGraphNeedObservedV1)
        query_context = query = None
        if observed.choice == 'no_graph':
            transition('close')
        elif observed.choice == 'require_graph':
            if type(adapter._broker_execution().events[-1]) is not NativePlanGraphQueryAuthorizedV1:
                transition('authorize')
            transition('start')
            try:
                with trace.phase('build_ranked_graph_acquisition') if trace is not None else nullcontext():
                    query_context, query = self.resolve_query(adapter.turn, context)
                self._check_query_result(query_context, query)
                transition('settle', query=query)
            except Exception:
                try:
                    transition('fail')
                except Exception:
                    logging.getLogger(__name__).exception('Could not retain uncertain Build Graph failure')
                raise
        else:
            raise AgentTurnServiceError('The saved context decision needs clarification before opening the Graph.',
                code='build_graph_scope_uncertain', status_code=409, provider_dispatched=False)
        return context, authority, query_context, query

    @staticmethod
    def _check_query_result(query_context, query):
        if (type(query) not in (NativeGraphQueryV4, NativePlanQueryUnavailableV1)
                or (type(query) is NativeGraphQueryV4 and (query_context is None or query_context.query != query))
                or (type(query) is NativePlanQueryUnavailableV1 and query_context is not None)):
            raise ValueError('Pending source requires its exact query preparation owner')

    def prepare(self, adapter):
        """Publish host contexts only after the transactional access owner returns."""
        if not uses_build_source_observation(adapter._broker_execution()):
            raise ValueError('Pending source owner cannot prepare another action family')
        receipt = adapter._broker_receipt()
        observed, _ = build_observations(receipt)
        if observed.managed_world_id != self.world_id:
            raise ValueError('Pending source preparation belongs to another World')
        stored = observed_build_source(receipt, adapter._broker_execution())
        prepared = []
        if stored is None:
            pending_source_work(adapter._broker_execution())
            if observed.binding is None or observed.requested_or_observed_revision is None:
                return False  # No later World/head may substitute for an unobserved scope.
            from application_state.agent_conversation.native_plan_graph_need import NativePlanSeedReadAuthorizedV1
            from .native_hybrid_seeds import configured_hybrid_models

            paths = configured_hybrid_models()
            if paths is not None or any(type(event) is NativePlanSeedReadAuthorizedV1
                    for event in adapter._broker_execution().events):
                prepared.append(self._prepare_ranked(adapter, paths))
            else:
                def materialize(turn):
                    context, authority = self._source(turn)
                    query_context, query = self.resolve_query(turn, context)
                    self._check_query_result(query_context, query)
                    prepared.append((context, authority, query_context, query))
                    return authority, query
                from .agent_turn_service import _require_fresh_execution_append
                adapter.turn = _require_fresh_execution_append(adapter.fence.commit('settle_pending_build_source',
                    event_id=uuid4(), materialize_source=materialize, authorize_current_access=self._authorize))
        else:
            def reopen(turn, source):
                context, _ = self._source(turn, source)
                query = source[1]
                query_context = self.reopen_query(query, self.principal) if type(query) is NativeGraphQueryV4 else None
                if query_context is not None and query_context.query != query:
                    raise ValueError('Pending query reopening changed its original discovery')
                if type(query) is NativeGraphQueryV4 and query_context is None:
                    raise ValueError('Pending query reopening did not verify its original authority')
                prepared.append((context, source[0], query_context, query))
                return source
            turn, fresh = adapter.fence.commit('reopen_pending_build_source', reopen_source=reopen,
                authorize_current_access=self._authorize)
            if fresh is not False:
                raise ValueError('Pending reopening cannot create new source authority')
            adapter.turn = turn
        if len(prepared) != 1:
            raise ValueError('Pending source requires its one checked preparation result')
        context, authority, query_context, query = prepared[0]
        if observed_build_source(adapter._broker_receipt(), adapter._broker_execution()) != (authority, query):
            raise ValueError('Pending host contexts differ from the admitted authority and query')
        adapter.native_corpus_context, adapter.native_source_authority = context, authority
        adapter.native_query_context, adapter.native_query = query_context, query
        return True


def prepare_pending_native_source(adapter):
    """Acquire native context only for unresolved lookup after App acquisition.

    Read App pages must first pass their coverage owner; their presence alone
    cannot authorize a second search or prove sufficient factual coverage.
    """
    if not uses_build_source_observation(adapter._broker_execution()):
        return False
    execution = adapter._broker_execution()
    work_rows = [event for event in execution.events if type(event) is ledger.BuildRequestedWorkResolutionV1]
    if any(event.resolution.get('source_scope') == 'current_saved_page' for event in work_rows):
        # An exclusive current-page request never permits native source lookup.
        # Only an acknowledged complete read can proceed, with its real
        # coverage verdict preserved even when the answer is partial.
        from application_state.agent_conversation.build_pending_app_coverage import pending_app_writer_terminal
        if pending_app_writer_terminal(execution) is not None:
            return False
        from application_state.agent_conversation.writer_evidence_selection import native_work_terminal
        terminal = native_work_terminal(adapter.turn)
        if terminal == {'status': 'ready', 'reason': 'pending_current_page_partial'}:
            return False
        raise ValueError('The requested current saved page is unavailable or insufficient')
    stored = observed_build_source(adapter._broker_receipt(), execution)
    if stored is None:
        if any(type(event) is ledger.BuildPriorBodyEvidenceAdmittedV3 for event in execution.events):
            return False
        work = [event for event in execution.events if type(event) is ledger.BuildRequestedWorkResolutionV1]
        if len(work) != 1:
            raise ValueError('Pending preparation requires one admitted work decision')
        work, = work
        from application_state.agent_conversation.build_source_free import pending_work_requests_evidence
        if not pending_work_requests_evidence(work, execution.policy):
            return False
        from application_state.agent_conversation.build_related_pages import RelatedPageRead
        if any(type(event) is RelatedPageRead for event in execution.events):
            from application_state.agent_conversation.build_pending_app_coverage import BuildAppCoverageDecidedV1
            decisions = [event for event in execution.events if type(event) is BuildAppCoverageDecidedV1]
            if len(decisions) != 1 or decisions[0].verdict != 'native_sources_required':
                return False
            pending_source_work(execution)
    owner = adapter.pending_build_source_preparation
    if type(owner) is not PendingBuildSourcePreparation:
        raise ValueError('Pending native preparation has no current host owner')
    return owner.prepare(adapter)
