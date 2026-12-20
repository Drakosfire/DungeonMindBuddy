"""Select completed session records in the ordinary World evidence ballot."""
from typing import Literal
from uuid import UUID

from pydantic import Field

from .model_markdown import project_retained_source_markdown
from .native_play_source_settlement import NativePlaySourceSettledV1
from .native_statement_input import Strict
from .rules_authority_types import canonical_sha256
from .world_session_records import SessionRecord


PREFIX = "completed-session:"
DESCRIPTIONS = {
    "review": "Session notes and closing reflections. Check for what actually happened in play.",
    "preparation": "Combat rosters captured for this session. Preparation alone cannot establish participation.",
    "plan": "Original Adventure plan for this session. A plan alone cannot establish participation.",
}


class WorldSessionRead(Strict):
    kind: Literal["world_session_read_v1"] = "world_session_read_v1"
    event_id: UUID
    sequence: int = Field(strict=True, ge=0)
    selection_event_id: UUID
    handle: str
    # A changed or unavailable review consumes its offer without supplying evidence.
    record: SessionRecord | None


def catalog(events):
    return next((e.world_sessions for e in events if type(e) is NativePlaySourceSettledV1), None)


def choices(index):
    if index is None:
        return {}
    return {
        PREFIX + canonical_sha256([index.world_id, row.model_dump(mode="json"), kind]): (row, kind)
        for row in index.sessions for kind in DESCRIPTIONS
    }


def candidates(events):
    from .jev_retrieval_contract import RetrievalCandidate

    opened = {e.handle for e in events if type(e) is WorldSessionRead}
    return tuple(
        RetrievalCandidate(
            handle=handle,
            label=f"{project_retained_source_markdown(row.title) or 'Session'} · ended {row.ended_at.isoformat()}",
            kind=DESCRIPTIONS[kind],
        )
        for handle, (row, kind) in choices(catalog(events)).items() if handle not in opened
    )


def require_offer(events, parent):
    offered = tuple(row for row in parent.candidates if row.handle.startswith(PREFIX))
    if not offered:
        return
    eligible = {row.handle: row for row in candidates(events)}
    if any(eligible.get(row.handle) != row for row in offered):
        raise ValueError("Completed session choice differs from the admitted World inventory")


def require_selection(execution, event):
    from .native_retrieval import _current_selection_from_execution, NativeReadBatchConcludedV1

    prefix = execution.model_copy(update={"events": execution.events[:event.sequence]})
    selected = _current_selection_from_execution(prefix)
    index = catalog(prefix.events[:selected.sequence])
    choice = choices(index).get(event.handle)
    if (execution.policy.action.surface_id != "world" or choice is None
            or execution.policy.action.intent.world_id != index.world_id
            or selected.event_id != event.selection_event_id or selected.operation != "select_candidates"
            or event.handle not in selected.selected_handles
            or any(type(e) is NativeReadBatchConcludedV1
                   or type(e) is WorldSessionRead and e.handle == event.handle for e in prefix.events)):
        raise ValueError("Session read requires a current, unused World selection")
    if event.record is not None and (event.record.world_id != index.world_id
            or (event.record.session, event.record.source.kind) != choice):
        raise ValueError("Session read differs from the exact selected record")
    return index, choice


def materialize(execution, event, authorize):
    import logging
    import psycopg

    from application_state.errors import ApplicationStateError
    from .world_session_records import read_selected_record

    if event.record is not None or event.sequence != len(execution.events) or not callable(authorize):
        raise ValueError("Only the App owner may materialize a selected session")
    index, (pointer, kind) = require_selection(execution, event)
    def access(world_id):
        # An error checking account authority must not become an optional source miss.
        try:
            return authorize(world_id)
        except (ApplicationStateError, psycopg.Error, ValueError) as exc:
            raise PermissionError("World access could not be verified") from exc

    try:
        record = read_selected_record(world_id=index.world_id, catalog=index, pointer=pointer,
                                      kind=kind, authorize=access)
    except (ApplicationStateError, psycopg.Error, ValueError):
        logging.getLogger(__name__).warning("Selected World session record unavailable")
        return event
    return event.model_copy(update={"record": record})
