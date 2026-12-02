"""Log-only timings for the existing hosted turn request."""

from contextlib import contextmanager, nullcontext
from contextvars import ContextVar
from dataclasses import dataclass, field
from time import monotonic


@dataclass(slots=True)
class AgentTurnHttpTiming:
    started_monotonic: float
    offsets_ms: dict[str, float] = field(default_factory=dict)
    trace_id: str | None = None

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

    def log_record(self) -> dict:
        return {"trace_id": self.trace_id, "offsets_ms": self.offsets_ms.copy()}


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
