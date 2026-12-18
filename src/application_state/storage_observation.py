"""Bounded request-local counts at existing App storage boundaries."""

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from time import monotonic_ns

import psycopg

STORAGE_METRIC_NAMES = frozenset({
    "connection", "sql_select", "sql_mutation", "sql_other", "sql_batch",
    "commit", "rollback", "transaction_unconfirmed", "locked_load", "turn_decode_validation",
    "turn_admission_acknowledgement",
    "execution_validation", "write_readback", "source_materialization",
    "native_graph_event", "native_graph_access", "native_graph_handoff_view_check",
    "native_source_event", "native_source_access", "native_source_event_owner",
    "native_source_event_selection", "native_source_event_authority", "native_source_handoff_view_check",
    "native_batch_owner_binding", "native_batch_read_proof", "native_batch_rules_gate",
    "native_batch_access_scope", "native_batch_access",
    "native_completion_output_verification", "completion_binding_validation",
    "pending_completion_input_validation", "completion_locked_owner_validation",
    "completion_locked_proof_inputs", "completion_before_turn_write",
    "history_schema_readiness", "history_active_pointer", "history_message_fetch", "history_message_references",
    "history_retry_lineage", "history_message_projection",
    "history_pointer", "history_active_conversation", "history_full_turns",
    "history_source_names", "history_build_draft_metadata", "history_retry_context_projection",
    "context_trace_schema_readiness", "context_trace_execution_read", "context_trace_attempts_read",
    "context_trace_decode", "context_trace_replay_projection",
    "context_trace_observation_validation", "context_trace_append_schema_readiness",
    "context_trace_append_decode", "context_trace_append_validation", "context_trace_payload_projection",
    "native_writer_execution_binding", "native_writer_rules_load", "native_writer_rules_prepare",
    "native_writer_play_owner", "native_writer_packet_verification",
    "native_writer_rules_persist", "native_writer_turn_persist",
})

@dataclass
class StorageMetric:
    count: int = 0
    failures: int = 0
    elapsed_ns: int = 0


MAX_STORAGE_INTERVALS = 192


@dataclass
class StorageIntervals:
    count: int = 0
    rows: list[tuple[str, int, int, bool]] = field(default_factory=list)


@dataclass
class _StorageObservation:
    metrics: dict[str, StorageMetric]
    intervals: StorageIntervals | None


_active: ContextVar[_StorageObservation | None] = ContextVar("app_storage_observation", default=None)


@contextmanager
def observe_storage(*, intervals: StorageIntervals | None = None):
    """The outer operation owns its counts, including synchronous nested calls."""
    if _active.get() is not None:
        yield None
        return
    metrics = {}
    token = _active.set(_StorageObservation(metrics, intervals))
    try:
        yield metrics
    finally:
        _active.reset(token)


def _record(observation, name, started, *, failed=False):
    metrics = observation.metrics
    if (metric := metrics.get(name)) is None:
        metric = metrics[name] = StorageMetric()
    metric.count += 1
    metric.failures += failed
    ended = monotonic_ns()
    metric.elapsed_ns += ended - started
    if (intervals := observation.intervals) is not None and name in STORAGE_METRIC_NAMES:
        intervals.count += 1
        if len(intervals.rows) < MAX_STORAGE_INTERVALS:
            intervals.rows.append((name, started, ended, failed))


@contextmanager
def storage_phase(name):
    observation = _active.get()
    if observation is None:
        yield
        return
    started = monotonic_ns()
    try:
        yield
    except BaseException:
        _record(observation, name, started, failed=True)
        raise
    else:
        _record(observation, name, started)


class _ObservedCursor(psycopg.Cursor):
    def execute(self, *args, **kwargs):
        observation = _active.get()
        if observation is None:
            return super().execute(*args, **kwargs)
        started = monotonic_ns()
        try:
            result = super().execute(*args, **kwargs)
        except BaseException:
            _record(observation, "sql_other", started, failed=True)
            raise
        # The result tag is already available. Never read or store SQL or parameters.
        tag = (self.pgresult.command_status or b"").partition(b" ")[0] if self.pgresult is not None else b""
        name = "sql_select" if tag == b"SELECT" else (
            "sql_mutation" if tag in {b"INSERT", b"UPDATE", b"DELETE", b"MERGE"} else "sql_other")
        _record(observation, name, started)
        return result

    def executemany(self, *args, **kwargs):
        with storage_phase("sql_batch"):
            return super().executemany(*args, **kwargs)


class _ObservedConnection(psycopg.Connection):
    def _exec_command(self, command, *args, **kwargs):
        # psycopg's transaction context and explicit conn.commit() both use this
        # boundary. Savepoint releases are distinct commands from root commits.
        observation = _active.get()
        if observation is None or command not in (b"COMMIT", b"ROLLBACK"):
            return (yield from super()._exec_command(command, *args, **kwargs))
        started = monotonic_ns()
        try:
            result = yield from super()._exec_command(command, *args, **kwargs)
        except BaseException:
            _record(observation, "transaction_unconfirmed", started, failed=True)
            raise
        tag = result.command_status if result is not None else None
        name = {b"COMMIT": "commit", b"ROLLBACK": "rollback"}.get(tag, "transaction_unconfirmed")
        _record(observation, name, started)
        return result


def connect_with_observation(dsn, *, observe_later=False, **options):
    if not observe_later and _active.get() is None:
        return psycopg.connect(dsn, **options)
    with storage_phase("connection"):
        return _ObservedConnection.connect(dsn, cursor_factory=_ObservedCursor, **options)
