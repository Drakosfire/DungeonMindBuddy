"""Bind creative instructions to the selected Domain and an owner-only revision."""
from uuid import UUID
import json

from pydantic import BaseModel, ConfigDict

from application_state.content import repository
from application_state.errors import ApplicationStateConflictError
from .response_prompt import ResponsePrompt, SavedPreference


class DirectionPin(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    document_id: UUID
    revision_id: UUID


def creative(execution):
    from .domain_link import DomainLinkV1
    from .native_retrieval import NativeRetrievalAuthorizedV1
    if execution.policy.action.surface_id != "world":
        return False
    links = [event.domain_step for event in execution.events
             if isinstance(event, NativeRetrievalAuthorizedV1)
             and isinstance(event.domain_step, DomainLinkV1)]
    return len(links) == 1 and links[0].selected in ("imagine", "make", "decide", "change")


def preference(conn, world_id, *, pin=None, lock=False):
    """A resumed request must use its exact revision, never a newer draft."""
    from psycopg.rows import tuple_row
    with conn.cursor(row_factory=tuple_row) as cur:
        row = cur.execute("""
            SELECT work_object_id, current_revision_id, direction_enabled
            FROM content.work_object WHERE world_id=%s AND kind='creative_direction'
        """ + (" FOR SHARE" if lock else ""), (world_id,)).fetchone()
    if pin is not None and (row is None or row[0] != pin.document_id):
        raise ApplicationStateConflictError("Creative Direction is no longer available")
    if not row or (pin is None and not row[2]):
        return None
    revision = repository.get_work_revision(conn, pin.revision_id if pin else row[1])
    if not revision or revision.work_object_id != row[0] or revision.world_id != world_id:
        raise ApplicationStateConflictError("Creative Direction revision mismatch")
    if revision.markdown.strip():
        return SavedPreference(world_id, row[0], revision.work_revision_id, revision.markdown)
    return None


def bind(prompt, adapter, execution, resumed):
    from application_state.unit_of_work import checked_unit_of_work
    pin = getattr(resumed, "creative_direction", None)
    if resumed is not None and pin is None:
        return prompt, None
    authorize = getattr(adapter, "authorize_saved_context", None)
    if not callable(authorize) or not creative(execution):
        if pin:
            raise ApplicationStateConflictError("Creative Direction access changed")
        return prompt, None
    world = adapter.fence.turn.world_id
    if authorize(world) is not None:
        raise ApplicationStateConflictError("Creative Direction access changed")
    with checked_unit_of_work() as conn:
        direction = preference(conn, world, pin=pin)
    if not direction:
        if pin:
            raise ApplicationStateConflictError("Creative Direction is missing")
        return prompt, None
    return (prompt.with_creative_direction(world_id=world, direction=direction),
            DirectionPin(document_id=direction.document_id, revision_id=direction.revision_id))


def verify(conn, world, execution, pin, prepared, *, replay):
    if not creative(execution):
        raise ApplicationStateConflictError("Creative Direction on an unrelated writer")
    direction = preference(conn, world, pin=pin if replay else None, lock=True)
    if not direction or (pin.document_id, pin.revision_id) != (direction.document_id, direction.revision_id):
        raise ApplicationStateConflictError("Creative Direction changed before authorization")
    suffix = ResponsePrompt(()).with_creative_direction(world_id=world, direction=direction).instructions
    packet = json.loads(prepared)
    if packet.get("tools"):
        raise ApplicationStateConflictError("Creative Direction cannot guide tool selection")
    if not packet["instructions"].endswith("\n\n" + suffix):
        raise ApplicationStateConflictError("Creative Direction missing from prepared instructions")
