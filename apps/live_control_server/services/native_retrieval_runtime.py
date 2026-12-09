"""Advance retrieval only after the preceding result has been applied."""

from contextlib import nullcontext
from functools import partial
from itertools import groupby
from uuid import uuid4

from application_state.agent_conversation.native_batch_completion import round_read_ids, selected_read_closure
from application_state.agent_conversation.native_execution import uses_build_source_observation
from application_state.agent_conversation.native_retrieval import NativeReadBatchConcludedV1
from .agent_turn_trace import observe_claim_lock_waits


CORPUS_READ_PREFIXES = ('native-direct-source:', 'native-body:', 'native-full-document:', 'native-corpus-search:')


def prepare_retrieval_start(adapter, *, placement_unresolved=False):
    """Use the surface's admitted work to skip or prepare source-required retrieval."""
    execution = adapter._broker_execution()
    surface = execution.policy.action.surface_id
    if surface == "plan":
        from application_state.agent_conversation.native_plan_opening import anchored_discussion

        return anchored_discussion(execution)
    if surface != "build":
        return None
    from application_state.agent_conversation.build_source_free import (
        pending_source_free_terminal, shared_explicit_anchored_work,
    )
    from application_state.agent_conversation.writer_evidence_selection import native_work_terminal

    if pending_source_free_terminal(execution) is None:
        from .build_pending_app_pages import discover_pending_app_pages
        from .build_pending_retained import admit_pending_conversation
        from .build_pending_source import prepare_pending_native_source

        admit_pending_conversation(adapter)
        discover_pending_app_pages(adapter)
        prepare_pending_native_source(adapter)
    trace = getattr(adapter, "trace", None)
    measure = getattr(trace, "measure_host_work", nullcontext)
    with measure("build_retrieval_terminal"):
        terminal = native_work_terminal(adapter.turn)
        execution = adapter._broker_execution()
        if terminal is None and shared_explicit_anchored_work(execution) is not None:
            raise ValueError("Anchored Build requires the exact admitted draft and attached references")
    if terminal is None and not placement_unresolved and not uses_build_source_observation(execution):
        from .build_pending_app_pages import discover_explicit_app_pages

        discover_explicit_app_pages(adapter)
    return terminal


def prepare_plan_scope(adapter, intent, *, prepare_graph, decide_graph_need):
    """Prepare only the Graph and source scope admitted by the Plan opening."""
    from application_state.agent_conversation.build_related_pages import PagePointer, PlanPageCatalogObservedV1
    from application_state.agent_conversation.native_context import NativePlanSourcePendingV1
    from application_state.agent_conversation.native_plan_graph_need import (
        NativePlanGraphNeedObservedV1, NativePlanGraphQueryClosedV1, NativePlanGraphQuerySettledV1,
    )
    from application_state.agent_conversation.native_retrieval import NativePlanGraphNeedAuthorizedV1
    from .agent_turn_service import AgentTurnServiceError, _require_fresh_execution_append
    from .build_related_pages import discover
    from .plan_graph_need_dispatch import settle_graph_need

    scope = intent.scope_observation
    events = adapter.fence.turn.graph_context_execution.events
    observed = next((e for e in events if type(e) is NativePlanGraphNeedObservedV1), None)
    if observed is None:
        if any(type(e) is NativePlanGraphNeedAuthorizedV1 for e in events):
            raise AgentTurnServiceError('The earlier Graph decision has an uncertain outcome and cannot be repeated.',
                code='plan_graph_need_outcome_uncertain', status_code=409, provider_dispatched=False)
        if scope.requested_work != 'clarify' and scope.source_use not in {
                'conversation_only', 'uncertain', 'saved_page_only'}:
            observed = decide_graph_need()
    if observed is None:
        adapter.native_query_context = adapter.native_query = None
    else:
        if observed.choice == 'uncertain':
            adapter.turn = adapter.fence.finish_shared_opening()
        prepare_corpus = (type(adapter.native_source_authority) is NativePlanSourcePendingV1
                          and scope.source_use == 'source_needed')
        clarification = settle_graph_need(adapter, observed, prepare_graph=prepare_graph,
                                          prepare_corpus=prepare_corpus)
        if clarification is not None:
            return clarification
    saved_page_only = scope.requested_work != 'clarify' and scope.source_use == 'saved_page_only'
    if saved_page_only or (observed is not None and (
            observed.choice == 'require_graph' or scope.source_use == 'source_needed')):
        execution = adapter.fence.turn.graph_context_execution
        if (execution.policy.action.related_page_catalog is None
                and not any(type(e) is PlanPageCatalogObservedV1 for e in execution.events)):
            source_decision = intent
            if not saved_page_only:
                source_decision, = (e for e in execution.events
                    if type(e) in (NativePlanGraphQueryClosedV1, NativePlanGraphQuerySettledV1))
            event = PlanPageCatalogObservedV1(
                event_id=uuid4(), sequence=len(execution.events), source_decision_event_id=source_decision.event_id,
                pages=tuple(PagePointer.model_validate(row) for row in discover(adapter.request)),
            )
            adapter.turn = _require_fresh_execution_append(
                adapter.fence.append('record_plan_page_catalog', 'event', event))
    adapter.turn = adapter.fence.finish_shared_opening()
    return None


def _eligible_moves(candidates, operations):
    from application_state.agent_conversation.native_source_keywords import KEYWORD_PREFIX

    return {row.handle for row in candidates if not row.handle.startswith(KEYWORD_PREFIX)}, "discover_more" in operations


def continue_after_selection(adapter, selection, arguments, *, prior_offer=None):
    """Resolve an outstanding read plan against the current, untried offer."""
    from application_state.agent_conversation.native_execution import BuildPendingExecutionV1, SurfaceNativeExecutionV1
    from application_state.agent_conversation.native_retrieval import native_selection_types

    if type(selection) not in native_selection_types():
        return True
    execution = adapter.fence.turn.graph_context_execution
    if type(execution) not in (BuildPendingExecutionV1, SurfaceNativeExecutionV1):
        return True
    candidates, discovery = _eligible_moves(arguments["candidates"], arguments["allowed_operations"])
    reason = None
    if prior_offer is not None:
        previous, previous_discovery = _eligible_moves(prior_offer.candidates, prior_offer.allowed_operations)
        if ((candidates or discovery) and (candidates, discovery) == (previous, previous_discovery)
                and not round_read_ids(execution.events[selection.sequence + 1:])):
            reason = "no_progress"
    if reason is None and not (candidates or discovery):
        reason = "exhausted"
    if reason is None:
        return True
    if not conclude_final_batch(adapter, selection.event_id, stop_reason=reason):
        raise ValueError("Retrieval stop requires its acknowledged native selection")
    return False


def selected_corpus_batches(handles, offered):
    """Keep corpus batches contiguous in the acknowledged selection."""
    def batchable(handle):
        return handle in offered and handle.startswith(CORPUS_READ_PREFIXES)

    for contiguous, group in groupby(handles, key=batchable):
        if contiguous:
            yield tuple(group)
        else:
            for handle in group:
                if handle in offered:
                    yield (handle,)


def selected_search_before_graph(handles, remaining, acquire):
    """Use an already selected search before the first fresh Graph grant."""
    search = next((h for h in handles if h in remaining and h.startswith('native-corpus-search:')), None)
    if search is None:
        return None

    def acquire_search():
        acquire((search,))
        remaining.remove(search)

    return acquire_search


def apply_acknowledged_reads(adapter, selection, corpus_handles, *, acquire_corpus,
                             acquire_support, acquire_other=None, acquire_pages_first=None,
                             acquire_tail=None, search_before_graph=False):
    """Apply the admitted handles once, then close the same batch if it is complete."""
    from application_state.agent_conversation.native_reads import saved_page_passage_handles

    trace = getattr(adapter, "trace", None)
    measure = getattr(trace, "measure_retrieval_interval", nullcontext)
    with measure("native_acknowledged_read_application"):
        handles = selection.selected_handles
        following = saved_page_passage_handles(handles)
        passages = acquire_pages_first(following) if acquire_pages_first is not None else ()
        before_first_grant = (
            selected_search_before_graph(handles, corpus_handles, partial(acquire_corpus, before_graph=True))
            if search_before_graph else None
        )
        acquire_support(before_first_grant)
        batches = {batch[0]: batch for batch in selected_corpus_batches(handles, corpus_handles)}
        terminal = getattr(selection, "post_read_plan", None) == "finish_if_selected_reads_succeed"
        for handle in handles:
            if handle in batches:
                batch = batches[handle]
                acquire_corpus(batch, conclude_if_terminal=terminal,
                               admitted_passages=passages if batch == following else ())
            elif acquire_other is not None:
                grants = acquire_other(handle, following)
                if grants is not None:
                    passages = grants
        if acquire_tail is not None:
            acquire_tail()
        return conclude_final_batch(adapter, selection.event_id)


def conclude_final_batch(adapter, selection_event_id, *, stop_reason=None):
    """Commit the shared closure proof using the surface's existing claim owner."""
    trace = getattr(adapter, "trace", None)
    measure = getattr(trace, "measure_retrieval_interval", nullcontext)
    with measure("native_batch_closure_snapshot"), observe_claim_lock_waits(trace, "native_batch_closure_claim_wait"):
        turn = adapter.fence.turn
        execution, receipt = turn.graph_context_execution, turn.graph_context_receipt
    if (execution.events and type(execution.events[-1]) is NativeReadBatchConcludedV1
            and execution.events[-1].selection_event_id == selection_event_id):
        adapter.turn = turn
        return True
    # App proves closure again against its locked owner before committing.
    with measure("native_batch_closure_proof"):
        pending_build = uses_build_source_observation(execution)
        if selected_read_closure(receipt, execution, selection_event_id, stop_reason=stop_reason) is None:
            return False

    fields = dict(event_id=uuid4(), selection_event_id=selection_event_id)
    if stop_reason is not None:
        fields["stop_reason"] = stop_reason
    if pending_build:
        fields['authorize_current_access'] = adapter.pending_build_access
    with observe_claim_lock_waits(trace, "native_batch_closure_claim_wait"):
        result = adapter.fence.commit("conclude_native_read_batch", **fields)
    from .agent_turn_service import _require_fresh_execution_append

    adapter.turn = _require_fresh_execution_append(result)
    return True

async def run_retrieval_loop(advance, dispatch, *, adapter, transport=None, api_key=None):
    """Share one client while dispatch gates remain bound to the current ballot."""
    from .plan_jev_dispatch import decision_client

    current = advance(None)
    if current is None:
        return
    trace = getattr(adapter, "trace", None)
    measure = getattr(trace, "phase_before_first_jev", nullcontext)
    measure_interval = getattr(trace, "measure_retrieval_interval", nullcontext)

    async def authorize(prepared):
        with measure("native_first_jev_authorization"):
            return current.authorize(prepared) if current is not None else False

    async def record(event):
        with (measure("native_first_jev_sending_acknowledgement")
              if event.outcome == "sending" else nullcontext()):
            return current.record(event) if current is not None else False

    async def select_context(prepared):
        return await current.select_context(prepared)

    client = decision_client(authorize=authorize, record=record, select_context=select_context,
        transport=transport, api_key=api_key, trace=trace)
    try:
        while current is not None:
            await dispatch(current, client)
            previous, current = current, None
            current = advance(previous)
    finally:
        with measure_interval("retrieval_client_close"):
            await client.aclose()
