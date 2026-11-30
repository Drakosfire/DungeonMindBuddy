"""Pending Build's actual native controller, using its own admitted source owner.

This driver grants no Core access. Selected IO stays with the existing guarded
native read owners; source preparation/discovery is never repeated here.
"""
from __future__ import annotations

from application_state.agent_conversation.native_retrieval import (
    NativeReadBatchConcludedV1, NativeRetrievalAuthorizedV1, NativeRetrievalSelectedV1,
    NativeRetrievalSelectedV2, owner,
)
from .native_object_navigation import object_candidates, object_read_state, read_selected_objects
from .plan_jev_dispatch import PlanJevDispatch


async def run_pending_native_retrieval(adapter, harness, *, dialogue=(), rules=None):
    """Collect under actual pending owners until an acknowledged explicit finish.

    The initial query is already frozen. No discovery retry or legacy Graph
    bootstrap is performed. Interrupted source IO remains an unresolved grant;
    the navigator refuses to repeat it. Stored completed acquisitions are reused.
    """
    from application_state.agent_conversation.build_pending_native import pending_native_owner
    from application_state.agent_conversation.native_retrieval import current_selection
    from application_state.agent_conversation.native_plan_assertions import NativeGraphQueryV4, object_record_catalog
    from application_state.agent_conversation.native_corpus import native_corpus_search_handle
    from application_state.agent_conversation.plan_jev_rules_lookup import RULES_HANDLE, rules_candidate
    from .native_retrieval_runtime import conclude_final_batch, run_retrieval_loop, selected_corpus_batches
    from .native_source_navigation import navigator
    _, _, settlement = pending_native_owner(adapter.fence.turn)
    query = settlement.native_query
    if getattr(adapter, 'native_query', None) != query:
        raise ValueError('Pending retrieval cannot substitute its prepared query')
    sources = None

    def advance(producing):
        nonlocal sources
        _, execution = owner(adapter.fence.turn)
        if any(type(e) is NativeReadBatchConcludedV1 for e in execution.events):
            return None
        auths = [e for e in execution.events if type(e) is NativeRetrievalAuthorizedV1]
        selected = None
        if auths:
            choices = [e for e in execution.events if type(e) in (NativeRetrievalSelectedV1, NativeRetrievalSelectedV2)
                       and e.controller_attempt_id == auths[-1].provider_attempt_id]
            if len(choices) != 1:
                raise ValueError('Pending native dispatch is unresolved and cannot be resent')
            selected = current_selection(adapter.fence.turn)
            if selected.operation == 'finish_retrieval':
                return None
            if selected.operation != 'select_candidates':
                raise ValueError('Pending native discovery was already prepared once')
            if producing is None and conclude_final_batch(adapter, selected.event_id):
                return None
        if sources is None:
            sources = navigator(adapter)
        if selected is not None:
            object_handles = ({u.handle for u in object_record_catalog(query).units}
                              if type(query) is NativeGraphQueryV4 else set())
            grant, search, auths_read, reads = sources._events()
            settled = {sources._handle(g) for g in auths_read if g.event_id in reads}
            if grant is not None and search is not None:
                settled.add(native_corpus_search_handle(grant.query_sha256))
            native_offers = {row.handle for row in sources.offered()}
            metadata = set(sources._keyword_catalog()) | {sources.expansion_handle()}
            known = object_handles | native_offers | settled | metadata | ({RULES_HANDLE} if rules is not None else set())
            if not set(selected.selected_handles) <= known:
                raise ValueError('Pending native selection differs from its actual acquisition catalogue')
            read_selected_objects(adapter, query, selected.selected_handles)
            # Keywords and expansion are already reflected in the acknowledged
            # selection. They change navigation without opening a source.
            eligible_reads = native_offers - settled - metadata
            for batch in selected_corpus_batches(selected.selected_handles, eligible_reads):
                sources.select(batch)
            if rules is not None and RULES_HANDLE in selected.selected_handles and not rules.selected:
                if producing is None or producing.selection_event != selected:
                    raise ValueError('Recovered Rules selection requires its original runtime and prepared proof')
                rules.lookup_selected(producing.proof['parent_request_json'])
            if conclude_final_batch(adapter, selected.event_id):
                return None
        offers, examined = (), ()
        if type(query) is NativeGraphQueryV4:
            state = object_read_state(adapter._broker_execution())
            catalog = object_record_catalog(query)
            attempts = dict(statement_attempts=state['statement'][2], assertion_attempts=state['assertion'][2])
            opened = {(family == 'assertion', identity) for family, (_, _, _, records) in state.items()
                      for identity in records}
            offers = object_candidates(catalog, **attempts)
            examined = object_candidates(catalog, examined=True, opened=opened, **attempts)
        candidates = [*offers, *sources.offered()]
        reviewed = [*examined, *sources.examined()]
        if rules is not None:
            (reviewed if rules.selected else candidates).append(rules_candidate())
        return PlanJevDispatch(adapter, candidates, dialogue=dialogue,
            examined_candidates=reviewed, allowed_operations=('select_candidates', 'finish_retrieval'))
    async def dispatch(producing, client):
        harness.failure_stage = 'controller_dispatch'
        try:
            await producing.run(client=client)
        finally:
            if producing.call is not None:
                harness.calls.append(producing.call)
                harness.timings.append(dict(phase='controller', elapsed_ms=producing.call['duration_ms']))
            if producing.response_received:
                harness.failure_stage = 'controller_validation'

    await run_retrieval_loop(advance, dispatch, adapter=adapter, transport=getattr(harness, "decision_transport", None))
    return {}  # Build's writer reconstructs its actual stored work.
