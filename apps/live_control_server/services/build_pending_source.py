"""Host-only pending Build source preparation and retained-query reopening."""
from __future__ import annotations

from uuid import uuid4
from application_state.agent_conversation import types as ledger
from application_state.agent_conversation.build_source_free import build_observations
from application_state.agent_conversation.build_pending_native import observed_build_source
from application_state.agent_conversation.native_execution import NativeBuildSourceUnavailableV1, uses_build_source_observation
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

    def _observe(self, revision):
        from ..integrations.dungeonmind.native_corpus_source import observe_build_source_pointer

        return observe_build_source_pointer(managed_world_id=self.world_id, principal=self.principal,
            revision_id=revision)

    def _captured_identity(self, binding, world_id):
        if world_id != self.world_id or binding is None:
            raise ValueError('Pending source identity differs from its captured World')
        current = self.resolve_identity(world_id)
        if any(getattr(current, field) != getattr(binding, field) for field in (
                'managed_world_id', 'native_world_id', 'binding_version', 'provisioning_id')):
            raise ValueError('Pending source ownership changed before preparation')
        return current

    def _authorize(self, conn, turn, prepared, *, unavailable_scope=None):
        if (not uses_build_source_observation(turn.graph_context_execution)
                or turn.world_id != self.world_id or self.principal.role != 'gm'
                or getattr(self.principal, 'managed_world_id', self.world_id) != self.world_id
                or self.app_access(conn, turn, None) is not True):
            return False
        observed, _ = build_observations(turn.graph_context_receipt)
        if observed.resolution_pending:
            if prepared is None:
                return True
            if type(prepared) is ledger.NativeCorpusUnavailableV1:
                current = self._observe(observed.requested_revision_id)
                expected = ('native_source_identity_unavailable' if current.binding is None else
                            'native_source_head_unavailable' if current.requested_or_observed_revision is None else None)
                return current == unavailable_scope and prepared.failure_code == expected
            if type(prepared) is not tuple or len(prepared) != 2 or type(prepared[0]) is not ledger.NativeCorpusAuthorityV1:
                return False
            binding = prepared[0]
            if observed.requested_revision_id is not None and binding.revision_id != observed.requested_revision_id:
                return False
        else:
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
                    or (not observed.resolution_pending
                        and prepared[0].revision_id != observed.requested_or_observed_revision)
                    or any(getattr(prepared[0], field) != getattr(binding, field) for field in fields)):
                return False
        return True

    def _source(self, observed, stored=None):
        binding = stored[0] if stored is not None else observed.binding
        revision = stored[0].revision_id if stored is not None else observed.requested_or_observed_revision
        if binding is None or revision is None:
            raise ValueError('Pending source has no captured scope to prepare')
        context, authority = self.prepare_source(self.world_id, self.principal, revision_id=revision,
            resolve_identity=lambda world_id: self._captured_identity(binding, world_id))
        if (context is None or type(authority) is not ledger.NativeCorpusAuthorityV1
                or context.authority != authority or authority.revision_id != revision
                or any(getattr(authority, field) != getattr(binding, field) for field in (
                    'managed_world_id', 'native_world_id', 'binding_version', 'provisioning_id'))):
            raise ValueError('Pending source preparation did not verify the captured revision')
        if stored is not None:
            original = stored[0]
            if (authority.model_dump(mode='json', exclude={'acquisition_epoch'})
                    != original.model_dump(mode='json', exclude={'acquisition_epoch'})
                    or authority.acquisition_epoch < original.acquisition_epoch):
                raise ValueError('Pending reopening changed its original source authority')
        return context, authority

    def prepare(self, adapter):
        """Publish host contexts only after the transactional access owner returns."""
        execution = adapter._broker_execution()
        if not uses_build_source_observation(execution):
            raise ValueError('Pending source owner cannot prepare another action family')
        receipt = adapter._broker_receipt()
        observed, _ = build_observations(receipt)
        if observed.managed_world_id != self.world_id:
            raise ValueError('Pending source preparation belongs to another World')
        if any(type(event) is NativeBuildSourceUnavailableV1 for event in execution.events):
            return False
        stored = observed_build_source(receipt, execution)
        from .plan_source_turn import prepare_source_and_graph

        prepared = []
        if stored is None:
            if not observed.resolution_pending and observed.permits_unavailable_scope_terminal:
                return False
            unavailable_scope = None

            def materialize(turn):
                nonlocal unavailable_scope
                scope = self._observe(observed.requested_revision_id) if observed.resolution_pending else observed
                if scope.binding is None or scope.requested_or_observed_revision is None:
                    unavailable_scope = scope
                    return ledger.NativeCorpusUnavailableV1(managed_world_id=self.world_id,
                        failure_code=('native_source_identity_unavailable' if scope.binding is None
                                      else 'native_source_head_unavailable'))
                query_context, query, context, authority = prepare_source_and_graph(
                    lambda: self._source(scope), resolve_query=lambda source_context: self.resolve_query(turn, source_context),
                )
                if (type(query) not in (NativeGraphQueryV4, NativePlanQueryUnavailableV1)
                        or (type(query) is NativeGraphQueryV4 and (query_context is None or query_context.query != query))
                        or (type(query) is NativePlanQueryUnavailableV1 and query_context is not None)):
                    raise ValueError('Pending source requires its exact query preparation owner')
                prepared.append((context, authority, query_context, query))
                return authority, query
            from .agent_turn_service import _require_fresh_execution_append
            adapter.turn = _require_fresh_execution_append(adapter.fence.commit('settle_pending_build_source',
                event_id=uuid4(), materialize_source=materialize,
                authorize_current_access=lambda conn, turn, prepared: self._authorize(
                    conn, turn, prepared, unavailable_scope=unavailable_scope)))
            if type(adapter._broker_execution().events[-1]) is NativeBuildSourceUnavailableV1:
                return False
        else:
            def reopen(turn, source):
                query = source[1]

                def reopen_recorded_query(_):
                    context = self.reopen_query(query, self.principal) if type(query) is NativeGraphQueryV4 else None
                    return context, query

                query_context, _, context, _ = prepare_source_and_graph(
                    lambda: self._source(observed, source), resolve_query=reopen_recorded_query,
                )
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
        if not pending_work_requests_evidence(work, execution.policy, allow_missing_target=True):
            return False
        from application_state.agent_conversation.build_related_pages import RelatedPageRead
        if any(type(event) is RelatedPageRead for event in execution.events):
            from application_state.agent_conversation.build_pending_app_coverage import BuildAppCoverageDecidedV1
            decisions = [event for event in execution.events if type(event) is BuildAppCoverageDecidedV1]
            if len(decisions) != 1 or decisions[0].verdict != 'native_sources_required':
                return False
    owner = adapter.pending_build_source_preparation
    if type(owner) is not PendingBuildSourcePreparation:
        raise ValueError('Pending native preparation has no current host owner')
    return owner.prepare(adapter)
