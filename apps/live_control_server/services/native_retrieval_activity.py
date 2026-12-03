"""Observations of issued native reads; the acquisition owner retains authority."""

from contextlib import nullcontext

_SOURCE_OPERATIONS = {
    'source_search': 'search',
    'source_document_read': 'read',
    'source_section_read': 'read',
}


def observe_native_retrieval(adapter, operation, target, *, completed=False, unavailable=False, label: str | None = None):
    source_action = _SOURCE_OPERATIONS.get(operation)
    if source_action and not completed and not unavailable:
        from .build_construction_stream import observe_retrieval

        # Searches can carry the full user prompt as their trace label.
        observe_retrieval({'stage': 'source', 'operation': source_action,
                           'label': label[:128] if source_action == 'read' and label else None})

    # v2 retains the exact selected handle followed by display-only request metadata.
    capture = getattr(adapter, 'context_capture', None)
    if capture is None:
        return
    measure = getattr(getattr(adapter, 'trace', None), 'measure_app_storage', nullcontext)
    storage_operation = None
    if source_action:
        storage_operation = 'record_native_source_progress'
    elif operation in ('assertion_read', 'statement_read'):
        storage_operation = 'record_native_graph_progress'
    with measure(storage_operation) if storage_operation else nullcontext():
        capture.observe(_progress(operation, target, label, completed=completed, unavailable=unavailable))


def observe_native_retrieval_completions(adapter, operation, completions):
    capture = getattr(adapter, 'context_capture', None)
    if capture is not None:
        measure = getattr(getattr(adapter, 'trace', None), 'measure_app_storage', nullcontext)
        with measure('record_native_source_progress'):
            capture.observe_progress(tuple(_progress(operation, handle, label, completed=True,
                unavailable=unavailable) for handle, label, unavailable in completions))


def _progress(operation, target, label, *, completed, unavailable):
    return {
        'kind': 'context_decision',
        'action': 'retained' if unavailable else 'retrieved' if completed else 'expanded',
        'item_ids': [target] if label is None else [target, label],
        'reason_code': 'unavailable' if unavailable else 'question_relevance',
        'policy_version': f'native_{operation}_progress_v{1 if label is None else 2}',
    }
