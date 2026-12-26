"""Numbered prose edits inside an authorized conversation transaction.

The caller supplies an admitted draft and immutable journal records. Revision
numbers are turn-wide, so adjacency must be established for the chosen draft.
"""
from uuid import UUID

from psycopg.rows import tuple_row
from pydantic import Field, model_validator

from application_state.errors import ApplicationStateConflictError as Conflict
from .collaboration import Closed
from .conversation_drafts import DraftVersion, _lock_producer, edit_draft
from .document_receipt import prove_edit_chain


class DraftChange(Closed):
    turn_id: UUID
    conversation_id: UUID
    actor_key: str = Field(min_length=1)
    before: DraftVersion
    after: DraftVersion
    inverse: bool = Field(strict=True)

    @model_validator(mode="after")
    def same_target(self):
        address = self.before.address
        if (address != self.after.address or self.conversation_id != address.conversation_id
                or self.turn_id == address.turn_id or self.before.revision >= self.after.revision
                or self.before.equivalent(self.after)):
            raise ValueError("Expected a change to one draft in this conversation")
        return self


def _append(conn, before, markdown):
    if markdown == before.locked_text(conn):
        raise Conflict("Expected a visible draft edit")
    edit_draft(conn, **before.address.model_dump(), expected_revision=before.revision, markdown=markdown)
    after, saved = before.address.read(conn)
    if saved != markdown:
        raise Conflict("Draft save differs from the resolved edit")
    return after


def apply(conn, before: DraftVersion, *, markdown: str, turn_id: UUID, conversation_id: UUID, actor_key: str):
    if conversation_id != before.address.conversation_id or turn_id == before.address.turn_id or not actor_key:
        raise Conflict("Wrong draft instruction")
    # A GM may have cleared the draft. Undo must restore those exact bytes.
    if not markdown.strip():
        raise Conflict("Expected a visible draft edit")
    return DraftChange(turn_id=turn_id, conversation_id=conversation_id, actor_key=actor_key,
                       before=before, after=_append(conn, before, markdown), inverse=False)


def prove_restored(conn, original: DraftChange, current: DraftVersion, later):
    """A sibling can advance the counter. An unjournaled target revision cannot be skipped."""
    address = original.after.address

    def successor(before, after):
        if before.address != address or after.address != address:
            raise Conflict("Wrong draft in edit history")
        with conn.cursor(row_factory=tuple_row) as cursor:
            row = cursor.execute(
                """SELECT min(revision) FROM agent.conversation_draft_revision
                   WHERE world_id=%s AND conversation_id=%s AND turn_id=%s
                     AND draft_number=%s AND revision>%s""",
                (address.world_id, address.conversation_id, address.turn_id,
                 address.draft_number, before.revision),
            ).fetchone()
        if row[0] != after.revision:
            raise Conflict("Missing intervening draft revision")
        after.historical_text(conn)

    original.before.historical_text(conn)
    prove_edit_chain(original, current, later, successor=successor)


def reverse(conn, original: DraftChange, later):
    address = original.after.address
    _lock_producer(conn, (address.world_id, address.conversation_id, address.turn_id))
    current, _ = address.read(conn)
    prove_restored(conn, original, current, later)
    restored = _append(conn, current, original.before.historical_text(conn))
    return DraftChange(turn_id=original.turn_id, conversation_id=original.conversation_id,
                       actor_key=original.actor_key, before=current, after=restored, inverse=True)
