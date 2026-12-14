"""Authorize a Build clarification continuation against the saved question."""

from . import repository
from .library import _reply_object
from application_state.errors import ApplicationStateConflictError


class BuildClarificationChoiceUnavailable(ApplicationStateConflictError):
    """The question or selected option no longer matches the active conversation."""


def retained_inputs(turn):
    execution = getattr(turn, "graph_context_execution", None)
    return getattr(getattr(getattr(execution, "policy", None), "action", None), "clarification_inputs", None)


def answer_inputs(turn, choice, message):
    """Only an explicit answer extends the prior request. Never parse numbered UI text."""
    from .rules_authority_reads import MixedCompletedTurnV1
    envelope = getattr(turn, "envelope", turn)
    if isinstance(turn, MixedCompletedTurnV1):
        base = turn.base_projection
        turn = base.turn if base.kind == "approved" else None
    previous = retained_inputs(turn) or (envelope.user_text,)
    answers = (message,) if choice.answers is None else tuple(a for a in choice.answers if a is not None)
    return previous + answers


def capture_inputs(service, world_id, intent):
    """Freeze one named predecessor. Admission checks the same inputs while locked."""
    from application_state.errors import ApplicationStateNotFoundError
    choice = intent.clarification_choice
    reference = choice or intent.retry_of
    if reference is None:
        return None
    try:
        parent = service.inspect_turn(world_id=world_id, turn_id=reference.turn_id)
    except ApplicationStateNotFoundError:
        return None  # Admission owns the stale-choice and retry refusals.
    return answer_inputs(parent, choice, intent.message) if choice else retained_inputs(parent)


def validate_choice(conn, submission, pointer, intent):
    """Called while admission holds the World pointer and conversation locks."""
    choice = intent.clarification_choice
    if choice.pointer_revision != pointer.revision:
        raise BuildClarificationChoiceUnavailable("The conversation changed. Choose from its latest reply.")
    turns, _ = repository.list_turn_page(
        conn, submission.world_id, submission.conversation_id,
        limit=1, before_sequence=None, lookahead=False,
    )
    turn = turns[0] if turns else None
    envelope = getattr(turn, "envelope", turn)
    if envelope is None or envelope.turn_id != choice.turn_id:
        raise BuildClarificationChoiceUnavailable("This question is no longer the latest reply.")
    action = submission.graph_context_execution.policy.action
    if action.clarification_inputs != answer_inputs(turn, choice, submission.user_text):
        raise BuildClarificationChoiceUnavailable("The original request differs from the saved question.")
    reply = _reply_object(turn, submission.world_id, submission.conversation_id)
    if (not reply or reply["kind"] != "questions"
            or reply["source"]["surface_id"] != "build"
            or reply["source"]["document_id"] != submission.provenance.primary_work.object_id):
        raise BuildClarificationChoiceUnavailable("This conversation has no selectable question for the current page.")
    if choice.answers is not None:
        if len(choice.answers) != len(reply["questions"]):
            raise BuildClarificationChoiceUnavailable("The saved questions have changed.")
        # Preserve positions even when the author skips a question.
        expected = (choice.answers[0] if len(choice.answers) == 1 else
                    "\n".join(f"{i}. " + answer.replace("\n", "\n   ") for i, answer in enumerate(choice.answers, 1)
                              if answer is not None))
        if submission.user_text != expected:
            raise BuildClarificationChoiceUnavailable("The submitted answers differ from the message.")
        return
    if len(reply["questions"]) != 1:
        raise BuildClarificationChoiceUnavailable("This question has no single selectable answer.")
    question = reply["questions"][0]
    options = question.get("options")
    if not options or choice.option_index >= len(options):
        raise BuildClarificationChoiceUnavailable("That answer is not available for the saved question.")
    continuations = reply.get("continuations")
    # Contextual choices display their full request beside the option.
    expected_message = (continuations if continuations is not None else options)[choice.option_index]
    if submission.user_text != expected_message:
        raise BuildClarificationChoiceUnavailable("The selected answer differs from the saved question.")
