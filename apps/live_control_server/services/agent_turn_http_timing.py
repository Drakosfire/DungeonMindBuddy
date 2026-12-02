"""Log-only timings for the existing hosted turn request."""

from contextlib import contextmanager
from dataclasses import dataclass, field
from time import monotonic


@dataclass(slots=True)
class AgentTurnHttpTiming:
    started_monotonic: float
    offsets_ms: dict[str, float] = field(default_factory=dict)
    trace_binding: tuple[str, float] | None = None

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

    def bind_trace(self, trace_id: str, started_monotonic: float) -> None:
        # The streaming worker may bind after the HTTP observer disconnects.
        self.trace_binding = (trace_id, started_monotonic)

    def log_record(self) -> dict:
        binding = self.trace_binding
        offsets = self.offsets_ms.copy()
        trace_id = None
        if binding is not None:
            trace_id, started_monotonic = binding
            offsets["turn_trace_start"] = round((started_monotonic - self.started_monotonic) * 1000, 1)
        return {"trace_id": trace_id, "offsets_ms": offsets}
