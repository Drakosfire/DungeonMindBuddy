"""Publish committed Page and recap search work from the durable queue."""

import asyncio
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import partial
import logging
from pathlib import Path
from threading import Event, Lock
from time import monotonic

from application_state.ingest.document_search_work import (
    DocumentSearchWork, SavedDocument, pending_document_search_work, watch_document_search_work,
)
from application_state.world_catalog.service import reuse_world_read_connection
from .. import config
from .document_search_publication import publish_pending_page
from .memory_watch import observe_memory
from .native_recap_source_admission import RetainedRecapBindingMismatch
from .saved_recap_passages import publish_pending_recap, stale_recap_bindings


_LOG = logging.getLogger(__name__)
_MAX_RETRY_SECONDS = 600
_MAX_RETRY_ENTRIES = 1024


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


def _publish(root, world_id, authorize, work):
    is_recap = work.recap_session is not None or work.document_class == "recap"
    publish = publish_pending_recap if is_recap else publish_pending_page
    operation = "recap_search_publication" if is_recap else "page_search_publication"
    try:
        # Each binding check still runs at current committed state. Share
        # only the idle catalog connection for this publication attempt.
        with (
            reuse_world_read_connection(),
            observe_memory(operation, fields=lambda: {"generation": work.generation}),
        ):
            published = publish(root, work, authorize_world=authorize)
        if world_id is not None:
            authorize(world_id)
        return published
    except PermissionError:
        if world_id is not None:
            raise
    except Exception as exc:
        if world_id is not None:
            authorize(world_id)
        _LOG.warning("Page search generation %s deferred (%s)", work.generation, type(exc).__name__)
        if world_id is None and isinstance(exc, RetainedRecapBindingMismatch) and work.binding_recheck:
            raise
    return False


@dataclass(frozen=True, slots=True)
class _Retry:
    work: DocumentSearchWork
    delay: float
    after: float


@dataclass(slots=True)
class _BackgroundPublisher:
    """Space out retries of previously indexed work after a binding change."""

    root: Path
    authorize: Callable[[str], None]
    retry_seconds: float
    deferred: OrderedDict[int, _Retry] = field(default_factory=OrderedDict, init=False)

    def _defer(self, work: DocumentSearchWork, delay: float) -> None:
        self.deferred[work.generation] = _Retry(work, delay, monotonic() + delay)
        self.deferred.move_to_end(work.generation)
        if len(self.deferred) > _MAX_RETRY_ENTRIES:
            self.deferred.popitem(last=False)

    def prepare_batch(self, work_items: list[DocumentSearchWork]) -> None:
        due = []
        now = monotonic()
        for work in work_items:
            if not work.binding_recheck or not work.recap_session or not work.recap_campaign_id:
                continue
            previous = self.deferred.get(work.generation)
            if previous is None or previous.work != work or now >= previous.after:
                due.append(work)
        if not due:
            return
        try:
            for work in due:
                self.authorize(work.world_id)
            stale = stale_recap_bindings(due)
        except Exception as exc:
            # The ordinary per-item path owns error handling and publication.
            _LOG.info("Recap binding batch check unavailable (%s)", type(exc).__name__)
            return
        for work in stale:
            self._defer(work, max(self.retry_seconds, _MAX_RETRY_SECONDS))
        if stale:
            _LOG.info("Deferred %d previously indexed recap bindings in batch", len(stale))

    def __call__(self, work: DocumentSearchWork) -> bool:
        generation = work.generation
        if not work.binding_recheck:
            self.deferred.pop(generation, None)
            return _publish(self.root, None, self.authorize, work)
        previous = self.deferred.get(generation)
        if previous is not None and previous.work != work:
            self.deferred.pop(generation, None)
            previous = None
        if previous is not None and monotonic() < previous.after:
            return False
        max_delay = max(self.retry_seconds, _MAX_RETRY_SECONDS)
        try:
            published = _publish(self.root, None, self.authorize, work)
        except RetainedRecapBindingMismatch:
            delay = max_delay
        else:
            if published:
                self.deferred.pop(generation, None)
                return True
            delay = self.retry_seconds if previous is None else min(2 * previous.delay, max_delay)
        self._defer(work, delay)
        return False


def _sweep(root, world_id, authorize, stopped, before_work=None, publish_work=None, prepare_batch=None):
    """Finish a finite recovery range, allowing committed saves between old jobs."""
    if publish_work is None:
        publish_work = partial(_publish, root, world_id, authorize)
    attempted = {}
    if before_work is not None:
        before_work(attempted)
    tail = pending_document_search_work(world_id=world_id, newest_first=True, limit=1)
    through = tail[0].generation if tail else 0
    cursor = acknowledged = deferred = 0
    while cursor < through and not stopped():
        batch = pending_document_search_work(
            world_id=world_id, after_generation=cursor, through_generation=through,
        )
        if not batch:
            break
        if prepare_batch is not None and not stopped():
            prepare_batch(batch)
        for work in batch:
            if before_work is not None:
                before_work(attempted)
            if stopped():
                return acknowledged, deferred
            cursor = work.generation
            if attempted.get(cursor) == work:
                continue
            attempted[cursor] = work
            if publish_work(work):
                acknowledged += 1
            else:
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

    hints: dict[SavedDocument, None] = {}
    hint_lock = Lock()
    publish_background = _BackgroundPublisher(root, check, retry_seconds)

    def wake(saved: SavedDocument):
        with hint_lock:
            if saved not in hints and len(hints) == 256:
                # The periodic recovery pass still owns every persisted save.
                hints.pop(next(iter(hints)))
            hints[saved] = None
        try:
            loop.call_soon_threadsafe(ready.set)
        except RuntimeError:
            # Shutdown can race a save hint. Startup will sweep persisted work.
            pass

    def publish_hints(attempted):
        with hint_lock:
            saved_documents = tuple(hints)
            hints.clear()
        for saved in saved_documents:
            if stopped():
                return
            pending = pending_document_search_work(world_id=saved.world_id, source_id=saved.source_id, limit=1)
            if pending:
                work = pending[0]
                if attempted.get(work.generation) != work:
                    attempted[work.generation] = work
                    publish_background(work)

    next_recovery = 0.0
    with watch_document_search_work(wake):
        while not stop.is_set():
            ready.clear()
            try:
                check(None)
                if loop.time() >= next_recovery:
                    try:
                        await asyncio.to_thread(
                            _sweep, root, None, check, stopped, publish_hints, publish_background,
                            publish_background.prepare_batch,
                        )
                    finally:
                        next_recovery = loop.time() + retry_seconds
                else:
                    await asyncio.to_thread(publish_hints, {})
            except asyncio.CancelledError:
                cancelled.set()
                raise
            except config.WorldGraphAuthorityConfigurationError:
                _LOG.warning("Page search disabled by mounted authority configuration")
                return
            except Exception as exc:
                _LOG.warning("Page search queue unavailable (%s)", type(exc).__name__)
                next_recovery = loop.time() + retry_seconds
            await _wait_for_next_sweep(stop, ready, max(0, next_recovery - loop.time()))


async def _wait_for_next_sweep(stop: asyncio.Event, ready: asyncio.Event, timeout: float) -> None:
    waiters = (asyncio.create_task(stop.wait()), asyncio.create_task(ready.wait()))
    try:
        await asyncio.wait(waiters, timeout=timeout, return_when=asyncio.FIRST_COMPLETED)
    finally:
        for waiter in waiters:
            waiter.cancel()
        await asyncio.gather(*waiters, return_exceptions=True)
