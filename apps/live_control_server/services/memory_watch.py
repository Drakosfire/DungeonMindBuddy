"""Bounded process memory evidence for failures that can kill Buddy before a request logs."""
from collections import deque
from collections.abc import Callable
from contextlib import contextmanager, nullcontext
from dataclasses import dataclass
import json
import logging
import os
import sys
from threading import Event, Lock, Thread, get_ident
from time import monotonic
from typing import TypeVar

_LOG = logging.getLogger("uvicorn.error")
_MIB = 1024 * 1024
_PAGE_SIZE = os.sysconf("SC_PAGE_SIZE") if sys.platform == "linux" else 4096
_PRESSURE_BYTES = 1536 * _MIB
_JUMP_BYTES = 128 * _MIB
_REPEAT_SECONDS = 15
_MAX_ACTIVE = 128
_MAX_RECENT = 32
_MAX_REPORTED = 16
_CODE_PREFIXES = ("apps.", "application_state.", "dungeonmind.", "worldkeeper.")
_OPERATING_METHODS = frozenset({"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"})
Metadata = dict[str, int | str | None]


def _resident_bytes() -> int | None:
    try:
        with open("/proc/self/statm", encoding="ascii") as statm:
            return int(statm.read(128).split()[1]) * _PAGE_SIZE
    except (OSError, ValueError, IndexError):
        return None


def request_memory_fields(scope, timing) -> Metadata:
    """Use the registered route template, even while a request is still active."""
    method = scope.get("method")
    known_route = scope.get("state", {}).get("hosted_memory_route", "<unmatched>")
    return {
        "method": method if method in _OPERATING_METHODS else "other",
        "route": getattr(scope.get("route"), "path", known_route),
        "trace_id": timing.trace_id if timing is not None else None,
    }


@dataclass(slots=True)
class _Operation:
    name: str
    started: float
    thread: int
    fields: Callable[[], Metadata] | None

    def record(self, now: float) -> Metadata:
        try:
            metadata = self.fields() if self.fields is not None else {}
        except Exception:
            metadata = {}
        return {
            "operation": self.name,
            "thread": self.thread,
            "elapsed_ms": round((now - self.started) * 1000),
            **{key: value for key, value in metadata.items() if value is not None},
        }


def _code_stacks(active_threads: set[int]) -> list[dict]:
    """Capture code locations only. Never format frames, source lines or locals."""
    own_thread = get_ident()
    stacks = []
    frames = sys._current_frames()
    for ident, frame in frames.items():
        if ident == own_thread:
            continue
        locations = []
        has_product_code = False
        for depth in range(32):
            if frame is None:
                break
            module = str(frame.f_globals.get("__name__", ""))
            owned = module.startswith(_CODE_PREFIXES)
            has_product_code |= owned
            if depth < 4 or owned:
                locations.append(f"{module[:100]}.{frame.f_code.co_name[:70]}:{frame.f_lineno}")
            if len(locations) == 12:
                break
            frame = frame.f_back
        if has_product_code or ident in active_threads:
            stacks.append({"thread": ident, "frames": locations})
    stacks.sort(key=lambda item: item["thread"] not in active_threads)
    return stacks[:8]


class _MemoryWatch:
    def __init__(self) -> None:
        self._lock = Lock()
        self._active: dict[int, _Operation] = {}
        self._recent: deque[tuple[float, Metadata]] = deque(maxlen=_MAX_RECENT)
        self._stop = Event()
        self._thread = Thread(target=self._run, name="buddy-memory-watch", daemon=True)
        self._previous: int | None = None
        self._last_report: tuple[float, int] | None = None

    def _log(self, event: str, rss: int, **fields) -> None:
        record = {
            "event": event,
            "pid": os.getpid(),
            "rss_mib": round(rss / _MIB, 1),
            "monotonic_ms": round(monotonic() * 1000),
            **fields,
        }
        log = _LOG.info if event == "armed" else _LOG.warning
        log("buddy_memory %s", json.dumps(record, separators=(",", ":")))

    def start(self) -> bool:
        rss = _resident_bytes()
        if rss is None:
            return False
        self._previous = rss
        try:
            self._thread.start()
        except RuntimeError:
            _LOG.warning("buddy_memory sampler thread unavailable")
            return False
        self._log("armed", rss)
        return True

    def stop(self) -> None:
        self._stop.set()
        if self._thread.is_alive():
            self._thread.join(timeout=0.2)

    @contextmanager
    def operation(self, name: str, fields: Callable[[], Metadata] | None):
        operation = _Operation(name, monotonic(), get_ident(), fields)
        token = id(operation)
        with self._lock:
            tracked = len(self._active) < _MAX_ACTIVE
            if tracked:
                self._active[token] = operation
        try:
            yield
        finally:
            if tracked:
                now = monotonic()
                result = operation.record(now)
                with self._lock:
                    self._active.pop(token)
                    self._recent.append((now, result))

    def _run(self) -> None:
        while not self._stop.wait(1):
            try:
                self.sample()
            except Exception as error:
                _LOG.warning("buddy_memory sample failed (%s)", type(error).__name__)
                return

    def sample(self) -> None:
        rss = _resident_bytes()
        if rss is None:
            return
        previous, self._previous = self._previous, rss
        increase = rss - previous if previous is not None else 0
        now = monotonic()
        last = self._last_report
        pressure = rss >= _PRESSURE_BYTES
        if not pressure:
            self._last_report = None
        if increase < _JUMP_BYTES and not (
            pressure and (last is None or rss - last[1] >= _JUMP_BYTES or now - last[0] >= _REPEAT_SECONDS)
        ):
            return
        self._last_report = (now, rss) if pressure else None
        with self._lock:
            active = list(self._active.values())
            recent = list(self._recent)
        now = monotonic()
        half = _MAX_REPORTED // 2
        reported = active[:half] + active[half:][-half:]
        self._log(
            "pressure" if pressure else "jump", rss, delta_mib=round(increase / _MIB, 1),
            active_count=len(active),
            active=[item.record(now) for item in reported],
            recent=[{**item, "ended_ago_ms": round((now - ended) * 1000)}
                    for ended, item in recent[-_MAX_REPORTED:] if now - ended <= _REPEAT_SECONDS],
            stacks=_code_stacks({item.thread for item in active}),
        )


_watch: _MemoryWatch | None = None


@contextmanager
def watch_process_memory():
    global _watch
    monitor = _MemoryWatch()
    _watch = monitor if monitor.start() else None
    try:
        yield
    finally:
        _watch = None
        monitor.stop()


def observe_memory(name: str, *, fields: Callable[[], Metadata] | None = None):
    monitor = _watch
    return monitor.operation(name, fields) if monitor is not None else nullcontext()


T = TypeVar("T")


def run_memory_operation(name: str, execute: Callable[..., T], *args, fields: Callable[[], Metadata] | None = None) -> T:
    """Keep thread-pool work observable until the worker itself returns."""
    with observe_memory(name, fields=fields):
        return execute(*args)
