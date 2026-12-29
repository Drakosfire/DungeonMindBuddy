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


def prepare_world_search(adapter, pending):
    """Publish outstanding saves after the read grant and before fixing the Core head."""
    if adapter.request.world_question:
        prepare_page_search(getattr(adapter, "root", None), adapter.request, getattr(adapter, "native_principal", None),
                            getattr(adapter, "authorize_saved_context", None), pending)


def prepare_page_search(root, request, principal, authorize, pending):
    from .page_search_backfill import reconcile_page_search
    from .world_inventory import authorized_scope

    from application_state.agent_conversation.native_context import NativePlanSourcePendingV1
    plan_world = pending.managed_world_id if type(pending) is NativePlanSourcePendingV1 else None
    if (request.retry_of is not None
            or getattr(getattr(request, "conversation_baseline", None), "retry_discussion", None) is not None
            or getattr(request.graph_request, "revision_pin", None) is not None
            or not authorized_scope(request, principal, authorize, plan_world=plan_world)):
        return
    world = request.owner_scope.world_id
    if pending.managed_world_id != world:
        raise PermissionError("Pending search belongs to another World")
    # An incomplete sweep must not remove otherwise eligible sources. The
    # passage reader checks current Page membership and records missing coverage.
    reconcile_page_search(root, world_id=world, authorize_world=authorize)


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
