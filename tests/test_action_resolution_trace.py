from types import SimpleNamespace as Row

import pytest

from application_state.agent_conversation.surface_action_catalog import conversation_work
from apps.live_control_server.services import provider_transcript
from apps.live_control_server.services.plan_jev_dispatch import _record_action_resolution


def resolution(monkeypatch, choice, share, *, revision=None, action=None, effective="discuss"):
    steps = []
    monkeypatch.setattr(provider_transcript, "application_step", lambda *args: steps.append(args))
    event = Row(controller_attempt_id="original", world_action=action, revision_response=revision)
    probabilities = {choice: share} if share is not None else {}
    vote = Row(selected=choice, probabilities=probabilities.copy())
    result = Row(answers={"requested_work": vote, "requested_result": Row(selected="answer_in_chat")})
    _record_action_resolution(event, result, effective)
    assert vote.selected == choice and vote.probabilities == probabilities
    return steps


@pytest.mark.parametrize("choice", ["write_document", "edit_document", "undo_document",
                                    "cancel_connection", "editable_chat_drafts", "preview_sky_accent"])
def test_split_action_explained_on_original_attempt(monkeypatch, choice):
    for share in (0.46, 0.5):
        assert conversation_work(choice, {choice: share}) == "discuss"
        assert resolution(monkeypatch, choice, share) == [
            ("original", "Action resolution",
             f"The selected action ({choice}) did not receive more than half the Action vote. Continue in chat.")]
    assert conversation_work(choice, {choice: 0.51}) == choice
    assert not resolution(monkeypatch, choice, 0.51, action=choice)
    assert not resolution(monkeypatch, choice, 0.51)


def test_no_false_split_and_retained_read(monkeypatch):
    assert not resolution(monkeypatch, "discuss", 0.4)
    assert not resolution(monkeypatch, "read_source", 0.4)
    assert not resolution(monkeypatch, "write_document", 0.4, revision=Row(relation="repeat"))
    steps = resolution(monkeypatch, "propose_build_edit_with_source", 0.9, effective="read_source")
    assert steps == [("original", "Action resolution",
                      "The result vote selected a chat reply. Source lookup remains selected. No editor suggestion.")]


def test_missing_probability_cannot_establish_a_split(monkeypatch):
    assert resolution(monkeypatch, "write_document", None) == [
        ("original", "Action resolution", "A majority could not be verified for write_document. Continue in chat.")]


def test_no_editor_rejection_on_edit_call(monkeypatch):
    from apps.live_control_server.services import conversation_caret as caret

    steps = []
    monkeypatch.setattr(provider_transcript, "application_step", lambda *args: steps.append(args))
    monkeypatch.setattr(caret.placement, "_basis", lambda *a, **kw: object())

    async def missing(*args, saved_boundary):
        assert saved_boundary
        return None

    monkeypatch.setattr(caret.placement, "_capture", missing)
    args = Row(operation="section_start", target="open_page", section_id="section3",
               quote="", page_reference="", title="")
    action = Row(calls=[dict(runtime_api_request_id="generationengine:original")])
    import asyncio
    message, effect = asyncio.run(caret.command(Row(submitted_intent=None), None, args, {}, None, action=action))
    assert effect is None and "open editor" in message
    assert steps == [("original", "Build edit rejected", "No matching editor snapshot returned")]


@pytest.mark.parametrize("anchored", [True, False])
def test_edit_request_preserves_unanchored_outline(monkeypatch, anchored):
    import asyncio
    import json
    from generationengine import GenerationClient
    from apps.live_control_server.services import action_arguments, conversation_caret, conversation_document_edit

    document = dict(title="Café", sections={"section1": "Early  plans"})
    if anchored:
        document.update(markdown="Early  plans", anchors={"1": "Early", "2": "plans"})
    state = dict(user_utterance="Edit this page.", document=document)
    captured = []

    class Captured(Exception):
        pass

    async def capture(self, request):
        captured.append(json.loads(request.user_prompt)[0]["content"])
        raise Captured

    monkeypatch.setenv("OPENAI_API_KEY", "synthetic-only")
    monkeypatch.setattr(GenerationClient, "generate_structured", capture)
    schema = conversation_document_edit._schema()
    if not anchored:
        schema = conversation_caret.build_schema(schema)
    with pytest.raises(Captured):
        asyncio.run(action_arguments.resolve_arguments(
            Row(trace=None), state, instructions="Edit the supplied page.", schema=schema,
            name="edit_document", effort="low", validate=None,
            document_writer=dict(provider="openai", model="gpt-6-luna", api_mode="responses")))
    original = json.dumps(state, ensure_ascii=False)
    content, = captured
    assert json.loads(content) == state
    if anchored:
        assert len(content) < len(original)
    else:
        assert content == original
