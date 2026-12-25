"""The reply binds the original instruction and the title supplied by the GM."""
from types import SimpleNamespace
from uuid import uuid4

import pytest

from application_state.agent_conversation.document_edit_question import (
    EditTitleQuestion, EditTitleReply, verify_edit_title,
)
from application_state.agent_conversation.document_receipt import Version
from application_state.errors import ApplicationStateConflictError


@pytest.mark.parametrize("mode", ["ok", "instruction", "origin", "question", "observed", "turn",
                                  "page", "selector", "cancel", "unresolved", "other_text", "missing_id"])
def test_edit_title_binding(mode):
    origin, question, turn_id, page = (uuid4() for _ in range(4))
    pending = EditTitleQuestion(origin_turn=origin, question_turn=question, revision_id=str(origin),
                                instruction="Append this exactly: See Dawn Courier.")
    reply = EditTitleReply(question_turn=question, turn_id=turn_id, change="select", document_id=page)
    command = SimpleNamespace(observed=question, selector="named",
                              target=Version.model_construct(document_id=page, title="Lantern Check"))
    turn = SimpleNamespace(turn_id=turn_id, user_text=" lantern check ")
    instruction = pending.instruction
    if mode == "instruction":
        instruction = "Replace the opening."
    elif mode == "origin":
        origin = uuid4()
    elif mode == "question":
        question = uuid4()
    elif mode == "observed":
        command.observed = uuid4()
    elif mode == "turn":
        turn.turn_id = uuid4()
    elif mode == "page":
        reply = reply.model_copy(update={"document_id": uuid4()})
    elif mode == "selector":
        command.selector = "previous"
    elif mode == "other_text":
        turn.user_text = "Tell me about Lantern Check"
    elif mode in {"cancel", "unresolved", "missing_id"}:
        reply = reply.model_copy(update={"change": "select" if mode == "missing_id" else mode, "document_id": None})
    args = turn, command, origin, question, reply.model_dump(mode="json"), (pending.model_dump(mode="json"), instruction)
    if mode == "ok":
        verify_edit_title(*args)
    else:
        with pytest.raises((ApplicationStateConflictError, ValueError)):
            verify_edit_title(*args)


def test_edit_title_card_only_accepts_bound_text_or_cancel():
    from application_state.agent_conversation.types import QuestionAnswer

    key = uuid4()
    question = EditTitleQuestion(origin_turn=key, question_turn=key, revision_id=str(key),
                                 instruction="Append the paragraph.")
    answer = QuestionAnswer(question_turn=key, action="text")
    assert question.accepts(answer, "Lantern Check")
    assert question.accepts(QuestionAnswer(question_turn=key, action="cancel"), "Cancel request")
    assert not question.accepts(answer, " ")
    assert not question.accepts(QuestionAnswer(question_turn=uuid4(), action="text"), "Lantern Check")
    assert not question.accepts(QuestionAnswer(question_turn=key, action="search"), "Lantern Check")
