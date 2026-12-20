"""A GM can request a new answer. No work authority transfers with the question."""
from . import types as t
from .native_execution import NativeWorldActionV1
from .native_retrieval import NativeRetrievalSelectedV1
from .surface_action_catalog import opening_choice


def intent(turn):
    action = getattr(getattr(getattr(turn, "graph_context_execution", None), "policy", None), "action", None)
    return action.intent if type(action) is NativeWorldActionV1 else None


def settled(conn, turn, *, lock):
    from .conversation_objective import effect_owner
    from .retry import rules_blocker

    original = intent(turn)
    if (original is None or original.client_work_state != "none" or original.working_text
            or original.pending_scene or turn.provenance.owner_reply):
        return "unverified"
    if effect_owner(conn, turn.world_id, turn.turn_id):
        return "existing_result"
    events = turn.graph_context_execution.events
    outcomes = {event.provider_attempt_id: event.outcome for event in events
                if isinstance(event, t.ProviderOutcomeEventV1)}
    if any(outcomes.get(event.provider_attempt_id) not in {"response_received", "known_not_sent"}
           for event in events if isinstance(event, t.ProviderAttemptAuthorizedEventV1)):
        return "unknown_outcome"
    selections = [event for event in events if type(event) is NativeRetrievalSelectedV1]
    if not selections or any(
        opening_choice(event) != "discuss" or event.revision_response or event.revision_destination
        or event.draft_origin for event in selections
    ):
        return "unverified"
    return rules_blocker(conn, turn, lock=lock) or "ready"


def validate(conn, submission, reference):
    from . import repository as repo
    from .retry import RetryUnavailableError, _edges, _settled

    parent = repo.lock_turn(conn, submission.world_id, reference.turn_id)
    current = submission.submitted_intent_v2
    if (not isinstance(parent, t.Turn) or parent.conversation_id != submission.conversation_id
            or parent.revision != reference.revision or type(current) is not t.WorldQuestionIntentV1
            or intent(submission) != current or parent.user_text != submission.user_text):
        raise RetryUnavailableError("This attempt is unavailable in the current conversation.")
    previous = intent(parent)
    if previous is None or previous.model_copy(update={"client_thread_id": current.client_thread_id}) != current:
        raise RetryUnavailableError("Retry requires the original question and context.")
    incoming, outgoing = _edges(conn, parent)
    if outgoing or _settled(conn, parent, lock=True) != "ready":
        raise RetryUnavailableError("This question cannot be retried.")
    return parent, incoming
