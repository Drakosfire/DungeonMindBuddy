"""One saved question at a time. No external providers or database."""
import asyncio
from hashlib import sha256
import json
from types import SimpleNamespace
from uuid import uuid4

import httpx
import httpx2
import pytest

from application_state.agent_conversation.passage_question import (
    Correction, Passage, PassageProposal, PassageReply, PendingPassage,
)
from application_state.agent_conversation.revision_destination import CitedParagraph
from application_state.agent_conversation.types import QuestionAnswer
from apps.live_control_server.services import action_arguments, passage_wording, plan_jev_writer


@pytest.fixture
def pending():
    doc, revision, turn = uuid4(), uuid4(), uuid4()
    first, last = "Míra left at noon.", "Míra arrived at dusk."
    raw = (first + "\n\n" + last).encode()

    def item(text):
        start = raw.index(text.encode())
        ref = CitedParagraph(document_id=doc, object_revision=3, working_copy_revision=None,
            work_revision_id=revision, start_byte=start, end_byte=start + len(text.encode()),
            content_sha256=sha256(raw).hexdigest(), paragraph_sha256=sha256(text.encode()).hexdigest())
        return Passage(target=ref, title="City gates", text=text)

    return PendingPassage(question_turn=turn, origin_turn=turn, revision_id="a" * 64,
        correction=Correction(user_utterance="Correct that time.", completed_exchanges=[
            dict(earlier_request="It was dawn.", earlier_reply="Understood.")]),
        passages=(item(first), item(last)))


def proposal(pending):
    turn = SimpleNamespace(turn_id=uuid4())
    decision = pending.selection(question_turn=pending.question_turn, key=list(pending.options())[1],
                                 turn_id=turn.turn_id)
    preview = pending.proposal_for(turn, decision, "Míra arrived at dawn.")
    assert pending.successor(turn, decision, preview) == preview
    return PassageProposal.model_validate_json(preview.model_dump_json())


def test_restored_choice_uses_one_question_and_one_document(pending):
    restored = PendingPassage.model_validate_json(pending.model_dump_json())
    card = restored.card(preview=True)
    a, b = card["choices"]
    assert a["view"] == b["view"] and a["key"] != b["key"]
    assert "without saving" in card["consequence"] and "saves" in pending.card()["consequence"]
    answer = QuestionAnswer(question_turn=pending.question_turn, key=b["key"], action="select")
    assert pending.accepts(answer, "City gates · excerpt · Míra arrived at dusk.")
    assert not pending.accepts(answer, "City gates · excerpt · Míra left at noon.")
    preview = proposal(restored)
    assert preview.passage == pending.passages[1] and preview.replacement in preview.card()["preview"]
    assert preview.accepts(QuestionAnswer(question_turn=preview.question_turn, action="apply"), "Apply")
    assert not preview.accepts(answer, "Apply")


@pytest.mark.parametrize("change", ["cancel", "reject", "apply", "select", "amend", "unresolved"])
@pytest.mark.parametrize("preview", [True, False])
def test_only_matching_replies_advance(pending, change, preview):
    current = proposal(pending) if preview else pending
    turn = SimpleNamespace(turn_id=uuid4(), user_text="Use sunrise instead.")
    reply = PassageReply(question_turn=current.question_turn, turn_id=turn.turn_id, change=change,
                         key=next(iter(pending.options())) if change == "select" else None)
    invalid = preview and change in ("select", "reject") or not preview and change == "apply"
    with pytest.raises(ValueError):
        reply.validate_for(current, uuid4())
    if invalid:
        with pytest.raises(ValueError):
            reply.validate_for(current, turn.turn_id)
        return
    reply.validate_for(current, turn.turn_id)
    if change in ("amend", "unresolved"):
        advanced = current.successor(turn, reply, current)
        assert advanced.question_turn == turn.turn_id and advanced.origin_turn == current.origin_turn
        assert advanced.correction.amendments == ((turn.user_text,) if change == "amend" else ())
        with pytest.raises(ValueError):
            reply.validate_for(advanced, turn.turn_id)
        if not preview:
            with pytest.raises(ValueError):
                advanced.selection(question_turn=turn.turn_id, turn_id=uuid4(), key=next(iter(pending.options())))


@pytest.mark.parametrize("title", ["City gates", "  CITY   Gates ", "Ｃity gates"])
def test_identical_visible_choices_on_distinct_pages_are_unsafe(pending, title):
    first = pending.passages[0]
    other = first.model_copy(update={"title": title, "target": first.target.model_copy(update={
        "document_id": uuid4(), "work_revision_id": uuid4()})})
    with pytest.raises(ValueError, match="distinguish"):
        PendingPassage.model_validate({**pending.model_dump(), "passages": [first, other]})


def test_no_swapped_text_duplicate_or_undisclosed_preview(pending):
    a, b = pending.passages
    with pytest.raises(ValueError):
        Passage(target=a.target, title=a.title, text=b.text)
    with pytest.raises(ValueError):
        PendingPassage.model_validate({**pending.model_dump(), "passages": [a, a]})
    offered = proposal(pending)
    turn = SimpleNamespace(turn_id=uuid4(), user_text="Keep that.")
    reply = PassageReply(question_turn=offered.question_turn, turn_id=turn.turn_id, change="unresolved")
    changed = offered.model_copy(update={"passage": a, "replacement": "Different."})
    assert offered.successor(turn, reply, changed) != changed.model_copy(update={"question_turn": turn.turn_id})


@pytest.mark.parametrize("vote,bound,expected", [
    ("excerpt_2", False, "select"), ("cancel", False, "cancel"), ("reject", True, "reject"),
    ("amend", True, "amend"), ("new", False, None), ("tie", False, None),
    ("tie", True, "unresolved"), ("apply", False, "apply")])
def test_interpret_uses_aliases_only(monkeypatch, pending, vote, bound, expected):
    current = proposal(pending) if vote == "apply" else pending
    turn = SimpleNamespace(turn_id=uuid4(), user_text="The arrival.")
    monkeypatch.setenv("TYPESAFE_JEV_API_KEY", "synthetic-only")

    class Wire(httpx2.AsyncBaseTransport):
        async def handle_async_request(self, request):
            raw = request.content.decode()
            for value in (*pending.options(), pending.origin_turn, turn.turn_id,
                          pending.passages[0].target.document_id, pending.revision_id):
                assert str(value) not in raw
            wire = json.loads(raw)
            state = wire["state"]
            assert state["reply"] == turn.user_text and state["question"] == current.card()["prompt"]
            options = wire["questions"]["response"]["criteria"]
            assert ("apply" in options) == isinstance(current, PassageProposal)
            if vote != "apply":
                assert state["excerpts"]["excerpt_2"]["text"] == pending.passages[1].text
            selected = "excerpt_2" if vote == "tie" else vote
            probabilities = {key: float(key == selected) for key in options}
            if vote == "tie":
                probabilities.update(excerpt_2=0.5, excerpt_1=0.5)
            answer = dict(type="choice", choice=selected, confidence=probabilities[selected],
                          probabilities=probabilities)
            return httpx2.Response(200, request=request, json=dict(model=wire["model"], answers=dict(response=answer),
                usage={"input_tokens": 85, "output_tokens": 9}))

    action = SimpleNamespace(renew=lambda: None, transport=Wire(), calls=[], trace=None, observe=None)
    reply = asyncio.run(passage_wording.interpret(action, current, turn, bound=bound))
    assert len(action.calls) == 1
    if expected is None:
        assert reply is None
    else:
        reply.validate_for(current, turn.turn_id)
        assert reply.change == expected
        if expected == "select":
            assert current.options()[reply.key] == pending.passages[1]


@pytest.mark.parametrize("text", ["Míra arrived at dawn.", None, "Míra arrived at dusk.", "# Header", "A.\n\nB."])
def test_writer_only_supplies_one_paragraph(monkeypatch, pending, text):
    provider = plan_jev_writer.PlanWriterProvider
    passage = pending.passages[1]
    correction = pending.correction.amend("Keep her name.")
    action = SimpleNamespace(renew=lambda: None, calls=[], trace=None, observe=None)

    def respond(request):
        wire = json.loads(request.content)
        assert not wire["tools"] and wire["text"]["format"]["name"] == "passage_wording"
        assert "max_output_tokens" not in wire
        state = json.loads(wire["input"][0]["content"])
        assert state == dict(**correction.model_dump(mode="json"), title=passage.title,
                             original_paragraph=passage.text, prior_preview=None)
        assert str(passage.target.document_id) not in request.content.decode()
        answer = dict(outcome="revised" if text else "needs_detail", replacement=text)
        return httpx.Response(200, json=dict(
            id="resp_test", object="response", created_at=1, status="completed", model=action_arguments.MODEL,
            output=[dict(type="message", id="msg_test", role="assistant", status="completed",
                         content=[dict(type="output_text", text=json.dumps(answer), annotations=[])])],
            usage=dict(input_tokens=60, output_tokens=30, total_tokens=90,
                       input_tokens_details=dict(cached_tokens=0), output_tokens_details=dict(reasoning_tokens=0))))

    monkeypatch.setattr(plan_jev_writer, "PlanWriterProvider",
                        lambda **kw: provider(api_key="test", transport=httpx.MockTransport(respond), **kw))
    run = passage_wording.revise(action, correction, passage)
    if text in ("# Header", "A.\n\nB."):
        with pytest.raises(ValueError, match="paragraph"):
            asyncio.run(run)
    else:
        result = asyncio.run(run)
        assert result.outcome == ("already_present" if text == passage.text else "revised" if text else "needs_detail")
    assert len(action.calls) == 1 and action.calls[0]["usage"]["input_tokens"] == 60


def test_document_creation_has_no_output_cutoff(monkeypatch):
    provider = plan_jev_writer.PlanWriterProvider
    action = SimpleNamespace(renew=lambda: None, calls=[], trace=None, observe=None)
    answer = {"markdown": "The courier crossed the bridge. " * 600}

    def respond(request):
        wire = json.loads(request.content)
        assert "max_output_tokens" not in wire
        assert wire["text"]["format"]["name"] == "create_document"
        return httpx.Response(200, json=dict(
            id="resp_test", object="response", created_at=1, status="completed", model=action_arguments.MODEL,
            output=[dict(type="message", id="msg_test", role="assistant", status="completed",
                         content=[dict(type="output_text", text=json.dumps(answer), annotations=[])])],
            usage=dict(input_tokens=60, output_tokens=3600, total_tokens=3660,
                       input_tokens_details=dict(cached_tokens=0), output_tokens_details=dict(reasoning_tokens=0))))

    monkeypatch.setattr(plan_jev_writer, "PlanWriterProvider",
                        lambda **kw: provider(api_key="test", transport=httpx.MockTransport(respond), **kw))
    result = asyncio.run(action_arguments.resolve_arguments(
        action, {"user_utterance": "Write the recap."}, instructions="Write the requested Markdown.",
        document_writer=dict(provider="openai", model=action_arguments.MODEL, api_mode="responses"),
        schema=dict(type="object", properties={"markdown": {"type": "string"}},
                    required=["markdown"], additionalProperties=False),
        name="create_document", effort="low", validate=lambda value: (value, {})))
    assert result == answer
    assert len(action.calls) == 1 and action.calls[0]["usage"]["output_tokens"] == 3600


def test_complete_passage_correction_survives_clarification(pending):
    from apps.live_control_server.services.direct_passage import _context

    dialogue = [{"role": "assistant", "content": "Unpaired."}]
    for i in range(6):
        dialogue.extend([{"role": "user", "content": "x" * 1300 + f" correction {i}"},
                         {"role": "assistant", "content": "y" * 1300 + f" reply {i}"}])
    dialogue.append({"role": "user", "content": "Incomplete."})
    state = _context(dialogue, "Make that change.")
    correction = Correction.model_validate(state)
    saved = pending.model_copy(update={"correction": correction})
    restored = PendingPassage.model_validate_json(saved.model_dump_json())
    assert proposal(restored).correction == correction
    assert [(p.earlier_request, p.earlier_reply) for p in restored.correction.completed_exchanges] == [
        (dialogue[i]["content"], dialogue[i + 1]["content"]) for i in range(1, 13, 2)]


@pytest.mark.parametrize("name", ["create_document", "create_adventure"])
def test_outline_request_matches_provider_schema(monkeypatch, name):
    from apps.live_control_server.services.conversation_document import _schema
    from apps.live_control_server.services.adventure_from_outline import Adventure

    schema = _schema() if name == "create_document" else Adventure.model_json_schema()
    provider = plan_jev_writer.PlanWriterProvider
    action = SimpleNamespace(renew=lambda: None, calls=[], trace=None, observe=None)
    answer = (dict(mode="from_outline", title="Crossing", outline_title=None, kind="adventure",
                   session=None, session_literal=None, background_campaigns=[], campaign=None, markdown="")
              if name == "create_document" else dict(scenes=[dict(title="Gate", prose="The gate opens.")]))

    def respond(request):
        wire = json.loads(request.content)
        assert "max_output_tokens" not in wire
        assert wire["text"]["format"]["name"] == name
        assert wire["text"]["format"]["schema"] == schema
        return httpx.Response(200, json=dict(
            id="resp_test", object="response", created_at=1, status="completed", model=action_arguments.MODEL,
            output=[dict(type="message", id="msg_test", role="assistant", status="completed",
                         content=[dict(type="output_text", text=json.dumps(answer), annotations=[])])],
            usage=dict(input_tokens=60, output_tokens=3600, total_tokens=3660,
                       input_tokens_details=dict(cached_tokens=0), output_tokens_details=dict(reasoning_tokens=0))))

    monkeypatch.setattr(plan_jev_writer, "PlanWriterProvider",
                        lambda **kw: provider(api_key="test", transport=httpx.MockTransport(respond), **kw))
    result = asyncio.run(action_arguments.resolve_arguments(
        action, {"user_utterance": "Make an Adventure."}, instructions="Prepare the Adventure.",
        document_writer=dict(provider="openai", model=action_arguments.MODEL, api_mode="responses"),
        schema=schema, name=name, effort="low", validate=lambda value: (value, {})))
    assert result == answer
    assert len(action.calls) == 1 and action.calls[0]["usage"]["output_tokens"] == 3600
