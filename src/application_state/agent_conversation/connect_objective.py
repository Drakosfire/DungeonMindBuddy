"""Host-only identity gap in a directed Graph Connect request."""
from hashlib import sha256
from typing import Literal
from uuid import UUID, uuid5

from psycopg.types.json import Jsonb
from pydantic import BaseModel, ConfigDict, Field, model_validator

from application_state.errors import ApplicationStateConflictError


def actor_key(subject: str) -> str:
    return sha256(subject.encode()).hexdigest()


class Participant(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    object_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    kind: str = ""
    detail: str = Field(default="", max_length=200)

    def label(self):
        return " · ".join(filter(None, (self.name, self.kind, self.detail)))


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
    alternatives: tuple[Participant, ...]
    rejected: tuple[str, ...] = ()
    searches: tuple[str, ...] = ()
    no_match: bool = False

    @model_validator(mode="after")
    def distinct_participants(self):
        ids = {item.object_id for item in self.alternatives}
        if self.no_match and (ids or not self.searches):
            raise ValueError("Only an empty search can have no match")
        if (not self.rejected and len(ids) < 2) or ids.intersection(self.rejected):
            raise ValueError("Invalid set of Connect choices")
        if len(ids) != len(self.alternatives) or self.fixed.object_id in ids:
            raise ValueError("Connect alternatives must identify distinct objects")
        return self

    def reject(self, turn_id):
        if not self.alternatives:
            raise ValueError("No choices to reject")
        return self.model_copy(update=dict(question_turn=turn_id, alternatives=(), no_match=False,
            rejected=(*self.rejected, *(p.object_id for p in self.alternatives))))

    def search_key(self, hint):
        return sha256(" ".join(hint.casefold().split()).encode()).hexdigest()

    def searched(self, turn_id, hint, choices, revision):
        key = self.search_key(hint)
        searches = self.searches if self.revision_id == revision else ()
        if self.alternatives or not self.rejected or not revision or not 0 < len(hint.strip()) <= 256:
            raise ValueError("A new hint is required")
        if key in searches:
            if choices:
                raise ValueError("An unchanged hint cannot add new choices")
            return self.model_copy(update=dict(question_turn=turn_id, no_match=True))
        return PendingIdentity.model_validate({**self.model_dump(), "question_turn": turn_id, "revision_id": revision,
            "alternatives": choices, "no_match": not choices, "searches": (*searches, key)})

    def display(self, person):
        if person.detail or sum(p.name.casefold() == person.name.casefold() for p in self.alternatives) > 1:
            return person.label()
        return person.name

    def choice_key(self, person):
        return str(uuid5(self.question_turn, person.object_id))

    def selection(self, *, question_turn, key, turn_id):
        if question_turn != self.question_turn:
            raise ValueError("Stale Connect answer")
        for person in self.alternatives:
            if self.choice_key(person) == key:
                return Continuation(question_turn=question_turn, turn_id=turn_id,
                                    change="select", participant=person.object_id)
        raise ValueError("Identity was not offered")

    def card(self):
        return dict(question_turn=str(self.question_turn), missing=self.missing,
                    fixed=self.fixed.name, predicate=self.predicate,
                    **({"no_match": True} if self.no_match else {}),
                    choices=[dict(key=self.choice_key(person), name=person.name, kind=person.kind or "object",
                                  detail=person.detail, node_id=person.object_id)
                             for person in self.alternatives])

    def resolve(self, *, question_turn: UUID, object_id: str) -> tuple[str, str, str]:
        if question_turn != self.question_turn:
            raise ValueError("Stale Connect answer")
        if not any(item.object_id == object_id for item in self.alternatives):
            raise ValueError("Identity was not offered")
        if self.missing == "source":
            return object_id, self.predicate, self.fixed.object_id
        return self.fixed.object_id, self.predicate, object_id


class Continuation(BaseModel):
    """A bounded decision for this particular claim, never a new write grant."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    question_turn: UUID
    turn_id: UUID
    change: Literal["select", "reverse", "role", "unresolved", "cancel", "reject", "search"]
    participant: str | None = None
    replacement: str | None = Field(default=None, min_length=1, max_length=64, exclude_if=lambda v: v is None)

    def validate_for(self, pending, turn_id):
        if pending is None or self.question_turn != pending.question_turn or self.turn_id != turn_id:
            raise ValueError("Stale Connect continuation")
        if (self.change == "role") != (self.replacement is not None):
            raise ValueError("Only a role correction supplies a new relationship")
        if (self.change == "reject" and not pending.alternatives) or (self.change == "search" and pending.alternatives):
            raise ValueError("Wrong Connect question state")
        if self.change in {"cancel", "unresolved", "reject", "search"}:
            if self.participant is not None:
                raise ValueError("No identity may be selected")
        elif self.change in {"select", "reverse", "role"}:
            pending.resolve(question_turn=self.question_turn, object_id=self.participant)
        else:
            raise ValueError("Unknown Connect continuation")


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
        """SELECT c.pending, t.completed_at, origin.user_text
           FROM agent.turn t JOIN agent.connect_transition c USING (turn_id)
           LEFT JOIN agent.turn origin ON origin.turn_id=(c.pending->>'origin_turn')::uuid
             AND origin.world_id=t.world_id AND origin.conversation_id=t.conversation_id
           WHERE t.world_id=%s AND t.conversation_id=%s AND c.actor_key=%s
           ORDER BY t.sequence DESC LIMIT 1""",
        (world_id, conversation_id, actor_key),
    ).fetchone()
    if row and accepted_at is not None and row[1] > accepted_at:
        raise ApplicationStateConflictError("The Connect question changed after this reply was sent")
    if not row or row[0] is None:
        return None, None
    if not row[2]:
        raise ApplicationStateConflictError("Missing originating Connect request")
    return PendingIdentity.model_validate(row[0]), row[2]


def visible_question(conn, world_id, conversation_id, actor, observed_reply_id, *, before_sequence=None):
    """Resolve the conversation as seen at Send, even across intervening ordinary replies."""
    if observed_reply_id is None:
        return None
    row = conn.execute(
        """SELECT CASE WHEN last_change.outcome='question' THEN last_change.turn_id END
           FROM agent.turn visible
           LEFT JOIN LATERAL (
              SELECT c.turn_id, c.outcome FROM agent.turn prior
              JOIN agent.connect_transition c USING (turn_id)
              WHERE prior.world_id=visible.world_id AND prior.conversation_id=visible.conversation_id
                AND prior.sequence<=visible.sequence AND c.actor_key=%s
              ORDER BY prior.sequence DESC LIMIT 1
           ) last_change ON true
           WHERE visible.world_id=%s AND visible.conversation_id=%s AND visible.turn_id=%s
             AND visible.status='completed' AND (%s::bigint IS NULL OR visible.sequence<%s)""",
        (actor, world_id, conversation_id, observed_reply_id, before_sequence, before_sequence),
    ).fetchone()
    if not row:
        raise ApplicationStateConflictError("This reply does not belong to the submitted conversation")
    return row[0]


def claim_question(conn, turn, actor, question_turn, *, continuation=None):
    """Caller holds the conversation lock through the transfer to Graph ownership."""
    if conn.execute(
        """SELECT 1 FROM agent.turn t JOIN agent.turn_graph_write g USING (turn_id)
           WHERE t.world_id=%s AND t.conversation_id=%s AND t.status='running'
             AND g.opening IS NOT NULL AND t.claim_expires_at > clock_timestamp()""",
        (turn.world_id, turn.conversation_id),
    ).fetchone():
        raise ApplicationStateConflictError("A Graph request is already being handled in this conversation")
    pending, instruction = current_question(conn, turn.world_id, turn.conversation_id, actor, accepted_at=turn.accepted_at)
    if question_turn != (pending.question_turn if pending else None):
        raise ApplicationStateConflictError("This reply does not belong to the current Connect question")
    if pending and getattr(turn, "user_text", None) == instruction and (
            continuation is None or continuation.change != "unresolved"):
        raise ApplicationStateConflictError("An unchanged request cannot settle a pending question")
    return pending, question_turn


def recovered_transition(conn, turn, *, outcome):
    """Only the exact question transferred to the recovered root may be closed."""
    row = conn.execute(
        """SELECT c.turn_id, c.actor_key FROM agent.turn_graph_write g
           JOIN agent.connect_transition c ON c.turn_id=g.answer_to
           JOIN agent.turn q ON q.turn_id=c.turn_id
           WHERE g.turn_id=%s AND q.world_id=%s AND q.conversation_id=%s""",
        (turn.provenance.graph_write_root_turn_id, turn.world_id, turn.conversation_id),
    ).fetchone()
    if not row:
        return None
    current, _ = current_question(conn, turn.world_id, turn.conversation_id, row[1])
    if current is not None and current.question_turn == row[0]:
        return Transition(actor_key=row[1], previous_question=row[0], outcome=outcome)
    return None


def append_transition(conn, turn, change: Transition):
    previous, _ = current_question(conn, turn.world_id, turn.conversation_id, change.actor_key)
    if (previous.question_turn if previous else None) != change.previous_question:
        raise ApplicationStateConflictError("The Connect question has changed")
    pending = change.pending
    if pending and (pending.question_turn != turn.turn_id or pending.origin_turn not in
                    (turn.turn_id, previous.origin_turn if previous else turn.turn_id)):
        raise ApplicationStateConflictError("Wrong Connect question owner")
    if pending and previous and pending.origin_turn == previous.origin_turn:
        # Only a recorded rejection or search may change the offered set.
        row = conn.execute(
            "SELECT opening #>> '{continuation,change}' FROM agent.turn_graph_write WHERE turn_id=%s AND answer_to=%s",
            (turn.turn_id, previous.question_turn),
        ).fetchone()
        expected = previous.model_copy(update={"question_turn": turn.turn_id})
        if row and row[0] == "reject":
            expected = previous.reject(turn.turn_id)
        elif row and row[0] == "search":
            expected = previous.searched(turn.turn_id, turn.user_text, pending.alternatives, pending.revision_id)
        if pending != expected:
            raise ApplicationStateConflictError("A repeated question cannot change a settled fact")
    conn.execute(
        """INSERT INTO agent.connect_transition
           (turn_id, actor_key, previous_question, outcome, pending)
           VALUES (%s, %s, %s, %s, %s)""",
        (turn.turn_id, change.actor_key, change.previous_question, change.outcome,
         Jsonb(pending.model_dump(mode="json")) if pending else None),
    )
