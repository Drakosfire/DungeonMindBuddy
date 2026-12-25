"""Use the registered Page owner for an original-account correction from any World page."""
import asyncio
import logging
from types import SimpleNamespace

from fastapi import HTTPException
from psycopg.errors import LockNotAvailable, QueryCanceled

from application_state.agent_conversation import passage_action, revision_discovery, revision_output, revision_selection
from application_state.content import pages
from application_state.agent_conversation.conversation_objective import Dispatch, Transition, actor_key
from application_state.agent_conversation.passage_question import (
    Correction, Passage, PassageProposal, PassageTitle, PendingPassage,
)
from application_state.agent_conversation.revision_destination import RevisionLeads
from application_state.agent_conversation.surface_action_catalog import PASSAGE
from application_state.agent_conversation.types import TurnResult
from application_state.errors import (
    ApplicationStateConflictError, ApplicationStateNotFoundError, ApplicationStateValidationError,
)

from . import direct_passage, passage_wording
from .conversation_opening import Binding, Resolution
from .hosted_native_graph_access import HostedOwnerGraphPrincipal

_LOG = logging.getLogger(__name__)
_UNAVAILABLE = "I couldn’t verify the original passage. I left the page unchanged."
_STALE = "The saved account changed before I could finish. I left it unchanged."


def _allows(request, principal):
    scope = getattr(request, "owner_scope", None)
    return (isinstance(principal, HostedOwnerGraphPrincipal) and principal.role == "gm"
            and principal.auth_method == "hosted_owner" and principal.subject == f"hosted_dms:{principal.dms_subject}"
            and request.world_question and scope is not None and scope.kind == "world"
            and scope.world_id == principal.managed_world_id == request.graph_request.world_id
            and request.retry_of is None and request.working_text is None and not request.reviewed_step
            and not request.plan_requested_operation and not request.clarification_choice
            and not request.native_statement_selection)


def _can_start(adapter):
    return callable(getattr(adapter, "authorize_saved_context", None))


def _authorize(adapter, world):
    if (not _allows(adapter.request, adapter.native_principal) or world != adapter.request.owner_scope.world_id
            or not _can_start(adapter) or adapter.authorize_saved_context(world) is not None):
        raise HTTPException(status_code=403)


def _action(adapter, calls, transport):
    fence = adapter.fence

    def renew():
        fence.renewer.renew_now()
        _authorize(adapter, fence.turn.world_id)

    return SimpleNamespace(renew=renew, trace=fence.trace, calls=calls, transport=transport,
                           observe=adapter.context_capture.observe if adapter.context_capture else None)


async def _resolve(adapter, calls, transport, pending, instruction):
    from application_state.agent_conversation.passage_question import PassageReply

    bound = adapter.request.conversation_baseline.question_answer is not None
    if not bound and adapter.request._admission.observed_reply_id != pending.question_turn:
        return None
    turn = adapter.fence.turn
    try:
        if instruction != pending.correction.user_utterance:
            raise ValueError("The original instruction changed")
        if isinstance(pending, PassageTitle):
            matches = set()
            if not getattr(adapter.request, "authored_references", None):
                _authorize(adapter, turn.world_id)
                with pages.page_read_snapshot() as conn:
                    matches = revision_discovery.matching_page_ids(conn, turn.world_id, turn.user_text)
            if len(matches) == 1:
                return PassageReply(question_turn=pending.question_turn, turn_id=turn.turn_id,
                                    change="title", key=next(iter(matches)))
            if bound or matches:
                return PassageReply(question_turn=pending.question_turn, turn_id=turn.turn_id, change="unresolved")
            return None
        return await passage_wording.interpret(_action(adapter, calls, transport), pending, turn, bound=bound)
    except Exception as exc:
        _LOG.warning("Passage response unavailable (%s)", type(exc).__name__)
        if bound:
            return PassageReply(question_turn=pending.question_turn, turn_id=turn.turn_id, change="unresolved")
        return None


async def _prepare(adapter, turn, decision, state, dialogue, action):
    pending, _, preview = state
    world = turn.world_id
    previous = selected = None
    if decision is None or isinstance(pending, PassageTitle):
        named = None
        origin = turn.turn_id
        correction = Correction.model_validate(direct_passage._context(dialogue, turn.user_text))
        if decision is not None:
            decision.validate_for(pending, turn.turn_id)
            if decision.change == "unresolved":
                return "I need one unique page title.", pending.successor(turn, decision, pending)
            origin, correction = pending.origin_turn, pending.correction
            named = (turn.user_text, decision.key)
        comparison = await direct_passage.compare(action, world_id=world, message=correction.user_utterance,
            dialogue=dialogue, authorize=lambda scope: _authorize(adapter, scope), named=named, preview=preview)
        if isinstance(comparison, str):
            question = None
            if comparison in ("discovery_required", "discovery_limit"):
                question = PassageTitle(origin_turn=origin, question_turn=turn.turn_id,
                                        revision_id=str(origin), correction=correction)
            return {
                "discovery_required": "I couldn’t find the original account. Which page tells that story?",
                "discovery_limit": "Which page should I search for the original passage?",
                "stale": _STALE,
                "dirty": "A possible source has unsaved changes. I left it untouched.",
            }.get(comparison, _UNAVAILABLE), question
        candidates = tuple(Passage(target=ref, **comparison.passages[f"passage{i}"])
                           for i, ref in enumerate(comparison.leads.passages, 1))
        digest = comparison.leads.page_catalog_sha256
        if comparison.selected is None:
            try:
                question = PendingPassage(origin_turn=origin, question_turn=turn.turn_id, revision_id=digest,
                                           correction=correction, passages=candidates)
            except ValueError:
                return "The accounts look identical. What distinguishes the one you want to change?", None
            return "I couldn’t identify a single original.", question
        selected = passage_action.SelectedOriginal.capture(turn, digest, comparison.selected)
        passage = next(item for item in candidates if item.target == comparison.selected)
    else:
        decision.validate_for(pending, turn.turn_id)
        if decision.change == "reject":
            return "I left those passages unchanged. Which other account did you mean?", None
        if decision.change == "unresolved" or decision.change == "amend" and isinstance(pending, PendingPassage):
            return "I left the page unchanged.", pending.repeat(turn, decision)
        origin, digest = pending.origin_turn, pending.revision_id
        correction = pending.correction
        if decision.change == "select":
            passage = pending.options()[decision.key]
        elif decision.change == "apply":
            return revision_output.SAVED + pending.replacement, (pending.passage.target, pending.replacement, digest, None)
        elif decision.change == "amend" and preview:
            passage = pending.passage
            previous = pending.replacement
            correction = correction.amend(turn.user_text)
        else:
            raise ValueError("Unknown passage reply")
        pinned = RevisionLeads(passages=(passage.target,), page_catalog_sha256=digest)
        # The GM supplied the destination. Only this exact saved paragraph matters.
        with pages.page_read_snapshot() as conn:
            conn.execute("SET LOCAL statement_timeout = '500ms'")
            if isinstance(revision_selection.current_passages(conn, world, pinned, direct=True), str):
                return _STALE, None

    result = await passage_wording.revise(action, correction, passage, previous=previous)
    if result.replacement is None:
        return revision_output.no_change_text(result.outcome), None
    if preview:
        proposal = PassageProposal(origin_turn=origin, question_turn=turn.turn_id, revision_id=digest,
            correction=correction, passage=passage, replacement=result.replacement)
        return "Here’s the proposed change. Nothing has been saved.", proposal
    return revision_output.SAVED + result.replacement, (passage.target, result.replacement, digest, selected)


def _execute(adapter, turn, decision, state, dialogue, calls, transport):
    return execute_page(adapter, turn, decision, state, dialogue, calls, transport,
                        capability=PASSAGE, prepare=_prepare, command_for=_correction, unavailable=_UNAVAILABLE)


def _correction(dispatch, adapter, result):
    target, text, digest, selected = result
    return passage_action.Correct(dispatch, adapter.request._admission.pointer_revision, target, text,
                                  adapter.native_principal, digest, selected)


def execute_page(adapter, turn, decision, state, dialogue, calls, transport, *,
                 capability, prepare, command_for, unavailable):
    """Share the Page owner's admission, lease and terminal transaction."""
    from .agent_turn_service import SettledAccessDenial

    principal = adapter.native_principal
    actor = actor_key(principal.subject)
    try:
        try:
            _authorize(adapter, turn.world_id)
            answer, result = asyncio.run(prepare(adapter, turn, decision, state, dialogue,
                                                  _action(adapter, calls, transport)))
        except HTTPException:
            raise
        except Exception as exc:
            # No command exists outside this step and no effect has been attempted.
            _LOG.warning("Page resolution unavailable (%s)", type(exc).__name__)
            answer, result = unavailable, None
        finally:
            current, error = adapter.fence.stop()
            if error:
                raise ApplicationStateConflictError("Page claim lost") from error

        def complete(text, *, question=None, command=None):
            _authorize(adapter, current.world_id)
            completed = adapter.service.complete_objective_turn(
                TurnResult(world_id=current.world_id, conversation_id=current.conversation_id,
                    turn_id=current.turn_id, expected_revision=current.revision, assistant_text=text),
                Transition(capability=capability.key, actor_key=actor, previous_question=state[1],
                    outcome="committed" if command else "question" if question else "rejected", pending=question),
                command=command, subject=principal.subject)
            return Resolution(completed, "committed" if command else "question" if question else "declined")

        if not isinstance(result, tuple):
            return complete(answer, question=result)
        dispatch = Dispatch(capability=capability.key, turn_id=current.turn_id, attempt=current.attempt)
        command = command_for(dispatch, adapter, result)
        try:
            return complete(answer, command=command)
        except (ApplicationStateConflictError, ApplicationStateNotFoundError, ApplicationStateValidationError,
                LockNotAvailable, QueryCanceled) as exc:
            # Only a known rejected transaction can report no change. Unknown results use exact recovery.
            _LOG.warning("Page revision rejected (%s)", type(exc).__name__)
            return complete(unavailable)
    except HTTPException as exc:
        raise SettledAccessDenial.interrupt(adapter, current, status_code=exc.status_code, calls=calls) from exc


def _no_journal(*args):
    raise ApplicationStateConflictError("The Page change shares the original turn transaction")


PASSAGE_BINDING = Binding(PASSAGE, _allows, _resolve, _execute, _no_journal, passage_action.undo, can_start=_can_start)
