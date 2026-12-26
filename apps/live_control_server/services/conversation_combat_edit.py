"""Resolve typed prepared roster coordinates without sending the roster to the writer."""
from pydantic import BaseModel, ConfigDict

from application_state.agent_conversation import document_journal, field_command, field_journal
from application_state.agent_conversation.revision_destination import mentioned_pages
from application_state.combat_encounters import repository
from application_state.combat_encounters.authored_field import CombatNote
from application_state.unit_of_work import checked_unit_of_work
from . import conversation_passage as owner

ASK = "Which prepared encounter and participant should I update? Please give both names."
INSTRUCTIONS = (
    " For a participant notes edit choose combat_note and copy encounter and participant names "
    "from the GM's request or earlier GM messages. Use previous_combat only to correct the last "
    "participant note edit. For all other destinations set encounter and participant to null. "
    "Never use names from proposed note content as targets. Use unclear for missing names, "
    "a running encounter or changes to mechanics, conditions, effects or turn order."
)


class Destination(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    destination: str
    encounter: str | None
    participant: str | None


def verified_label(items, label, get, turn, exchanges):
    """Verify a typed name against whole literal evidence, excluding nested matches."""
    if not label or not label.strip():
        return None
    labels = {i: get(item) for i, item in enumerate(items)}
    matches = [i for i, value in labels.items() if value.strip().casefold() == label.strip().casefold()]
    if len(matches) != 1:
        return None
    index = matches[0]
    for request in [turn.user_text, *(pair["earlier_request"] for pair in reversed(exchanges))]:
        present = mentioned_pages(request, labels)
        if present:
            return items[index] if index in present else None
        if label.strip().casefold() in request.casefold():
            # A partial mention cannot borrow a whole match from older dialogue.
            return None
    return None


def options(conn, turn, actor, observed, exchanges, surface):
    inventory = repository.list_encounter_picker(conn, world_id=turn.world_id)
    previous = previous_offered(conn, turn, actor, observed, exchanges)
    # Skip the extra destination call when no named argument can validate.
    # On Combat retain clarification for missing or unavailable targets.
    requests = [turn.user_text, *(pair["earlier_request"] for pair in exchanges)]
    available = (previous or (surface.surface_id == "workspace" and surface.instance_id == "admission-combat")
                 or any(row.draft.title.strip().casefold() in msg.casefold() for row in inventory for msg in requests))
    return inventory, previous, available


def previous_offered(conn, turn, actor, observed, exchanges):
    if not observed or not exchanges:
        return False
    record = next(document_journal._records(conn, turn.world_id, turn.conversation_id, turns=[observed],
                                            include_fields=True, include_drafts=True), None)
    return bool(record and isinstance(record[0], field_journal.CombatChange) and not record[1]
                and record[0].actor_key == actor and record[2] == exchanges[-1]["earlier_reply"])


def named(conn, turn, inventory, target, exchanges):
    pin = verified_label(inventory, target.encounter, lambda item: item.draft.title, turn, exchanges)
    if pin is None:
        return None
    record = repository.get_encounter(conn, encounter_id=pin.encounter_id, world_id=turn.world_id)
    if not record or record.revision != pin.revision:
        return None
    row = verified_label(record.draft.entities, target.participant, lambda item: item.name, turn, exchanges)
    if row is None:
        return None
    address = CombatNote(world_id=turn.world_id, encounter_id=pin.encounter_id,
                         participant_id=row.id, field="notes")
    version, text = address.read(conn)
    if version.revision != pin.revision:
        return None
    return version, text


async def prepare(adapter, turn, actor, observed, context, action, selected, inventory, target):
    from .conversation_play_edit import write_field
    owner._authorize(adapter, turn.world_id)
    followup = target.destination == "previous_combat"
    with checked_unit_of_work() as conn:
        if followup:
            version = field_command.previous(conn, turn, actor, observed, combat=True)
            current, text = version.address.read(conn)
            if current != version:
                return "The roster changed since my last edit. Which participant should I update now?", None
        else:
            result = named(conn, turn, inventory, target, context["completed_exchanges"])
            if result is None:
                return ASK, None
            version, text = result
    return await write_field(adapter, turn, observed, context, action, selected, version, text,
                             followup=followup, combat=True)
