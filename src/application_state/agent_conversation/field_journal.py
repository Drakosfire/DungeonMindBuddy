"""Project private authored field edits and reverse the original committed operation."""
from uuid import uuid5

from psycopg.rows import tuple_row
from psycopg.types.json import Jsonb

from application_state.errors import ApplicationStateConflictError as Conflict
from .action_change import InverseReceipt, SavedPlayEdit, VerifiedChange
from application_state.combat_encounters.authored_field import CombatNote, NoteVersion
from . import combat_document_edit, play_document_edit
from .action_change import SavedCombatEdit
from .play_document_edit import PlayChange
from .combat_document_edit import CombatChange

CHANGES = (PlayChange, CombatChange)


def answer(address):
    if isinstance(address, CombatNote):
        return "Updated the participant notes."
    return ("Updated the scene notes." if address.field == "scene_note"
            else "Updated the closing reflections.")


def number(version):
    if isinstance(version, NoteVersion):
        return version.revision
    return getattr(version, version.counter)


def inverse(undo):
    address = undo.after.address
    if isinstance(address, CombatNote):
        return InverseReceipt(operation_id=uuid5(undo.turn_id, "undo:edit_document"),
                              receipt=f"combat:{address.encounter_id}:{address.participant_id}:{undo.after.revision}")
    return InverseReceipt(operation_id=uuid5(undo.turn_id, "undo:edit_document"),
                          receipt=f"play:{address.run_id}:{address.scene_id or address.field}:{number(undo.after)}")


def link(saved, undo):
    version = saved.after
    address = version.address
    if isinstance(address, CombatNote):
        return SavedCombatEdit(kind="combat_note", turn_id=saved.turn_id, encounter_id=address.encounter_id,
                               participant_id=address.participant_id, field="notes", revision=version.revision,
                               change=VerifiedChange(before=f"Participant notes · revision {saved.before.revision}",
                                                     after=f"Participant notes · revision {version.revision}",
                                                     undo=inverse(undo) if undo else None))
    label = "Scene notes" if address.scene_id else "Closing reflections"
    return SavedPlayEdit(kind="play_field", turn_id=saved.turn_id, run_id=address.run_id,
                         field=address.field, scene_id=address.scene_id, run_revision=version.run_revision,
                         review_revision=version.review_revision, change=VerifiedChange(
                             before=f"{label} · revision {number(saved.before)}",
                             after=f"{label} · revision {number(version)}",
                             undo=inverse(undo) if undo else None))


def verified_pair(world, conversation, turn, actor, payload, key, reversal):
    model = CombatChange if "encounter_id" in payload["after"]["address"] else PlayChange
    saved = model.model_validate(payload)
    if (saved.turn_id != turn or saved.inverse or saved.actor_key != actor
            or saved.conversation_id != conversation or saved.after.address.world_id != world):
        raise Conflict("Field receipt differs from its original instruction")
    if key is None:
        return saved, None
    undo = model.model_validate(reversal)
    if (key != inverse(undo).operation_id or not undo.inverse or undo.turn_id != turn
            or undo.actor_key != actor or undo.conversation_id != conversation
            or number(undo.before) < number(saved.after) or not undo.before.equivalent(saved.after)
            or not undo.after.equivalent(saved.before)):
        raise Conflict("Field reversal differs from its instruction")
    return saved, undo


def undo_edit(conn, saved, prior, principal, key):
    from . import document_journal as journal
    from .passage_action import _authorize

    address = saved.after.address
    world = address.world_id
    _authorize(principal, world, saved.actor_key)
    with conn.cursor(row_factory=tuple_row) as cursor:
        ids = [row[0] for row in cursor.execute("""
            SELECT s.turn_id FROM agent.passage_receipt s JOIN agent.turn t USING (turn_id)
            WHERE t.world_id=%s AND t.conversation_id=%s AND t.status='completed'
              AND NOT s.inverse AND s.payload#>'{after,address}'=%s
        """, (world, saved.conversation_id, Jsonb(address.model_dump(mode="json"))))]
    later = []
    for edit, reversal, reply in journal._records(conn, world, saved.conversation_id, turns=ids, include_fields=True):
        if number(edit.after) <= number(saved.after) or prior and number(edit.after) > number(prior.before):
            continue
        if reply != answer(address):
            raise Conflict("Unexpected intervening field answer")
        later.append(edit)
        if reversal:
            later.append(reversal)
    later.sort(key=lambda change: number(change.after))
    owner = combat_document_edit if isinstance(saved, CombatChange) else play_document_edit
    if prior:
        owner.prove_restored(saved, prior.before, later)
        return inverse(prior)
    restored = owner.reverse(conn, saved, later)
    _authorize(principal, world, saved.actor_key)
    journal._store(conn, restored, key)
    return inverse(restored)
