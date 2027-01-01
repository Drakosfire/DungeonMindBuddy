"""Publish committed Page and recap search work from the durable queue."""

import asyncio
from collections.abc import Callable
from dataclasses import dataclass
import logging
from pathlib import Path
from threading import Event

from application_state.ingest.document_search_work import pending_document_search_work, watch_document_search_work
from .. import config
from .document_search_publication import publish_pending_page
from .memory_watch import observe_memory
from .saved_recap_passages import publish_pending_recap


_LOG = logging.getLogger(__name__)


@dataclass(frozen=True)
class SearchProgress:
    acknowledged: int
    deferred: int
    pending: bool


def reconcile_page_search(
    root: Path, *, world_id: str, authorize_world: Callable[[str], None],
) -> SearchProgress:
    """One authorized World, before pinning Core. Pending is not a verified miss."""
    if not world_id:
        raise ValueError("A World is required")

    denied = None

    def check(selected):
        nonlocal denied
        if denied is not None:
            raise denied
        try:
            if selected != world_id or authorize_world(selected) is not None:
                raise PermissionError("Page search access denied")
        except Exception as exc:
            # An admission owner may translate a callback failure into status.
            denied = exc
            raise

    check(world_id)
    config.world_graph_authority_mode()
    acknowledged, deferred = _sweep(root, world_id, check, lambda: False)
    check(world_id)
    return SearchProgress(acknowledged, deferred, bool(pending_document_search_work(world_id=world_id, limit=1)))


def _sweep(root, world_id, authorize, stopped):
    """Finish a finite generation range even when concurrent saves keep arriving."""
    tail = pending_document_search_work(world_id=world_id, newest_first=True, limit=1)
    through = tail[0].generation if tail else 0
    cursor = acknowledged = deferred = 0
    while cursor < through and not stopped():
        batch = pending_document_search_work(
            world_id=world_id, after_generation=cursor, through_generation=through,
        )
        if not batch:
            break
        for work in batch:
            if stopped():
                return acknowledged, deferred
            cursor = work.generation
            is_recap = work.recap_session is not None or work.document_class == "recap"
            publish = publish_pending_recap if is_recap else publish_pending_page
            operation = "recap_search_publication" if is_recap else "page_search_publication"
            try:
                with observe_memory(operation, fields=lambda generation=work.generation: {"generation": generation}):
                    published = publish(root, work, authorize_world=authorize)
                if world_id is not None:
                    authorize(world_id)
                if published:
                    acknowledged += 1
                    continue
            except PermissionError:
                if world_id is not None:
                    raise
            except Exception as exc:
                if world_id is not None:
                    authorize(world_id)
                _LOG.warning("Page search generation %s deferred (%s)", cursor, type(exc).__name__)
            deferred += 1
    return acknowledged, deferred


async def reconcile_page_search_until_stopped(root: Path, stop: asyncio.Event, *, retry_seconds: float = 15):
    """The system worker acts only on pending, committed, non-guest saves."""
    cancelled = Event()

    def stopped():
        return stop.is_set() or cancelled.is_set()

    def check(_world):
        config.world_graph_authority_mode()
        if stopped():
            raise PermissionError("Stopping Page publication")

    loop = asyncio.get_running_loop()
    ready = asyncio.Event()

    def wake():
        try:
            loop.call_soon_threadsafe(ready.set)
        except RuntimeError:
            # Shutdown can race a save hint. Startup will sweep persisted work.
            pass

    with watch_document_search_work(wake):
        while not stop.is_set():
            # Clear before the sweep so a save during it triggers another round.
            ready.clear()
            try:
                check(None)
                await asyncio.to_thread(_sweep, root, None, check, stopped)
            except asyncio.CancelledError:
                cancelled.set()
                raise
            except config.WorldGraphAuthorityConfigurationError:
                _LOG.warning("Page search disabled by mounted authority configuration")
                return
            except Exception as exc:
                _LOG.warning("Page search queue unavailable (%s)", type(exc).__name__)
            await _wait_for_next_sweep(stop, ready, retry_seconds)


async def _wait_for_next_sweep(stop: asyncio.Event, ready: asyncio.Event, timeout: float) -> None:
    waiters = (asyncio.create_task(stop.wait()), asyncio.create_task(ready.wait()))
    try:
        await asyncio.wait(waiters, timeout=timeout, return_when=asyncio.FIRST_COMPLETED)
    finally:
        for waiter in waiters:
            waiter.cancel()
        await asyncio.gather(*waiters, return_exceptions=True)
