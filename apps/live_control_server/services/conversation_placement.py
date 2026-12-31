"""Ask a registered editor for placement only after the shared World choice."""
import asyncio
import logging
from concurrent.futures import Future
from types import SimpleNamespace
from uuid import UUID

from application_state.agent_conversation.adventure_placement import AdventureCapture, Placement
from application_state.agent_conversation.adventure_reservation import AdventureReservation, require_card_origin, suggestion_opening
from application_state.agent_conversation.jev_retrieval_contract import RetrievalDialogue
from application_state.agent_conversation.placement_history import placement_history
from application_state.agent_conversation.plan_authoring import PlanAuthoringBasisV1
from .action_arguments import decide_arguments
from application_state.agent_conversation.build_placement import BuildPlacement
from application_state.agent_conversation.build_reservation import BuildReservation, argument_digest, build_opening
from application_state.build_proposal.types import BuildWriteCapability
from .discussion_draft import AdventureTarget, BuildTarget


def available(adapter):
    """A registration offers a destination, never a condition for sending."""
    request = adapter.request
    baseline = getattr(request, "conversation_baseline", None)
    return bool(baseline and not baseline.retry_discussion and not baseline.question_answer
        and request.world_question and request.surface.surface_id in ("plan", "build")
        and request.client_work_state == "none" and request.origin_work and not request.working_text
        and not request.pending_scene and not request.retry_of
        and getattr(adapter, "draft_reader", None) is not None
        and callable(getattr(adapter, "resolve_saved_context", None))
        and callable(getattr(adapter, "authorize_saved_context", None)))


def _basis(adapter, turn, *, intent=None):
    if intent is None:
        intent = turn.graph_context_execution.policy.action.intent
    if (intent.origin_work != adapter.request.origin_work or intent.surface_instance_id != adapter.request.surface.instance_id
            or adapter.authorize_saved_context(turn.world_id) is not None):
        raise ValueError("Suggestion origin unavailable")
    # Placement reads the same pinned page as discussion. A plain page
    # need not be enrolled for processing to receive an editor suggestion.
    resolve = adapter.resolve_saved_context
    if intent.surface_id == "build":
        resolve = getattr(adapter, "resolve_discussion_page", resolve)
    work = resolve(adapter.request, {"kind":"world", "id":turn.world_id})
    if intent.surface_id == "build":
        page = work.build_source
        pin = intent.origin_work.work
        if (work.owner_kind != "world" or work.owner_id != turn.world_id or work.changed_since_expected
                or (page.world_id, page.document_id, page.revision, page.content_sha256) != (
                    turn.world_id, pin.object_id, pin.expected_revision, pin.expected_content_sha256)
                or adapter.authorize_saved_context(turn.world_id) is not None):
            raise ValueError("Build revision unavailable")
        return page
    basis = PlanAuthoringBasisV1.model_validate({
        name:getattr(work.content_basis, name) for name in PlanAuthoringBasisV1.model_fields})
    submitted = intent.origin_work.work
    if ((basis.world_id, basis.document_id, basis.object_revision, basis.revision_n, basis.content_sha256)
            != (turn.world_id, submitted.object_id, submitted.expected_revision, submitted.expected_revision_n,
                submitted.expected_content_sha256) or adapter.authorize_saved_context(turn.world_id) is not None):
        raise ValueError("Adventure revision unavailable")
    return basis


async def _capture(adapter, turn, basis, *, saved_boundary=False):
    from .plan_source_turn import _DRAFT_WAIT_SECONDS

    baseline = adapter.request.conversation_baseline
    surface = turn.provenance.surface_id
    build = surface == "build"
    target_type = BuildTarget if build else AdventureTarget
    target = target_type(**({"saved_boundary": True} if build and saved_boundary else {}),
        conversation_id=turn.conversation_id, document_id=basis.document_id,
        revision=basis.revision if build else basis.object_revision, content_sha256=basis.content_sha256,
        pointer_revision=baseline.expected_pointer_revision + int(baseline.expected_active_conversation_id is None))
    pending = Future()
    try:
        adapter.draft_reader.call_soon_threadsafe(pending, turn.world_id, turn.turn_id, turn.attempt,
            surface, turn.provenance.surface_instance_id, purpose=f"{surface}_authoring", target=target)
        editor = await asyncio.wait_for(asyncio.wrap_future(pending), timeout=_DRAFT_WAIT_SECONDS)
    finally:
        pending.cancel()
    if build:
        if (type(editor) is BuildWriteCapability and editor.basis.visibility == basis.visibility_state
                and target.matches(editor, turn.world_id, adapter.request.turn_id)):
            return editor
        return None
    if type(editor) is not AdventureCapture or not target.matches(editor.capture, turn.world_id, adapter.request.turn_id):
        return None
    return editor


async def build_selection(adapter, turn):
    """Private reference for an edit, never a destination or write capability."""
    if not available(adapter) or turn.provenance.surface_id != "build":
        return None
    from application_state.agent_conversation.types import (
        WorldQuestionIntentV1, submitted_turn_intent_fingerprint_v2,
    )
    intent = adapter.submitted_intent
    if (not isinstance(intent, WorldQuestionIntentV1) or intent.surface_id != "build"
            or intent.world_id != turn.world_id or not intent.origin_work or not intent.origin_work.text_selection
            or submitted_turn_intent_fingerprint_v2(intent) != turn.submitted_intent_fingerprint_v2):
        return None
    page = _basis(adapter, turn, intent=intent)
    editor = await _capture(adapter, turn, page)
    if editor is None or not editor.basis.selection:
        return None
    if _basis(adapter, turn, intent=intent) != page:
        return None
    return editor.basis.selection.text


async def prepare(adapter, driver, rules, proof, *, transport, api_key):
    fence = adapter.fence
    turn = fence.turn
    opening = suggestion_opening(turn.graph_context_execution) or build_opening(turn.graph_context_execution)
    if not opening or not available(adapter):
        return

    def access(conn, current):
        return current.world_id == turn.world_id and adapter.authorize_saved_context(current.world_id) is None

    def renew():
        fence.renewer.renew_now()
        if not access(None, fence.turn):
            raise ValueError("Suggestion access changed")

    try:
        basis = _basis(adapter, turn)
        editor = await _capture(adapter, turn, basis)
        if editor is None:
            return
        dialogue = tuple(RetrievalDialogue.model_validate(row) for row in proof["dialogue"])
        build = type(editor) is BuildWriteCapability
        if build:
            client_id = UUID(adapter.request.turn_id)
            placement = BuildPlacement(opening, editor, question=turn.user_text, dialogue=dialogue, title=basis.title[:512],
                                       explicit_caret=True)
        else:
            require_card_origin(turn.graph_context_execution.policy.action.intent, editor)
            placement = Placement(opening, editor, question=turn.user_text, dialogue=dialogue)
        context = SimpleNamespace(renew=renew, trace=fence.trace, calls=driver.calls,
            transport=transport, api_key=api_key,
            observe=adapter.context_capture.observe if adapter.context_capture else None)
        answers = await decide_arguments(context, placement.request, lambda *_: {})
        if build:
            if placement.resolve(answers) is None:
                return
            bound = BuildReservation(opening_id=opening.event_id, turn_id=turn.turn_id, attempt=turn.attempt,
                client_turn_id=client_id, baseline=adapter.request.conversation_baseline.model_dump(),
                editor=editor, title=basis.title[:512], placement_format="explicit_caret_v1",
                history_format="complete_v2", dialogue=placement_history(dialogue), answers=answers,
                arguments_sha256=argument_digest(placement, editor, answers))
            # Keep unusable placement out of writer authorization. Chat still proceeds.
            bound.writer_work(turn.graph_context_execution, turn_id=turn.turn_id, attempt=turn.attempt,
                idempotency_key=turn.idempotency_key, conversation_id=turn.conversation_id, dialogue=dialogue)
            proof["build_suggestion"] = bound
            return
        status, target = placement.resolve(answers)
        if status != "unique" or target is None:
            return
        witness = AdventureReservation(opening_id=opening.event_id, turn_id=turn.turn_id, attempt=turn.attempt,
            baseline=adapter.request.conversation_baseline.model_dump(), basis=basis, editor=editor,
            history_format="complete_v2", dialogue=placement_history(dialogue), answers=answers, target_capture_sha256=target.sha256)
        action, _ = adapter.service.reserve_plan_authoring_action(capture=target, turn_id=turn.turn_id,
            expected_revision=fence.turn.revision, adventure=witness, authorize_current_access=access)
    except Exception as exc:
        # The writer can still help in chat. Keep draft bytes and exception details off its wire.
        logging.getLogger(__name__).warning("World suggestion unavailable (%s)", type(exc).__name__)
        return
    rules.authoring = (action, target)
    proof["adventure"] = witness
