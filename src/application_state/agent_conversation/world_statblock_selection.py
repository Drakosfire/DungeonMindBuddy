"""Host-only World sheet identities, Jev choices and verified discussion reads."""
from typing import Literal
from uuid import UUID

from pydantic import Field, JsonValue

from .native_play_source_settlement import NativePlaySourceSettledV1, WorldSheetPointer
from .native_statement_input import Strict
from .rules_authority_types import canonical_sha256

PREFIX = "world-sheet:"


class WorldSheetRead(Strict):
    kind: Literal["world_sheet_read_v1"] = "world_sheet_read_v1"
    event_id: UUID
    sequence: int = Field(strict=True, ge=0)
    selection_event_id: UUID
    handle: str
    sheet: WorldSheetPointer
    definition: dict[str, JsonValue] | None


def choices(events):
    entries = next((e.world_sheets for e in events if type(e) is NativePlaySourceSettledV1), ())
    return {PREFIX + canonical_sha256(row.model_dump(mode="json")): row for row in entries}


def candidates(events):
    from .jev_retrieval_contract import RetrievalCandidate

    attempted = {e.handle for e in events if type(e) is WorldSheetRead}
    return tuple(
        RetrievalCandidate(handle=handle, label=row.name,
                           kind="Saved statblock. Select for creature mechanics, not session participation.")
        for handle, row in choices(events).items() if handle not in attempted
    )


def examined(events):
    from .jev_retrieval_contract import RetrievalCandidate

    return tuple(
        RetrievalCandidate(handle=e.handle, label=e.sheet.name,
            kind=("Saved statblock: exact creature mechanics acquired for this answer"
                  if e.definition is not None else "Saved statblock: unavailable for this answer"))
        for e in events if type(e) is WorldSheetRead
    )


def require_offer(events, parent):
    reviewed = tuple(row for row in parent.examined_candidates if row.handle.startswith(PREFIX))
    if reviewed != examined(events):
        raise ValueError("Examined sheets differ from the World reads")
    offered = [row for row in parent.candidates if row.handle.startswith(PREFIX)]
    if offered:
        eligible = {row.handle: row for row in candidates(events)}
        if any(eligible.get(row.handle) != row for row in offered):
            raise ValueError("Sheet choice differs from the authorized World catalog")


def require_selection(execution, event):
    from .native_retrieval import NativeReadBatchConcludedV1, _current_selection_from_execution

    prefix = execution.model_copy(update={"events": execution.events[:event.sequence]})
    selected = _current_selection_from_execution(prefix)
    action = execution.policy.action
    if (action.surface_id != "world" or action.intent.world_id != event.sheet.world_id
            or choices(prefix.events[:selected.sequence]).get(event.handle) != event.sheet
            or selected.event_id != event.selection_event_id or selected.operation != "select_candidates"
            or event.handle not in selected.selected_handles
            or any(type(e) is NativeReadBatchConcludedV1
                   or type(e) is WorldSheetRead and e.handle == event.handle for e in prefix.events)):
        raise ValueError("Sheet read requires a current unused World selection")
    if event.definition is not None:
        from apps.live_control_server.integrations.dungeonmind_statblocks.definition_digest import (
            source_definition_digest_from_body,
        )
        if (source_definition_digest_from_body(event.definition) != event.sheet.locator.definition_digest
                or not isinstance(event.definition.get("identity"), dict)
                or event.definition["identity"].get("name") != event.sheet.name):
            raise ValueError("Sheet content differs from the selected revision")


def references(execution):
    return [
        dict(name=e.sheet.name, world_id=e.sheet.world_id,
             draft_id=str(e.sheet.draft_id), revision_id=e.sheet.locator.revision_id)
        for e in execution.events if type(e) is WorldSheetRead and e.definition is not None
    ]


def writer_records(execution):
    from .build_saved_statblock import MECHANICS_FIELDS

    return [
        {"name": e.sheet.name, "status": "unavailable"} if e.definition is None
        else {"mechanics": {key: e.definition[key] for key in MECHANICS_FIELDS if key in e.definition}}
        for e in execution.events if type(e) is WorldSheetRead
    ]
