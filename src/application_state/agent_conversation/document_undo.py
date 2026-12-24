"""A chat reversal points at the same single inverse as the original Undo button."""
from dataclasses import dataclass
from uuid import UUID, uuid5

from psycopg.rows import tuple_row
from psycopg.types.json import Jsonb

from application_state.errors import ApplicationStateConflictError as Conflict
from . import document_journal as journal
from .action_change import DocumentReversal as Receipt, VerifiedChange
from .document_receipt import Change

KEY = "undo_document"
ASK_TARGET = "Which document change did you mean? I can undo the latest saved change on one page."


@dataclass(frozen=True)
class Reverse:
    dispatch: object
    principal: object
    pointer_revision: int
    observed: UUID
    target: str
    title: str | None
    original: Change
    token: str | None


def answer(saved):
    title = saved.after.title
    return (f"Undid creation of “{title}”." if saved.before is None
            else f"Restored “{title}” to the version before my last edit.")


def _receipt(turn_id, saved, inverse):
    return Receipt(turn_id=turn_id, original=saved.turn_id, document_id=saved.after.document_id, inverse=inverse,
                   change=VerifiedChange(before=journal.answer(saved.after.title, created=saved.before is None),
                                         after=answer(saved)))


def commit(conn, turn, command, subject, reply):
    from .conversation_objective import actor_key
    from .document_destination import campaign, resolve_undo
    from .repository import get_world_state

    pointer = get_world_state(conn, turn.world_id)
    if (not pointer or pointer.active_conversation_id != turn.conversation_id
            or pointer.revision != command.pointer_revision or command.dispatch.capability != KEY):
        raise Conflict("Undo lost its original conversation")
    conn.execute("SET LOCAL lock_timeout = '500ms'")
    saved = resolve_undo(conn, turn, actor_key(subject), command.observed,
                         target=command.target, title=command.title)
    if saved != command.original or reply != answer(saved) or campaign(conn, saved.after) != command.token:
        raise Conflict("Undo destination changed")
    capability = journal.WRITE if saved.before is None else journal.EDIT
    inverse = journal.undo(conn, turn.world_id, saved.turn_id, saved.turn_id, command.principal,
                           uuid5(saved.turn_id, f"undo:{capability}"))
    receipt = _receipt(turn.turn_id, saved, inverse)
    conn.execute("""INSERT INTO agent.passage_receipt(turn_id, inverse, operation_id, payload)
                    VALUES (%s, false, %s, %s)""",
                 (turn.turn_id, turn.turn_id, Jsonb(receipt.model_dump(mode="json", exclude={"document_id"}))))
    return receipt


def read_receipts(conn, world, conversation, answers):
    with conn.cursor(row_factory=tuple_row) as cur:
        rows = cur.execute("""SELECT t.turn_id, c.actor_key, r.payload FROM agent.turn t
            JOIN agent.capability_claim c USING(turn_id)
            JOIN agent.passage_receipt r USING(turn_id)
            WHERE t.world_id=%s AND t.conversation_id=%s AND t.turn_id=ANY(%s)
              AND c.capability=%s AND c.grant_basis='instruction' AND NOT r.inverse""",
            (world, conversation, list(answers), KEY)).fetchall()
    # Derive the affected page from the verified original, keeping the journal format unchanged.
    links = [(key, actor, UUID(raw["original"]), raw) for key, actor, raw in rows]
    if len(links) != len(answers):
        raise Conflict("Missing Undo acknowledgment")
    records = {s.turn_id: (s, inverse, text) for s, inverse, text in journal._records(
        conn, world, conversation, turns=[original for _, _, original, _ in links])}
    result = {}
    for key, actor, original, raw in links:
        if original not in records or "document_id" in raw:
            raise Conflict("Missing original document operation")
        saved, inverse, text = records[original]
        link = Receipt.model_validate(dict(raw, document_id=saved.after.document_id))
        if (not inverse or saved.actor_key != actor or text != link.change.before
                or link != _receipt(key, saved, journal._inverse(inverse)) or answers[key] != answer(saved)):
            raise Conflict("Invalid document Undo acknowledgment")
        result[key] = link
    return result
