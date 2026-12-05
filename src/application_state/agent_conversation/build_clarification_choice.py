"""Authorize a Build clarification continuation against the saved question."""

from . import repository
from .library import _reply_object
from application_state.errors import ApplicationStateConflictError


class BuildClarificationChoiceUnavailable(ApplicationStateConflictError):
    """The question or selected option no longer matches the active conversation."""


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
    reply = _reply_object(turn, submission.world_id, submission.conversation_id)
    if (not reply or reply["kind"] != "questions"
            or reply["source"]["surface_id"] != "build"
            or reply["source"]["document_id"] != submission.provenance.primary_work.object_id):
        raise BuildClarificationChoiceUnavailable("This conversation has no selectable question for the current page.")
    if len(reply["questions"]) != 1:
        raise BuildClarificationChoiceUnavailable("This question has no single selectable answer.")
    question = reply["questions"][0]
    options = question.get("options")
    if not options or choice.option_index >= len(options):
        raise BuildClarificationChoiceUnavailable("That answer is not available for the saved question.")
    expected_message = (
        f"Continue my original Build request using my answers below.\n\nOriginal request:\n{envelope.user_text}\n\n"
        f"My answer to your clarifying question:\n\nQuestion: {question['text']}\n"
        f"My answer: {options[choice.option_index]}"
    )
    continuations = reply.get("continuations")
    if continuations is not None:
        expected_message += f"\n\nContinue with:\n{continuations[choice.option_index]}"
    if submission.user_text != expected_message:
        raise BuildClarificationChoiceUnavailable("The selected answer differs from the saved question.")
