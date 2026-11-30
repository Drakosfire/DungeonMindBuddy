"""Advance retrieval only after the preceding result has been applied."""

from contextlib import nullcontext
from itertools import groupby
from uuid import uuid4

from application_state.agent_conversation.native_batch_completion import selected_read_closure
from application_state.agent_conversation.native_execution import BuildPendingExecutionV1


def selected_corpus_batches(handles, offered):
    """Keep corpus batches contiguous in the acknowledged selection."""
    physical = ('native-direct-source:', 'native-body:', 'native-full-document:', 'native-corpus-search:')

    def batchable(handle):
        return handle in offered and handle.startswith(physical)

    for contiguous, group in groupby(handles, key=batchable):
        if contiguous:
            yield tuple(group)
        else:
            for handle in group:
                if handle in offered:
                    yield (handle,)


def conclude_final_batch(adapter, selection_event_id):
    """Commit the shared closure proof using the surface's existing claim owner."""
    turn = adapter.fence.turn
    execution, receipt = turn.graph_context_execution, turn.graph_context_receipt
    pending_build = type(execution) is BuildPendingExecutionV1
    if pending_build:
        from application_state.agent_conversation.native_retrieval import owner

        receipt, execution = owner(turn)
    if selected_read_closure(receipt, execution, selection_event_id) is None:
        return False

    fields = dict(event_id=uuid4(), selection_event_id=selection_event_id)
    if pending_build:
        result = adapter.fence.commit("conclude_pending_native_read_batch",
            authorize_current_access=adapter.pending_build_access, **fields)
    else:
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
        transport=transport, api_key=api_key, on_dispatch=getattr(trace, "mark_first_jev_dispatch", None))
    try:
        while current is not None:
            await dispatch(current, client)
            previous, current = current, None
            current = advance(previous)
    finally:
        await client.aclose()
