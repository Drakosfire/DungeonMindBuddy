"""Acquire an Adventure destination only after the shared World opening selects a suggestion."""
import asyncio
import logging
from concurrent.futures import Future
from types import SimpleNamespace

from application_state.agent_conversation.adventure_placement import AdventureCapture, Placement
from application_state.agent_conversation.adventure_reservation import AdventureReservation, require_card_origin, suggestion_opening
from application_state.agent_conversation.jev_retrieval_contract import RetrievalDialogue, _recent_pairs
from application_state.agent_conversation.plan_authoring import PlanAuthoringBasisV1
from .action_arguments import decide_arguments
from .discussion_draft import AdventureTarget


def available(adapter):
    """A registration offers a destination, never a condition for sending."""
    request = adapter.request
    baseline = getattr(request, "conversation_baseline", None)
    return bool(baseline and not baseline.retry_discussion and not baseline.question_answer
        and request.world_question and request.surface.surface_id == "plan"
        and request.client_work_state == "none" and request.origin_work and not request.working_text
        and not request.pending_scene and not request.retry_of
        and getattr(adapter, "draft_reader", None) is not None
        and callable(getattr(adapter, "resolve_saved_context", None))
        and callable(getattr(adapter, "authorize_saved_context", None)))


def _basis(adapter, turn):
    intent = turn.graph_context_execution.policy.action.intent
    if (intent.origin_work != adapter.request.origin_work or intent.surface_instance_id != adapter.request.surface.instance_id
            or adapter.authorize_saved_context(turn.world_id) is not None):
        raise ValueError("Adventure origin unavailable")
    work = adapter.resolve_saved_context(adapter.request, {"kind":"world", "id":turn.world_id})
    basis = PlanAuthoringBasisV1.model_validate({
        name:getattr(work.content_basis, name) for name in PlanAuthoringBasisV1.model_fields})
    submitted = intent.origin_work.work
    if ((basis.world_id, basis.document_id, basis.object_revision, basis.revision_n, basis.content_sha256)
            != (turn.world_id, submitted.object_id, submitted.expected_revision, submitted.expected_revision_n,
                submitted.expected_content_sha256) or adapter.authorize_saved_context(turn.world_id) is not None):
        raise ValueError("Adventure revision unavailable")
    return basis


async def _capture(adapter, turn, basis):
    from .plan_source_turn import _DRAFT_WAIT_SECONDS

    baseline = adapter.request.conversation_baseline
    target = AdventureTarget(conversation_id=turn.conversation_id, document_id=basis.document_id,
        revision=basis.object_revision, content_sha256=basis.content_sha256,
        pointer_revision=baseline.expected_pointer_revision + int(baseline.expected_active_conversation_id is None))
    pending = Future()
    try:
        adapter.draft_reader.call_soon_threadsafe(pending, turn.world_id, turn.turn_id, turn.attempt,
            "plan", turn.provenance.surface_instance_id, purpose="plan_authoring", target=target)
        editor = await asyncio.wait_for(asyncio.wrap_future(pending), timeout=_DRAFT_WAIT_SECONDS)
    finally:
        pending.cancel()
    if type(editor) is not AdventureCapture or not target.matches(editor.capture, turn.world_id, adapter.request.turn_id):
        return None
    return editor


async def prepare(adapter, driver, rules, proof, *, transport, api_key):
    fence = adapter.fence
    turn = fence.turn
    opening = suggestion_opening(turn.graph_context_execution)
    if not opening or not available(adapter):
        return

    def access(conn, current):
        return current.world_id == turn.world_id and adapter.authorize_saved_context(current.world_id) is None

    def renew():
        fence.renewer.renew_now()
        if not access(None, fence.turn):
            raise ValueError("Adventure access changed")

    try:
        basis = _basis(adapter, turn)
        editor = await _capture(adapter, turn, basis)
        if editor is None:
            return
        require_card_origin(turn.graph_context_execution.policy.action.intent, editor)
        dialogue = tuple(RetrievalDialogue.model_validate(row) for row in proof["dialogue"])
        placement = Placement(opening, editor, question=turn.user_text, dialogue=dialogue)
        context = SimpleNamespace(renew=renew, trace=fence.trace, calls=driver.calls,
            transport=transport, api_key=api_key,
            observe=adapter.context_capture.observe if adapter.context_capture else None)
        answers = await decide_arguments(context, placement.request, lambda *_: {})
        status, target = placement.resolve(answers)
        if status != "unique" or target is None:
            return
        witness = AdventureReservation(opening_id=opening.event_id, turn_id=turn.turn_id, attempt=turn.attempt,
            baseline=adapter.request.conversation_baseline.model_dump(), basis=basis, editor=editor,
            dialogue=_recent_pairs(dialogue), answers=answers, target_capture_sha256=target.sha256)
        action, _ = adapter.service.reserve_plan_authoring_action(capture=target, turn_id=turn.turn_id,
            expected_revision=fence.turn.revision, adventure=witness, authorize_current_access=access)
    except Exception as exc:
        # The writer can still help in chat. Keep draft bytes and exception details off its wire.
        logging.getLogger(__name__).warning("Adventure suggestion unavailable (%s)", type(exc).__name__)
        return
    rules.authoring = (action, target)
    proof["adventure"] = witness
