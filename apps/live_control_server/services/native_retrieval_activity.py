"""Observations of issued native reads; the acquisition owner retains authority."""


def observe_native_retrieval(adapter, operation, target, *, completed=False, unavailable=False, label: str | None = None):
    # v2 retains the exact selected handle followed by display-only request metadata.
    capture = getattr(adapter, 'context_capture', None)
    if capture is None:
        return
    capture.observe(_progress(operation, target, label, completed=completed, unavailable=unavailable))


def observe_native_retrieval_starts(adapter, operation, selected, *, queued=False):
    if len(selected) == 1:
        handle, label = selected[0]
        observe_native_retrieval(adapter, operation, handle, label=label)
        return
    capture = getattr(adapter, 'context_capture', None)
    if capture is not None:
        capture.observe_progress(tuple(_progress(operation, handle, label, completed=False,
            unavailable=False, queued=queued) for handle, label in selected))


def observe_native_retrieval_completions(adapter, operation, completions):
    capture = getattr(adapter, 'context_capture', None)
    if capture is not None:
        capture.observe_progress(tuple(_progress(operation, handle, label, completed=True,
            unavailable=unavailable) for handle, label, unavailable in completions))


def _progress(operation, target, label, *, completed, unavailable, queued=False):
    return {
        'kind': 'context_decision',
        'action': 'retained' if unavailable else 'retrieved' if completed else 'expanded',
        'item_ids': [target] if label is None else [target, label],
        'reason_code': 'unavailable' if unavailable else 'question_relevance',
        'policy_version': f'native_{operation}_progress_v{3 if queued else 1 if label is None else 2}',
    }
