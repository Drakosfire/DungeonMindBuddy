"""Host-only pending Build source preparation and retained-query reopening."""
from __future__ import annotations

from contextlib import nullcontext
from uuid import uuid4
from application_state.agent_conversation import types as ledger
from application_state.agent_conversation.build_source_free import build_observations, pending_source_work, scoped_core_page
from application_state.agent_conversation.build_pending_native import observed_build_source
from application_state.agent_conversation.native_execution import uses_build_source_observation
from application_state.agent_conversation.native_plan_assertions import NativeGraphQueryV4
from application_state.agent_conversation.native_plan_statements import NativePlanQueryUnavailableV1


class PendingBuildSourcePreparation:
    def __init__(self, *, world_id, principal, app_access, prepare_source, resolve_query,
                 resolve_identity=None, reopen_query=None, allow_selective=False, reopen_source=None):
        if (not world_id or principal is None or principal.role != 'gm'
                or getattr(principal, 'managed_world_id', world_id) != world_id or not callable(app_access)
                or not callable(prepare_source) or not callable(resolve_query)):
            raise ValueError('Pending source preparation requires its authenticated host owners')
        if resolve_identity is None:
            from .managed_world_graph_projection import resolve_managed_source_identity
            resolve_identity = resolve_managed_source_identity
        self.world_id, self.principal, self.app_access = world_id, principal, app_access
        self.prepare_source, self.resolve_query = prepare_source, resolve_query
        self.resolve_identity, self.reopen_query = resolve_identity, reopen_query
        self.allow_selective = allow_selective
        self.reopen_source = reopen_source or prepare_source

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
        revision = observed.requested_or_observed_revision
        if binding is None or (revision is None and not observed.deferred_head):
            return False
        current = self.resolve_identity(self.world_id)
        fields = ('managed_world_id', 'native_world_id', 'binding_version', 'provisioning_id')
        if any(getattr(current, field) != getattr(binding, field) for field in fields):
            return False
        if prepared is not None:
            if (type(prepared) is not tuple or len(prepared) != 2
                    or type(prepared[0]) is not ledger.NativeCorpusAuthorityV1
                    or (revision is not None and prepared[0].revision_id != revision)
                    or any(getattr(prepared[0], field) != getattr(binding, field) for field in fields)):
                return False
        return True

    @staticmethod
    def _require_prepared_source(authority, observed, revision):
        if (type(authority) is not ledger.NativeCorpusAuthorityV1
                or (revision is not None and authority.revision_id != revision)
                or any(getattr(authority, field) != getattr(observed.binding, field) for field in (
                    'managed_world_id', 'native_world_id', 'binding_version', 'provisioning_id'))):
            raise ValueError('Pending source preparation did not verify the captured revision')

    def _reopen_source(self, turn, stored):
        observed, _ = build_observations(turn.graph_context_receipt)
        original = stored[0]
        revision = original.revision_id
        if observed.binding is None or (revision is None and not observed.deferred_head):
            raise ValueError('Pending source has no captured scope to prepare')
        context, authority = self.reopen_source(self.world_id, self.principal, revision_id=revision,
            resolve_identity=lambda world_id: self._captured_identity(turn, world_id))
        if context is None or context.authority != authority:
            raise ValueError('Pending source preparation did not verify the captured revision')
        self._require_prepared_source(authority, observed, revision)
        if (authority.model_dump(mode='json', exclude={'acquisition_epoch'})
                != original.model_dump(mode='json', exclude={'acquisition_epoch'})
                or authority.acquisition_epoch < original.acquisition_epoch):
            raise ValueError('Pending reopening changed its original source authority')
        return context

    def prepare(self, adapter):
        """Publish host contexts only after the transactional access owner returns."""
        from .plan_source_turn import prepare_source_and_graph, publish_prepared_source_and_graph
        from .build_construction_stream import observe_native_discovery, observe_retrieval, retrieval_sink
        from ..integrations.dungeonmind.native_corpus_source import NativeSourceHeadUnavailable

        if not uses_build_source_observation(adapter._broker_execution()):
            raise ValueError('Pending source owner cannot prepare another action family')
        receipt = adapter._broker_receipt()
        observed, _ = build_observations(receipt)
        if observed.managed_world_id != self.world_id:
            raise ValueError('Pending source preparation belongs to another World')
        trace = getattr(adapter, "trace", None)
        stored = observed_build_source(receipt, adapter._broker_execution())
        prepared = []
        if stored is None:
            pending_source_work(adapter._broker_execution(), allow_missing_target=True)
            if (observed.binding is None or (observed.requested_or_observed_revision is None
                                             and not observed.deferred_head)):
                return False  # No later World/head may substitute for an unobserved scope.
            if observed.deferred_head and adapter._broker_execution().policy.action.core_page_search:
                from .world_conversation_catalog import prepare_page_search

                def authorize(world):
                    if adapter.authorize_conversation(world) is not None:
                        raise PermissionError("Build Page access denied")
                    self._captured_identity(adapter.turn, world)

                self._captured_identity(adapter.turn, self.world_id)
                prepare_page_search(adapter.root, adapter.request, self.principal, authorize, observed)

            def materialize(turn):
                if retrieval_sink.get() is not None:
                    from application_state.agent_conversation.build_intentional_response import RECORDED_SOURCE_NEED_OPTIONS
                    work = next((event for event in adapter._broker_execution().events
                                 if type(event) is ledger.BuildRequestedWorkResolutionV1), None)
                    scope = work.resolution.get('source_scope') if work is not None else None
                    if scope in RECORDED_SOURCE_NEED_OPTIONS:
                        observe_retrieval({'stage': 'intent', 'options': [scope], 'selected': scope})
                    observe_retrieval({'stage': 'native_retrieval'})
                current, _ = build_observations(turn.graph_context_receipt)
                revision = current.requested_or_observed_revision

                def resolve_graph(source):
                    if source is None:
                        return None, NativePlanQueryUnavailableV1(
                            managed_world_id=self.world_id, reason='native_graph_head_unavailable')
                    self._require_prepared_source(getattr(source, 'authority', None), current, revision)
                    return self.resolve_query(turn, source)

                page_only = scoped_core_page(turn.graph_context_execution)
                query_context, query, context, authority = prepare_source_and_graph(
                    self.world_id, self.principal, revision_id=revision,
                    resolve_identity=lambda world_id: self._captured_identity(turn, world_id),
                    prepare_source=self.prepare_source, resolve_query=None if page_only else resolve_graph,
                    phase=getattr(trace, 'phase', nullcontext),
                    source_phase='build_native_source_authority', query_phase='build_native_statement_query',
                    allow_selective=self.allow_selective,
                )
                if page_only:
                    from application_state.agent_conversation.build_source_free import page_producer_digest
                    from ..integrations.dungeonmind.native_source_coverage import pinned_page_source

                    basis = turn.graph_context_receipt.work_context.source_basis
                    page = pinned_page_source(context, basis) if context is not None else None
                    query = NativePlanQueryUnavailableV1(
                        managed_world_id=self.world_id, reason="current_page_only",
                        page_producer_sha256=page_producer_digest(
                            basis, page.source_artifact, page.source_revision) if page else None)
                if (context is None and type(authority) is ledger.NativeCorpusUnavailableV1
                        and authority.managed_world_id == self.world_id
                        and authority.failure_code == 'native_source_head_unavailable'):
                    raise NativeSourceHeadUnavailable('Captured Build source scope has no available head')
                if context is None:
                    raise ValueError('Pending source preparation did not verify the captured revision')
                if (type(query) not in (NativeGraphQueryV4, NativePlanQueryUnavailableV1)
                        or (type(query) is NativeGraphQueryV4 and (query_context is None or query_context.query != query))
                        or (type(query) is NativePlanQueryUnavailableV1 and query_context is not None)):
                    raise ValueError('Pending source requires its exact query preparation owner')
                prepared.append((context, authority, query_context, query))
                return authority, query
            from .agent_turn_service import _require_fresh_execution_append
            try:
                adapter.turn = _require_fresh_execution_append(adapter.fence.commit('settle_pending_build_source',
                    event_id=uuid4(), materialize_source=materialize, authorize_current_access=self._authorize))
            except NativeSourceHeadUnavailable:
                # The shared ballot can still use its captured App page offers.
                return False
        else:
            def reopen(turn, source):
                query = source[1]
                context = self._reopen_source(turn, source)
                query_context = None
                if type(query) is NativeGraphQueryV4:
                    if self.reopen_query is None:
                        from .native_graph_reads import reopen_settled_context
                        query_context = reopen_settled_context(query, self.principal, context)
                    else:
                        query_context = self.reopen_query(query, self.principal)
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
        with trace.measure_host_work("pending_build_source_handoff") if trace is not None else nullcontext():
            if len(prepared) != 1:
                raise ValueError('Pending source requires its one checked preparation result')
            context, authority, query_context, query = prepared[0]
            if observed_build_source(adapter._broker_receipt(), adapter._broker_execution()) != (authority, query):
                raise ValueError('Pending host contexts differ from the admitted authority and query')
            if stored is None:
                publish_prepared_source_and_graph(adapter, context=query_context, query=query,
                    source=context, authority=authority)
            else:
                adapter.native_corpus_context, adapter.native_source_authority = context, authority
                adapter.native_query_context, adapter.native_query = query_context, query
        if stored is None:
            with trace.measure_host_work("pending_build_discovery_publication") if trace is not None else nullcontext():
                observe_native_discovery(query, context=query_context)
        return True


def prepare_pending_native_source(adapter):
    """Prepare native context for unresolved lookup before its shared ballot."""
    if not uses_build_source_observation(adapter._broker_execution()):
        return False
    execution = adapter._broker_execution()
    stored = observed_build_source(adapter._broker_receipt(), execution)
    if stored is None:
        from application_state.agent_conversation.native_retrieval import NativeRetrievalAuthorizedV1

        # A committed App-only ballot must resume with that exact scope, even
        # if native sources become available later.
        if any(type(event) in (ledger.BuildPriorBodyEvidenceAdmittedV3, NativeRetrievalAuthorizedV1)
               for event in execution.events):
            return False
        work = [event for event in execution.events if type(event) is ledger.BuildRequestedWorkResolutionV1]
        if len(work) != 1:
            raise ValueError('Pending preparation requires one admitted work decision')
        work, = work
        from application_state.agent_conversation.build_source_free import pending_work_requests_evidence
        from application_state.agent_conversation.build_source_free import current_page_only
        if (current_page_only((work,)) and not scoped_core_page(execution)) or not pending_work_requests_evidence(work, execution.policy, allow_missing_target=True):
            return False
    owner = adapter.pending_build_source_preparation
    if type(owner) is not PendingBuildSourcePreparation:
        raise ValueError('Pending native preparation has no current host owner')
    return owner.prepare(adapter)
