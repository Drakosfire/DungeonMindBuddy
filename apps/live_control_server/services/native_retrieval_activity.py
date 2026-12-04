"""Observations of issued native reads; the acquisition owner retains authority."""

from contextlib import nullcontext
from .agent_turn_trace import observe_claim_lock_waits

_SOURCE_OPERATIONS = {
    'source_search': 'search',
    'source_document_read': 'read',
    'source_section_read': 'read',
}


def _publish_source_activity(action, label):
    from .build_construction_stream import observe_retrieval

    # Search labels can carry the complete user prompt.
    observe_retrieval({'stage': 'source', 'operation': action,
                       'label': label[:128] if action == 'read' and label else None})


def observe_native_retrieval(adapter, operation, target, *, completed=False, unavailable=False, label: str | None = None):
    source_action = _SOURCE_OPERATIONS.get(operation)
    if source_action and not completed and not unavailable:
        _publish_source_activity(source_action, label)

    # v2 retains the exact selected handle followed by display-only request metadata.
    capture = getattr(adapter, 'context_capture', None)
    if capture is None:
        return
    trace = getattr(adapter, 'trace', None)
    measure = getattr(trace, 'measure_app_storage', nullcontext)
    storage_operation = None
    if source_action:
        storage_operation = 'record_native_source_progress'
    elif operation in ('assertion_read', 'statement_read'):
        storage_operation = 'record_native_graph_progress'
    wait = observe_claim_lock_waits(trace, 'source_progress_claim_wait') if source_action else nullcontext()
    with (measure(storage_operation) if storage_operation else nullcontext()), wait:
        capture.observe(_progress(operation, target, label, completed=completed, unavailable=unavailable))


def _observe_source_group(adapter, observations):
    capture = getattr(adapter, 'context_capture', None)
    if capture is not None:
        trace = getattr(adapter, 'trace', None)
        measure = getattr(trace, 'measure_app_storage', nullcontext)
        with measure('record_native_source_progress'), observe_claim_lock_waits(trace, 'source_progress_claim_wait'):
            capture.observe_progress(observations)


def observed_native_source_reads(adapter, operation, group):
    """Record a granted group as queued and announce each member at its read."""
    if len(group) == 1:
        handle, _, label = group[0]
        observe_native_retrieval(adapter, operation, handle, label=label)
        yield group[0]
        return

    _observe_source_group(adapter, tuple(_progress(operation, handle, label, completed=False,
        unavailable=False, queued=True) for handle, _, label in group))
    for row in group:
        _publish_source_activity('read', row[2])
        yield row


def observe_native_retrieval_completions(adapter, operation, completions):
    _observe_source_group(adapter, tuple(_progress(operation, handle, label, completed=True,
        unavailable=unavailable) for handle, label, unavailable in completions))


def _progress(operation, target, label, *, completed, unavailable, queued=False):
    version = 3 if queued else 2 if label is not None else 1
    return {
        'kind': 'context_decision',
        'action': 'retained' if unavailable else 'retrieved' if completed else 'expanded',
        'item_ids': [target] if label is None else [target, label],
        'reason_code': 'unavailable' if unavailable else 'question_relevance',
        'policy_version': f'native_{operation}_progress_v{version}',
    }
