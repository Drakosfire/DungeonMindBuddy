"""Log-only timings for the existing hosted turn request."""

from contextlib import contextmanager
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
