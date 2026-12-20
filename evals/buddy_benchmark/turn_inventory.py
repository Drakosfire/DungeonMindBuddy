"""Offline review aid for one mounted request in an isolated capture process."""

from contextlib import contextmanager
from contextvars import ContextVar
import sys

from .artifacts import immutable_save


_active_request = ContextVar("mounted_request", default=None)


def plan_source_readers():
    """Actual source boundaries, excluding primary revision and target verification."""
    from application_state.play import session_evidence
    from apps.live_control_server.services import build_related_pages, native_graph_reads, plan_source_turn
    from apps.live_control_server.services.rules_lookup_broker import prepare_plan_lookup
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source

    return (
        session_evidence.recent_session_evidence, session_evidence.read_session_evidence,
        build_related_pages.discover, build_related_pages.acquire_plan_page,
        build_related_pages.acquire_plan_pages_with_passages,
        plan_source_turn.prepare_source_and_graph, native_graph_reads.prepare_query,
        native_graph_reads.read_selected, native_graph_reads.read_authored_reference,
        native_corpus_source.prepare_native_source_context, native_corpus_source.capture_native_sources,
        native_corpus_source.read_authored_source, native_corpus_source.read_native_corpus_member,
        prepare_plan_lookup,
    )


@contextmanager
def capture_turn_inventory(directory, turn_id, *, readers=()):
    """Record Python entry points across threads, including aliases and resumptions.

    Deliberately include coincident activity. Filtering by a ContextVar would
    hide worker threads that did not inherit the caller's context. Never
    record arguments, paths, locals or source text. Native code and child
    processes need separate evidence.
    """
    monitoring = sys.monitoring
    events = monitoring.events
    kinds = (events.PY_START, events.PY_RESUME, events.PY_THROW)
    tool = 3  # CPython reserves 0, 1, 2 and 5 for other tools.
    calls = set()
    owners = {id(reader.__code__): reader.__code__ for reader in readers}
    request = object()
    attempts = []

    def record(code, offset, *ignored):
        record_entry(code, sys._getframe(1))

    def record_entry(code, frame):
        module = frame.f_globals.get("__name__")
        if isinstance(module, str):
            calls.add((module, code.co_qualname, code.co_firstlineno))

    def start(code, offset):
        record_entry(code, sys._getframe(1))
        if owners.get(id(code)) is code:
            attempts.append({"entry": [sys._getframe(1).f_globals["__name__"], code.co_qualname,
                                       code.co_firstlineno], "scoped": _active_request.get() is request})

    monitoring.use_tool_id(tool, "buddy-mounted-turn")
    try:
        for kind in kinds:
            monitoring.register_callback(tool, kind, start if owners and kind == events.PY_START else record)
        monitoring.set_events(tool, sum(kinds))
        token = _active_request.set(request)
        try:
            yield
        finally:
            _active_request.reset(token)
    finally:
        monitoring.set_events(tool, 0)
        for kind in kinds:
            monitoring.register_callback(tool, kind, None)
        monitoring.free_tool_id(tool)
    immutable_save(directory, "turn-inventory", {
        "schema": "dmb_python_turn_inventory_v1",
        "client_turn_id": turn_id,
        "entries": [list(row) for row in sorted(calls)],
        **({"source_starts": attempts} if owners else {}),
    })
