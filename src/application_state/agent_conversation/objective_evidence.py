"""Conversation-owned evidence for a single unresolved gap."""
from hashlib import sha256
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ObjectiveGap(BaseModel):
    """The owning claim scopes the gap. A new gap starts with empty searches."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    origin_turn: UUID
    question_turn: UUID
    revision_id: str = Field(min_length=1)
    searches: tuple[str, ...] = ()

    def accepts(self, answer, message):
        """Validate the submitted display text against the same projection as history."""
        card = self.card()
        if answer.question_turn != self.question_turn:
            return False
        if card["mode"] == "preview":
            return (answer.action, message) in (("apply", "Apply"), ("cancel", "Dismiss"))
        if answer.action == "select":
            return any(c["key"] == str(answer.key) and message == " · ".join(
                filter(None, (c["name"], c["kind"], c["detail"]))) for c in card["choices"])
        if answer.action == "cancel":
            return message == "Cancel request"
        if answer.action == "reject":
            return card["mode"] == "choose" and message == "None of these"
        if answer.action == "search":
            return card["mode"] == "search" and 0 < len(message.strip()) <= 256
        return answer.action == "text" and card["mode"] in ("choose", "edit_title", "edit_location", "preview_title") and bool(message.strip())

    def successor(self, turn, decision, pending):
        """By default a new question changes only its answer binding."""
        return self.model_copy(update={"question_turn": turn.turn_id})

    def searched_before(self, hint: str) -> bool:
        return _key(hint) in self.searches

    def observe(self, turn_id: UUID, hint: str, revision: str, *, found: bool):
        """Keep all exhausted hints at this basis. Only new evidence can reopen one."""
        key = _key(hint)
        searches = self.searches if revision == self.revision_id else ()
        if key in searches:
            if found:
                raise ValueError("An unchanged hint cannot add new choices")
        else:
            searches = (*searches, key)
        return dict(question_turn=turn_id, revision_id=revision, searches=searches)


def _key(hint: str) -> str:
    if not 0 < len(hint.strip()) <= 256:
        raise ValueError("A new hint is required")
    return sha256(" ".join(hint.casefold().split()).encode()).hexdigest()
