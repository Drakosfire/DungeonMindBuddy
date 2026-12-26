"""Bind a conversation choice to an offered private cue or new tracked record."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal
from uuid import UUID, uuid5

from psycopg.rows import dict_row, tuple_row
from psycopg.types.json import Jsonb
from pydantic import Field, model_validator

from application_state.agent_conversation.action_change import InverseReceipt, SavedLooseEnd, VerifiedChange
from application_state.agent_conversation.collaboration import Closed
from application_state.agent_conversation.objective_evidence import ObjectiveGap
from application_state.errors import ApplicationStateConflictError, ApplicationStateIntegrityError

from application_state.loose_ends.types import Reason, SceneContext, ThreadText, Title

if TYPE_CHECKING:
    from application_state.agent_conversation.conversation_objective import Dispatch

KEY = "loose_end_opportunities"
Action = Literal["pin", "track"]


class OfferedIdea(Closed):
    title: Title
    idea: Reason
    already_tracked: bool


class OpportunityReply(Closed):
    question_turn: UUID
    turn_id: UUID
    change: Literal["select", "cancel", "reject", "unresolved"]
    key: UUID | None = None

    def validate_for(self, pending, turn_id):
        if (self.turn_id != turn_id or self.question_turn != pending.question_turn
                or self.turn_id == self.question_turn or (self.change == "select") != (self.key is not None)
                or (self.key is not None and self.key not in pending.options())):
            raise ValueError("Unbound opportunity choice")


class PendingOpportunity(ObjectiveGap):
    scene: SceneContext | None
    scene_title: str | None
    ideas: tuple[OfferedIdea, ...] = Field(min_length=1, max_length=4)

    @model_validator(mode="after")
    def has_action(self):
        if (self.scene is None) != (self.scene_title is None) or not self.options() or self.searches:
            raise ValueError("Opportunity choices require available private work")
        return self

    def options(self) -> dict[UUID, tuple[OfferedIdea, Action]]:
        offered = {}
        for index, idea in enumerate(self.ideas):
            if self.scene:
                offered[uuid5(self.question_turn, f"pin:{index}")] = idea, "pin"
            if not idea.already_tracked:
                offered[uuid5(self.question_turn, f"track:{index}")] = idea, "track"
        return offered

    def selection(self, *, question_turn, key, turn_id):
        selected = OpportunityReply(question_turn=question_turn, turn_id=turn_id, change="select", key=key)
        selected.validate_for(self, turn_id)
        return selected

    def card(self, *, preview=False):
        return dict(
            question_turn=str(self.question_turn), mode="choose",
            prompt="Would you like to keep one of these ideas?",
            preview=self.scene_title or "Adventure opportunities",
            consequence="Pinning saves a private scene cue. Tracking adds a GM ledger record.",
            choices=[dict(key=str(key), name=idea.title, kind="Pin to card" if action == "pin" else "Track in ledger",
                          detail="", view=None) for key, (idea, action) in self.options().items()],
        )


@dataclass(frozen=True)
class ApplyOpportunity:
    dispatch: Dispatch
    key: UUID


def owner_subject(subject: str) -> str | None:
    return subject.removeprefix("hosted_dms:") if subject.startswith("hosted_dms:") else None


def answer_for(idea: OfferedIdea, action: Action) -> str:
    if action == "pin":
        return f"Pinned {idea.title} as a private cue on the saved Adventure card."
    return f"Added {idea.title} to the private Loose Ends ledger."


def _offered_choice(conn, turn, command: ApplyOpportunity, subject: str):
    from application_state.agent_conversation.conversation_objective import actor_key

    with conn.cursor(row_factory=tuple_row) as cur:
        row = cur.execute("""
            SELECT q.pending, c.opening->'continuation' AS continuation
            FROM agent.capability_claim c
            JOIN agent.objective_transition q ON q.turn_id = c.answer_to AND q.actor_key = c.actor_key
            JOIN agent.turn prior ON prior.turn_id = q.turn_id
            WHERE c.turn_id = %s AND c.actor_key = %s AND c.capability = %s
              AND q.capability = c.capability AND q.outcome = 'question'
              AND prior.world_id = %s AND prior.conversation_id = %s
            """, (turn.turn_id, actor_key(subject), KEY, turn.world_id, turn.conversation_id)).fetchone()
    if row is None:
        raise ApplicationStateConflictError("The original opportunity is unavailable.")
    pending = PendingOpportunity.model_validate(row[0])
    reply = OpportunityReply.model_validate(row[1])
    reply.validate_for(pending, turn.turn_id)
    if reply.change != "select" or reply.key != command.key:
        raise ApplicationStateConflictError("The selected action differs from the offered opportunity.")
    idea, action = pending.options()[command.key]
    return pending, idea, action


def commit(conn, turn, command: ApplyOpportunity, subject: str, answer: str) -> SavedLooseEnd:
    from application_state.loose_ends import opportunities, scene_pins, service

    pending, idea, action = _offered_choice(conn, turn, command, subject)
    if answer != answer_for(idea, action):
        raise ApplicationStateConflictError("The Loose Ends reply differs from the selected action.")
    effect_id = turn.turn_id
    playable_id = scene_id = None
    with conn.cursor(row_factory=dict_row) as cur:
        service._require_world(cur, turn.world_id, owner_subject(subject), lock=True)
        if action == "pin":
            scene = pending.scene
            opportunities.scene_context(conn, turn.world_id, scene, lock=True)
            playable_id = scene_pins._scene_source(conn, turn.world_id, scene.surface, scene.work_id, scene.scene_id)
            scene_id = scene.scene_id
            scene_pins.save_idea(cur, (turn.world_id, playable_id, scene_id),
                                 scene_pins.IdeaCue(cue_id=effect_id, title=idea.title, cue=idea.idea))
        else:
            service._insert(cur, turn.world_id, effect_id, ThreadText(title=idea.title, description=idea.idea), subject)
        receipt = SavedLooseEnd(turn_id=turn.turn_id, effect_id=effect_id, action=action, title=idea.title,
                               playable_id=playable_id, scene_id=scene_id, change=VerifiedChange(before=None, after=answer))
        cur.execute("""
            INSERT INTO loose_ends.conversation_effect (turn_id, world_id, conversation_id, receipt)
            VALUES (%s, %s, %s, %s)
            """, (turn.turn_id, turn.world_id, turn.conversation_id, Jsonb(receipt.model_dump(mode="json"))))
    return receipt


def read_receipts(conn, world, conversation, answers):
    with conn.cursor(row_factory=tuple_row) as cur:
        rows = cur.execute("""
            SELECT turn_id, receipt FROM loose_ends.conversation_effect
            WHERE world_id = %s AND conversation_id = %s AND turn_id = ANY(%s)
            """, (world, conversation, list(answers))).fetchall()
    receipts = {ident: SavedLooseEnd.model_validate(value) for ident, value in rows}
    if any(actual.change.after != answers[ident] for ident, actual in receipts.items()):
        raise ApplicationStateIntegrityError("The retained Loose Ends receipt differs from the original reply.")
    return receipts


def verified_change(turn):
    receipt = getattr(turn, "saved_loose_end", None)
    return receipt.change if receipt else None


def undo(conn, world, turn, root, principal, key):
    from application_state.loose_ends import service

    with conn.cursor(row_factory=dict_row) as cur:
        service._require_world(cur, world, owner_subject(principal.subject), lock=True)
        cur.execute("SELECT receipt FROM loose_ends.conversation_effect WHERE world_id = %s AND turn_id = %s FOR UPDATE",
                    (world, root))
        row = cur.fetchone()
        if row is None or root != turn:
            raise ApplicationStateConflictError("The original Loose Ends action is unavailable.")
        receipt = SavedLooseEnd.model_validate(row["receipt"])
        if receipt.change.undo:
            return receipt.change.undo
        if receipt.action == "pin":
            cur.execute("""
                DELETE FROM loose_ends.scene_pin WHERE world_id = %s AND playable_id = %s AND scene_id = %s
                  AND cue_id = %s AND thread_id IS NULL
                """, (world, receipt.playable_id, receipt.scene_id, receipt.effect_id))
            if not cur.rowcount:
                raise ApplicationStateConflictError("The private cue was already removed.")
            message = "Removed the private scene cue."
        else:
            thread = service._thread(cur, world, receipt.effect_id, lock=True)
            if thread.status != "open" or thread.version != 1:
                raise ApplicationStateConflictError("The tracked record has changed.")
            service._change(cur, world, thread, principal.subject, "dismiss", status="dismissed",
                            reason="Undid tracking from Buddy.")
            message = "Dismissed the tracked record."
        inverse = InverseReceipt(operation_id=key, receipt=message)
        restored = receipt.model_copy(update={"change": receipt.change.model_copy(update={"undo": inverse})})
        cur.execute("UPDATE loose_ends.conversation_effect SET receipt = %s WHERE turn_id = %s AND world_id = %s",
                    (Jsonb(restored.model_dump(mode="json")), root, world))
        return inverse
