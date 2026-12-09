"""Advance retrieval only after the preceding result has been applied."""

from contextlib import nullcontext
from functools import partial
from itertools import groupby
from uuid import uuid4

from application_state.agent_conversation.native_batch_completion import selected_read_closure
from application_state.agent_conversation.native_execution import uses_build_source_observation
from application_state.agent_conversation.native_retrieval import NativeReadBatchConcludedV1
from .agent_turn_trace import observe_claim_lock_waits


CORPUS_READ_PREFIXES = ('native-direct-source:', 'native-body:', 'native-full-document:', 'native-corpus-search:')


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


def conclude_final_batch(adapter, selection_event_id):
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
        if selected_read_closure(receipt, execution, selection_event_id) is None:
            return False

    fields = dict(event_id=uuid4(), selection_event_id=selection_event_id)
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
