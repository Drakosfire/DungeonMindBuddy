"""Private participant note changes inside the authorized document transaction."""
from hashlib import sha256
from uuid import UUID

from pydantic import Field, model_validator

from application_state.combat_encounters.authored_field import NoteVersion, replace_note
from application_state.errors import ApplicationStateConflictError as Conflict
from .collaboration import Closed
from .document_receipt import prove_edit_chain


def _adjacent(before, after):
    return (before.address == after.address and before.revision + 1 == after.revision
            and before.content_sha256 == after.content_sha256
            and before.text_sha256 != after.text_sha256)


class CombatChange(Closed):
    turn_id: UUID
    conversation_id: UUID
    actor_key: str = Field(min_length=1)
    before: NoteVersion
    after: NoteVersion
    original: str = Field(strict=True, max_length=4096)
    inverse: bool = Field(strict=True)

    @model_validator(mode="after")
    def one_note(self):
        if (not _adjacent(self.before, self.after)
                or sha256(self.original.encode()).hexdigest() != self.before.text_sha256):
            raise ValueError("Expected one participant note change on consecutive revisions")
        return self


def apply(conn, before: NoteVersion, *, text: str, turn_id: UUID, conversation_id: UUID, actor_key: str):
    current, prior = before.address.read(conn)
    if current != before or not actor_key:
        raise Conflict("Expected the selected participant note and instruction")
    after, _ = replace_note(conn, before, text=text)
    return CombatChange(turn_id=turn_id, conversation_id=conversation_id, actor_key=actor_key,
                        before=before, after=after, original=prior, inverse=False)


def prove_restored(original: CombatChange, current: NoteVersion, later):
    def successor(before, after):
        if not _adjacent(before, after):
            raise Conflict("Missing intervening participant note change")

    prove_edit_chain(original, current, later, successor=successor)


def reverse(conn, original: CombatChange, later):
    current, text = original.after.address.read(conn)
    prove_restored(original, current, later)
    restored, _ = replace_note(conn, current, text=original.original)
    if not original.before.equivalent(restored):
        raise Conflict("The original participant note was not restored")
    return CombatChange(turn_id=original.turn_id, conversation_id=original.conversation_id,
                        actor_key=original.actor_key, before=current, after=restored,
                        original=text, inverse=True)
