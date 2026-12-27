"""Retain the missing part of one edit separately from its verified destination."""
from hashlib import sha256
from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from application_state.errors import ApplicationStateConflictError as Conflict
from .collaboration import Closed
from .document_receipt import Digest, Version
from .objective_evidence import ObjectiveGap


class SavedExcerpt(Closed):
    """Reference to saved text, never a copy of an editor draft."""

    page: Version
    start: int = Field(strict=True, ge=0)
    end: int = Field(strict=True, gt=0)
    digest: Digest

    @classmethod
    def capture(cls, page: Version, markdown: str, selection: str):
        body, fragment = markdown.encode(), selection.encode()
        start = body.find(fragment)
        if (not selection.strip() or start < 0 or start != body.rfind(fragment)
                or sha256(body).hexdigest() != page.content_sha256):
            raise Conflict("Selection cannot be identified on the saved page")
        return cls(page=page, start=start, end=start + len(fragment),
                   digest=sha256(fragment).hexdigest())

    def read(self, current: Version, markdown: str) -> str:
        body = markdown.encode()
        fragment = body[self.start:self.end]
        try:
            text = fragment.decode()
        except UnicodeDecodeError as exc:
            raise Conflict("Invalid saved selection boundary") from exc
        if (current != self.page or sha256(body).hexdigest() != current.content_sha256
                or self.end > len(body) or not text.strip()
                or sha256(fragment).hexdigest() != self.digest):
            raise Conflict("Saved selection changed")
        return text


class EditLocation(Closed):
    """The destination is known. Only placement is outstanding."""

    destination: Version
    prompt: str = Field(min_length=1)
    reference: SavedExcerpt | None = None

    @model_validator(mode="after")
    def check_scope(self):
        if not self.prompt.strip() or (self.reference and
                self.reference.page.world_id != self.destination.world_id):
            raise ValueError("Invalid placement question")
        return self

    def locked(self, conn, world_id: str):
        """Caller supplies current authorization. Never follow a title to a new page."""
        page = self.destination
        if page.world_id != world_id or Version.locked(conn, world_id, page.document_id) != page:
            raise Conflict("Edit destination changed")
        if not self.reference:
            return page, None
        source = Version.locked(conn, world_id, self.reference.page.document_id)
        revision, _ = source.history(conn)
        return page, self.reference.read(source, revision.markdown)


class EditTitleQuestion(ObjectiveGap):
    instruction: str = Field(min_length=1)
    location: EditLocation | None = Field(default=None, exclude_if=lambda value: value is None)

    @model_validator(mode="after")
    def check_instruction(self):
        if self.searches or not self.instruction.strip() or self.revision_id != str(self.origin_turn):
            raise ValueError("Expected an edit awaiting its page title")
        return self

    def card(self, *, preview=False):
        if self.location:
            return dict(question_turn=str(self.question_turn), mode="edit_location",
                        prompt=self.location.prompt, preview=self.location.destination.title,
                        consequence="", choices=[])
        return dict(question_turn=str(self.question_turn), mode="edit_title",
                    prompt="Which saved document should I edit?",
                    preview="Enter the exact page title to apply your requested edit.",
                    consequence="", choices=[])


class EditTitleReply(Closed):
    question_turn: UUID
    turn_id: UUID
    change: Literal["select", "place", "cancel", "unresolved"]
    document_id: UUID | None = None

    def validate_for(self, pending, turn_id):
        if (type(pending) is not EditTitleQuestion or self.turn_id != turn_id
                or turn_id in (pending.origin_turn, pending.question_turn)
                or self.question_turn != pending.question_turn
                or (self.change in ("select", "place")) != (self.document_id is not None)
                or (self.change == "select" and pending.location is not None)
                or (self.change == "place" and (pending.location is None
                    or pending.location.destination.document_id != self.document_id))):
            raise ValueError("Unbound edit title reply")


def verify_edit_title(turn, command, origin, previous, raw, row):
    """Verify a continuation inside the journal before the existing locked page checks."""
    payload, instruction = row
    question = EditTitleQuestion.model_validate(payload)
    answer = EditTitleReply.model_validate(raw)
    answer.validate_for(question, turn.turn_id)
    if (question.origin_turn != origin or question.question_turn != previous
            or question.instruction != instruction or answer.change not in ("select", "place")
            or command.observed != previous or command.selector != "named"
            or not isinstance(command.target, Version)
            or answer.document_id != command.target.document_id):
        raise Conflict("Edit differs from the destination answer")
    if question.location:
        if (command.target != question.location.destination or command.literal is not None
                or command.caret is not None or command.card is not None):
            raise Conflict("Placement answer changed the original destination")
        return question.location
    if command.target.title.strip().casefold() != turn.user_text.strip().casefold():
        raise Conflict("Edit differs from the destination title")
