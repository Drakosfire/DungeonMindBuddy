"""Host-only World inventory after Jev requests evidence."""
import logging

import psycopg

from application_state.agent_conversation.native_play_source_settlement import (
    WorldSessionCatalog, WorldSessionPointer, WorldSheetPointer,
)
from application_state.errors import ApplicationStateError, ApplicationStateUnavailableError
from apps.live_control_server.config import ArtifactDataRootError, artifact_data_root
from apps.live_control_server.integrations.dungeonmind_statblocks.errors import StatblockIntegrationError
from . import statblock_saved_revision as mechanics
from application_state.play import session_evidence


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


def _sheets(root, world_id, *, only_draft=None):
    try:
        return tuple(WorldSheetPointer(world_id=world_id, name=name, draft_id=draft, locator=locator)
                     for name, draft, locator in mechanics.iter_saved_mechanics(
                         artifact_data_root(default=root), world_id=world_id, optional_lookup=True, only_draft=only_draft,
                     ) if name.strip())
    except (ArtifactDataRootError, ApplicationStateError, OSError, ValueError, KeyError):
        logging.getLogger(__name__).warning("Saved World sheet inventory unavailable")
        return ()


def acquire_sheet(adapter, handle, selection):
    from uuid import uuid4
    from application_state.agent_conversation.world_statblock_selection import (
        WorldSheetRead, choices, require_selection,
    )
    from .agent_turn_service import _require_fresh_execution_append

    execution = adapter._broker_execution()
    sheet = choices(execution.events)[handle]
    event = WorldSheetRead(event_id=uuid4(), sequence=len(execution.events), sheet=sheet,
                           handle=handle, selection_event_id=selection.event_id, definition=None)
    require_selection(execution, event)
    authorize = adapter.authorize_saved_context
    if authorize(sheet.world_id) is not None:
        raise PermissionError("World sheet access changed")
    if sheet in _sheets(adapter.root, sheet.world_id, only_draft=str(sheet.draft_id)):
        if authorize(sheet.world_id) is not None:
            raise PermissionError("World sheet access changed")
        try:
            definition = mechanics.read_accepted_definition(sheet.locator)
        except (StatblockIntegrationError, ApplicationStateError, OSError, ValueError):
            logging.getLogger(__name__).warning("Selected World sheet unavailable")
        else:
            event = event.model_copy(update={"definition": definition})
    adapter.turn = _require_fresh_execution_append(adapter.fence.append(
        "record_world_sheet_read", "event", event, authorize=authorize))


def discover_world_catalogs(adapter):
    request = adapter.request
    authorize = getattr(adapter, "authorize_saved_context", None)
    if not request.world_question or not callable(authorize):
        return (), None, ()
    world_id = request.owner_scope.world_id
    if authorize(world_id) is not None:
        return (), None, ()
    # The first slot is retained for historical settlements. Fresh Page
    # navigation comes exclusively from the pinned Core source context.
    return (), _completed_sessions(world_id), _sheets(adapter.root, world_id)
