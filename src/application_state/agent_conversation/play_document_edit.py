"""Private Play field receipts for the authorized document journal transaction."""
from hashlib import sha256
from uuid import UUID, uuid5

from pydantic import Field, model_validator

from application_state.errors import ApplicationStateConflictError as Conflict
from application_state.play.authored_field import FieldVersion, replace_field
from .collaboration import Closed
from .document_receipt import prove_edit_chain


def _adjacent(before, after):
    counter = before.counter
    expected = before.model_copy(update={
        counter: getattr(before, counter) + 1,
        "text_sha256": after.text_sha256,
        "present": after.present,
    })
    return expected == after and not before.equivalent(after)


class PlayChange(Closed):
    turn_id: UUID
    conversation_id: UUID
    actor_key: str = Field(min_length=1)
    before: FieldVersion
    after: FieldVersion
    # Run progress has no immutable text history. Preserve absence separately from "".
    original: str | None
    inverse: bool = Field(strict=True)

    @model_validator(mode="after")
    def one_field(self):
        if (not _adjacent(self.before, self.after)
                or self.before.present != (self.original is not None)
                or sha256((self.original or "").encode()).hexdigest() != self.before.text_sha256
                or (not self.after.present and (not self.inverse
                    or self.after.text_sha256 != sha256(b"").hexdigest()))
                or (self.before.address.field == "closing_reflections"
                    and (not self.before.present or not self.after.present or not self.before.review_revision))):
            raise ValueError("Expected consecutive revisions of one Play field")
        return self


def apply(conn, before: FieldVersion, *, text: str, turn_id: UUID, conversation_id: UUID, actor_key: str):
    current, prior = before.address.read(conn)
    if current != before or not isinstance(text, str) or not actor_key:
        raise Conflict("Expected the original Play field and instruction")
    after = replace_field(conn, before, text=text, command_id=turn_id)
    return PlayChange(turn_id=turn_id, conversation_id=conversation_id, actor_key=actor_key,
                      before=before, after=after, original=prior if before.present else None, inverse=False)


def prove_restored(original: PlayChange, current: FieldVersion, later):
    def successor(before, after):
        if not _adjacent(before, after):
            raise Conflict("Missing intervening Play field change")

    prove_edit_chain(original, current, later, successor=successor)


def reverse(conn, original: PlayChange, later):
    current, text = original.after.address.read(conn)
    prove_restored(original, current, later)
    restored = replace_field(conn, current, text=original.original,
                             command_id=uuid5(original.turn_id, "undo:edit_document"))
    if not original.before.equivalent(restored):
        raise Conflict("Play field was not restored")
    return PlayChange(turn_id=original.turn_id, conversation_id=original.conversation_id,
                      actor_key=original.actor_key, before=current, after=restored,
                      original=text, inverse=True)
