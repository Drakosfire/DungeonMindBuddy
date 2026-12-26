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


def test_saved_location_round_trip_keeps_selection_out_of_card_and_storage(monkeypatch):
    from hashlib import sha256
    from application_state.agent_conversation.document_edit_question import EditLocation, SavedExcerpt
    from application_state.agent_conversation.types import QuestionAnswer
    from application_state.content.pages import PageMetadata

    def page(title, text):
        return Version(world_id="world", document_id=uuid4(), title=title, work_revision_id=uuid4(),
                       revision_n=3, object_revision=5, content_sha256=sha256(text.encode()).hexdigest(),
                       campaign_id=None, metadata=PageMetadata(), layout_writer_profile=None,
                       require_processing_intent=False, presentation_sha256=None)

    original = "Å\u2003bell\n\nA hidden passage 🔑."
    source = page("Recap", original)
    target = page("Prep", "## Encounters")
    selection = "hidden passage 🔑"
    excerpt = SavedExcerpt.capture(source, original, selection)
    assert excerpt.start == len("Å\u2003bell\n\nA ".encode())
    for start, end in [(1, 2), (2, 5)]:
        damaged = excerpt.model_copy(update={
            "start": start, "end": end, "digest": sha256(original.encode()[start:end]).hexdigest(),
        })
        with pytest.raises(ApplicationStateConflictError):
            damaged.read(source, original)
    pending = EditLocation(destination=target, prompt="Where should the encounter go?", reference=excerpt)
    key = uuid4()
    legacy = EditTitleQuestion(origin_turn=key, question_turn=key, instruction="Add an encounter",
                               revision_id=str(key))
    assert "location" not in legacy.model_dump(mode="json")
    question = EditTitleQuestion(**legacy.model_dump(), location=pending)
    raw = question.model_dump_json()
    assert selection not in raw
    assert EditTitleQuestion.model_validate_json(raw) == question
    card = question.card()
    assert card["mode"] == "edit_location" and card["preview"] == "Prep"
    assert str(source.document_id) not in str(card) and selection not in str(card)
    assert question.accepts(QuestionAnswer(question_turn=key, action="text"), "Under Major beats")
    assert not question.accepts(QuestionAnswer(question_turn=uuid4(), action="text"), "Under Major beats")
    pages = {target.document_id: target, source.document_id: source}
    monkeypatch.setattr(Version, "locked", classmethod(lambda cls, c, w, k: pages[k]))
    monkeypatch.setattr(Version, "history", lambda self, c: (SimpleNamespace(markdown=original), None))
    assert pending.locked(None, "world") == (target, selection)
    with pytest.raises(ApplicationStateConflictError):
        pending.locked(None, "other")
    for current in (source, target):
        pages[current.document_id] = current.model_copy(update={"work_revision_id": uuid4()})
        with pytest.raises(ApplicationStateConflictError):
            pending.locked(None, "world")
        pages[current.document_id] = current
    for text, fragment in ((original, "unsaved"), (original + "!", selection), (original, "a")):
        with pytest.raises(ApplicationStateConflictError):
            SavedExcerpt.capture(source, text, fragment)
    with pytest.raises(ApplicationStateConflictError):
        excerpt.model_copy(update={"end": len(original.encode())+1}).read(source, original)
    with pytest.raises(ValueError):
        EditLocation(destination=target.model_copy(update={"world_id":"other"}),
                     prompt="Where?", reference=excerpt)
