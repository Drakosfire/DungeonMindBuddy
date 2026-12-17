"""Opt-in, request-local measurement of deliberate document processing.

No event is stored by the reader. Collectors receive numeric measurements
and opaque identifiers only. Parent spans include their children.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from math import isfinite
from time import perf_counter_ns, time_ns
from uuid import uuid4

_collector = ContextVar("processing_collector", default=None)
_active = ContextVar("processing_trace", default=None)
_passes = frozenset({
    "actor_pass", "location_pass", "collective_pass", "object_pass",
    "thread_pass", "event_pass", "edge_pass", "beat_pass", "encounter_job_pass",
})


@contextmanager
def collect_processing(emit):
    """Install a local collector for this execution context only."""
    token = _collector.set(emit)
    try:
        yield
    finally:
        _collector.reset(token)


@contextmanager
def worker_attempt(operation):
    emit = _collector.get()
    if emit is None:
        yield
        return
    trace = dict(version=1, operation=str(operation["operation_id"]),
                 revision=operation["page_revision"], attempt=str(uuid4()), epoch_ns=time_ns())
    token = _active.set((trace, perf_counter_ns(), emit))
    try:
        with span("worker"):
            yield
    finally:
        _active.reset(token)


def _number(value):
    if type(value) in (int, float) and 0 <= value < 1e16 and isfinite(value):
        return value
    return None


@contextmanager
def span(stage, *, reader_pass=None):
    active = _active.get()
    if active is None:
        yield None
        return
    trace, origin, emit = active
    start = perf_counter_ns()
    result = {}
    returned = False
    try:
        yield result
        returned = True
    finally:
        stop = perf_counter_ns()
        try:
            event = dict(trace, stage=stage, start_ns=start-origin, end_ns=stop-origin,
                         returned=returned)
            if reader_pass is not None:
                usage = result.get("usage") or {}
                event.update(reader_pass=reader_pass if reader_pass in _passes else "other",
                             input_tokens=_number(usage.get("input_tokens")),
                             cached_tokens=_number(usage.get("cached_tokens")),
                             output_tokens=_number(usage.get("output_tokens")),
                             cost_usd=_number(result.get("cost_usd")),
                             provider_ms=_number(result.get("elapsed_ms")),
                             first_token_ms=_number(result.get("first_token_ms")))
            emit(event)
        except Exception:
            # A failed diagnostic must never alter dispatch or publication.
            pass
