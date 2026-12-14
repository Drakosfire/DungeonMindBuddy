"""Offline review aid for one mounted request in an isolated capture process."""

from contextlib import contextmanager
import sys

from .artifacts import immutable_save


@contextmanager
def capture_turn_inventory(directory, turn_id):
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

    def record(code, offset, *ignored):
        module = sys._getframe(1).f_globals.get("__name__")
        if isinstance(module, str):
            calls.add((module, code.co_qualname, code.co_firstlineno))

    monitoring.use_tool_id(tool, "buddy-mounted-turn")
    try:
        for kind in kinds:
            monitoring.register_callback(tool, kind, record)
        monitoring.set_events(tool, sum(kinds))
        yield
    finally:
        monitoring.set_events(tool, 0)
        for kind in kinds:
            monitoring.register_callback(tool, kind, None)
        monitoring.free_tool_id(tool)
    immutable_save(directory, "turn-inventory", {
        "schema": "dmb_python_turn_inventory_v1",
        "client_turn_id": turn_id,
        "entries": [list(row) for row in sorted(calls)],
    })
