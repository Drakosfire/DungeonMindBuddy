"""Warm process imports and the hosted admission session without model calls."""

import asyncio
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
    # Hosted startup loads Build. Plan and Play are also imported before selection.
    "apps.live_control_server.services.plan_jev_harness",
    "apps.live_control_server.services.play_jev_harness",
    "apps.live_control_server.services.conversation_graph_write",
)
_lock = Lock()
_log = logging.getLogger("uvicorn.error")


async def warm_hosted_worker(idle):
    try:
        await asyncio.to_thread(_load)
    except Exception as exc:
        _log.warning("buddy_sdk_warmup error_type=%s", type(exc).__name__)
    started = monotonic()
    try:
        await asyncio.to_thread(idle.warm_admission)
    except Exception as exc:
        _log.warning("buddy_admission_warmup error_type=%s", type(exc).__name__)
    else:
        _log.info("buddy_admission_warmup elapsed_ms=%.1f", (monotonic() - started) * 1000)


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
