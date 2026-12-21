"""Exercise the hosted HTTP boundary with controlled DMS and model responses, real APP history and Pages."""
import asyncio
import json
from types import SimpleNamespace
from uuid import UUID, uuid4

import httpx
import httpx2
import pytest

from application_state.agent_conversation import AgentConversationService, library, passage_action
from application_state.content import pages
from apps.live_control_server.routes import agent
from apps.live_control_server.services import passage_wording
from apps.live_control_server.services.play_jev_harness import WorldPiRuntime
from tests.hosted_world_discussion import hosted_discussion
from tests.page_fixtures import create_page_fixture, save_page

WORLD = "managed"
URL = "/api/live/agent/worlds/managed/conversations"
MESSAGE = "Correct the original account of the crossing in Mirathorn. The courier reached it at dawn."
OLD = "The courier reached the crossing at dusk."
OTHER = "The courier passed the bridge at noon."
NEW = "The courier reached the crossing at dawn."


@pytest.fixture
def chat(application_state_dsn, tmp_path, monkeypatch):
    service = AgentConversationService()
    monkeypatch.setenv("TYPESAFE_JEV_API_KEY", "synthetic-only")
    monkeypatch.setattr(agent, "_conversation_service", lambda _: service)
    monkeypatch.setattr(agent, "repo_root", lambda: tmp_path)
    monkeypatch.setattr(agent, "_managed_world_root", lambda: tmp_path)
    monkeypatch.setattr(agent, "session_dir", lambda: tmp_path / "sessions")
    monkeypatch.setattr(agent, "get_world_container", lambda key: SimpleNamespace(world_id=key, name="Test World"))
    monkeypatch.setattr("apps.live_control_server.services.agent_graph_policy.resolve_agent_graph_openai_inference",
                        lambda **_: ("openai-api", "gpt-6-luna", "https://api.openai.com/v1"))
    for name in ("_work_resolver", "_historical_work_resolver", "_graph_resolver"):
        monkeypatch.setattr(agent, name, lambda *a, **kw: pytest.fail("Unexpected workspace read"))

    def add(title, body):
        page = create_page_fixture(tmp_path, world_id=WORLD, campaign_id=WORLD, title=title,
            kind="worldbuilding_source", source_domain="worldbuilding", document_class="lore",
            authority_state="draft", visibility_state="internal")
        save_page(tmp_path, page.document_id, body)
        return page.document_id

    doc = add("Mirathorn", OLD)
    unrelated = add("Maelthor", "Keep the lantern lit.")
    calls = []
    scenario = SimpleNamespace(preview=False, answer="excerpt_1", replacement=NEW, calls=calls,
        save=lambda body: save_page(tmp_path, doc, body), doc=doc, add=add)

    def read(document=doc):
        with pages.page_read_snapshot() as conn:
            return pages.saved_prose_snapshot(conn, UUID(document), world_id=WORLD)

    class Wire(httpx2.AsyncBaseTransport):
        async def handle_async_request(self, request):
            wire = json.loads(request.content)
            fields = wire["questions"]
            calls.append(tuple(fields))
            assert doc not in str(wire) and unrelated not in str(wire)
            answers = {}
            for name, question in fields.items():
                if name == "requested_work":
                    vote = "preview_revise_passage" if scenario.preview else "revise_passage"
                elif name == "requested_result":
                    vote = "use_action"
                elif name == "response":
                    vote = scenario.answer
                elif name == "intended_passage":
                    vote = "passage1" if getattr(scenario, "unique", False) else "unresolved"
                else:
                    vote = "mention" if name == "passage2" and getattr(scenario, "unique", False) else "original"
                assert vote in question["criteria"]
                answers[name] = dict(type="choice", choice=vote, confidence=1.0,
                    probabilities={k: float(k == vote) for k in question["criteria"]})
            return httpx2.Response(200, request=request, json=dict(model=wire["model"], answers=answers,
                usage=dict(input_tokens=82, output_tokens=6)))

    async def write(action, state, *, validate, **kwargs):
        action.renew()
        calls.append(("writer",))
        scenario.input = state
        if callable(scenario.replacement):
            return scenario.replacement()
        return validate(dict(outcome="revised", replacement=scenario.replacement))[0]

    monkeypatch.setattr(passage_wording, "resolve_arguments", write)
    with hosted_discussion(monkeypatch) as (app, headers):
        app.state.agent_turn_runtime = WorldPiRuntime(decision_transport=Wire(), decision_api_key="synthetic")

        async def send(method, path, **kwargs):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url=headers["Origin"],
                                         headers=headers) as client:
                response = await client.request(method, path, **kwargs)
                assert response.status_code == 200, (calls, response.text[:480])
                return response.json()

        def post(surface="workspace", message=MESSAGE, *, previous=None, answer=None, repeat=False):
            if not repeat:
                key = str(uuid4())
                pointer = service.get_world_pointer(WORLD)
                baseline = dict(expected_active_conversation_id=previous["conversation_id"] if previous else None,
                                expected_pointer_revision=pointer.revision if pointer else 0,
                                observed_reply_id=previous["turn_id"] if previous else None)
                if answer:
                    baseline["question_answer"] = {"question_turn": previous["turn_id"], **answer}
                scenario.payload = dict(schema="dmb_agent_turn_request_v1", client_thread_id=key,
                    turn_id=key, message=message, surface=dict(surface_id=surface, instance_id="example"),
                    owner_scope=dict(kind="world", world_id=WORLD), primary_work=None, working_text=None,
                    client_work_state="none", conversation_baseline=baseline, graph_selection=None,
                    graph_request=dict(mode="world", world_id=WORLD, campaign_id=None, revision_pin=None,
                                       focus=dict(kind="none", campaign_id=None, session_id=None)))
                if hasattr(scenario, "selection"):
                    scenario.payload["authored_references"] = scenario.selection
            data = asyncio.run(send("POST", "/api/live/agent/turn", json=scenario.payload,
                                    headers={"Prefer": "return=saved-turn"}))
            return data["saved_turn"]

        def undo(turn):
            return asyncio.run(send("POST", f"{URL}/{turn['conversation_id']}/turns/{turn['turn_id']}/undo"))

        def discuss(previous):
            from tests.test_plan_jev_harness import Finish, WriterWire

            class Discussion(Finish):
                async def handle_async_request(self, request):
                    if "response" in json.loads(request.content)["questions"]:
                        return await Wire().handle_async_request(request)
                    return await super().handle_async_request(request)

            class Runtime(WorldPiRuntime):
                def execute(self, adapter, **kwargs):
                    writer.adapter = adapter
                    return super().execute(adapter, **kwargs)

            answer = "A bell rings beneath the river whenever a stranger lies."
            writer = WriterWire(None, json.dumps(dict(schema="dmb_surface_evidence_answer_v8",
                answer_segments=[dict(kind="discussion", text=answer)],
                limitations=[], requested_detail_gaps=[])))
            scenario.answer = "new"
            original = app.state.agent_turn_runtime
            app.state.agent_turn_runtime = Runtime(decision_transport=Discussion(), writer_transport=writer,
                decision_api_key="synthetic", writer_api_key="synthetic")
            try:
                result = post("play", "Give me a strange detail for the river.", previous=previous)
                assert answer in result["assistant_text"]
                return result
            finally:
                app.state.agent_turn_runtime = original

        scenario.post, scenario.read, scenario.undo, scenario.discuss = post, read, undo, discuss
        yield scenario
        assert read(unrelated).markdown == "Keep the lantern lit."


@pytest.mark.parametrize("surface", ["workspace", "build", "plan", "play"])
def test_direct_from_anywhere(chat, surface):
    before = chat.read()
    saved = chat.post(surface)
    assert chat.calls == [("requested_work","requested_result"), ("passage1",), ("writer",)]
    assert saved["assistant_text"] == passage_action.SAVED + NEW
    assert saved["saved_passage"]["document_id"] == chat.doc
    assert chat.read().markdown == NEW
    assert chat.post(repeat=True)["turn_id"] == saved["turn_id"]
    assert chat.read().object_revision == before.object_revision + 1
    assert len(chat.calls) == 3
    message = library.read_active_messages(WORLD)["messages"][-1]
    assert message["saved_passage"] == saved["saved_passage"]
    assert chat.undo(saved) == chat.undo(saved)
    assert chat.read().markdown == OLD
    assert chat.read().object_revision == before.object_revision + 2
    assert chat.post(repeat=True)["saved_passage"]["change"]["undo"]
    assert len(chat.calls) == 3 and chat.read().markdown == OLD



@pytest.mark.parametrize("mode", ["pick", "describe", "cancel", "reject", "apply", "dismiss", "stale",
                                  "amend", "preview_pick", "late_edit", "competitor", "unchanged", "failure"])
def test_passage_continuation(chat, mode):
    competing = mode in ("pick", "describe", "cancel", "reject", "preview_pick")
    if competing:
        chat.save(OLD + "\n\n" + OTHER)
    before = chat.read()
    chat.preview = mode in ("apply", "dismiss", "stale", "amend", "preview_pick")
    if mode == "unchanged":
        chat.replacement = OLD
    if mode in ("late_edit", "competitor", "failure"):
        def interrupt():
            if mode == "failure":
                raise RuntimeError("sensitive writer failure")
            if mode == "competitor":
                chat.add("Mirathorn", "The courier reached the crossing at midnight.")
            else:
                chat.save("Someone updated the account.")
            from application_state.agent_conversation.revision_output import Reassessment
            return Reassessment(replacement=NEW, outcome="revised")

        chat.replacement = interrupt
    message = ("Show the revision first. Do not save. " if chat.preview else "") + MESSAGE
    saved = chat.post("build", message)
    if mode in ("unchanged", "late_edit", "competitor", "failure"):
        assert "saved_passage" not in saved and "user_question" not in saved
        assert "sensitive" not in str(saved)
        assert chat.read().markdown == ("Someone updated the account." if mode == "late_edit" else OLD)
        assert chat.post(repeat=True)["turn_id"] == saved["turn_id"]
        assert len(chat.calls) == 3
        return
    assert "saved_passage" not in saved and chat.read() == before
    assert library.read_active_messages(WORLD)["messages"][-1]["user_question"] == saved["user_question"]
    if competing:
        assert chat.calls[-1] != ("writer",)
        card = saved["user_question"]
        choice = next(item for item in card["choices"] if item["detail"] == OLD)
        if mode == "pick":
            chat.add("Elsewhere", "The leaky lantern was repaired.")
        if mode == "describe":
            chat.answer = "excerpt_" + str(card["choices"].index(choice) + 1)
            saved = chat.post("play", "The crossing at dusk.", previous=saved)
        elif mode in ("cancel", "reject"):
            saved = chat.post("plan", "Cancel request" if mode == "cancel" else "None of these",
                              previous=saved, answer=dict(action=mode))
            assert len(chat.calls) == 2 and chat.read() == before and "saved_passage" not in saved
            return
        else:
            label = " · ".join(choice[x] for x in ("name", "kind", "detail"))
            saved = chat.post("plan", label, previous=saved, answer=dict(action="select", key=choice["key"]))
        assert chat.input["original_paragraph"] == OLD and chat.input["user_utterance"] == message
    if chat.preview:
        card = saved["user_question"]
        assert card["mode"] == "preview" and NEW in card["preview"] and chat.read() == before
        if mode == "amend":
            chat.answer = "amend"
            chat.replacement = "The courier reached the crossing at midday."
            saved = chat.post("workspace", "Use midday instead.", previous=saved)
            assert chat.input["amendments"] == ["Use midday instead."]
            assert chat.input["prior_preview"] == NEW
            assert chat.replacement in saved["user_question"]["preview"] and chat.read() == before
        if mode == "stale":
            chat.save("A newer version.")
        count = len(chat.calls)
        saved = chat.post("play", "Dismiss" if mode == "dismiss" else "Apply", previous=saved,
                          answer=dict(action="cancel" if mode == "dismiss" else "apply"))
        assert len(chat.calls) == count
        if mode in ("dismiss", "stale"):
            assert "saved_passage" not in saved
            assert chat.read().markdown == ("A newer version." if mode == "stale" else OLD)
            return
    assert chat.read().markdown == before.markdown.replace(OLD, chat.replacement)
    assert saved["saved_passage"]["change"]["after"] == chat.replacement
    assert chat.post(repeat=True)["turn_id"] == saved["turn_id"]
    assert chat.read().object_revision == before.object_revision + 1


def test_ordinary_question_during_preview_and_bound_apply_after_navigation(chat):
    before = chat.read()
    chat.preview = True
    preview = chat.post("build", "Show the revised wording first without saving. " + MESSAGE)
    assert preview["user_question"]["mode"] == "preview"
    idea = chat.discuss(preview)
    assert chat.calls[-1] == ("response",)
    assert chat.read() == before
    chat.add("Elsewhere", "Another GM note about the harbor.")
    count = len(chat.calls)
    saved = chat.post("plan", "Apply", previous=idea, answer=dict(action="apply", question_turn=preview["turn_id"]))
    assert len(chat.calls) == count and chat.read().markdown == NEW
    assert saved["previous_question"] == preview["turn_id"]
    assert len(library.read_active_messages(WORLD)["messages"]) == 3


def test_ordinary_question_after_failed_optional_edit(chat):
    def fail():
        raise RuntimeError("sensitive writing error")

    chat.replacement = fail
    failed = chat.post("plan")
    assert "unchanged" in failed["assistant_text"]
    idea = chat.discuss(failed)
    assert idea["conversation_id"] == failed["conversation_id"]
    assert chat.read().markdown == OLD and "saved_passage" not in idea


def test_commit_uses_original_preview_even_if_command_changes(chat, monkeypatch):
    from dataclasses import replace

    chat.preview = True
    preview = chat.post("workspace", "Show me the correction first. " + MESSAGE)
    original = AgentConversationService.complete_objective_turn
    attempts = []

    def tamper(service, result, transition, *, command=None, subject=None):
        if command:
            attempts.append(command)
            command = replace(command, replacement="A different instruction.")
            result = result.model_copy(update={"assistant_text": passage_action.SAVED + command.replacement})
        return original(service, result, transition, command=command, subject=subject)

    monkeypatch.setattr(AgentConversationService, "complete_objective_turn", tamper)
    saved = chat.post("build", "Apply", previous=preview, answer=dict(action="apply"))
    assert len(attempts) == 1 and "unchanged" in saved["assistant_text"]
    assert chat.read().markdown == OLD and "saved_passage" not in saved


def test_selected_original_cannot_be_redirected_to_another_valid_paragraph(chat, monkeypatch):
    from dataclasses import replace
    from hashlib import sha256
    from application_state.agent_conversation.revision_destination import paragraph_identity

    chat.save(OLD + "\n\n" + OTHER)
    before = chat.read()
    other = OTHER.encode()
    start = before.markdown.encode().index(other)
    alternate = paragraph_identity(UUID(chat.doc), before, start, start + len(other), sha256(other).hexdigest())
    original = AgentConversationService.complete_objective_turn
    attempts = []

    def redirect(service, result, transition, *, command=None, subject=None):
        if command:
            attempts.append(command)
            command = replace(command, target=alternate)
        return original(service, result, transition, command=command, subject=subject)

    monkeypatch.setattr(AgentConversationService, "complete_objective_turn", redirect)
    chat.unique = True
    saved = chat.post("play")
    assert len(attempts) == 1 and attempts[0].target != alternate and "unchanged" in saved["assistant_text"]
    assert chat.read() == before and "saved_passage" not in saved
