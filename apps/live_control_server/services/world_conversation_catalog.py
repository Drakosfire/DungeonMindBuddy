"""Host-only World inventory after Jev requests evidence."""
import logging

import psycopg

from application_state.agent_conversation.native_play_source_settlement import (
    WorldSessionCatalog, WorldSessionPointer,
)
from application_state.errors import ApplicationStateUnavailableError
from application_state.play import session_evidence
from .build_related_pages import discover_world_pages


def _completed_sessions(world_id):
    try:
        index = session_evidence.recent_session_evidence_index(world_id=world_id, optional_lookup=True)
        if index["world_id"] != world_id:
            raise ValueError("Unexpected session index World")
        return WorldSessionCatalog(
            world_id=world_id,
            sessions=tuple(
                WorldSessionPointer(
                    run_id=row["run_id"], review_revision=row["review_revision"],
                    title=row["title"], ended_at=row["ended_at"], source_count=row["source_count"],
                )
                for row in index["sessions"]
            ),
        )
    except (ApplicationStateUnavailableError, psycopg.Error, KeyError, TypeError, ValueError):
        logging.getLogger(__name__).warning("Completed World session inventory unavailable")
        return None


def discover_world_catalogs(adapter):
    request = adapter.request
    authorize = getattr(adapter, "authorize_saved_context", None)
    if not request.world_question or not callable(authorize):
        return (), None
    world_id = request.owner_scope.world_id
    if authorize(world_id) is not None:
        return (), None
    return discover_world_pages(request), _completed_sessions(world_id)
