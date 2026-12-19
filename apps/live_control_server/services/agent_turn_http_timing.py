"""Bounded host timings for Buddy's turn and conversation history requests."""

from contextlib import contextmanager, nullcontext
from contextvars import ContextVar
from dataclasses import dataclass, field
from time import monotonic
from uuid import uuid4

from application_state.storage_observation import observe_storage

HISTORY_REQUEST_HEADER = b"x-buddy-history-request"
PLAN_REVISION_REQUEST_HEADER = b"x-buddy-plan-revision-request"
CONTEXT_TRACE_REQUEST_HEADER = b"x-buddy-context-trace-request"


@dataclass(slots=True)
class AgentTurnHttpTiming:
    started_monotonic: float
    offsets_ms: dict[str, float] = field(default_factory=dict)
    trace_id: str | None = None
    storage: dict[str, dict] = field(default_factory=dict, kw_only=True)

    def mark(self, boundary: str, at: float | None = None) -> None:
        if boundary not in self.offsets_ms:
            timestamp = monotonic() if at is None else at
            self.offsets_ms[boundary] = round((timestamp - self.started_monotonic) * 1000, 1)

    @contextmanager
    def phase(self, boundary: str):
        self.mark(f"{boundary}_start")
        try:
            yield
        finally:
            self.mark(f"{boundary}_end")

    @contextmanager
    def measure_storage(self, boundary: str):
        with self.phase(boundary), observe_storage() as metrics:
            try:
                yield
            finally:
                if metrics is not None:
                    self.storage[boundary] = {
                        name: {"count": item.count, "failures": item.failures,
                               "elapsed_ms": round(item.elapsed_ns / 1_000_000, 1)}
                        for name, item in metrics.items()
                    }

    def log_record(self) -> dict:
        record = {"trace_id": self.trace_id, "offsets_ms": self.offsets_ms.copy(),
                  "request_start_monotonic_ms": round(self.started_monotonic * 1000, 1)}
        if self.storage:
            record["app_storage"] = self.storage.copy()
        return record


@dataclass(slots=True)
class AgentReadHttpTiming(AgentTurnHttpTiming):
    receipt_header: bytes = field(kw_only=True)
    log_key: str = field(kw_only=True)
    trace_id: str = field(default_factory=lambda: uuid4().hex)
    rows: int | None = None
    body_bytes: int = 0
    warmup: dict[str, str] = field(default_factory=dict)
    durable_turn_id: str | None = None

    def log_record(self) -> dict:
        record = {**AgentTurnHttpTiming.log_record(self), "rows": self.rows,
                  "body_bytes": self.body_bytes, "warmup": self.warmup, "app_storage": self.storage}
        if self.durable_turn_id is not None:
            record["durable_turn_id"] = self.durable_turn_id
        return record


# Only the owned turn worker binds this. A completed live turn can also
# project a saved receipt with a second trace before returning its response.
active_turn_http_timing: ContextVar[AgentTurnHttpTiming | None] = ContextVar(
    "active_turn_http_timing", default=None,
)


def trace_log_phase(trace_id: str | None, phase: str):
    timing = active_turn_http_timing.get()
    if timing is None:
        return nullcontext()
    prefix = "turn_trace" if trace_id == timing.trace_id else "receipt_trace"
    return timing.phase(f"{prefix}_{phase}")


def reply_projection_phase(boundary: str, *, app_storage: bool = False):
    """Use the turn POST clock for fixed response construction boundaries."""
    timing = active_turn_http_timing.get()
    if timing is None:
        return nullcontext()
    return timing.measure_storage(boundary) if app_storage else timing.phase(boundary)
