"""Conversation-owned objective revisions and immutable authority."""
from hashlib import sha256
from typing import Literal
from uuid import UUID

from psycopg.types.json import Jsonb
from pydantic import BaseModel, ConfigDict, Field, SerializeAsAny, model_validator

from application_state.errors import ApplicationStateConflictError

from . import surface_action_catalog as catalog


def actor_key(subject: str) -> str:
    return sha256(subject.encode()).hexdigest()


class Dispatch(BaseModel):
    """Host-only fence carried to the owner's journal transaction."""
    model_config = ConfigDict(frozen=True, extra="forbid")

    capability: str
    turn_id: UUID
    attempt: int

    def authorize(self, conn, world, subject):
        if self.capability not in catalog.CAPABILITIES or not conn.execute(
            """WITH locked AS MATERIALIZED (
               SELECT t.claim_expires_at FROM agent.turn t JOIN agent.capability_claim c USING(turn_id)
               WHERE t.world_id=%s AND t.turn_id=%s AND t.attempt=%s AND t.status='running'
                 AND c.actor_key=%s
                 AND c.capability=%s AND c.grant_basis='instruction'
               FOR UPDATE OF t) SELECT 1 FROM locked WHERE claim_expires_at > clock_timestamp()""",
            (world, self.turn_id, self.attempt, actor_key(subject), self.capability),
        ).fetchone():
            raise ApplicationStateConflictError("The operation lost its authorization before dispatch")


class EffectOwner(BaseModel):
    """The claim identifies the owner. Its journal holds the only executable arguments."""
    model_config = ConfigDict(frozen=True, extra="forbid")

    root: UUID
    capability: str
    actor: str | None
    grant: str


def effect_owner(conn, world_id, turn_id):
    from .repository import journal_root_select

    row = conn.execute(
        f"""SELECT c.turn_id, c.capability, c.actor_key, c.grant_basis,
                  origin.world_id=t.world_id AND origin.conversation_id=t.conversation_id
             FROM agent.turn t
             JOIN agent.capability_claim c ON c.turn_id=COALESCE({journal_root_select("t")},t.turn_id)
             JOIN agent.turn origin ON origin.turn_id=c.turn_id
            WHERE t.world_id=%s AND t.turn_id=%s""", (world_id, turn_id),
    ).fetchone()
    if not row:
        return None
    if not row[4]:
        raise ApplicationStateConflictError("Operation belongs to a different conversation")
    return EffectOwner(root=row[0], capability=row[1], actor=row[2], grant=row[3])


class UnavailableQuestion(BaseModel):
    """Keep only the pointer needed to supersede an unavailable operation."""

    origin_turn: UUID
    question_turn: UUID

    def accepts(self, answer, message):
        return False


class Transition(BaseModel):
    """An append-only change. The conversation turn owns the triggering instruction."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    actor_key: str = Field(min_length=1)
    previous_question: UUID | None
    outcome: Literal["question", "cancelled", "committed", "rejected"]
    capability: str
    pending: SerializeAsAny[BaseModel] | None = None

    @model_validator(mode="after")
    def question_only(self):
        if (self.outcome == "question") != (self.pending is not None):
            raise ValueError("Only a question can carry an unresolved objective")
        return self


def current_question(conn, world_id, conversation_id, actor_key, *, accepted_at=None):
    # Filter by outcome *after* choosing the latest transition. A terminal
    # transition retires the question even when no receipt was produced.
    row = conn.execute(
        """SELECT c.pending, t.completed_at, origin.user_text, c.capability, claim.origin_turn, c.turn_id
           FROM agent.turn t JOIN agent.objective_transition c USING (turn_id)
           LEFT JOIN agent.capability_claim claim ON claim.turn_id=c.turn_id
             AND claim.capability=c.capability AND claim.actor_key=c.actor_key
           LEFT JOIN agent.turn origin ON origin.turn_id=claim.origin_turn
             AND origin.world_id=t.world_id AND origin.conversation_id=t.conversation_id
           WHERE t.world_id=%s AND t.conversation_id=%s AND c.actor_key=%s
           ORDER BY t.sequence DESC LIMIT 1""",
        (world_id, conversation_id, actor_key),
    ).fetchone()
    if row and accepted_at is not None and row[1] > accepted_at:
        raise ApplicationStateConflictError("The pending question changed after this reply was sent")
    if not row or row[0] is None:
        return None, None
    if not row[2]:
        raise ApplicationStateConflictError("Missing originating instruction")
    capability = catalog.CAPABILITIES.get(row[3])
    if not capability:
        return UnavailableQuestion(origin_turn=row[4], question_turn=row[5]), row[2]
    payload = capability.restore(row[0])
    if (payload.origin_turn, payload.question_turn) != (row[4], row[5]):
        raise ApplicationStateConflictError("Question revision differs from its objective")
    return payload, row[2]


def visible_question(conn, world_id, conversation_id, actor, observed_reply_id, *, before_sequence=None):
    """Resolve the conversation as seen at Send, even across intervening ordinary replies."""
    if observed_reply_id is None:
        return None, None
    row = conn.execute(
        """SELECT CASE WHEN last_change.outcome='question' THEN last_change.turn_id END,
                       CASE WHEN last_change.outcome='question' THEN last_change.capability END
           FROM agent.turn visible
           LEFT JOIN LATERAL (
              SELECT c.turn_id, c.outcome, c.capability FROM agent.turn prior
              JOIN agent.objective_transition c USING (turn_id)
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
    return row[0], row[1]


def claim_question(conn, turn, actor, question_turn, *, continuation=None):
    """Caller holds the conversation lock through the claim."""
    if conn.execute(
        """SELECT 1 FROM agent.turn t JOIN agent.capability_claim g USING (turn_id)
           WHERE t.world_id=%s AND t.conversation_id=%s AND t.status='running'
             AND t.claim_expires_at > clock_timestamp()""",
        (turn.world_id, turn.conversation_id),
    ).fetchone():
        raise ApplicationStateConflictError("A capability request is already being handled in this conversation")
    pending, instruction = current_question(conn, turn.world_id, turn.conversation_id, actor, accepted_at=turn.accepted_at)
    if question_turn != (pending.question_turn if pending else None):
        raise ApplicationStateConflictError("This reply does not belong to the current pending question")
    if pending and getattr(turn, "user_text", None) == instruction and (
            continuation is None or continuation.change != "unresolved"):
        raise ApplicationStateConflictError("An unchanged request cannot settle a pending question")
    return pending, question_turn


def recovered_transition(conn, turn, *, outcome):
    """Only the exact question transferred to the recovered root may be closed."""
    row = conn.execute(
        """SELECT c.turn_id, g.actor_key, g.capability FROM agent.capability_claim g
           JOIN agent.objective_transition c ON c.turn_id=g.answer_to AND c.actor_key=g.actor_key
           JOIN agent.turn q ON q.turn_id=c.turn_id
           WHERE g.turn_id=%s AND q.world_id=%s AND q.conversation_id=%s""",
        (turn.effect_root, turn.world_id, turn.conversation_id),
    ).fetchone()
    if not row:
        return None
    current, _ = current_question(conn, turn.world_id, turn.conversation_id, row[1])
    if current is not None and current.question_turn == row[0]:
        return Transition(capability=row[2], actor_key=row[1], previous_question=row[0], outcome=outcome)
    return None


def commit_atomic(conn, turn, transition, command, subject, answer):
    """The caller supplies frozen inputs, never an implementation or a success flag."""
    registration = catalog.CAPABILITIES.get(transition.capability)
    owner = registration.atomic if registration else None
    if (not owner or type(command) is not owner.command_type or not subject
            or transition.actor_key != actor_key(subject) or transition.outcome != "committed"
            or turn.provenance.surface_id not in registration.surfaces
            or not turn.provenance.capability_reply or turn.effect_root != turn.turn_id):
        raise ApplicationStateConflictError("No matching atomic operation")
    dispatch = Dispatch(capability=transition.capability, turn_id=turn.turn_id, attempt=turn.attempt)
    if getattr(command, "dispatch", None) != dispatch:
        raise ApplicationStateConflictError("Frozen operation belongs to a different claim")
    dispatch.authorize(conn, turn.world_id, subject)
    expected = owner.commit(conn, turn, command, subject, answer)
    # Equal visible text can describe separate objects or different revisions.
    actual = owner.load(conn, turn.world_id, turn.conversation_id, {turn.turn_id: answer})[turn.turn_id]
    if type(expected) is not owner.receipt_type or actual.change.undo is not None or actual != expected:
        raise ApplicationStateConflictError("The saved effect did not match its receipt")


def append_transition(conn, turn, change: Transition):
    previous, _ = current_question(conn, turn.world_id, turn.conversation_id, change.actor_key)
    if (previous.question_turn if previous else None) != change.previous_question:
        raise ApplicationStateConflictError("The pending question has changed")
    pending = change.pending
    owner = catalog.CAPABILITIES.get(change.capability)
    if not owner or (pending and not owner.owns(pending)):
        raise ApplicationStateConflictError("Wrong question payload")
    if pending:
        # Reject unvalidated model_copy updates before they can poison later admission.
        try:
            restored = owner.restore(pending.model_dump(mode="json"))
        except ValueError as exc:
            raise ApplicationStateConflictError("Invalid saved question") from exc
        if restored != pending:
            raise ApplicationStateConflictError("Saved question changed during serialization")
    root = turn.effect_root
    claim = conn.execute(
        """SELECT origin_turn, opening->'continuation', grant_basis FROM agent.capability_claim
           WHERE turn_id=%s AND actor_key=%s AND capability=%s AND answer_to IS NOT DISTINCT FROM %s""",
        (root, change.actor_key, change.capability, change.previous_question),
    ).fetchone()
    if not claim or (pending and pending.origin_turn != claim[0]):
        raise ApplicationStateConflictError("Transition does not match the admitted objective")
    if pending and type(pending) is owner.proposal_type and claim[2] != "preview":
        raise ApplicationStateConflictError("Only a preview can offer Apply")
    if pending and (pending.question_turn != turn.turn_id or pending.origin_turn not in
                    (turn.turn_id, previous.origin_turn if previous else turn.turn_id)):
        raise ApplicationStateConflictError("Wrong pending question owner")
    if pending and previous and pending.origin_turn == previous.origin_turn:
        if not owner.owns(previous):
            raise ApplicationStateConflictError("Wrong question owner")
        decision = owner.reply_type.model_validate(claim[1])
        expected = previous.successor(turn, decision, pending)
        if pending != expected:
            raise ApplicationStateConflictError("A repeated question cannot change a settled fact")
    conn.execute(
        """INSERT INTO agent.objective_transition
           (turn_id, capability, actor_key, previous_question, outcome, pending)
           VALUES (%s, %s, %s, %s, %s, %s)""",
        (turn.turn_id, change.capability, change.actor_key, change.previous_question, change.outcome,
         Jsonb(pending.model_dump(mode="json")) if pending else None),
    )
