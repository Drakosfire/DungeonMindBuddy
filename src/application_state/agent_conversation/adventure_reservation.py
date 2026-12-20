"""Bind one selected World suggestion to its actual Adventure editor and owner."""
from uuid import UUID

from pydantic import Field

from application_state.errors import ApplicationStateValidationError
from . import types as t
from .adventure_placement import AdventureCapture, Placement
from .jev_retrieval_contract import RetrievalDialogue, _recent_pairs
from .plan_authoring import Frozen, PlanAuthoringBasisV1, digest
from .surface_action_catalog import ADVENTURE_SUGGESTIONS


def suggestion_opening(execution):
    from .native_execution import NativeWorldActionV1
    from .native_retrieval import NativeRetrievalSelectedV1

    if type(execution.policy.action) is NativeWorldActionV1:
        opening = next((row for row in execution.events if isinstance(row, NativeRetrievalSelectedV1)), None)
        if opening and opening.world_action in ADVENTURE_SUGGESTIONS:
            return opening
    return None


def require_card_origin(intent, editor):
    origin = intent.origin_work
    if origin and origin.text_selection:
        if editor.capture.target_kind != "replace_selection":
            raise ApplicationStateValidationError("Adventure placement requires its original text selection")
        return
    if not origin or _focus(editor.capture.playable_target) != _focus(origin.playable_target):
        raise ApplicationStateValidationError("Adventure placement differs from its submitted origin")


class AdventureReservation(Frozen):
    """Host proof for a reviewable change. This carries no permission to Save."""
    opening_id: UUID
    turn_id: UUID
    attempt: int = Field(strict=True, ge=1)
    baseline: t.ConversationBaseline
    basis: PlanAuthoringBasisV1
    editor: AdventureCapture
    dialogue: tuple[RetrievalDialogue, ...] = Field(max_length=6)
    answers: dict[str, str]
    target_capture_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")

    def fingerprint(self):
        return digest(self.model_dump(mode="json", by_alias=True))

    def resolve(self, execution):
        opening = suggestion_opening(execution)
        if opening is None or opening.event_id != self.opening_id:
            raise ApplicationStateValidationError("Missing original Adventure suggestion choice")
        intent = execution.policy.action.intent
        require_card_origin(intent, self.editor)
        origin, basis, original = intent.origin_work, self.basis, self.editor.capture
        if (intent.surface_id != "plan" or not origin or intent.working_text or intent.pending_scene
                or self.baseline.question_answer or self.baseline.retry_discussion
                or (intent.world_id, origin.work.object_id, origin.work.expected_revision,
                    origin.work.expected_revision_n, origin.work.expected_content_sha256) != (
                    basis.world_id, basis.document_id, basis.object_revision, basis.revision_n, basis.content_sha256)
                or (original.world_id, original.document_id, original.base_revision, original.base_content_sha256)
                != (basis.world_id, basis.document_id, basis.object_revision, basis.content_sha256)
                or _recent_pairs(self.dialogue) != [row.model_dump() for row in self.dialogue]):
            raise ApplicationStateValidationError("Adventure placement differs from its submitted origin")
        placement = Placement(opening, self.editor, question=intent.message, dialogue=self.dialogue)
        outcome, target = placement.resolve(self.answers)
        if outcome != "unique" or target is None or target.sha256 != self.target_capture_sha256:
            raise ApplicationStateValidationError("Adventure placement requires one exact target")
        return opening, target

    def writer_work(self, execution, *, turn_id, attempt, conversation_id, idempotency_key, dialogue):
        """Only the selected prose and operation reach the writer. No editor JSON or pins."""
        _, target = self.resolve(execution)
        if ((turn_id, attempt, conversation_id, idempotency_key)
                != (self.turn_id, self.attempt, target.conversation_id, target.idempotency_key)
                or _recent_pairs(tuple(RetrievalDialogue.model_validate(row) for row in dialogue))
                != [row.model_dump() for row in self.dialogue]):
            raise ValueError("Adventure writer differs from its original request")
        return _fragment_work(self.editor, target)

    def require_turn(self, conn, turn, capture):
        from .native_context import SurfaceNativeContextReceiptV1
        from .native_execution import SurfaceNativeExecutionV1
        from .repository import get_turn_conversation_baseline_hash

        receipt, execution = turn.graph_context_receipt, turn.graph_context_execution
        pointer = self.baseline.expected_pointer_revision
        active = self.baseline.expected_active_conversation_id
        if (type(receipt) is not SurfaceNativeContextReceiptV1 or type(execution) is not SurfaceNativeExecutionV1
                or turn.status != "running" or (turn.turn_id, turn.attempt) != (self.turn_id, self.attempt)
                or active not in (None, turn.conversation_id)
                or (capture.conversation_id, capture.expected_pointer_revision, capture.idempotency_key)
                != (turn.conversation_id, pointer + int(active is None), turn.idempotency_key)
                or get_turn_conversation_baseline_hash(conn, turn.turn_id) != t.request_fingerprint(self.baseline)):
            raise ApplicationStateValidationError("Adventure placement belongs to another submission")
        opening, target = self.resolve(execution)
        if target != capture:
            raise ApplicationStateValidationError("Adventure placement cannot transfer to a different editor")
        return opening


def _insertion_context(target):
    """Project nearby prose, counting UTF-16 text units and ProseMirror node edges."""
    from .plan_authoring import strict_json
    from .plan_slot_layout import prose_editor_node_size

    def text(node):
        if node["type"] == "text":
            return node["text"]
        if node["type"] in {"hardBreak", "horizontalRule", "mediaImage"}:
            return "\n"
        return "\n" + "".join(text(child) for child in node.get("content", [])) + "\n"

    nodes = strict_json(target.editor_json).get("content", [])
    position = (sum(prose_editor_node_size(node) for node in nodes[:target.root_boundary])
                if target.target_kind == "insert_at_boundary" else target.from_)
    prose = "".join(text(node) for node in nodes).encode("utf-16-le")
    split = 2 * position
    if split > len(prose):
        raise ValueError("Insertion lies outside the captured Adventure")
    return dict(preceding_text=prose[:split].decode("utf-16-le").strip()[-360:],
                following_text=prose[split:].decode("utf-16-le").strip()[:360])


def _fragment_work(editor, target):
    focus = {"kind": target.target_kind}
    if target.playable_target:
        focus.update(playable_body=target.playable_target.body_markdown,
                     instruction="Return the complete edited card body once. Preserve unchanged blocks in order.")
    elif target.target_kind == "replace_selection":
        focus.update(selected_text=target.selected_text,
                     instruction="Return only the replacement text. Preserve everything outside the selection.")
    else:
        focus["instruction"] = "Insert only new material. Leave the surrounding passages intact."
        if target.target_kind == "insert_at_slot_boundary":
            from .plan_composed_targeting import ComposedPlanPlacementCatalogV1
            catalog = ComposedPlanPlacementCatalogV1.freeze(editor.capture)
            paragraph = catalog.paragraph_for(target.slot_address)
            focus.update(existing_paragraph_text=paragraph.text,
                         location=f"Immediately {target.slot_address.relation} the paragraph in its {paragraph.column}",
                         instruction="Insert only new prose paragraphs. Leave the existing paragraph and layout intact.")
        else:
            focus["location"] = _insertion_context(target)
    work = {"requested_work": "write_current_page", "focused_edit_target": focus}
    if target.target_kind.startswith("insert_"):
        work["current_page_draft"] = {"markdown": target.draft_markdown}
    return work


def _focus(target):
    return (target.kind, target.id) if target else None
