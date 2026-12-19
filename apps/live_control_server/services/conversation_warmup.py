"""Import shared SDK and runtime code after a surface opens, without constructing a client."""

from importlib import import_module
import logging
import sys
from threading import Lock
from time import monotonic

from fastapi import BackgroundTasks


_MODULES = (
    "generationengine.providers.typesafe_decision",
    "generationengine.providers.typesafe_dispatch",
    "openai.resources.responses",
    # These are imported together on the first Send, before runtime selection.
    "apps.live_control_server.services.build_jev_harness",
    "apps.live_control_server.services.plan_jev_harness",
    "apps.live_control_server.services.play_jev_harness",
    "apps.live_control_server.services.build_jev_runtime",
)
_lock = Lock()
_log = logging.getLogger("uvicorn.error")


def schedule(background_tasks: BackgroundTasks):
    if any(name not in sys.modules for name in _MODULES):
        background_tasks.add_task(_load)


def _load():
    if not _lock.acquire(blocking=False):
        return
    try:
        for name in _MODULES:
            if name in sys.modules:
                continue
            started = monotonic()
            try:
                import_module(name)
            except Exception as exc:
                _log.warning("buddy_sdk_import module=%s error_type=%s", name, type(exc).__name__)
            else:
                _log.info("buddy_sdk_import module=%s elapsed_ms=%.1f", name, (monotonic() - started) * 1000)
    finally:
        _lock.release()
