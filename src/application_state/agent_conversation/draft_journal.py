"""Numbered draft receipts under the existing edit_document capability."""
from uuid import uuid5

from psycopg.rows import tuple_row
from psycopg.types.json import Jsonb

from application_state.errors import ApplicationStateConflictError as Conflict
from .action_change import SavedDraftEdit, VerifiedChange, InverseReceipt
from .draft_document_edit import DraftChange, prove_restored


def answer(saved):
    return f"Updated chat draft {saved.after.address.draft_number}."


def inverse(change):
    version = change.after
    address = version.address
    return InverseReceipt(operation_id=uuid5(change.turn_id, "undo:edit_document"),
                          receipt=f"draft:{address.turn_id}:{address.draft_number}:{version.revision}")


def link(saved, undo):
    address = saved.after.address
    prefix = f"Draft {address.draft_number} · revision "
    return SavedDraftEdit(kind="chat_draft", turn_id=saved.turn_id, producer_turn_id=address.turn_id,
                          draft_number=address.draft_number, revision=saved.after.revision,
                          change=VerifiedChange(before=prefix + str(saved.before.revision),
                                                after=prefix + str(saved.after.revision),
                                                undo=inverse(undo) if undo else None))


def verified_pair(conn, world, conversation, turn, actor, payload, key, reversal):
    saved = DraftChange.model_validate(payload)
    address = saved.after.address
    if (saved.turn_id != turn or saved.inverse or saved.actor_key != actor
            or saved.conversation_id != conversation or address.world_id != world):
        raise Conflict("Draft receipt belongs to another instruction")
    if not conn.execute("""
            SELECT 1 FROM agent.turn p JOIN agent.turn t USING (world_id, conversation_id)
            WHERE p.world_id=%s AND p.conversation_id=%s AND p.turn_id=%s AND t.turn_id=%s
              AND p.status='completed' AND p.sequence<t.sequence
            """, (world, conversation, address.turn_id, turn)).fetchone():
        raise Conflict("Draft producer must precede this edit")
    prove_restored(conn, saved, saved.after, ())
    if key is None:
        return saved, None
    undo = DraftChange.model_validate(reversal)
    if (key != inverse(undo).operation_id or not undo.inverse or undo.turn_id != turn
            or undo.actor_key != actor or undo.conversation_id != conversation
            or undo.before.revision < saved.after.revision or not undo.before.equivalent(saved.after)
            or not undo.after.equivalent(saved.before)):
        raise Conflict("Draft reversal differs from its instruction")
    prove_restored(conn, undo.model_copy(update={"inverse": False}), undo.after, ())
    return saved, undo


def undo_edit(conn, saved, prior, principal, key):
    """Follow only this numbered alternative, including on an acknowledgment retry."""
    from . import document_journal as journal
    from .draft_document_edit import reverse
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
    for edit, reversal, reply in journal._records(conn, world, saved.conversation_id,
                                                 turns=ids, include_drafts=True):
        if edit.after.revision <= saved.after.revision or prior and edit.after.revision > prior.before.revision:
            continue
        if reply != answer(edit):
            raise Conflict("Unverified intervening draft edit")
        later.append(edit)
        if reversal:
            later.append(reversal)
    later.sort(key=lambda change: change.after.revision)
    if prior:
        prove_restored(conn, saved, prior.before, later)
        return inverse(prior)
    _authorize(principal, world, saved.actor_key)
    restored = reverse(conn, saved, later)
    journal._store(conn, restored, key)
    return inverse(restored)
