"""Bounded request-local counts at existing App storage boundaries."""

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from time import monotonic_ns

import psycopg

STORAGE_METRIC_NAMES = frozenset({
    "connection", "sql_select", "sql_mutation", "sql_other", "sql_batch",
    "commit", "rollback", "transaction_unconfirmed", "locked_load", "turn_decode_validation",
    "execution_validation", "write_readback", "source_materialization",
    "native_graph_event", "native_graph_access",
    "native_source_event", "native_source_access", "native_source_event_owner",
    "native_source_event_selection", "native_source_event_authority",
    "native_completion_output_verification", "completion_binding_validation",
    "pending_completion_input_validation", "completion_locked_owner_validation",
    "completion_locked_proof_inputs", "completion_before_turn_write",
    "history_schema_readiness", "history_active_pointer", "history_message_fetch", "history_message_references",
    "history_retry_lineage", "history_message_projection",
    "history_pointer", "history_active_conversation", "history_full_turns",
    "history_source_names", "history_build_draft_metadata", "history_retry_context_projection",
})

@dataclass
class StorageMetric:
    count: int = 0
    failures: int = 0
    elapsed_ns: int = 0


_active: ContextVar[dict[str, StorageMetric] | None] = ContextVar("app_storage_observation", default=None)


@contextmanager
def observe_storage():
    """The outer operation owns its counts, including synchronous nested calls."""
    if _active.get() is not None:
        yield None
        return
    metrics = {}
    token = _active.set(metrics)
    try:
        yield metrics
    finally:
        _active.reset(token)


def _record(metrics, name, started, *, failed=False):
    if (metric := metrics.get(name)) is None:
        metric = metrics[name] = StorageMetric()
    metric.count += 1
    metric.failures += failed
    metric.elapsed_ns += monotonic_ns() - started


@contextmanager
def storage_phase(name):
    metrics = _active.get()
    if metrics is None:
        yield
        return
    started = monotonic_ns()
    try:
        yield
    except BaseException:
        _record(metrics, name, started, failed=True)
        raise
    else:
        _record(metrics, name, started)


class _ObservedCursor(psycopg.Cursor):
    def execute(self, *args, **kwargs):
        metrics = _active.get()
        if metrics is None:
            return super().execute(*args, **kwargs)
        started = monotonic_ns()
        try:
            result = super().execute(*args, **kwargs)
        except BaseException:
            _record(metrics, "sql_other", started, failed=True)
            raise
        # The result tag is already available. Never read or store SQL or parameters.
        tag = (self.pgresult.command_status or b"").partition(b" ")[0] if self.pgresult is not None else b""
        name = "sql_select" if tag == b"SELECT" else (
            "sql_mutation" if tag in {b"INSERT", b"UPDATE", b"DELETE", b"MERGE"} else "sql_other")
        _record(metrics, name, started)
        return result

    def executemany(self, *args, **kwargs):
        with storage_phase("sql_batch"):
            return super().executemany(*args, **kwargs)


class _ObservedConnection(psycopg.Connection):
    def _exec_command(self, command, *args, **kwargs):
        # psycopg's transaction context and explicit conn.commit() both use this
        # boundary. Savepoint releases are distinct commands from root commits.
        metrics = _active.get()
        if metrics is None or command not in (b"COMMIT", b"ROLLBACK"):
            return (yield from super()._exec_command(command, *args, **kwargs))
        started = monotonic_ns()
        try:
            result = yield from super()._exec_command(command, *args, **kwargs)
        except BaseException:
            _record(metrics, "transaction_unconfirmed", started, failed=True)
            raise
        tag = result.command_status if result is not None else None
        name = {b"COMMIT": "commit", b"ROLLBACK": "rollback"}.get(tag, "transaction_unconfirmed")
        _record(metrics, name, started)
        return result


def connect_with_observation(dsn, **options):
    if _active.get() is None:
        return psycopg.connect(dsn, **options)
    with storage_phase("connection"):
        return _ObservedConnection.connect(dsn, cursor_factory=_ObservedCursor, **options)
