"""Bind a review suggestion to the World turn that requested it. Never grant Save."""
from typing import Literal
from uuid import UUID

from pydantic import Field

from application_state.build_proposal.types import (
    BuildProposalOrigin, BuildProposalReservation, BuildProseBoundaryReservation,
    BuildProseBoundaryTarget, BuildWriteCapability,
)
from application_state.errors import ApplicationStateConflictError, ApplicationStateValidationError
from . import types as t
from .build_placement import BuildPlacement
from .jev_retrieval_contract import RetrievalDialogue
from .placement_history import placement_history
from .plan_authoring import Frozen, digest
from .surface_action_catalog import BUILD_SUGGESTIONS


def build_opening(execution):
    from .native_execution import NativeWorldActionV1
    from .native_retrieval import NativeRetrievalSelectedV1

    if type(execution.policy.action) is NativeWorldActionV1:
        opening = next((row for row in execution.events if isinstance(row, NativeRetrievalSelectedV1)), None)
        if type(opening) is NativeRetrievalSelectedV1 and opening.world_action in BUILD_SUGGESTIONS:
            return opening
    return None


class BuildReservation(Frozen):
    opening_id: UUID
    turn_id: UUID
    client_turn_id: UUID
    attempt: int = Field(strict=True, ge=1)
    baseline: t.ConversationBaseline
    editor: BuildWriteCapability
    title: str = Field(max_length=512)
    insertion_context_format: Literal["page_v1"] | None = Field(default=None, exclude_if=lambda v: v is None)
    history_format: Literal["complete_v2"] | None = Field(default=None, exclude_if=lambda v: v is None)
    dialogue: tuple[RetrievalDialogue, ...]
    answers: dict[str, str]
    arguments_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")

    def resolve(self, execution):
        opening = build_opening(execution)
        if opening is None or opening.event_id != self.opening_id:
            raise ValueError("Missing original Build suggestion choice")
        intent = execution.policy.action.intent
        origin, basis = intent.origin_work, self.editor.basis
        active = self.baseline.expected_active_conversation_id
        if (intent.surface_id != "build" or not origin or origin.work.kind != "build"
                or intent.working_text or intent.client_work_state != "none"
                or self.baseline.question_answer or self.baseline.retry_discussion
                or (intent.world_id, origin.work.object_id, origin.work.expected_revision,
                    origin.work.expected_content_sha256)
                != (basis.world_id, basis.document_id, basis.registry_revision, basis.content_sha256)
                or active not in (None, self.editor.conversation_id)
                or self.editor.expected_pointer_revision != self.baseline.expected_pointer_revision + int(active is None)
                or self.editor.idempotency_key != t.world_turn_key(intent.world_id, str(self.client_turn_id))
                or placement_history(self.dialogue, legacy=self.history_format is None) != [row.model_dump() for row in self.dialogue]):
            raise ValueError("Build placement differs from its submitted origin")
        placement = BuildPlacement(opening, self.editor, question=intent.message,
                                   dialogue=self.dialogue, title=self.title)
        target = placement.resolve(self.answers)
        if target is None or self.arguments_sha256 != argument_digest(placement, self.editor, self.answers):
            raise ValueError("Build placement requires one exact original target")
        return placement, target

    def require_identity(self, *, turn_id, attempt, conversation_id, idempotency_key):
        if (turn_id, attempt, conversation_id, idempotency_key) != (
                self.turn_id, self.attempt, self.editor.conversation_id, self.editor.idempotency_key):
            raise ValueError("Build placement belongs to a different World turn")

    def require_turn(self, conn, turn, authorize):
        from .repository import get_turn_conversation_baseline_hash, get_world_state

        self.require_identity(turn_id=turn.turn_id, attempt=turn.attempt, conversation_id=turn.conversation_id,
                              idempotency_key=turn.idempotency_key)
        if not callable(authorize) or authorize(turn.world_id) is not None:
            raise ApplicationStateConflictError("Build suggestion access changed")
        pointer = get_world_state(conn, turn.world_id)
        if (not pointer or (pointer.active_conversation_id, pointer.revision)
                != (turn.conversation_id, self.editor.expected_pointer_revision)):
            raise ApplicationStateConflictError("Build suggestion conversation changed")
        if (turn.status != "running" or turn.world_id != self.editor.basis.world_id
                or get_turn_conversation_baseline_hash(conn, turn.turn_id) != t.request_fingerprint(self.baseline)):
            raise ApplicationStateValidationError("Build suggestion admission changed")

    def reservation(self, execution):
        """Reconstruct only the chosen proposal authority, excluding every unused offer."""
        _, target = self.resolve(execution)
        editor = self.editor
        origin = BuildProposalOrigin(client_turn_id=self.client_turn_id, durable_turn_id=self.turn_id,
            turn_attempt=self.attempt, broker_operation_id=str(self.opening_id), arguments_sha256=self.arguments_sha256)
        common = dict(origin=origin, instruction=execution.policy.action.intent.message, basis=editor.basis,
            conversation_id=editor.conversation_id, idempotency_key=editor.idempotency_key,
            expected_pointer_revision=editor.expected_pointer_revision)
        if isinstance(target, BuildProseBoundaryTarget):
            return BuildProseBoundaryReservation(**common, prose_target=target)
        return BuildProposalReservation(**common,
            page_body_offer=editor.page_body_offer if target == "page_body" else None,
            page_end_offer=editor.page_end_offer if target == "page_end" else None)

    def writer_work(self, execution, *, dialogue, **identity):
        self.require_identity(**identity)
        if placement_history(dialogue, legacy=self.history_format is None) != [
                row.model_dump() for row in self.dialogue]:
            raise ValueError("Build placement dialogue changed")
        placement, target = self.resolve(execution)
        draft = self.editor.draft_markdown
        if isinstance(target, BuildProseBoundaryTarget):
            alias = target.alias.split(":")[0]
            anchor = next(p for p in placement.catalog.passages if p.alias == alias)
            return dict(target=target.operation, passage=anchor.passage, headings=list(anchor.headings))
        if target == "selection":
            return dict(target=target, passage=self.editor.basis.selection.text)
        # Historical authorizations must reproduce the exact original writer input.
        context = {"page": draft} if self.insertion_context_format == "page_v1" else {}
        if target == "page_end":
            return dict(target=target, **(context or {"ending": draft[-1200:]}))
        if target == "caret":
            if not placement.catalog:
                return dict(target=target, surrounding_text="unavailable", **context)
            from .plan_authoring import strict_json
            from .plan_slot_layout import insertion_context

            nodes = strict_json(self.editor.boundary_editor_json)["content"]
            return dict(target=target, **context, **insertion_context(nodes, self.editor.basis.caret))
        return dict(target=target, page=draft)


class BuildWriterBinding(Frozen):
    placement: BuildReservation
    payload_utf8_bytes: int = Field(strict=True, gt=0)


def argument_digest(placement, editor, answers):
    return digest(dict(request=placement.request.model_dump(mode="json"), answers=answers,
                       editor=editor.model_dump(mode="json")))
