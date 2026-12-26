"""Serve the admitted Adventure opportunity operation and its explicit follow-up choices."""

import logging

from fastapi import HTTPException
from psycopg.errors import LockNotAvailable, ObjectNotInPrerequisiteState

from application_state.agent_conversation.conversation_objective import Dispatch, Transition, actor_key
from application_state.agent_conversation.surface_action_catalog import LOOSE_END_OPPORTUNITIES
from application_state.agent_conversation.types import (
    PLAN_PLAYABLE_TARGET_REFERENCE_KIND, TurnResult, decode_plan_playable_target_reference,
)
from application_state.errors import ApplicationStateError, ApplicationStateConflictError
from application_state.loose_ends import conversation, opportunities

from .conversation_opening import Binding, Resolution
from .loose_end_history_model import infer_history

_LOG = logging.getLogger(__name__)
_UNAVAILABLE = "I couldn’t verify the saved context for these opportunities."


def _allows(request, principal):
    scope = getattr(request, "owner_scope", None)
    return (getattr(principal, "role", None) == "gm"
            and principal.auth_method in {"hosted_owner", "local_operator", "local_session"}
            and request.world_question and scope is not None and scope.kind == "world"
            and getattr(principal, "managed_world_id", scope.world_id) == scope.world_id
            and request.graph_request.world_id in {None, scope.world_id} and request.retry_of is None
            and not request.working_text and not request.reviewed_step and not request.native_statement_selection
            and not request.plan_requested_operation and not request.clarification_choice)


def _can_start(adapter):
    return callable(getattr(adapter, "authorize_saved_context", None))


def _authorize(adapter, world):
    if (not _allows(adapter.request, adapter.native_principal)
            or world != adapter.request.owner_scope.world_id
            or not _can_start(adapter) or adapter.authorize_saved_context(world) is not None):
        raise HTTPException(status_code=403)


def _saved_scene(turn):
    origin = turn.provenance
    if origin.surface_id == "plan":
        target = next((decode_plan_playable_target_reference(ref) for ref in origin.supporting_work
                       if ref.kind == PLAN_PLAYABLE_TARGET_REFERENCE_KIND), None)
        if target and target.kind == "scene":
            return opportunities.SceneContext(surface="prep", work_id=origin.primary_work.object_id,
                                              scene_id=target.id, source_revision=origin.primary_work.object_revision)
    if origin.surface_id == "play" and (saved := turn.play_context_receipt):
        when_inspected = getattr(saved, "inspected_scene_id", None)
        if scene_id := when_inspected or saved.scene_id:
            revision = getattr(saved, "edition_revision_id", None) or saved.runbook_work_revision_id
            return opportunities.SceneContext(surface="run", work_id=saved.run_id,
                                              scene_id=scene_id, source_revision=revision)
    return None


def _response(result):
    if not result.suggestions:
        return "I didn’t find a relevant opportunity in the available Adventure context."
    parts = []
    for idea in result.suggestions:
        part = f"**{idea.title}**\n\nWhy now: {idea.why_now}\n\nPrep idea: {idea.idea}"
        if idea.evidence:
            evidence = idea.evidence[0]
            line = f"{evidence.title}, saved revision {evidence.revision_n}, line {evidence.line}"
            part += f"\n\nRecorded evidence ({line}):\n\n> {evidence.excerpt}"
        parts.append(part)
    return "\n\n".join(parts)


async def _resolve(adapter, calls, transport, pending, instruction):
    # The review card supplies typed actions. An unrelated free-text turn
    # can still enter Buddy's ordinary opening without taking the offer.
    return None


def _execute(adapter, turn, decision, state, dialogue, calls, transport):
    from .agent_turn_service import SettledAccessDenial

    principal = adapter.native_principal
    fence = adapter.fence
    actor = actor_key(principal.subject)
    pending, previous, _ = state
    current = turn
    selection = None
    next_question = None

    def authorize():
        fence.renewer.renew_now()
        _authorize(adapter, turn.world_id)

    try:
        try:
            authorize()
            if decision is None:
                scene = _saved_scene(turn)
                result = opportunities.suggest(
                    turn.world_id, opportunities.Request(focus=turn.user_text, scene=scene),
                    owner_subject=conversation.owner_subject(principal.subject), authorize=authorize, infer=infer_history,
                )
                reply = _response(result)
                ideas = tuple(conversation.OfferedIdea(title=item.title, idea=item.idea,
                               already_tracked=item.tracked_thread_id is not None) for item in result.suggestions)
                if any(scene or not idea.already_tracked for idea in ideas):
                    next_question = conversation.PendingOpportunity(
                        origin_turn=turn.turn_id, question_turn=turn.turn_id, revision_id=str(turn.turn_id),
                        scene=scene, scene_title=result.scene_title, ideas=ideas,
                    )
            else:
                decision.validate_for(pending, turn.turn_id)
                if decision.change == "select":
                    idea, action = pending.options()[decision.key]
                    dispatch = Dispatch(capability=conversation.KEY, turn_id=turn.turn_id, attempt=turn.attempt)
                    selection = conversation.ApplyOpportunity(dispatch=dispatch, key=decision.key)
                    reply = conversation.answer_for(idea, action)
                elif decision.change == "unresolved":
                    next_question = pending.successor(turn, decision, pending)
                    reply = "Choose a pin or track action from the opportunity card."
                else:
                    reply = "I left the ideas available in this conversation."
        except (ApplicationStateError, ValueError) as exc:
            _LOG.warning("Loose Ends conversation operation unavailable (%s).", type(exc).__name__)
            selection = next_question = None
            reply = _UNAVAILABLE
        finally:
            current, error = fence.stop()
            if error:
                raise ApplicationStateConflictError("The Loose Ends turn lost its claim.") from error

        def complete(message, *, question=None, command=None):
            _authorize(adapter, current.world_id)
            completed = adapter.service.complete_objective_turn(
                TurnResult(world_id=current.world_id, conversation_id=current.conversation_id,
                           turn_id=current.turn_id, expected_revision=current.revision, assistant_text=message),
                Transition(capability=conversation.KEY, actor_key=actor, previous_question=previous, pending=question,
                           outcome="committed" if command else "question" if question else "rejected"),
                command=command, subject=principal.subject,
            )
            return Resolution(completed, "committed" if command else "question" if question else "declined")

        if selection is None:
            return complete(reply, question=next_question)
        try:
            return complete(reply, command=selection)
        except (ApplicationStateError, LockNotAvailable, ObjectNotInPrerequisiteState) as exc:
            _LOG.warning("Loose Ends conversation action rejected (%s).", type(exc).__name__)
            return complete("The original opportunity or saved card changed before I could apply that choice.")
    except HTTPException as exc:
        raise SettledAccessDenial.interrupt(adapter, current, status_code=exc.status_code, calls=calls) from exc


def _no_journal(*args):
    raise ApplicationStateConflictError("The saved action is recoverable from its original completed turn.")


OPPORTUNITIES_BINDING = Binding(LOOSE_END_OPPORTUNITIES, _allows, _resolve, _execute, _no_journal,
                                conversation.undo, can_start=_can_start)
