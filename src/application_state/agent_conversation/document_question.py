"""Resolve a missing destination without re-composing or changing a retained document."""
from typing import Literal
from uuid import UUID, uuid5

from pydantic import Field, model_validator

from application_state.errors import ApplicationStateConflictError as Conflict
from .collaboration import Closed
from .document_creation import NewPage
from .objective_evidence import ObjectiveGap


class DocumentReply(Closed):
    question_turn: UUID
    turn_id: UUID
    change: Literal["select", "cancel", "reject", "unresolved"]
    key: UUID | None = None

    def validate_for(self, pending, turn_id):
        if (self.turn_id != turn_id or turn_id == self.question_turn
                or self.question_turn != pending.question_turn
                or (self.change == "select") != (self.key is not None)
                or self.key is not None and self.key not in pending.options()):
            raise ValueError("Unbound document reply")


class DocumentQuestion(ObjectiveGap):
    instruction: str = Field(min_length=1)
    markdown: str
    targets: tuple[NewPage, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def same_page(self):
        first = self.targets[0]
        fields = {"recap_campaign_id", "acknowledged"}
        if (self.searches or len({(page.recap_campaign_id or "").casefold() for page in self.targets}) != len(self.targets)
                or any(page.model_dump(exclude=fields) != first.model_dump(exclude=fields)
                       for page in self.targets)):
            raise ValueError("Choices must describe the same document")
        return self

    def options(self):
        return {uuid5(self.question_turn, str(i)): page for i, page in enumerate(self.targets)}

    def selection(self, *, question_turn, key, turn_id):
        answer = DocumentReply(question_turn=question_turn, turn_id=turn_id, change="select", key=key)
        answer.validate_for(self, turn_id)
        return answer

    def card(self, *, preview=False):
        first = self.targets[0]
        choices = [dict(key=str(key), name=page.recap_campaign_id or page.title,
                        kind="Create separate copy" if page.acknowledged else "Campaign",
                        detail=f"{len(page.acknowledged)} existing" if page.acknowledged else "", view=None)
                   for key, page in self.options().items()]
        return dict(question_turn=str(self.question_turn), mode="choose",
            prompt="Where should I save this recap?" if len(choices) > 1 or not first.acknowledged else "Create a separate document?",
            preview=first.title + (f" · Session {first.recap_session}" if first.recap_session else ""),
            consequence="Choosing creates a new page and leaves existing pages unchanged.", choices=choices)


def verify_selection(conn, turn, command, actor):
    """Bind a continued edit or creation to its own retained question."""
    claim = conn.execute("""SELECT origin_turn,answer_to,opening->'continuation'
        FROM agent.capability_claim WHERE turn_id=%s AND actor_key=%s AND capability=%s""",
        (turn.turn_id, actor, command.dispatch.capability)).fetchone()
    if not claim:
        raise Conflict("Missing document instruction")
    origin, previous, raw = claim
    if origin == turn.turn_id:
        if raw is not None or getattr(command.target, "acknowledged", None):
            raise Conflict("A separate document requires a retained choice")
        return
    row = conn.execute("""SELECT q.pending, o.user_text FROM agent.objective_transition q
        JOIN agent.turn t ON t.turn_id=q.turn_id
        JOIN agent.turn o ON o.world_id=t.world_id AND o.conversation_id=t.conversation_id
        WHERE q.turn_id=%s AND q.outcome='question' AND q.actor_key=%s AND q.capability=%s
          AND t.world_id=%s AND t.conversation_id=%s AND o.turn_id=%s""",
        (previous, actor, command.dispatch.capability, turn.world_id, turn.conversation_id, origin)).fetchone()
    if not row:
        raise Conflict("Missing document question")
    from .document_journal import EDIT
    if command.dispatch.capability == EDIT:
        from .document_edit_question import verify_edit_title

        return verify_edit_title(turn, command, origin, previous, raw, row)
    question, instruction = DocumentQuestion.model_validate(row[0]), row[1]
    if (question.origin_turn != origin
            or question.question_turn != previous or question.instruction != instruction):
        raise Conflict("Missing document destination")
    reply = DocumentReply.model_validate(raw)
    reply.validate_for(question, turn.turn_id)
    if (reply.change != "select" or question.options()[reply.key] != command.target
            or command.markdown != question.markdown):
        raise Conflict("Document differs from the retained choice")
