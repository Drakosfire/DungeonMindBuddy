"""A missing page title continues one saved edit instruction, never a creation."""
from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from application_state.errors import ApplicationStateConflictError as Conflict
from .collaboration import Closed
from .objective_evidence import ObjectiveGap


class EditTitleQuestion(ObjectiveGap):
    instruction: str = Field(min_length=1)

    @model_validator(mode="after")
    def check_instruction(self):
        if self.searches or not self.instruction.strip() or self.revision_id != str(self.origin_turn):
            raise ValueError("Expected an edit awaiting its page title")
        return self

    def card(self, *, preview=False):
        return dict(question_turn=str(self.question_turn), mode="edit_title",
                    prompt="Which saved document should I edit?",
                    preview="Enter the exact page title to apply your requested edit.",
                    consequence="", choices=[])


class EditTitleReply(Closed):
    question_turn: UUID
    turn_id: UUID
    change: Literal["select", "cancel", "unresolved"]
    document_id: UUID | None = None

    def validate_for(self, pending, turn_id):
        if (type(pending) is not EditTitleQuestion or self.turn_id != turn_id
                or turn_id in (pending.origin_turn, pending.question_turn)
                or self.question_turn != pending.question_turn
                or (self.change == "select") != (self.document_id is not None)):
            raise ValueError("Unbound edit title reply")


def verify_edit_title(turn, command, origin, previous, raw, row):
    """Verify a continuation inside the journal before the existing locked page checks."""
    from .document_receipt import Version

    payload, instruction = row
    question = EditTitleQuestion.model_validate(payload)
    answer = EditTitleReply.model_validate(raw)
    answer.validate_for(question, turn.turn_id)
    if (question.origin_turn != origin or question.question_turn != previous
            or question.instruction != instruction or answer.change != "select"
            or command.observed != previous or command.selector != "named"
            or not isinstance(command.target, Version)
            or answer.document_id != command.target.document_id
            or command.target.title.strip().casefold() != turn.user_text.strip().casefold()):
        raise Conflict("Edit differs from the destination answer")
