"""Host-only identity gap in a directed Graph Connect request."""
from hashlib import sha256
from typing import Literal
from uuid import UUID

from psycopg.types.json import Jsonb
from pydantic import BaseModel, ConfigDict, Field, model_validator

from application_state.errors import ApplicationStateConflictError


def actor_key(subject: str) -> str:
    return sha256(subject.encode()).hexdigest()


class Participant(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    object_id: str = Field(min_length=1)
    name: str = Field(min_length=1)


class PendingIdentity(BaseModel):
    """The question turn identifies this revision. Only one endpoint remains open."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    origin_turn: UUID
    question_turn: UUID
    native_world_id: str
    binding_version: int
    revision_id: str
    missing: Literal["source", "target"]
    fixed: Participant
    predicate: str = Field(min_length=1, max_length=64)
    alternatives: tuple[Participant, ...] = Field(min_length=2)

    @model_validator(mode="after")
    def distinct_participants(self):
        ids = {item.object_id for item in self.alternatives}
        if len(ids) != len(self.alternatives) or self.fixed.object_id in ids:
            raise ValueError("Connect alternatives must identify distinct objects")
        return self

    def resolve(self, *, question_turn: UUID, object_id: str) -> tuple[str, str, str]:
        if question_turn != self.question_turn:
            raise ValueError("Stale Connect answer")
        if not any(item.object_id == object_id for item in self.alternatives):
            raise ValueError("Identity was not offered")
        if self.missing == "source":
            return object_id, self.predicate, self.fixed.object_id
        return self.fixed.object_id, self.predicate, object_id


class Transition(BaseModel):
    """An append-only change. The conversation turn owns the triggering instruction."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    actor_key: str = Field(min_length=1)
    previous_question: UUID | None
    outcome: Literal["question", "cancelled", "committed", "rejected"]
    pending: PendingIdentity | None = None

    @model_validator(mode="after")
    def question_only(self):
        if (self.outcome == "question") != (self.pending is not None):
            raise ValueError("Only a clarification can carry an unresolved identity")
        return self


def current_question(conn, world_id, conversation_id, actor_key, *, accepted_at=None):
    # Filter by outcome *after* choosing the latest transition. A terminal
    # transition retires the question even when no receipt was produced.
    row = conn.execute(
        """SELECT c.pending, t.completed_at FROM agent.turn t JOIN agent.connect_transition c USING (turn_id)
           WHERE t.world_id=%s AND t.conversation_id=%s AND c.actor_key=%s
           ORDER BY t.sequence DESC LIMIT 1""",
        (world_id, conversation_id, actor_key),
    ).fetchone()
    if row and accepted_at is not None and row[1] > accepted_at:
        raise ApplicationStateConflictError("The Connect question changed after this reply was sent")
    return PendingIdentity.model_validate(row[0]) if row and row[0] is not None else None


def claim_question(conn, turn, actor):
    """Caller holds the conversation lock through the transfer to Graph ownership."""
    if conn.execute(
        """SELECT 1 FROM agent.turn t JOIN agent.turn_graph_write g USING (turn_id)
           WHERE t.world_id=%s AND t.conversation_id=%s AND t.status='running'
             AND g.opening IS NOT NULL AND t.claim_expires_at > clock_timestamp()""",
        (turn.world_id, turn.conversation_id),
    ).fetchone():
        raise ApplicationStateConflictError("A Graph request is already being handled in this conversation")
    return current_question(conn, turn.world_id, turn.conversation_id, actor, accepted_at=turn.accepted_at)


def append_transition(conn, turn, change: Transition):
    previous = current_question(conn, turn.world_id, turn.conversation_id, change.actor_key)
    if (previous.question_turn if previous else None) != change.previous_question:
        raise ApplicationStateConflictError("The Connect question has changed")
    pending = change.pending
    if pending and (pending.question_turn != turn.turn_id or pending.origin_turn not in
                    (turn.turn_id, previous.origin_turn if previous else turn.turn_id)):
        raise ApplicationStateConflictError("Wrong Connect question owner")
    if pending and previous and pending.origin_turn == previous.origin_turn:
        if pending != previous.model_copy(update={"question_turn": turn.turn_id}):
            raise ApplicationStateConflictError("A repeated question cannot change a settled fact")
    conn.execute(
        """INSERT INTO agent.connect_transition
           (turn_id, actor_key, previous_question, outcome, pending)
           VALUES (%s, %s, %s, %s, %s)""",
        (turn.turn_id, change.actor_key, change.previous_question, change.outcome,
         Jsonb(pending.model_dump(mode="json")) if pending else None),
    )
