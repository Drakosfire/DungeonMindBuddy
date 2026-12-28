"""Publish committed Page work through the same owners on startup and on demand."""

import asyncio
from collections.abc import Callable
from dataclasses import dataclass
import logging
from pathlib import Path

from application_state.ingest.document_search_work import pending_document_search_work
from .. import config
from .document_search_publication import publish_pending_page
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

    def check(selected):
        if selected != world_id or authorize_world(selected) is not None:
            raise PermissionError("Page search access denied")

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
            publish = (publish_pending_recap if work.recap_session is not None or work.document_class == "recap"
                       else publish_pending_page)
            try:
                if publish(root, work, authorize_world=authorize):
                    acknowledged += 1
                    continue
            except PermissionError:
                if world_id is not None:
                    raise
            except Exception as exc:
                _LOG.warning("Page search generation %s deferred (%s)", cursor, type(exc).__name__)
            deferred += 1
    return acknowledged, deferred


async def reconcile_page_search_until_stopped(root: Path, stop: asyncio.Event, *, retry_seconds: float = 15):
    """The system worker acts only on pending, committed, non-guest saves."""
    def check(_world):
        config.world_graph_authority_mode()
        if stop.is_set():
            raise PermissionError("Stopping Page publication")

    while not stop.is_set():
        try:
            check(None)
            await asyncio.to_thread(_sweep, root, None, check, stop.is_set)
        except config.WorldGraphAuthorityConfigurationError:
            _LOG.warning("Page search disabled by mounted authority configuration")
            return
        except Exception as exc:
            _LOG.warning("Page search queue unavailable (%s)", type(exc).__name__)
        try:
            await asyncio.wait_for(stop.wait(), retry_seconds)
        except TimeoutError:
            continue
