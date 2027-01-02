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
def chat(application_state_dsn, tmp_path, monkeypatch, request):
    service = AgentConversationService()
    monkeypatch.setenv("TYPESAFE_JEV_API_KEY", "synthetic-only")
    monkeypatch.setattr(agent, "_conversation_service", lambda _: service)
    monkeypatch.setattr(agent, "repo_root", lambda: tmp_path)
    monkeypatch.setattr(agent, "_managed_world_root", lambda: tmp_path)
    monkeypatch.setattr(agent, "session_dir", lambda: tmp_path / "sessions")
    monkeypatch.setattr(agent, "get_world_container", lambda key: SimpleNamespace(world_id=key, name="Test World"))
    monkeypatch.setenv("DUNGEONMIND_HERMES_GRAPH_MODEL", "gpt-6-luna")
    real_resolver = agent._work_resolver
    for name in ("_work_resolver", "_historical_work_resolver", "_graph_resolver"):
        monkeypatch.setattr(agent, name, lambda *a, **kw: pytest.fail("Unexpected workspace read"))

    def add(title, body):
        page = create_page_fixture(tmp_path, world_id=WORLD, campaign_id=WORLD, title=title,
            kind="worldbuilding_source", source_domain="worldbuilding", document_class="lore",
            authority_state="draft", visibility_state="internal")
        save_page(tmp_path, page.document_id, body)
        return page.document_id

    if getattr(request, "param", None) == "plain":
        page = create_page_fixture(tmp_path, world_id=WORLD, campaign_id=WORLD, title="Mirathorn",
            kind="worldbuilding_source", source_domain="worldbuilding", document_class=None,
            require_processing_intent=True, authority_state="draft", visibility_state="internal")
        doc = page.document_id
        save_page(tmp_path, doc, OLD)
    else:
        doc = add("Mirathorn", OLD)
    unrelated = add("Maelthor", "Keep the lantern lit.")
    calls = []
    scenario = SimpleNamespace(preview=False, answer="excerpt_1", replacement=NEW, calls=calls,
        save=lambda body: save_page(tmp_path, doc, body), doc=doc, add=add, unrelated=unrelated)

    def read(document=doc):
        with pages.page_read_snapshot() as conn:
            return pages.saved_prose_snapshot(conn, UUID(document), world_id=WORLD)

    class Wire(httpx2.AsyncBaseTransport):
        async def handle_async_request(self, request):
            wire = json.loads(request.content)
            if "requested_work" in wire["questions"]:
                scenario.opening = wire["state"]
                scenario.menu = wire["questions"]["requested_work"]["criteria"]
            fields = wire["questions"]
            calls.append(tuple(fields))
            assert doc not in str(wire) and unrelated not in str(wire)
            answers = {}
            for name, question in fields.items():
                if name == "domain":
                    vote = getattr(scenario, "domain", None)
                    if vote is None:
                        vote = "make" if getattr(scenario, "vote", None) == "write_document" else "change"
                elif name == "requested_work":
                    vote = getattr(scenario, "vote", "preview_revise_passage" if scenario.preview else "revise_passage")
                elif name == "requested_result":
                    vote = "use_action"
                elif name == "source_scope":
                    vote = "exclude"
                elif name == "operation":
                    vote = "finish_retrieval"
                elif name == "post_read_plan":
                    vote = "finish_if_selected_reads_succeed"
                elif name.startswith("candidate_"):
                    label = wire["state"]["candidates"][int(name.split("_")[1])]["label"]
                    vote = "include" if label == scenario.preview_title else "exclude"
                    if vote == "include":
                        scenario.included.append(label)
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
        scenario.instructions = kwargs.get("instructions")
        if kwargs.get("name") == "undo_document":
            return validate(scenario.reversal)[0]
        if kwargs.get("name") == "edit_document":
            if "combat_notes" in state:
                scenario.combat_options = state["combat_notes"]
                return validate(scenario.destination)[0]
            if "chat_drafts" in state or "play_fields" in state:
                scenario.offered = state.get("play_fields", state.get("chat_drafts"))
                scenario.draft_choices = set(state.get("chat_drafts", {}))
                return validate(dict(destination=scenario.destination))[0]
            if "adventure" in state:
                scenario.operations = kwargs["schema"]["properties"]["operation"]["enum"]
            edit = scenario.edit() if callable(scenario.edit) else scenario.edit
            fields = dict(requires_recap=False, campaign=None, session=None, session_literal=None, background_campaigns=[])
            if "destination_source" in kwargs["schema"]["properties"]:
                fields["destination_source"] = "instruction" if edit.get("campaign") or edit.get("session") else "document"
            if "page_reference" in kwargs["schema"]["properties"]:
                assert "open_page" in kwargs["schema"]["properties"]["target"]["enum"]
                assert "document" not in state
                fields.update(page_reference="", quote="")
            reply = {**fields, **edit}
            if "original" in reply:
                quote = reply.pop("original")
                anchors = list(state.get("document", {}).get("anchors", {}).values())
                ids = [i for i, text in enumerate(anchors, 1) if text == quote.rstrip(".")]
                first = ids[0] if ids else None
                reply.update(first_id=first, last_id=first + 1 if first and quote.endswith(".") else first)
            return validate(reply)[0]
        if kwargs.get("name") == "create_adventure":
            scenario.source_outline = state["outline"]
            return validate(scenario.scenes)[0]
        if kwargs.get("name") == "create_document":
            return validate(scenario.creation)[0]
        if callable(scenario.replacement):
            return scenario.replacement()
        return validate(dict(outcome="revised", replacement=scenario.replacement))[0]

    from apps.live_control_server.services import conversation_document
    scenario.resolve = conversation_document.resolve_arguments
    from apps.live_control_server.services import adventure_from_outline
    monkeypatch.setattr(adventure_from_outline, "resolve_arguments", write)
    monkeypatch.setattr(conversation_document, "resolve_arguments", write)
    monkeypatch.setattr(passage_wording, "resolve_arguments", write)
    with hosted_discussion(monkeypatch) as (app, headers):
        app.state.agent_turn_runtime = WorldPiRuntime(decision_transport=Wire(), decision_api_key="synthetic")

        async def send(method, path, *, status=200, **kwargs):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url=headers["Origin"],
                                         headers=headers) as client:
                response = await client.request(method, path, **kwargs)
                assert response.status_code == status, (calls, response.text[:480])
                return response.json()

        def post(surface="workspace", message=MESSAGE, *, previous=None, answer=None, repeat=False, status=200):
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
                if surface == "play" and hasattr(scenario, "play_origin"):
                    scenario.payload["origin_work"] = scenario.play_origin
                if surface == "plan" and hasattr(scenario, "plan_origin"):
                    scenario.payload["origin_work"] = scenario.plan_origin
                if hasattr(scenario, "selection"):
                    scenario.payload["authored_references"] = scenario.selection
            headers = {"Prefer": "return=saved-turn"}
            if getattr(scenario, "vote", None) == "loose_end_opportunities":
                headers["X-Buddy-Loose-Ends"] = "1"
            data = asyncio.run(send("POST", "/api/live/agent/turn", json=scenario.payload, status=status, headers=headers))
            return data["saved_turn"] if status == 200 else data["detail"]

        def undo(turn):
            return asyncio.run(send("POST", f"{URL}/{turn['conversation_id']}/turns/{turn['turn_id']}/undo"))

        def discuss(previous, message="Give me a strange detail for the river."):
            from tests.test_plan_jev_harness import Finish, WriterWire

            class Discussion(Finish):
                async def handle_async_request(self, request):
                    questions = json.loads(request.content)["questions"]
                    scenario.discussion_calls.append(tuple(questions))
                    if getattr(scenario, "vote", None) == "editable_chat_drafts" or hasattr(scenario, "preview_title") or getattr(scenario, "accent", False) or "response" in questions or "domain" in questions:
                        return await Wire().handle_async_request(request)
                    return await super().handle_async_request(request)

            class Runtime(WorldPiRuntime):
                def execute(self, adapter, **kwargs):
                    writer.adapter = adapter
                    return super().execute(adapter, **kwargs)

            answer = getattr(scenario, "discussion_reply", "A bell rings beneath the river whenever a stranger lies.")
            segments = [dict(kind="discussion", text=answer)]
            if getattr(scenario, "proposal_preview", False):
                segments = [dict(kind="proposal", text=answer, label="invented_idea")]
            if getattr(scenario, "vote", None) == "editable_chat_drafts":
                segments = [dict(kind="proposal", text=value, label="invented_idea")
                            for value in (answer, "Second option.")]
            if getattr(scenario, "cite_preview", False):
                segments[:0] = [dict(kind="related_page_claim", text=text, passage_id="p1.1")
                                for text in (NEW, "The courier arrived at dawn.")]
            writer = WriterWire(None, json.dumps(dict(schema="dmb_surface_evidence_answer_v8",
                answer_segments=segments,
                limitations=[], requested_detail_gaps=[])))
            scenario.discussion_calls = []
            scenario.answer = "new"
            original = app.state.agent_turn_runtime
            app.state.agent_turn_runtime = Runtime(decision_transport=Discussion(), writer_transport=writer,
                decision_api_key="synthetic", writer_api_key="synthetic")
            try:
                result = post("play", message, previous=previous)
                assert answer in result["assistant_text"]
                return result
            finally:
                app.state.agent_turn_runtime = original

        scenario.post, scenario.read, scenario.undo, scenario.discuss = post, read, undo, discuss
        def location(turn, status=200):
            path = f"/api/live/agent/worlds/{WORLD}/conversation/turns/{turn['turn_id']}/saved-passage"
            return asyncio.run(send("GET", path, status=status))

        def exported_document(turn):
            path = f"/api/live/agent/worlds/{WORLD}/conversation/turns/{turn['turn_id']}/context-trace"
            trace, = asyncio.run(send("GET", path))["attempts"]
            bundle = asyncio.run(send("GET", f"{path}/{trace['trace_id']}/export"))
            assert bundle["trace"]["turn_id"] == turn["turn_id"]
            return bundle["trace"]["exchange"].get("saved_document")

        scenario.exported_document = exported_document
        scenario.location = location
        scenario.stream = app, headers, real_resolver
        yield scenario
        assert read(unrelated).markdown == "Keep the lantern lit."


@pytest.mark.parametrize("surface", ["workspace", "build", "plan", "play"])
def test_direct_from_anywhere(chat, surface):
    before = chat.read()
    saved = chat.post(surface)
    assert chat.calls == [("domain",), ("requested_work", "source_scope"), ("passage1",), ("writer",)]
    assert saved["assistant_text"] == passage_action.SAVED + NEW
    assert saved["saved_passage"]["document_id"] == chat.doc
    assert chat.read().markdown == NEW
    assert chat.post(repeat=True)["turn_id"] == saved["turn_id"]
    assert chat.read().object_revision == before.object_revision + 1
    assert len(chat.calls) == 4
    message = library.read_active_messages(WORLD)["messages"][-1]
    assert message["saved_passage"] == saved["saved_passage"]
    assert chat.undo(saved) == chat.undo(saved)
    assert chat.read().markdown == OLD
    assert chat.read().object_revision == before.object_revision + 2
    assert chat.post(repeat=True)["saved_passage"]["change"]["undo"]
    assert len(chat.calls) == 4 and chat.read().markdown == OLD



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
        assert len(chat.calls) == 4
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
            assert len(chat.calls) == 3 and chat.read() == before and "saved_passage" not in saved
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
    assert chat.discussion_calls == [("response",), ("domain",), ("requested_work", "source_scope")]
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


@pytest.mark.parametrize("surface", ["workspace", "build", "plan", "play"])
def test_document_creation(chat, surface):
    chat.vote = "write_document"
    chat.creation = dict(mode="compose", title="River", kind="lore", session=None, session_literal=None, background_campaigns=[], campaign=None, markdown=OLD)
    saved = chat.post(surface, "Save a new page called River. " + OLD)
    assert saved["assistant_text"] == "Created “River”."
    link = saved["saved_document"]
    assert chat.exported_document(saved) == link
    assert chat.read(link["document_id"]).markdown == OLD
    assert chat.post(repeat=True)["saved_document"] == link
    assert library.read_active_messages(WORLD)["messages"][-1]["saved_document"] == link
    assert chat.undo(saved) == chat.undo(saved)
    assert chat.post(repeat=True)["saved_document"]["change"]["undo"]
    assert chat.exported_document(saved) == chat.post(repeat=True)["saved_document"]
    assert len(pages.list_pages(world_id=WORLD)) == 2
    assert chat.calls == [("domain",), ("requested_work", "source_scope"), ("writer",)]


@pytest.mark.parametrize("kind,session", [("document", 33), ("document", None), ("lore", 33)])
def test_new_page_uses_only_metadata_for_its_kind(chat, kind, session):
    chat.vote = "write_document"
    chat.creation = dict(mode="compose", title="Session 33 Prep", kind=kind,
                         session=session, session_literal="33" if session else None,
                         background_campaigns=["C10"] if kind == "lore" else [],
                         campaign="C20", markdown=OLD)
    saved = chat.post("build", "Create a page for Session 33 Prep. " + OLD)
    link = saved["saved_document"]
    page = pages.snapshot_page(link["document_id"], world_id=WORLD)
    assert page.markdown == OLD
    assert page.metadata == pages.PageMetadata(document_class="lore" if kind == "lore" else None)
    assert chat.post(repeat=True)["saved_document"] == link
    assert chat.undo(saved) == chat.undo(saved)


@pytest.mark.parametrize("metadata", [dict(session_literal="33"), dict(background_campaigns=["C10"])])
def test_missing_material_cannot_supply_session_evidence(metadata):
    from apps.live_control_server.services.conversation_document import _materialize
    args = dict(mode="need_notes", title="", kind="document", session=None,
                session_literal=None, background_campaigns=[], campaign=None, markdown="")
    with pytest.raises(ValueError, match="A material request"):
        _materialize(args | metadata, {})


@pytest.mark.parametrize("mode", ["duplicate", "decline", "missing", "preview", "false_save", "mixed_question"])
def test_document_no_effect(chat, mode):
    chat.vote = "write_document"
    chat.creation = dict(mode="compose", title="River", kind="lore", session=None, session_literal=None, background_campaigns=[], campaign=None, markdown=OLD)
    if mode == "duplicate":
        chat.creation.update(title="MIRATHORN")
    elif mode == "decline":
        chat.creation.update(mode="decline", markdown="")
    elif mode == "false_save":
        chat.creation.update(mode="need_notes", title="", kind="document", markdown="I saved the recap.")
    elif mode == "mixed_question":
        chat.creation.update(mode="need_notes", markdown="")
    elif mode == "missing":
        chat.creation.update(mode="copy_reply", markdown="")
    else:
        chat.creation.update(mode="preview")
    saved = chat.post("workspace", "Show me a potential page.")
    assert saved["assistant_text"] not in ("I saved the recap.", "What would you like to explore next?")
    assert "saved_document" not in saved
    assert chat.exported_document(saved) is None
    assert chat.read().markdown == OLD
    assert len(pages.list_pages(world_id=WORLD)) == 2


@pytest.mark.parametrize(("model", "mismatch"), [
    ("gpt-6-luna", None), ("gpt-6-luna", "missing_material"), ("gpt-6.1-sol", None),
    ("gpt-6.1-sol", "undo_document"), ("gpt-6.1-sol", "create_document"), ("gpt-6.1-sol", "edit_document"),
])
def test_copy_actual_previous_answer_through_sdk(chat, monkeypatch, model, mismatch):
    monkeypatch.setenv("DUNGEONMIND_HERMES_GRAPH_MODEL", model)
    from apps.live_control_server.services import conversation_document, plan_jev_writer

    # Preserve a long answer from another page beyond the opening excerpt.
    chat.unique = True
    chat.replacement = "The courier walked all night. " * 60 + "Dawn."
    prior = chat.post("build")
    assert len(prior["assistant_text"]) > 1200
    chat.vote = "write_document"
    message = "Save that answer as a new page called River."
    provider = plan_jev_writer.PlanWriterProvider
    wires = []

    def respond(request):
        wire = json.loads(request.content)
        wires.append(wire)
        output = dict(mode="copy_reply", title="River", kind="document", session=None, session_literal=None, background_campaigns=[], campaign=None, markdown="")
        if mismatch == "missing_material":
            output.update(mode="need_selection", title="", markdown="")
        if wire["text"]["format"]["name"] == "undo_document":
            output = dict(target="previous", title=None)
        if wire["text"]["format"]["name"] == "edit_document":
            offered = json.loads(wire["input"][0]["content"])["document"]["anchors"]
            first = next(int(key) for key, value in offered.items() if value == "Dawn")
            assert offered[str(first + 1)] == "."
            output = dict(target="previous", title="River", requires_recap=False, campaign=None,
                          session=None, session_literal=None, background_campaigns=[], operation="replace", first_id=first, last_id=first + 1, replacement="Sunrise.")
        return httpx.Response(200, json=dict(id="resp_test", object="response", created_at=1, status="completed",
            model="gpt-6-luna" if mismatch == wire["text"]["format"]["name"] else wire["model"], output=[dict(type="message", id="msg_test", role="assistant", status="completed",
                content=[dict(type="output_text", text=json.dumps(output), annotations=[])])],
            usage=dict(input_tokens=90, output_tokens=32, total_tokens=122,
                       input_tokens_details=dict(cached_tokens=0), output_tokens_details=dict(reasoning_tokens=0))))

    attempts = []

    async def recorded(action, *args, **kwargs):
        try:
            return await chat.resolve(action, *args, **kwargs)
        finally:
            attempts.append(dict(action.calls[-1]))

    def check_attempt():
        call = attempts[-1]
        assert call["requested_model"] == model
        assert call["response_model"] == ("gpt-6-luna" if mismatch == wires[-1]["text"]["format"]["name"] else model)
        assert call["status"] == ("error" if mismatch == wires[-1]["text"]["format"]["name"] else "ok")
        assert call["usage"] == dict(status="reported", input_tokens=90, output_tokens=32)

    monkeypatch.setattr(conversation_document, "resolve_arguments", recorded)
    monkeypatch.setattr(plan_jev_writer, "PlanWriterProvider",
                        lambda **kw: provider(api_key="test", transport=httpx.MockTransport(respond), **kw))
    saved = chat.post("workspace", message, previous=prior)
    wire, = wires
    from apps.live_control_server.services.provider_transcript import read_transcript
    trace, = AgentConversationService().list_context_trace_attempts(
        world_id=WORLD, turn_id=UUID(saved["turn_id"]))
    domain, opening, writer = read_transcript(trace)["calls"]
    assert json.loads(domain["response"])["answers"]["domain"]["choice"] == "make"
    assert json.loads(opening["request"])["state"]["user_utterance"] == message
    assert json.loads(opening["response"])["answers"]["requested_work"]["choice"] == "write_document"
    assert json.loads(writer["request"]) == wire
    assert wire["instructions"].startswith("The selected action is write_document.")
    assert set(wire["text"]["format"]["schema"]["properties"]["mode"]["enum"]) == {
        "compose", "copy_reply", "blank", "need_notes", "need_selection", "need_subject"}
    assert writer["phase"] == opening["phase"] == "complete"
    text = json.loads(writer["response"])["output"][0]["content"][0]["text"]
    if mismatch == "missing_material":
        assert json.loads(text)["mode"] == "need_selection"
        assert writer["application"][0]["outcome"].startswith("Missing document material.")
        assert saved["assistant_text"] == "Which part of our conversation should I save?"
        assert not saved.get("saved_document")
        return
    assert json.loads(text)["mode"] == "copy_reply"
    if not mismatch:
        assert writer["application"][0]["outcome"] == "Document arguments accepted"
    check_attempt()
    assert wire["model"] == model
    assert not wire["tools"] and wire["text"]["format"]["name"] == "create_document"
    assert json.loads(wire["input"][0]["content"]) == dict(user_utterance=message,
        completed_exchanges=[dict(earlier_request=MESSAGE, earlier_reply=prior["assistant_text"])])
    if mismatch == "create_document":
        assert not saved.get("saved_document")
        assert len(pages.list_pages(world_id=WORLD)) == 2
        return
    page = pages.snapshot_page(saved["saved_document"]["document_id"], world_id=WORLD)
    assert page.metadata.document_class is None
    assert page.markdown == prior["assistant_text"]
    chat.vote = "edit_document"
    changed = chat.post("plan", "Change Dawn to Sunrise in that document.", previous=saved)
    check_attempt()
    if mismatch == "edit_document":
        assert wires[1]["model"] == model
        assert not changed.get("saved_document")
        assert pages.snapshot_page(saved["saved_document"]["document_id"], world_id=WORLD).markdown == page.markdown
        return
    assert changed["saved_document"]["document_id"] == saved["saved_document"]["document_id"]
    assert len(wires) == 2 and wires[1]["text"]["format"]["name"] == "edit_document"
    assert wires[1]["model"] == model
    assert "latest saved page in this conversation" in wires[1]["instructions"]
    assert wires[1]["instructions"].startswith("The selected action is edit_document.")
    assert "Only user_utterance" not in wires[1]["instructions"]
    fields = wires[1]["text"]["format"]["schema"]["properties"]
    assert "decline" not in fields["operation"]["enum"] and "decline" not in fields["target"]["enum"]
    document = json.loads(wires[1]["input"][0]["content"])["document"]
    assert document["title"] == "River" and document["markdown"] == page.markdown
    assert "original" not in fields and {"first_id", "last_id"} <= fields.keys()
    updated = pages.snapshot_page(saved["saved_document"]["document_id"], world_id=WORLD)
    assert updated.markdown == page.markdown.replace("Dawn.", "Sunrise.")
    chat.vote = "undo_document"
    undone = chat.post("play", "Undo that.", previous=changed)
    assert len(wires) == 3 and wires[-1]["text"]["format"]["name"] == "undo_document"
    assert wires[-1]["instructions"].startswith("The selected action is undo_document.")
    assert wires[-1]["text"]["format"]["schema"]["properties"]["target"]["enum"] == [
        "previous", "named", "unresolved"]
    check_attempt()
    if mismatch == "undo_document":
        assert "document_reversal" not in undone
        assert pages.snapshot_page(saved["saved_document"]["document_id"], world_id=WORLD).markdown == updated.markdown
    else:
        assert undone["assistant_text"].startswith("Restored “River”")
        assert pages.snapshot_page(saved["saved_document"]["document_id"], world_id=WORLD).markdown == page.markdown


@pytest.mark.parametrize("case", ["save", "edit", "rebind", "wrong_named", "unknown_campaign", "wrong_previous", "processing", "prefix", "other", "wrong_session", "multiple", "omitted", "unavailable", "choose", "chat_cancel", "text_cancel", "stale", "cancel", "changed"])
def test_recap_argument_binding(chat, monkeypatch, case):
    _bind_campaigns(monkeypatch, unavailable=case == "unavailable")
    from application_state.unit_of_work import unit_of_work
    chat.vote = "write_document"
    chat.creation = dict(mode="compose", title="Crossing", kind="recap", session=32, session_literal="32", background_campaigns=[], campaign="C20", markdown=OLD)
    message = "Save a new Session 32 recap for C20. " + OLD
    if case in ("choose", "chat_cancel", "text_cancel", "stale", "cancel", "changed"):
        chat.creation.update(campaign=None)
        message = "Save a new Session 32 recap. " + OLD
        first = chat.post("workspace", message)
        assert "saved_document" not in first
        card = first["user_question"]
        assert library.read_active_messages(WORLD)["messages"][-1]["user_question"] == card
        option = next(c for c in card["choices"] if c["name"] == "C20")
        if case == "stale":
            with unit_of_work() as conn:
                conn.execute("UPDATE workspace.world_native_binding SET binding_version=binding_version+1 WHERE world_id=%s", (WORLD,))
        if case == "changed":
            chat.add("Crossing", "Intervening save")
        if case == "cancel":
            result = chat.post("build", "Cancel request", previous=first, answer=dict(action="cancel"))
        elif case in ("text_cancel", "chat_cancel"):
            if case == "text_cancel":
                result = chat.post("plan", "cancel", previous=first, answer=dict(action="text"))
            else:
                result = chat.discuss(first, "cancel")
            assert "saved_document" not in result and len(pages.list_pages(world_id=WORLD)) == 2
            return
        else:
            result = chat.post("play", "C20 · Campaign", previous=first,
                               answer=dict(action="select", key=option["key"]))
        assert chat.calls == [("domain",), ("requested_work", "source_scope"), ("writer",)]
        if case in ("stale", "cancel", "changed"):
            assert "saved_document" not in result
            assert len(pages.list_pages(world_id=WORLD)) == (3 if case == "changed" else 2)
            return
        assert chat.post(repeat=True)["saved_document"] == result["saved_document"]
        page = pages.snapshot_page(result["saved_document"]["document_id"], world_id=WORLD)
        assert page.metadata.recap_campaign_id == "C20" and page.metadata.recap_session == 32
        assert page.markdown == OLD
        assert chat.undo(result) == chat.undo(result)
        return
    if case == "prefix":
        chat.creation.update(campaign="C2")
    elif case == "other":
        message += " Also C2."
        chat.creation.update(campaign=None)
    elif case == "wrong_session":
        chat.creation.update(session=31)
    elif case == "multiple":
        message += " Include Session 31."
        chat.creation.update(session=None, session_literal=None)
    elif case in {"omitted", "unavailable"}:
        chat.creation.update(campaign=None)
    saved = chat.post("workspace", message)
    if case not in ("save", "edit", "rebind", "wrong_named", "unknown_campaign", "wrong_previous", "processing"):
        assert "saved_document" not in saved
        assert len(pages.list_pages(world_id=WORLD)) == 2
        return
    page = pages.snapshot_page(saved["saved_document"]["document_id"], world_id=WORLD)
    assert page.markdown == OLD
    assert page.metadata == pages.PageMetadata(document_class="recap", recap_campaign_id="C20", recap_session=32)
    if case in ("wrong_named", "unknown_campaign", "wrong_previous"):
        chat.vote = "edit_document"
        message = ("Change dusk to dawn in Crossing, C2 Session 32." if case == "wrong_named"
                   else "Change dusk to dawn in that recap, Session 31.")
        if case == "unknown_campaign":
            message = "Change dusk to dawn in Crossing, campaign C99, Session 32."
        session = 31 if case == "wrong_previous" else 32
        chat.edit = dict(target="previous" if case == "wrong_previous" else "named", title="Crossing",
                         operation="replace", original="dusk", replacement="dawn", requires_recap=True,
                         session=session, session_literal=str(session),
                         campaign={"wrong_named": "C2", "unknown_campaign": "C99"}.get(case))
        refused = chat.post("plan", message, previous=saved)
        assert "saved_document" not in refused and chat.calls[-1] == ("writer",)
        assert pages.snapshot_page(saved["saved_document"]["document_id"], world_id=WORLD).markdown == OLD
        return
    if case == "processing":
        key = saved["saved_document"]["document_id"]
        with unit_of_work() as conn:
            conn.execute("""UPDATE content.page_metadata m SET ready_object_revision=w.object_revision,
                ready_context_sha256=i.target_sha256 FROM ingest.document_processing_target i
                JOIN content.work_object w ON w.work_object_id=i.source_id
                WHERE m.work_object_id=%s AND i.source_id=m.work_object_id""", (key,))
            conn.execute("SELECT ingest.schedule_document_revision(%s)", (key,))
            assert conn.execute("SELECT 1 FROM ingest.current_document_ingest_input WHERE source_id=%s", (key,)).fetchone()
    if case in ("edit", "rebind", "processing"):
        chat.vote = "edit_document"

        def correction():
            if case == "rebind":
                with unit_of_work() as conn:
                    conn.execute("UPDATE workspace.world_native_binding SET binding_version=2 WHERE world_id=%s", (WORLD,))
            return dict(target="previous", title="Crossing", operation="replace", original="dusk", replacement="dawn")

        chat.edit = correction
        changed = chat.post("plan", "Change dusk to dawn in that recap.", previous=saved)
        current = pages.snapshot_page(saved["saved_document"]["document_id"], world_id=WORLD)
        assert current.metadata == page.metadata
        if case == "rebind":
            assert "saved_document" not in changed and current.markdown == OLD
            return
        if case == "processing":
            with unit_of_work() as conn:
                assert not conn.execute("SELECT 1 FROM ingest.current_document_ingest_input WHERE source_id=%s", (key,)).fetchone()
        assert current.markdown == NEW and chat.undo(changed) == chat.undo(changed)
        if case == "processing":
            with unit_of_work() as conn:
                assert not conn.execute("SELECT 1 FROM ingest.current_document_ingest_input WHERE source_id=%s", (key,)).fetchone()
            return
        assert pages.snapshot_page(saved["saved_document"]["document_id"], world_id=WORLD).markdown == OLD
    assert chat.undo(saved) == chat.undo(saved)


@pytest.mark.parametrize("changed", [False, True])
def test_duplicate_requires_explicit_separate_choice(chat, changed):
    chat.vote = "write_document"
    chat.creation = dict(mode="compose", title="Mirathorn", kind="lore", session=None, session_literal=None, background_campaigns=[], campaign=None, markdown=NEW)
    first = chat.post("build", "Save a new Mirathorn page. " + NEW)
    choice, = first["user_question"]["choices"]
    assert choice["kind"] == "Create separate copy"
    assert len(pages.list_pages(world_id=WORLD)) == 2
    if changed:
        from application_state.unit_of_work import unit_of_work
        with unit_of_work() as conn:
            conn.execute("UPDATE content.work_object SET title='Renamed',object_revision=object_revision+1 WHERE work_object_id=%s",
                         (UUID(chat.doc),))
        chat.add("Mirathorn", "Replacement")
    label = " · ".join(choice[k] for k in ("name", "kind", "detail"))
    saved = chat.post("workspace", label, previous=first, answer=dict(action="select", key=choice["key"]))
    if changed:
        assert "saved_document" not in saved and len(pages.list_pages(world_id=WORLD)) == 3
        return
    assert chat.read(saved["saved_document"]["document_id"]).markdown == NEW
    assert chat.read().markdown == OLD
    assert chat.undo(saved) == chat.undo(saved)
    assert len(pages.list_pages(world_id=WORLD)) == 2


@pytest.mark.parametrize("target", ["previous", "named", "different"])
def test_edit_previous_document(chat, target):
    chat.vote = "write_document"
    chat.creation = dict(mode="compose", title="River", kind="lore", session=None, session_literal=None, background_campaigns=[], campaign=None, markdown=OLD)
    first = chat.post(message="Save a new page called River. " + OLD)
    document = first["saved_document"]["document_id"]
    chat.vote = "edit_document"
    chat.edit = dict(target="previous" if target == "previous" else "named",
                     title="Mirathorn" if target == "different" else "River",
                     operation="replace", original="dusk", replacement="dawn")
    second = chat.post("plan", "Change dusk to dawn in that saved page.", previous=first)
    if target == "different":
        assert not second.get("saved_document")
        assert chat.read(document).markdown == OLD
        assert chat.read().markdown == OLD
        return
    assert second["saved_document"]["document_id"] == document, second["assistant_text"]
    assert chat.read(document).markdown == NEW
    assert chat.post(repeat=True)["turn_id"] == second["turn_id"]
    assert chat.undo(second) == chat.undo(second)
    assert chat.read(document).markdown == OLD
    assert chat.undo(first) == chat.undo(first)
    assert len(pages.list_pages(world_id=WORLD)) == 2


@pytest.mark.parametrize("mode", ["named", "late", "wrong", "duplicate", "decline"])
def test_edit_named_document(chat, mode):
    chat.vote = "edit_document"

    def edit():
        if mode == "late":
            chat.save(OTHER)
        if mode == "duplicate":
            chat.add("Mirathorn", "An unrelated document.")
        return dict(target="decline" if mode == "decline" else "named",
                    title="Maelthor" if mode == "wrong" else "Mirathorn",
                    operation="replace", original="dusk", replacement="dawn")

    chat.edit = edit
    saved = chat.post("play", "Replace dusk with dawn in Mirathorn.")
    assert bool(saved.get("saved_document")) == (mode == "named"), saved["assistant_text"]
    assert chat.read().markdown == (NEW if mode == "named" else OTHER if mode == "late" else OLD)


@pytest.mark.parametrize("clarify", [False, True])
def test_repeated_document_selection_and_undo(chat, clarify):
    source = "First dusk. Second dusk."
    chat.save(source)
    chat.vote = "edit_document"
    selected = None if clarify else 5
    chat.edit = dict(target="named", title="Mirathorn", operation="clarify" if clarify else "replace",
                     first_id=selected, last_id=selected, replacement="" if clarify else "dawn")
    which = "" if clarify else "the second "
    saved = chat.post("play", f"Replace {which}dusk with dawn in Mirathorn.")
    if clarify:
        assert saved["user_question"]["mode"] == "edit_location"
        assert saved["assistant_text"].startswith("Where in “Mirathorn” should I make this edit?")
        assert not saved.get("saved_document")
    else:
        assert saved["saved_document"]
        assert chat.read().markdown == "First dusk. Second dawn."
        assert chat.post(repeat=True)["turn_id"] == saved["turn_id"]
        chat.undo(saved)
    assert chat.read().markdown == source


def test_repeated_selection_after_clarification(chat):
    source = "First dusk. Second dusk."
    chat.save(source)
    chat.vote = "edit_document"
    chat.edit = dict(target="named", title="Mirathorn", operation="clarify",
                     first_id=None, last_id=None, replacement="")
    instruction = "In Mirathorn, make dusk read dawn."
    question = chat.post("play", instruction)
    assert question["user_question"]["mode"] == "edit_location"
    assert not question.get("saved_document") and chat.read().markdown == source
    chat.answer = "place"
    chat.edit.update(operation="replace", first_id=5, last_id=5, replacement="dawn")
    reply = "Only the last one in Mirathorn."
    saved = chat.post("plan", reply, previous=question)
    assert chat.input["pending_edit"] == instruction
    assert chat.input["user_utterance"] == reply
    assert saved["saved_document"]
    assert chat.read().markdown == "First dusk. Second dawn."
    chat.undo(saved)
    assert chat.read().markdown == source


@pytest.mark.parametrize("target,operation,reply", [
    ("unresolved", "clarify", "Which saved document"),
    ("unresolved", "replace", "Which saved document"),
    ("named", "clarify", "Which passage"),
    ("named", "unsupported", "I can edit the saved document"),
])
def test_missing_edit_arguments_never_apply_patch(chat, target, operation, reply):
    chat.vote = "edit_document"
    chat.edit = dict(target=target, title="Mirathorn", operation=operation, original="dusk", replacement="dawn")
    saved = chat.post("play", "Apply that change to Mirathorn.")
    assert saved["assistant_text"].startswith(reply)
    assert not saved.get("saved_document")
    assert chat.read().markdown == OLD


def test_recap_request_cannot_edit_unbound_lore(chat):
    chat.vote = "edit_document"
    chat.edit = dict(target="named", title="Mirathorn", operation="replace", original="dusk",
                     replacement="dawn", requires_recap=True, campaign="C99", session=32, session_literal="32")
    saved = chat.post("plan", "Change dusk to dawn in the Mirathorn recap, campaign C99, Session 32.")
    assert "saved_document" not in saved
    assert chat.calls == [("domain",), ("requested_work", "source_scope"), ("writer",)]
    assert chat.read().markdown == OLD


def test_campaign_word_in_document_title(chat):
    key = chat.add("Campaign Notes", OLD)
    chat.vote = "edit_document"
    chat.edit = dict(target="named", title="Campaign Notes", operation="replace", original="dusk", replacement="dawn")
    saved = chat.post("plan", "Replace dusk with dawn in Campaign Notes.")
    assert saved["saved_document"]["document_id"] == key
    assert chat.read(key).markdown == NEW


@pytest.mark.parametrize("case", ["same", "same_named", "different", "different_named", "punctuation_named", "stale", "stale_named", "duplicate"])
def test_quoted_title_in_previous_result_edit(chat, case, tmp_path):
    selection = "named" if case.endswith("_named") else "previous"
    case = case.removesuffix("_named")
    chat.vote = "write_document"
    chat.creation = dict(mode="compose", title="River", kind="lore", session=None, session_literal=None, background_campaigns=[], campaign=None, markdown=OLD)
    first = chat.post(message="Save a new page called River. " + OLD)
    document = first["saved_document"]["document_id"]
    if case == "stale":
        save_page(tmp_path, document, OLD + " A later change.")
    if case == "duplicate":
        chat.add("River", OTHER)
    title = "Mirathorn" if case in ("different", "punctuation") else "River"
    chat.vote = "edit_document"
    chat.edit = dict(target=selection, title=title, operation="replace", original="dusk", replacement=title)
    if case == "punctuation":
        chat.edit.update(original="dusk.", replacement=title + ".")
    changed = chat.post("plan", f'In that saved page, replace “dusk” with “{title}”.', previous=first)
    if case == "same":
        assert changed["saved_document"]["document_id"] == document
        assert chat.read(document).markdown == OLD.replace("dusk", title)
        assert chat.undo(changed) == chat.undo(changed)
    else:
        assert "saved_document" not in changed
    assert chat.read(document).markdown == (OLD + " A later change." if case == "stale" else OLD)
    assert chat.read().markdown == OLD


@pytest.mark.parametrize("mode", ["discussion", "two", "three", "action", "other", "undone", "stale_browser"])
def test_followup_through_discussion(chat, mode):
    chat.vote = "write_document"
    chat.creation = dict(mode="compose", title="Crossing", kind="lore", session=None, session_literal=None, background_campaigns=[], campaign=None, markdown=OLD)
    saved = chat.post(message="Save a new page called Crossing. " + OLD)
    doc = saved["saved_document"]["document_id"]
    topic = "What about Mirathorn?" if mode == "other" else "Discuss the mood of that scene."
    if mode == "action":
        chat.accent = True
        chat.vote = "preview_sky_accent"
    latest = chat.discuss(saved, topic)
    if mode == "action":
        assert latest["accent_preview"] == "sky"
    if mode in ("two", "three"):
        latest = chat.discuss(latest)
    if mode == "three":
        latest = chat.discuss(latest)
    assert chat.read(doc).markdown == OLD
    if mode == "undone":
        chat.undo(saved)
    chat.vote = "edit_document"
    chat.edit = dict(target="previous", title="Crossing", operation="replace", original="dusk", replacement="dawn")
    result = chat.post("plan", "Change dusk to dawn in that saved page.",
                       previous=saved if mode == "stale_browser" else latest)
    if mode in ("discussion", "two", "three"):
        assert result["saved_document"]["document_id"] == doc
        assert chat.read(doc).markdown == NEW
        assert chat.post(repeat=True)["turn_id"] == result["turn_id"]
        chat.undo(result)
        assert chat.read(doc).markdown == OLD
    else:
        assert "saved_document" not in result
        if mode != "undone":
            assert chat.read(doc).markdown == OLD


@pytest.mark.parametrize("competing", [False, True])
def test_prior_correction_across_discussion(chat, competing, monkeypatch):
    from application_state.agent_conversation import document_destination

    monkeypatch.setattr(document_destination, "WORLD_HISTORY_LIMIT", 2)
    chat.vote = "write_document"
    chat.creation = dict(mode="compose", title="Crossing", kind="lore", session=None, session_literal=None, background_campaigns=[], campaign=None, markdown=OLD)
    saved = chat.post(message="Save a new page called Crossing. " + OLD)
    doc = saved["saved_document"]["document_id"]
    latest = saved
    topics = ["Correction for later. Dawn, not dusk. Don't edit yet.",
              "What about Mirathorn?" if competing else "What about noon instead?",
              "No, reject noon.", "What might the river sound like?", "Keep the rest unchanged."]
    for topic in topics:
        latest = chat.discuss(latest, topic)
        assert chat.read(doc).markdown == OLD
    chat.vote = "edit_document"
    chat.edit = dict(target="previous", title="Crossing", operation="replace", original="dusk", replacement="dawn")
    result = chat.post("plan", "Apply my original correction to that saved page.", previous=latest)
    if competing:
        assert "saved_document" not in result
        assert chat.read(doc).markdown == OLD
    else:
        assert [p["earlier_request"] for p in chat.input["completed_exchanges"]][1:] == topics
        assert result["saved_document"]["document_id"] == doc
        assert chat.read(doc).markdown == NEW
        chat.undo(result)
        assert chat.read(doc).markdown == OLD


@pytest.mark.parametrize("selection", ["named", "previous"])
def test_title_in_replacement_after_long_discussion(chat, selection):
    chat.vote = "write_document"
    chat.creation = dict(mode="compose", title="Crossing", kind="lore", session=None, session_literal=None, background_campaigns=[], campaign=None, markdown=OLD)
    saved = chat.post(message="Save a new page called Crossing. " + OLD)
    doc = saved["saved_document"]["document_id"]
    correction = "Later, change the word dusk. Just discuss for now."
    latest = chat.discuss(saved, correction)
    for _ in range(3):
        latest = chat.discuss(latest)
    chat.vote = "edit_document"
    chat.edit = dict(target=selection, title="Crossing", operation="replace", original="dusk", replacement="Crossing")
    result = chat.post("plan", "Replace the word we discussed with “Crossing” in that saved page.", previous=latest)
    assert chat.input["completed_exchanges"][1]["earlier_request"] == correction
    assert result["saved_document"]["document_id"] == doc
    assert chat.read(doc).markdown == OLD.replace("dusk", "Crossing")


@pytest.mark.parametrize("mode", ["direct", "discussion", "concurrent", "other", "stale", "later_save"])
def test_resume_restored_document(chat, mode):
    chat.vote = "edit_document"
    chat.edit = dict(target="named", title="Mirathorn", operation="replace", original="dusk", replacement="dawn")
    edited = chat.post("plan", "Replace dusk with dawn in Mirathorn.")
    link = edited["saved_document"]
    assert chat.undo(edited) == chat.undo(edited)
    assert chat.read().markdown == OLD
    latest = edited
    if mode == "later_save":
        chat.save(OTHER)
        chat.save(OLD)  # Same text at a different revision must not qualify.
    if mode in ("discussion", "stale", "other"):
        topic = "What about Maelthor?" if mode == "other" else "How would the mood change?"
        latest = chat.discuss(edited, topic)

    def revise():
        if mode == "concurrent":
            chat.save(OTHER)
        return dict(target="previous", title="Mirathorn", operation="replace", original="dusk", replacement="noon")

    chat.edit = revise
    result = chat.post("build", "In that restored page, use noon instead of dusk.",
                       previous=edited if mode == "stale" else latest)
    if mode in ("direct", "discussion"):
        assert result["saved_document"]["document_id"] == link["document_id"], result["assistant_text"]
        assert "subsequently undone" in chat.input["completed_exchanges"][0]["earlier_reply"]
        assert chat.input["document"]["markdown"] == OLD
        assert chat.read().markdown == OLD.replace("dusk", "noon")
        assert chat.post(repeat=True)["turn_id"] == result["turn_id"]
        assert chat.undo(result) == chat.undo(result)
        assert chat.read().markdown == OLD
    else:
        assert not result.get("saved_document")
        assert chat.read().markdown == (OTHER if mode == "concurrent" else OLD)


@pytest.mark.parametrize("mode", ["created", "edited", "discussion", "other", "named", "stale",
                                  "wrong_actor", "later_save", "reversed", "known", "unknown", "nested", "archived"])
def test_chat_undo_target(chat, mode, monkeypatch):
    from application_state.agent_conversation import document_destination
    monkeypatch.setattr(document_destination, "WORLD_HISTORY_LIMIT", 1)
    from application_state.agent_conversation.conversation_objective import actor_key
    from application_state.agent_conversation.document_destination import resolve_undo
    from application_state.errors import ApplicationStateConflictError
    from application_state.unit_of_work import unit_of_work

    chat.vote = "write_document"
    created_title = "Mirathorn Prep" if mode == "nested" else "Sundial"
    chat.creation = dict(mode="compose", title=created_title, kind="lore", session=None, session_literal=None, background_campaigns=[], campaign=None, markdown=OLD)
    first = chat.post("workspace", f"Create {created_title}. " + OLD)
    latest = first
    if mode not in ("created", "nested"):
        chat.vote = "edit_document"
        chat.edit = dict(target="named", title="Mirathorn", operation="replace", original="dusk", replacement="dawn")
        latest = chat.post("plan", "Replace dusk with dawn in Mirathorn.", previous=first)
    saved = latest
    if mode == "nested":
        latest = chat.discuss(saved, "How would the mood change in Mirathorn Prep?")
    if mode in ("discussion", "other", "stale"):
        latest = chat.discuss(saved, "Why Maelthor?" if mode == "other" else "How would the mood change?")
    if mode == "archived":
        chat.undo(first)
    if mode == "reversed":
        chat.undo(saved)
    if mode == "later_save":
        chat.save(OTHER)
        chat.save(NEW)
    observed = UUID((saved if mode == "stale" else latest)["turn_id"])
    actor = actor_key("hosted_dms:peer" if mode == "wrong_actor" else "hosted_dms:owner")
    with unit_of_work() as conn:
        sequence, = conn.execute("SELECT sequence FROM agent.turn WHERE turn_id=%s",
                                 (UUID(latest["turn_id"]),)).fetchone()
        title = {"named": "Sundial", "known": "Mirathorn", "unknown": "Missing Page",
                 "archived": "Sundial"}.get(mode)
        target = "named" if title else "previous"
        turn = SimpleNamespace(world_id=WORLD, conversation_id=UUID(first["conversation_id"]),
                               sequence=sequence + 1, user_text=f"Undo {title}." if title else "Undo that.")
        if mode in ("created", "edited", "discussion", "known", "nested"):
            change = resolve_undo(conn, turn, actor, observed, target=target, title=title)
            assert change.turn_id == UUID(saved["turn_id"])
            assert str(change.after.document_id) == saved["saved_document"]["document_id"]
        else:
            with pytest.raises(ApplicationStateConflictError):
                resolve_undo(conn, turn, actor, observed, target=target, title=title)


@pytest.mark.parametrize("mode", ["direct", "discussion", "unknown", "decline", "unresolved", "creation", "continue"])
def test_chat_undo_execution(chat, mode):
    if mode == "creation":
        chat.vote = "write_document"
        chat.creation = dict(mode="compose", title="Sundial", kind="lore", session=None, session_literal=None, background_campaigns=[], campaign=None, markdown=OLD)
        saved = chat.post("workspace", "Create Sundial. " + OLD)
    else:
        chat.vote = "edit_document"
        chat.edit = dict(target="named", title="Mirathorn", operation="replace", original="dusk", replacement="dawn")
        saved = chat.post("plan", "Replace dusk with dawn in Mirathorn.")
    latest = chat.discuss(saved) if mode == "discussion" else saved
    chat.vote = "undo_document"
    chat.reversal = dict(target="previous", title=None)
    if mode == "unknown":
        chat.reversal = dict(target="named", title="Bog")
    if mode == "decline":
        chat.reversal = dict(target="decline", title=None)
    if mode == "unresolved":
        chat.reversal = dict(target="unresolved", title=None)
    prompt = {"unresolved": "Undo the first half of that edit.", "unknown": "Undo Bog.",
              "decline": "Can I undo that?"}.get(mode, "Undo that.")
    result = chat.post("play", prompt, previous=latest)
    assert chat.post(repeat=True)["turn_id"] == result["turn_id"]
    original = library.read_active_messages(WORLD)["messages"][0]["saved_document"]["change"]
    if mode == "unresolved":
        assert result["assistant_text"].startswith("Which document change")
        assert not result.get("document_reversal")
    if mode in ("unknown", "decline", "unresolved"):
        assert not original.get("undo") and chat.read().markdown == NEW
        return
    assert original.get("undo"), result["assistant_text"]
    notice = dict(turn_id=result["turn_id"], original=saved["turn_id"],
                  document_id=saved["saved_document"]["document_id"], inverse=original["undo"])
    assert result["document_reversal"] == chat.post(repeat=True)["document_reversal"] == notice
    assert chat.read().markdown == OLD
    assert len(pages.list_pages(world_id=WORLD)) == 2
    if mode == "continue":
        chat.vote = "edit_document"
        chat.edit = dict(target="previous", title="Mirathorn", operation="replace", original="dusk", replacement="noon")
        changed = chat.post("build", "Now change that to noon.", previous=result)
        assert changed["saved_document"]["document_id"] == saved["saved_document"]["document_id"]
        assert chat.input["document"]["markdown"] == OLD
        assert chat.read().markdown == OLD.replace("dusk", "noon")
        return
    again = chat.post("build", "Undo that.", previous=result)
    assert "unchanged" in again["assistant_text"]


def _bind_campaigns(monkeypatch, *, unavailable=False):
    from application_state.unit_of_work import unit_of_work
    from apps.live_control_server.services import conversation_document, recap_ingest_context as context

    with unit_of_work() as conn:
        native, version = conn.execute("""INSERT INTO workspace.world_native_binding
            (world_id, native_world_id, status, binding_version, validated_at, validated_head_revision_id)
            VALUES (%s,'native','active',1,'2026-12-23','head') RETURNING native_world_id,binding_version""",
            (WORLD,)).fetchone()
    binding = SimpleNamespace(native_world_id=native, binding_version=version, managed_world_id=WORLD)
    monkeypatch.setattr(conversation_document, "list_recap_campaigns",
                        lambda scope: (context.recap_binding_token(binding), ["C2"] if unavailable else ["C2", "C20", "cancel"]))
    monkeypatch.setattr(context, "resolve_document_campaign", lambda **kw: binding)


@pytest.mark.parametrize("case", ["recap", "lore", "multiple", "missing", "campaign", "override", "stale", "unknown", "bare_unknown", "prior_unknown", "comparison", "words", "corrected", "later_campaign", "reaffirm"])
def test_develop_then_create(chat, monkeypatch, case):
    _bind_campaigns(monkeypatch)
    topics = ["Session 32 for C20. The courier reached the crossing at dusk.",
              "Correction for later. It was dawn. Keep the crossing.",
              "What if the courier had a magical compass?",
              "Leave the compass out. No changes yet."]
    if case == "recap":
        topics.extend(["How would that sound at the table?", "Keep the prose spare.",
                       "Could the river have a voice?", "No, leave out the voice.",
                       "What would a player notice?", "Just keep the established details."])
        topics.extend(f"Review detail {n} without changing it." for n in range(42))
    if case == "multiple":
        topics.append("Compare with Session 31.")
    if case == "missing":
        topics[0] = "For C20. The courier reached the crossing at dusk."
        chat.discussion_reply = "Perhaps this could be Session 32."
    if case == "campaign":
        topics.append("Also compare C2.")
    if case == "prior_unknown":
        topics.append("Actually, campaign C99.")
    if case == "later_campaign":
        topics[0] = "Session 32. The courier reached the crossing at dusk."
        topics.append("Use campaign C20 for that recap.")
    if case == "comparison":
        topics.append("Compare with Session 31 in C2 for background only.")
    if case == "words":
        topics[0] = "For C20, session thirty-two. The courier arrived at dusk."
    if case == "corrected":
        topics.extend(["I meant Session 31 in C2.", "Correction, use Session 32 in C20 after all."])
    latest = None
    for topic in topics:
        earlier, latest = latest, chat.discuss(latest, topic)
    message = "Create a new document page, of type recap and populate it with these details"
    chat.vote = "write_document"
    chat.creation = dict(mode="compose", title="Crossing", kind="recap", session=32, session_literal="32", background_campaigns=[], campaign="C20", markdown=NEW)
    if case == "lore":
        message = "Create a new lore document with these details."
        chat.creation.update(kind="lore", session=None, session_literal=None, background_campaigns=[], campaign=None)
    if case == "comparison":
        chat.creation.update(background_campaigns=["C2"])
    if case == "words":
        chat.creation.update(session_literal="thirty-two")
    if case == "multiple":
        chat.creation.update(session=None, session_literal=None)
    if case == "campaign":
        chat.creation.update(campaign=None)
    if case in ("unknown", "bare_unknown", "prior_unknown"):
        chat.creation.update(campaign="C99")
    if case == "reaffirm":
        message += " for Session 32"
    if case == "bare_unknown":
        message += " for C99"
    if case == "unknown":
        message += " for campaign C99"
    if case == "override":
        message = "Create the recap from those details for Session 33 in C20."
        chat.creation.update(session=33, session_literal="33")
    result = chat.post("build", message, previous=earlier if case == "stale" else latest)
    if case in ("multiple", "missing", "campaign", "stale", "unknown", "bare_unknown", "prior_unknown"):
        assert not result.get("saved_document")
        assert len(pages.list_pages(world_id=WORLD)) == 2
        if case in ("multiple", "missing"):
            assert "which session" in result["assistant_text"].lower()
        if case in ("campaign", "unknown", "bare_unknown", "prior_unknown"):
            assert result["user_question"]["mode"] == "choose"
        return
    assert chat.opening["completed_exchanges"] == chat.input["completed_exchanges"]
    assert [x["earlier_request"] for x in chat.input["completed_exchanges"]] == topics
    assert chat.input["user_utterance"] == message
    doc = result["saved_document"]["document_id"]
    page = pages.snapshot_page(doc, world_id=WORLD)
    assert page.markdown == NEW
    if case != "lore":
        assert page.metadata.recap_session == chat.creation["session"]
        assert page.metadata.recap_campaign_id == "C20"
    assert chat.post(repeat=True)["saved_document"] == result["saved_document"]
    assert chat.undo(result) == chat.undo(result)


@pytest.mark.parametrize(("known", "unknown"), [("north-c2", "north-c99"), ("C20", "c99")])
def test_unavailable_numbered_campaign(known, unknown):
    from apps.live_control_server.services.conversation_document import _series_ids

    assert _series_ids(f"Save the recap for {unknown}.", [known]) == {unknown}


@pytest.mark.parametrize("followup", [True, False])
def test_explicit_passage_after_broad_discussion(chat, followup):
    earlier = " ".join(f"topic{n}" for n in range(1050)) + " Keep dawn."
    if followup:
        names = [f"Archive{i}" for i in range(13)]
        for name in names:
            chat.add(name, "Retain the old record.")
        earlier = "Compare " + " ".join(names)
    prior = chat.discuss(None, earlier)
    if followup:
        prior = chat.discuss(prior, "In Mirathorn, the courier arrived at dawn.")
    result = chat.post("build", "Apply that correction." if followup else MESSAGE, previous=prior)
    assert result["saved_passage"]["document_id"] == chat.doc
    assert chat.read().markdown == NEW
    assert chat.input["completed_exchanges"][0]["earlier_request"] == earlier


@pytest.mark.parametrize("mode", ["again", "stale", "switch"])
def test_successive_document_undo(chat, mode, monkeypatch):
    from application_state.agent_conversation import document_destination
    monkeypatch.setattr(document_destination, "WORLD_HISTORY_LIMIT", 1)
    chat.vote = "write_document"
    chat.creation = dict(mode="compose", title="Sundial", kind="lore", session=None, session_literal=None, background_campaigns=[], campaign=None, markdown=OLD)
    previous = chat.post("workspace", "Create Sundial. " + OLD)
    edits = []
    for old, new in [("dusk", "dawn"), ("dawn", "noon"), ("noon", "midnight")]:
        chat.vote = "edit_document"
        chat.edit = dict(target="named", title="Mirathorn", operation="replace", original=old, replacement=new)
        previous = chat.post("plan", f"In Mirathorn replace {old} with {new}.", previous=previous)
        edits.append(previous)
    chat.vote = "undo_document"
    chat.reversal = dict(target="previous", title=None)
    for index in (2, 1, 0):
        if mode == "stale" and index == 1:
            chat.save(OTHER)
        request = {2: "Undo that.", 1: "Undo the previous change to that same page too.", 0: "Undo one more."}[index]
        previous = chat.post("play", request, previous=previous)
        if index == 1:
            assert chat.input["user_utterance"] == request
            assert "Mirathorn" in chat.input["completed_exchanges"][-1]["earlier_reply"]
            assert "Use previous with title null" in chat.instructions
            assert "Never copy a title from history" in chat.instructions
        assert chat.post(repeat=True)["turn_id"] == previous["turn_id"]
        if mode == "stale" and index == 1:
            assert not previous.get("document_reversal") and chat.read().markdown == OTHER
            return
        assert previous["document_reversal"]["original"] == edits[index]["turn_id"]
        assert chat.read().markdown == [OLD, NEW, OLD.replace("dusk", "noon")][index]
    if mode == "switch":
        refused = chat.post("workspace", "Undo one more.", previous=previous)
        assert not refused.get("document_reversal")
        assert not library.read_active_messages(WORLD)["messages"][0]["saved_document"]["change"].get("undo")
        return
    chat.vote = "edit_document"
    chat.edit = dict(target="previous", title="Mirathorn", operation="replace", original="dusk", replacement="night")
    chat.post("build", "Change that to night.", previous=previous)
    assert chat.read().markdown == OLD.replace("dusk", "night")


def test_successive_document_undo_stops_after_creation(chat):
    chat.vote = "edit_document"
    chat.edit = dict(target="named", title="Mirathorn", operation="replace", original="dusk", replacement="dawn")
    older = chat.post("plan", "Replace dusk with dawn in Mirathorn.")
    chat.vote = "write_document"
    chat.creation = dict(mode="compose", title="Sundial", kind="lore", session=None, session_literal=None, background_campaigns=[], campaign=None, markdown=OLD)
    created = chat.post("workspace", "Create Sundial. " + OLD, previous=older)
    chat.vote = "edit_document"
    chat.edit = dict(target="previous", title="Sundial", operation="replace", original="dusk", replacement="noon")
    changed = chat.post("build", "Change dusk to noon in that page.", previous=created)
    assert len(pages.list_pages(world_id=WORLD)) == 3
    chat.vote = "undo_document"
    chat.reversal = dict(target="previous", title=None)
    latest = changed
    for original in [changed, created]:
        latest = chat.post("play", "Undo that.", previous=latest)
        assert latest["document_reversal"]["original"] == original["turn_id"]
        assert chat.post(repeat=True)["document_reversal"] == latest["document_reversal"]
    assert len(pages.list_pages(world_id=WORLD)) == 2
    refused = chat.post("workspace", "Undo one more.", previous=latest)
    assert not refused.get("document_reversal") and chat.read().markdown == NEW



@pytest.mark.parametrize("pending", [True, False])
def test_same_notes_after_creation_or_recall(chat, monkeypatch, pending):
    """Control the two model outcomes and verify the inputs and actual page effects."""
    _bind_campaigns(monkeypatch)
    first = ("Create a recap for Session 32 in C20. I will supply the notes next."
             if pending else "Refresh me on the previous sessions.")
    chat.discussion_reply = "What happened in the session?" if pending else "The party rested."
    prior = chat.discuss(None, first)
    if pending:
        chat.vote = "write_document"
        chat.creation = dict(mode="compose", title="Crossing", kind="recap", session=32, session_literal="32", background_campaigns=[],
                             campaign="C20", markdown=OLD)
        saved = chat.post("plan", OLD, previous=prior)
        assert chat.input == dict(user_utterance=OLD, completed_exchanges=[
            dict(earlier_request=first, earlier_reply=prior["assistant_text"])])
    else:
        chat.discussion_reply = "Who witnessed the crossing?"
        saved = chat.discuss(prior, OLD)
    assert len(pages.list_pages(world_id=WORLD)) == 2 + int(pending)
    if pending:
        page = pages.snapshot_page(saved["saved_document"]["document_id"], world_id=WORLD)
        assert page.metadata.recap_session == 32 and page.metadata.recap_campaign_id == "C20"
        assert page.markdown == OLD
    else:
        assert not saved.get("saved_document")
        assert saved["assistant_text"] == "Who witnessed the crossing?"



def test_prior_save_is_background_for_creation(chat):
    chat.vote = "write_document"
    chat.creation = dict(mode="compose", title="Crossing", kind="lore", session=None, session_literal=None, background_campaigns=[], campaign=None, markdown=OLD)
    first = chat.post("workspace", "Create a lore document called Crossing. " + OLD)
    assert first.get("saved_document")
    later = chat.discuss(first, "What about the crossing?")
    chat.creation.update(mode="need_subject", title="", kind="document", markdown="")
    last = chat.post("plan", NEW, previous=later)
    assert last["assistant_text"] == "What should the new document cover?"
    assert "first 1 completed_exchanges are background only" in chat.instructions
    assert [pair["earlier_request"] for pair in chat.input["completed_exchanges"]] == [
        first["user_text"], later["user_text"]]
    assert not last.get("saved_document")
    assert len(pages.list_pages(world_id=WORLD)) == 3



def test_answer_to_missing_material_retains_requested_campaign(chat, monkeypatch):
    _bind_campaigns(monkeypatch)
    chat.vote = "write_document"
    chat.creation = dict(mode="need_notes", title="", kind="document", session=None, session_literal=None, background_campaigns=[], campaign=None, markdown="")
    initial = chat.post("workspace", "Create a recap for Session 32 in C20. I will supply the notes next.")
    assert not initial.get("saved_document")
    assert initial["assistant_text"] == "What happened during the session?"
    chat.creation = dict(mode="compose", title="Crossing", kind="recap", session=32, session_literal="32", background_campaigns=[], campaign="C20", markdown=OLD)
    saved = chat.post("plan", OLD, previous=initial)
    assert "background only" not in chat.instructions
    page = pages.snapshot_page(saved["saved_document"]["document_id"], world_id=WORLD)
    assert page.metadata.recap_campaign_id == "C20" and page.metadata.recap_session == 32
    assert page.markdown == OLD



def test_failed_creation_does_not_supply_a_campaign(chat, monkeypatch):
    _bind_campaigns(monkeypatch)
    chat.vote = "write_document"
    chat.creation = dict(mode="invalid", title="", kind="document", session=None, session_literal=None, background_campaigns=[], campaign=None, markdown="")
    first = chat.post("workspace", "Create a recap for Session 32 in C20.")
    assert not first.get("saved_document")
    chat.creation = dict(mode="compose", title="Crossing", kind="recap", session=32, session_literal="32", background_campaigns=[], campaign="C20", markdown=OLD)
    second = chat.post("plan", "Save a recap for Session 32. " + OLD, previous=first)
    assert "background only" in chat.instructions
    assert not second.get("saved_document") and second["user_question"]["mode"] == "choose"


@pytest.mark.parametrize("session,campaign", [(32, "C20"), (31, "C20"), (32, "C2")])
def test_title_only_edit_reply(chat, monkeypatch, session, campaign):
    _bind_campaigns(monkeypatch)
    chat.vote = "write_document"
    chat.creation = dict(mode="compose", title="Crossing", kind="recap", session=32, session_literal="32", background_campaigns=[], campaign="C20", markdown=OLD)
    saved = chat.post("workspace", "Create a recap for Session 32 in C20. " + OLD)
    doc = saved["saved_document"]["document_id"]
    correction = "Use dawn instead of dusk. Reject noon."
    prior = chat.discuss(saved, correction)
    chat.vote = "edit_document"
    chat.edit = dict(target="unresolved", title="Crossing", operation="clarify", original="", replacement="")
    request = f"Apply that correction to the Session {session} recap in {campaign}. Is it Crossing or Mirathorn?"
    asked = chat.post("plan", request, previous=prior)
    assert asked["assistant_text"] == "Which saved document should I change?"
    chat.edit = dict(target="named", title="Crossing", operation="replace", original="dusk", replacement="dawn")
    chat.edit.update(requires_recap=True, campaign=campaign, session=session, session_literal=str(session))
    result = chat.post("workspace", "Crossing", previous=asked)
    if session != 32 or campaign != "C20":
        assert "saved_document" not in result and chat.read(doc).markdown == OLD
        return
    assert result["saved_document"]["document_id"] == doc
    assert chat.read(doc).markdown == NEW
    assert chat.input["completed_exchanges"][-2:] == [
        dict(earlier_request=correction, earlier_reply=prior["assistant_text"]),
        dict(earlier_request=request, earlier_reply=asked["assistant_text"])]


def test_pending_campaign_cannot_target_unbound_lore(chat, monkeypatch):
    _bind_campaigns(monkeypatch)
    chat.vote = "edit_document"
    asked = chat.post("workspace", "In the recap in C20 replace dusk with dawn.")
    assert asked["assistant_text"] == "Which saved document should I change?"
    chat.edit = dict(target="named", title="Mirathorn", operation="replace", original="dusk", replacement="dawn")
    # The writer omitted the pending restriction. The catalog must still bind it.
    chat.calls.clear()
    result = chat.post("plan", "Mirathorn", previous=asked)
    assert chat.calls == [("writer",)]
    assert "no matching campaign" in result["assistant_text"]
    assert "saved_document" not in result and chat.read().markdown == OLD


@pytest.mark.parametrize("title", ["Mirathorn", "Bog"])
def test_resolve_chat_undo_question(chat, title):
    chat.vote = "edit_document"
    chat.edit = dict(target="named", title="Mirathorn", operation="replace", original="dusk", replacement="dawn")
    original = chat.post("plan", "Replace dusk with dawn in Mirathorn.")
    chat.vote = "undo_document"
    chat.reversal = dict(target="unresolved", title=None)
    asked = chat.post("play", "Undo part of that.", previous=original)
    assert asked["assistant_text"].startswith("Which document change")
    assert chat.read().markdown == NEW
    chat.reversal = dict(target="named", title=title)
    result = chat.post("workspace", f"Undo the entire last change to {title}.", previous=asked)
    if title == "Bog":
        assert not result.get("document_reversal") and chat.read().markdown == NEW
    else:
        assert result["document_reversal"]["original"] == original["turn_id"]
        assert chat.read().markdown == OLD


@pytest.mark.parametrize("correction,literal,expected", [
    ("Create the recap for Session 33 in C99.", "32", "campaign"),
    ("Create the recap for Session 33.", "33", "campaign"),
    ("Use C99 instead.", "32", "campaign"),
    ("Change to C2.", "32", "campaign"),
    ("Save the result.", "courier", "session"),
    ("Save the result.", "thirty-one", "session"),
])
def test_recap_rejects_stale_or_false_evidence(chat, monkeypatch, correction, literal, expected):
    _bind_campaigns(monkeypatch)
    prior = chat.discuss(None, "Session 32 in C20. The courier reached the crossing at dusk. Compare thirty-one.")
    chat.vote = "write_document"
    chat.creation = dict(mode="compose", title="Crossing", kind="recap", session=33 if literal == "33" else 32,
                         session_literal=literal, background_campaigns=[], campaign="C20", markdown=OLD)
    result = chat.post("build", correction, previous=prior)
    assert not result.get("saved_document")
    assert expected in result["assistant_text"].lower()
    assert len(pages.list_pages(world_id=WORLD)) == 2


@pytest.mark.parametrize("topics", [
    ("Session 32 in C20.", "Session 33 was at dusk."),
    ("Session 33 in C2.", "Session 32 in C20."),
])
def test_campaign_cannot_migrate_between_sessions(chat, monkeypatch, topics):
    _bind_campaigns(monkeypatch)
    first = chat.discuss(None, topics[0])
    second = chat.discuss(first, topics[1])
    chat.vote = "write_document"
    chat.creation = dict(mode="compose", title="Crossing", kind="recap", session=33,
                         session_literal="33", background_campaigns=[], campaign="C20", markdown=OLD)
    result = chat.post("build", "Save that recap.", previous=second)
    assert not result.get("saved_document")
    assert result["user_question"]["mode"] == "choose"
    assert len(pages.list_pages(world_id=WORLD)) == 2


@pytest.mark.parametrize("content", ["Session 31 in campaign C99", "Mirathornian"])
def test_named_edit_keeps_content_separate_from_target(chat, content):
    chat.vote = "edit_document"
    chat.edit = dict(target="named", title="Mirathorn", operation="replace", original="dusk", replacement=content)
    saved = chat.post("plan", f'In Mirathorn replace “dusk” with “{content}”.')
    assert saved["saved_document"]["document_id"] == chat.doc
    assert chat.read().markdown == OLD.replace("dusk", content)
    chat.undo(saved)
    assert chat.read().markdown == OLD

def test_repeated_patch_title_cannot_identify_destination(chat):
    chat.vote = "edit_document"
    chat.edit = dict(target="named", title="Mirathorn", operation="replace", original="dusk", replacement="Mirathorn")
    reply = chat.post("plan", "Replace dusk with Mirathorn. Spell it Mirathorn.")
    assert "saved_document" not in reply and chat.read().markdown == OLD


@pytest.mark.parametrize("restricted,returned_binding", [(True, True), (True, False), (False, False)])
def test_title_inside_patch_followup(chat, monkeypatch, restricted, returned_binding):
    _bind_campaigns(monkeypatch)
    chat.vote = "edit_document"
    chat.edit = dict(target="named", title="Maelthor", operation="append",
                     original="", replacement="See Maelthor.")
    # Hosted Home returned the recap qualifiers alongside the title from the insertion.
    if returned_binding:
        chat.edit.update(requires_recap=True, campaign="C20")
    destination = "the recap in C20" if restricted else "the page"
    asked = chat.post("workspace", f"Append ‘See Maelthor.’ to {destination}.")
    assert "Which document should I edit?" in asked["assistant_text"]
    assert not asked.get("saved_document")
    # The writer omitted any campaign qualifier in the title-only answer.
    chat.edit = dict(chat.edit, title="Mirathorn", requires_recap=False, campaign=None)
    chat.calls.clear()
    result = chat.post("plan", "Mirathorn", previous=asked)
    assert chat.calls == [("writer",)]
    if restricted:
        assert "no matching campaign" in result["assistant_text"]
        assert not result.get("saved_document")
        assert chat.read().markdown == OLD
    else:
        assert result["saved_document"]["document_id"] == str(chat.doc)
        assert chat.read().markdown == OLD + "\n\nSee Maelthor."


@pytest.mark.parametrize("mode", ["same", "claim", "different", "stale", "content", "world",
                                  "unbound", "multiple", "competing", "action", "other_claim",
                                  "navigation", "unfinished_search", "foreign_search", "body", "wrong_read", "wrong_family"])
def test_previous_edit_through_saved_preview(monkeypatch, mode):
    """Use the retained World discovery → ballot → read shape from Session 32."""
    from hashlib import sha256
    from application_state.agent_conversation import document_destination as destination, repository, saved_outcome, types
    from application_state.agent_conversation.build_related_pages import PageReference, RelatedPageRead, plan_handle
    from application_state.agent_conversation.native_retrieval import NativeRetrievalSelectedV1, NativeRetrievalSelectedV2
    from application_state.errors import ApplicationStateConflictError

    page = PageReference(world_id=WORLD, document_id=uuid4(), registry_revision=2, title="Mirathorn",
                         content_sha256=sha256(OLD.encode()).hexdigest(), visibility="internal")
    first = NativeRetrievalSelectedV1.model_construct(operation="discover_more", selected_handles=[],
        world_action="edit_document" if mode == "action" else None)
    ballot = NativeRetrievalSelectedV2.model_construct(event_id=uuid4(), operation="select_candidates",
        selected_handles=[plan_handle(page)], post_read_plan="finish_if_selected_reads_succeed")
    read = RelatedPageRead(event_id=uuid4(), sequence=13, read_id=uuid4(), page=page, markdown=OLD,
                           selection_event_id=uuid4() if mode == "unbound" else ballot.event_id)
    events = [first, ballot, read]
    if mode in ("claim", "navigation", "unfinished_search", "foreign_search", "body", "wrong_read", "wrong_family"):
        from application_state.agent_conversation.native_corpus import (
            NativeBodySearchAuthorizedV1, NativeBodySearchObservedV1, native_corpus_search_handle,
        )
        from application_state.agent_conversation.native_source_keywords import keyword_catalog

        ballot.controller_attempt_id = uuid4()
        grant = NativeBodySearchAuthorizedV1.model_construct(
            event_id=uuid4(), query_sha256="a" * 64,
            provider_attempt_id=uuid4() if mode == "foreign_search" else ballot.controller_attempt_id)
        ballot.selected_handles.extend([native_corpus_search_handle(grant.query_sha256),
                                        *keyword_catalog("lantern check opening line", "b" * 64)])
        events.append(grant)
        if mode != "unfinished_search":
            events.append(NativeBodySearchObservedV1.model_construct(authorization_event_id=grant.event_id))
        if mode == "body":
            ballot.selected_handles.append("native-full-document:" + "c" * 64)
    if mode == "multiple":
        events.append(read)
    if mode == "competing":
        ballot.selected_handles.append("saved-authored-page:" + str(uuid4()))
    action = SimpleNamespace(intent=types.WorldQuestionIntentV1.model_construct())
    execution = SimpleNamespace(events=events, policy=SimpleNamespace(action=action))
    prior = types.Turn.model_construct(graph_context_execution=execution)
    monkeypatch.setattr(repository, "get_turn", lambda *_: prior)
    attachments = [{"kind": "completion"}]
    if mode in ("claim", "wrong_read", "wrong_family"):
        attachments.append(dict(kind="citation", segment_index=0,
                                family="session_record" if mode == "wrong_family" else "related_page",
                                read_id=str(uuid4() if mode == "wrong_read" else read.read_id)))
    monkeypatch.setattr(saved_outcome, "project_saved_turn", lambda *a, **k: {"attachments": attachments})
    kind = "related_page_claim" if len(attachments) > 1 else (
        "session_record_claim" if mode == "other_claim" else "discussion")
    pins = destination._discussion(None, WORLD, uuid4(), "discussion" if kind == "discussion" else "authored_grounded",
                                   [{"kind": kind}])
    if mode in ("unbound", "multiple", "competing", "action", "other_claim",
                "unfinished_search", "foreign_search", "body", "wrong_read", "wrong_family"):
        assert pins is None
        return
    assert pins == [page]
    previous = SimpleNamespace(world_id="elsewhere" if mode == "world" else WORLD,
        document_id=uuid4() if mode == "different" else page.document_id,
        object_revision=3 if mode == "stale" else 2,
        content_sha256="0" * 64 if mode == "content" else page.content_sha256)
    if mode in ("same", "claim", "navigation"):
        destination._verify_reads(pins, previous)
    else:
        with pytest.raises(ApplicationStateConflictError):
            destination._verify_reads(pins, previous)


@pytest.mark.parametrize(("preview_title", "cite", "proposal"), [
    ("Mirathorn", False, False), ("Maelthor", False, False), ("Mirathorn", True, False),
    ("Mirathorn", False, True), ("Maelthor", False, True), ("Mirathorn", True, True),
])
def test_edit_after_world_page_preview(chat, preview_title, cite, proposal, monkeypatch):
    from application_state.agent_conversation.types import NativeCorpusUnavailableV1

    def pages_only(world_id, *args, **kwargs):
        return None, NativeCorpusUnavailableV1(managed_world_id=world_id, failure_code="native_source_head_unavailable")

    monkeypatch.setattr("apps.live_control_server.services.plan_source_turn.prepare", pages_only)
    chat.vote = "edit_document"
    chat.edit = dict(target="named", title="Mirathorn", operation="replace", original="dusk", replacement="dawn")
    saved = chat.post("plan", "Replace dusk with dawn in Mirathorn.")
    assert saved["saved_document"]
    chat.vote = "preview_document"
    chat.proposal_preview = proposal
    chat.cite_preview = cite
    chat.preview_title = preview_title
    chat.included = []
    preview = chat.discuss(saved, "What if we cut the opening?")
    assert chat.included == [preview_title]
    if cite:
        assert NEW in preview["assistant_text"]
    if cite or proposal:
        chat.proposal_preview = False
        chat.cite_preview = False
        chat.vote = "discuss"
        preview = chat.discuss(preview, "Actually I prefer noon to dawn.")
    assert chat.read().markdown == NEW
    chat.vote = "edit_document"
    chat.edit = dict(target="named" if proposal else "previous", title="Mirathorn",
                     operation="replace", original="dawn", replacement="noon")
    changed = chat.post("workspace", "Apply that wording correction to the saved document." if proposal
                        else "Actually, use noon in that document.", previous=preview)
    if preview_title == "Mirathorn":
        assert changed["saved_document"]["document_id"] == saved["saved_document"]["document_id"]
        assert chat.read().markdown == NEW.replace("dawn", "noon")
        chat.undo(changed)
    else:
        assert not changed.get("saved_document")
    assert chat.read().markdown == NEW


@pytest.mark.parametrize("mode", ["published", "search_only", "unfinished", "other_catalog", "foreign", "unknown"])
def test_document_continuity_through_reference_search(monkeypatch, mode):
    from application_state.agent_conversation import document_destination, repository, saved_outcome, types
    from application_state.agent_conversation import native_corpus as corpus
    from application_state.agent_conversation.native_retrieval import NativeRetrievalSelectedV1, NativeRetrievalSelectedV2

    def ballot(operation, handles):
        return NativeRetrievalSelectedV2.model_construct(
            operation=operation, controller_attempt_id=uuid4(), selected_handles=handles)

    search = ballot("select_candidates", [corpus.native_corpus_search_handle("a" * 64)])
    grant = corpus.NativeBodySearchAuthorizedV1.model_construct(
        event_id=uuid4(), provider_attempt_id=search.controller_attempt_id, query_sha256="a" * 64)
    catalog = corpus.NativePublishedRecapCatalogV1.model_construct(catalog_sha256="b" * 64)
    result = corpus.NativeBodySearchObservedV1.model_construct(
        event_id=uuid4(), authorization_event_id=grant.event_id, catalogs=() if mode == "other_catalog" else (catalog,))
    events = [NativeRetrievalSelectedV1.model_construct(operation="discover_more", selected_handles=[]),
              search, grant, result]
    if mode != "search_only":
        select = ballot("select_candidates", [corpus.native_body_handle(catalog.catalog_sha256, "section")])
        read = corpus.NativeBodyReadAuthorizedV1.model_construct(
            event_id=uuid4(), provider_attempt_id=uuid4() if mode == "foreign" else select.controller_attempt_id,
            search_event_id=result.event_id, catalog_sha256=catalog.catalog_sha256,
            section_id="section", retrieval_kind="section")
        events.extend([select, read])
        if mode != "unfinished":
            events.append(corpus.NativeBodyReadObservedV1.model_construct(
                authorization_event_id=read.event_id, excerpt=object(), failure_code=None))
        if mode == "unknown":
            select.selected_handles.append("another-source")
    events.append(ballot("finish_retrieval", []))
    action = SimpleNamespace(intent=types.WorldQuestionIntentV1.model_construct())
    prior = types.Turn.model_construct(graph_context_execution=SimpleNamespace(
        events=events, policy=SimpleNamespace(action=action)))
    monkeypatch.setattr(repository, "get_turn", lambda *_: prior)
    monkeypatch.setattr(saved_outcome, "project_saved_turn", lambda *a, **k: {"attachments": [{"kind": "completion"}]})
    pins = document_destination._discussion(None, WORLD, uuid4(), "creative_proposal", [{"kind": "proposal"}])
    assert pins == ([] if mode in ("published", "search_only") else None)


@pytest.mark.parametrize("mode", ["answer", "cancel", "repeat", "unknown", "topic", "delayed", "conflict"])
def test_document_title_question(chat, mode):
    chat.vote = "edit_document"
    chat.edit = dict(target="named", title="Maelthor", operation="append",
                     original="", replacement="See Maelthor.")
    message = "Append this paragraph to the saved document exactly as written: See Maelthor."
    asked = chat.post("build", message)
    assert asked["user_question"]["mode"] == "edit_title"
    assert library.read_active_messages(WORLD)["messages"][-1]["user_question"] == asked["user_question"]
    chat.calls.clear()
    if mode == "topic":
        chat.discuss(asked)
    elif mode == "cancel":
        reply = chat.post("workspace", "Cancel request", previous=asked, answer=dict(action="cancel"))
        assert not reply.get("saved_document") and not reply.get("user_question") and not chat.calls
    else:
        if mode in ("repeat", "unknown"):
            asked = chat.post("workspace", message if mode == "repeat" else "Missing",
                              previous=asked, answer=None if mode == "repeat" else dict(action="text"))
            assert asked["user_question"] and not chat.calls
        if mode != "conflict":
            chat.edit = dict(chat.edit, title="Mirathorn")
        observed = chat.discuss(asked) if mode == "delayed" else asked
        chat.calls.clear()
        reply = chat.post("play", "Mirathorn", previous=observed,
                          answer=dict(action="text", question_turn=asked["turn_id"]))
        assert chat.calls == [("writer",)]
        if mode == "conflict":
            assert not reply.get("saved_document")
        else:
            assert reply["saved_document"]["document_id"] == chat.doc
            assert chat.input["completed_exchanges"][0]["earlier_request"] == message
            assert chat.read().markdown == OLD + "\n\nSee Maelthor."
            assert chat.post(repeat=True)["turn_id"] == reply["turn_id"]
            assert chat.calls == [("writer",)]
            chat.undo(reply)
    assert chat.read().markdown == OLD

@pytest.mark.parametrize("message", [
    "Append ‘See Maelthor.’ to Mirathorn.",
    "In the saved document “Mirathorn”, append this paragraph exactly:\nSee Maelthor.",
    'In "Mirathorn" append “See Maelthor.”',
    "Append ‘See Maelthor.’ to “Mirathorn”.",
    "At the end of Mirathorn add this paragraph:\nSee Maelthor.",
    "Mirathorn needs this at the bottom\r\n\r\nSee Maelthor.",
    "[TEST] Append “See Maelthor.” to Mirathorn.",
    "At the end of Mirathorn add this paragraph: “See Maelthor.”",
])
def test_competing_append(chat, message):
    chat.vote = "edit_document"
    chat.edit = dict(target="named", title="Mirathorn", operation="append", original="", replacement="See Maelthor.")
    other = chat.read(chat.unrelated)
    saved = chat.post("play", message)
    assert chat.input["candidate_titles"] == ["Maelthor", "Mirathorn"]
    assert "document" not in chat.input
    assert chat.calls.count(("writer",)) == 1
    assert saved["saved_document"]["document_id"] == chat.doc
    assert chat.read().markdown == OLD.rstrip() + "\n\nSee Maelthor."
    assert chat.read(chat.unrelated) == other
    chat.undo(saved)
    assert chat.read().markdown == OLD


@pytest.mark.parametrize("case", ["conflict", "invented", "reversed", "duplicate", "campaign", "repeated",
                                  "bare", "unquoted_conflict", "partial_block", "indent", "quoted_fragment", "other_wrapper", "swapped_clause",
                                  "swapped", "swapped_period", "quoted_target", "fragment", "nested", "alternatives", "outer_single", "corner"])
def test_competing_append_refuses(chat, case):
    chat.vote = "edit_document"
    message = "Append ‘See Maelthor.’ to Mirathorn."
    if case == "duplicate":
        chat.add("Mirathorn", "Another page")
    if case == "conflict":
        message += " Or Maelthor?"
    if case == "repeated":
        message += " See Maelthor."
    if case == "unquoted_conflict":
        message = "Append See Maelthor. to Mirathorn or Maelthor."
    if case == "quoted_fragment":
        message = "To “Mirathorn” append “See Maelthor. Keep going.”"
    if case == "other_wrapper":
        message = "To Mirathorn append “one more thing” or this:\nSee Maelthor."
    if case == "indent":
        message = "Append this to Mirathorn.\n    See Maelthor."
    if case == "partial_block":
        message = "Append this to Mirathorn.\nSee Maelthor.\nKeep going."
    if case in ("bare", "swapped_period", "swapped_clause"):
        message = "Append See Maelthor. to Mirathorn."
    if case == "quoted_target":
        message = "Append See Maelthor. to “Mirathorn”"
    if case == "fragment":
        message = "Append ‘See Maelthor. Or wait.’ to Mirathorn."
    if case == "nested":
        message = "Append “He said ‘See Maelthor.’ and left.” to Mirathorn."
    if case == "corner":
        message = 'Append 「He said "See Maelthor." and left.」 to Mirathorn.'
    if case == "outer_single":
        message = """Append 'He said "See Maelthor." and left.' to Mirathorn."""
    if case == "alternatives":
        message = "Append ‘See Maelthor.’ or ‘See the courier.’ to Mirathorn."
    swapped = case in ("swapped", "swapped_period", "swapped_clause", "quoted_target")
    chat.edit = dict(target="named", title="Maelthor" if swapped or case == "reversed" else "Mirathorn",
                     operation="append", original="", requires_recap=case == "campaign",
                     replacement="Mirathorn" if swapped else "See Maelthor!" if case == "invented" else "See Maelthor.")
    if case == "swapped_clause":
        chat.edit["replacement"] = "to Mirathorn."
    if case == "swapped_period":
        chat.edit["replacement"] = "Mirathorn."
    other = chat.read(chat.unrelated)
    saved = chat.post("plan", message)
    assert "saved_document" not in saved and chat.read().markdown == OLD
    assert chat.read(chat.unrelated) == other

def test_competing_append_rechecks_catalog(chat):
    chat.vote = "edit_document"

    def changed():
        chat.add("Mirathorn", "Conflicting title created during argument resolution")
        return dict(target="named", title="Mirathorn", operation="append", original="", replacement="See Maelthor.")

    chat.edit = changed
    saved = chat.post("workspace", "Append ‘See Maelthor.’ to Mirathorn.")
    assert "saved_document" not in saved and chat.read().markdown == OLD


def test_competing_append_after_discussion(chat):
    prior = chat.discuss(None, "What might the courier find?")
    chat.vote = "edit_document"
    chat.edit = dict(target="named", title="Mirathorn", operation="append", original="", replacement="See Maelthor.")
    saved = chat.post("plan", "Now append ‘See Maelthor.’ to Mirathorn.", previous=prior)
    assert chat.input["completed_exchanges"][-1]["earlier_reply"] == prior["assistant_text"]
    assert saved["saved_document"]["document_id"] == chat.doc
    chat.undo(saved)
    assert chat.read().markdown == OLD


@pytest.mark.parametrize("name", ["O'Neil", "O’Neil"])
def test_competing_append_apostrophe(chat, name):
    other = chat.add(name, "Untouched")
    chat.vote = "edit_document"
    chat.edit = dict(target="named", title="Mirathorn", operation="append", original="", replacement=f"See {name}.")
    saved = chat.post("play", f"Append “See {name}.” to Mirathorn.")
    assert saved["saved_document"]["document_id"] == chat.doc
    assert chat.read().markdown.endswith(f"See {name}.")
    assert chat.read(other).markdown == "Untouched"
    chat.undo(saved)


@pytest.mark.parametrize("change", ["ownership", "competing_save", "same_text_new_revision"])
def test_chat_undo_rechecks_after_resolution(chat, monkeypatch, change):
    from apps.live_control_server.services import conversation_document_undo, hosted_native_graph_access

    chat.vote = "edit_document"
    chat.edit = dict(target="named", title="Mirathorn", operation="replace", original="dusk", replacement="dawn")
    saved = chat.post("plan", "Replace dusk with dawn in Mirathorn.")
    assert chat.read().markdown == NEW
    chat.vote = "undo_document"
    chat.reversal = dict(target="previous", title=None)
    command = conversation_document_undo._command
    expected = []
    attempts = []

    def intervene(*args, **kwargs):
        result = command(*args, **kwargs)
        attempts.append(result.dispatch.turn_id)
        if change == "ownership":
            monkeypatch.setattr(hosted_native_graph_access.catalog, "get_world_owner", lambda world: "peer")
        else:
            chat.save(OTHER)
            if change == "same_text_new_revision":
                chat.save(NEW)
        expected.append(chat.read().object_revision)
        return result

    monkeypatch.setattr(conversation_document_undo, "_command", intervene)
    revoked = change == "ownership"
    reply = chat.post("workspace", "Undo that.", previous=saved, status=403 if revoked else 200)
    if revoked:
        assert reply["code"] == "conversation_access_unavailable"
        trace, = AgentConversationService().list_context_trace_attempts(
            world_id=WORLD, turn_id=attempts[0])
        assert trace.terminal_status == "interrupted"
        assert [e.code for e in trace.observations if e.kind == "failure"] == [reply["code"]]
    else:
        assert "left the documents unchanged" in reply["assistant_text"]
        assert chat.post(repeat=True)["turn_id"] == reply["turn_id"]
    assert not reply.get("document_reversal")
    assert expected == [chat.read().object_revision]
    assert chat.read().markdown == (OTHER if change == "competing_save" else NEW)
    original = library.read_active_messages(WORLD)["messages"][0]["saved_document"]["change"]
    assert not original.get("undo")


@pytest.mark.parametrize("case", ["matching", "different_campaign", "different_session",
                                  "label_conflict", "current_conflict", "body_only"])
def test_competing_recap_append_metadata(chat, monkeypatch, case):
    _bind_campaigns(monkeypatch)
    title = "Session 31 - Crossing"
    chat.vote = "write_document"
    chat.creation = dict(mode="compose", title=title, kind="recap", session=31,
                         session_literal="31", background_campaigns=[], campaign="C20", markdown=OLD)
    saved = chat.post("workspace", f"Create a recap for Session 31 in C20 titled {title}. " + OLD)
    doc = saved["saved_document"]["document_id"]
    other = chat.read(chat.unrelated)
    chat.vote = "edit_document"
    line = "See Maelthor."
    label = "Session 31"
    if case == "body_only":
        line = "See Maelthor, thirty-one."
        label = "thirty-one"
    chat.edit = dict(target="named", title=title, operation="append", original="", replacement=line,
                     campaign="C2" if case == "different_campaign" else "C20",
                     session=32 if case == "different_session" else 31,
                     session_literal="Session 32" if case == "label_conflict" else label)
    qualifier = " in C2" if case == "current_conflict" else ""
    result = chat.post("plan", f"In “{title}”{qualifier}, append this paragraph exactly:\n{line}", previous=saved)
    assert "document" not in chat.input
    assert chat.read(chat.unrelated) == other
    if case == "matching":
        assert result["saved_document"]["document_id"] == doc
        assert chat.read(doc).markdown == OLD.rstrip() + "\n\n" + line
        chat.undo(result)
    else:
        assert "saved_document" not in result
    assert chat.read(doc).markdown == OLD


@pytest.mark.parametrize("campaign,session,literal,source,accepted", [
    ("C20", 32, "32", "document", True), ("C2", 32, "32", "document", False),
    (None, 32, "32", "instruction", False),
    (None, None, None, "instruction", False),
    (None, None, None, "document", True),
    ("C20", 31, "31", "document", False), ("C20", 32, "31", "document", False),
])
def test_previous_recap_metadata_echo(chat, monkeypatch, campaign, session, literal, source, accepted):
    _bind_campaigns(monkeypatch)
    chat.vote = "write_document"
    chat.creation = dict(mode="compose", title="Crossing", kind="recap", session=32,
                         session_literal="32", background_campaigns=[], campaign="C20", markdown=OLD)
    saved = chat.post("workspace", "Create a recap for Session 32 in C20. " + OLD)
    doc = saved["saved_document"]["document_id"]
    prior = chat.discuss(saved, "Actually dawn, not dusk. Keep that correction in chat for now.")
    chat.vote = "edit_document"
    chat.edit = dict(target="previous", title="Crossing", operation="replace", original="dusk",
                     replacement="dawn", requires_recap=False, campaign=campaign,
                     session=session, session_literal=literal, destination_source=source)
    request = ("Apply that correction to the Session 31 recap." if source == "instruction"
               else "Apply that correction to the recap.")
    result = chat.post("workspace", request, previous=prior)
    assert ("saved_document" in result) is accepted, result["assistant_text"]
    if accepted:
        assert result["saved_document"]["document_id"] == doc
    assert chat.read(doc).markdown == (NEW if accepted else OLD)


@pytest.mark.parametrize("mode", ["named", "answer", "wrong_session", "wrong_campaign"])
def test_named_recap_metadata_echo(chat, monkeypatch, mode):
    _bind_campaigns(monkeypatch)
    chat.vote = "write_document"
    chat.creation = dict(mode="compose", title="Crossing", kind="recap", session=32,
                         session_literal="32", background_campaigns=[], campaign="C20", markdown=OLD)
    saved = chat.post("workspace", "Save a Session 32 recap for C20. " + OLD)
    doc = saved["saved_document"]["document_id"]
    prior = chat.discuss(saved, "The courier left at dawn instead of dusk. Don't edit yet.")
    chat.vote = "edit_document"
    request = "Apply that correction to Crossing."
    if mode != "named":
        chat.edit = dict(target="unresolved", title="", operation="clarify", original="", replacement="")
        qualifier = {"wrong_session": "Session 31 ", "wrong_campaign": "C2 "}.get(mode, "")
        prior = chat.post("workspace", f"Apply that correction to the {qualifier}recap. Crossing or Mirathorn?",
                          previous=prior)
        assert prior["user_question"]
        request = "Crossing"
    chat.edit = dict(target="named", title="Crossing", operation="replace", original="dusk",
                     replacement="dawn", requires_recap=False, campaign="C20", session=32, session_literal="32")
    chat.edit["destination_source"] = "instruction" if mode.startswith("wrong") else "document"
    if mode == "wrong_session":
        chat.edit["campaign"] = None
    result = chat.post("workspace", request, previous=prior)
    if mode.startswith("wrong"):
        assert "saved_document" not in result and chat.read(doc).markdown == OLD
    else:
        assert result["saved_document"]["document_id"] == doc
        assert chat.read(doc).markdown == NEW


@pytest.mark.parametrize("prior,accepted", [("Use C20", True), ("Use this campaign", False)])
def test_append_campaign_requires_gm_provenance(prior, accepted):
    from apps.live_control_server.services import conversation_document_edit as edit

    title, text = "Session 31 - Crossing", "See Maelthor in C20."
    page = SimpleNamespace(title=title, metadata=SimpleNamespace(recap_campaign_id="C20", recap_session=31))
    patch = edit.EditArguments(target="named", title=title, operation="append", replacement=text,
                               first_id=None, last_id=None, requires_recap=False, campaign="C20",
                               session=31, session_literal="Session 31", background_campaigns=[])
    literal = edit.LiteralAppend({uuid4(): title, uuid4(): "Maelthor"}, title, text)
    assert edit._matches_destination(
        patch, page, True, [f"In “{title}”, append exactly:\n{text}"], ["C20", "C2"],
        literal=literal, exchanges=[dict(earlier_request=prior, earlier_reply="C20")],
    ) is accepted


@pytest.mark.parametrize("case", ["label", "campaign", "both", "current_conflict", "wrong_session",
                                  "wrong_label", "previous_conflict"])
def test_single_named_recap_proof(chat, monkeypatch, case):
    _bind_campaigns(monkeypatch)
    title = "Session 31 - Crossing"
    chat.vote = "write_document"
    chat.creation = dict(mode="compose", title=title, kind="recap", session=31,
                         session_literal="31", background_campaigns=[], campaign="C20", markdown=OLD)
    saved = chat.post("workspace", f"Save a Session 31 recap in C20 titled {title}. " + OLD)
    doc = saved["saved_document"]["document_id"]
    before = chat.read(doc)
    prior = chat.discuss(saved, "Actually dawn instead of dusk. Don't edit yet.")
    chat.vote = "edit_document"
    previous = case == "previous_conflict"
    target = "that Session 32 recap" if previous else f"“{title}”"
    if case == "current_conflict":
        target += " in C2"
    chat.edit = dict(target="previous" if previous else "named", title=title, operation="replace",
                     original="dusk", replacement="dawn", destination_source="instruction",
                     campaign=None if case == "label" or previous else "C20",
                     session=32 if case == "wrong_session" else 31,
                     session_literal={"campaign": "31", "wrong_label": "Session 32",
                                      "wrong_session": "Session 32"}.get(case, "Session 31"))
    result = chat.post("plan", f"Apply that correction to {target}.", previous=prior)
    if case in ("label", "campaign", "both"):
        assert result.get("saved_document", {}).get("document_id") == doc, result["assistant_text"]
        assert chat.read(doc).markdown == NEW
        chat.undo(result)
    else:
        assert "saved_document" not in result
        assert chat.read(doc) == before
    assert chat.read(doc).markdown == OLD
    assert pages.snapshot_page(doc, world_id=WORLD).metadata == pages.PageMetadata(
        document_class="recap", recap_campaign_id="C20", recap_session=31)


@pytest.mark.parametrize("speaker", ["assistant", "gm"])
def test_single_named_campaign_speaker(chat, monkeypatch, speaker):
    _bind_campaigns(monkeypatch)
    doc = chat.doc
    pages.update_page(doc, world_id=WORLD, expected_revision=chat.read().object_revision,
                      metadata=pages.PageMetadata(document_class="recap"),
                      recap_campaign_id="C20", recap_session=31)
    before = chat.read()
    chat.discussion_reply = "Campaign C20."
    prior = chat.discuss(None, "Use C20." if speaker == "gm" else "Which campaign?")
    chat.vote = "edit_document"
    chat.edit = dict(target="named", title="Mirathorn", operation="replace", original="dusk",
                     replacement="dawn", destination_source="instruction", campaign="C20")
    result = chat.post("workspace", "In Mirathorn change dusk to dawn.", previous=prior)
    if speaker == "assistant":
        assert "saved_document" not in result
        assert chat.read() == before
    else:
        assert result["saved_document"]["document_id"] == doc
        assert chat.read().markdown == NEW
        chat.undo(result)
        assert chat.read().markdown == OLD


@pytest.mark.parametrize("chat", ["plain"], indirect=True)
@pytest.mark.parametrize("changed", [False, True])
def test_plain_original_preview_apply_undo(chat, changed):
    def current(expected):
        page = pages.snapshot_page(chat.doc, world_id=WORLD)
        assert page.metadata.document_class is None and page.require_processing_intent
        assert page.committed_revision.markdown == expected
        return page.page.object_revision

    before = current(OLD)
    chat.preview = True
    saved = chat.post("workspace", "Preview only. " + MESSAGE)
    assert "user_question" in saved, saved["assistant_text"]
    assert NEW in saved["user_question"]["preview"]
    assert current(OLD) == before
    if changed:
        chat.save(OTHER)
    applied = chat.post("build", "Apply", previous=saved, answer=dict(action="apply"))
    if changed:
        assert "saved_passage" not in applied and current(OTHER) == before + 1
        return
    assert applied["saved_passage"]["document_id"] == chat.doc
    assert applied["saved_passage"]["change"]["after"] == NEW
    assert current(NEW) == before + 1
    assert chat.undo(applied) == chat.undo(applied)
    assert current(OLD) == before + 2


@pytest.mark.parametrize("chat", ["plain"], indirect=True)
def test_plain_original_amend(chat):
    chat.preview = True
    first = chat.post("workspace", "Preview only. " + MESSAGE)
    chat.answer = "amend"
    chat.replacement = "The courier reached the crossing at midday."
    revised = chat.post("plan", "Use midday instead.", previous=first)
    assert chat.input["prior_preview"] == NEW
    assert chat.input["original_paragraph"] == OLD
    assert chat.replacement in revised["user_question"]["preview"]
    assert pages.snapshot_page(chat.doc, world_id=WORLD).committed_revision.markdown == OLD


@pytest.mark.parametrize("chat", ["plain"], indirect=True)
@pytest.mark.parametrize("competitor", [False, True])
def test_plain_original_direct_commit(chat, tmp_path, competitor):
    from application_state.agent_conversation.revision_output import Reassessment

    def compose():
        if competitor:
            other = pages.create_page(world_id=WORLD, title="Another account", require_processing_intent=True)
            save_page(tmp_path, str(other.page.work_object_id), OTHER)
        return Reassessment(outcome="revised", replacement=NEW)

    chat.replacement = compose
    saved = chat.post("workspace", MESSAGE)
    assert chat.calls[-1] == ("writer",)
    assert ("saved_passage" in saved) == (not competitor)
    page = pages.snapshot_page(chat.doc, world_id=WORLD)
    assert page.committed_revision.markdown == (OLD if competitor else NEW)


@pytest.mark.parametrize("incomplete", [False, True])
def test_passage_search_clarification(chat, incomplete):
    from application_state.agent_conversation.revision_destination import MAX_REVISION_LEADS

    before = chat.read()
    if incomplete:
        for number in range(MAX_REVISION_LEADS + 1):
            chat.add(f"Dispatch {number}", "The courier waited.")
    prior = chat.discuss(None, "Tell me about the courier." if incomplete else "Tell me about unicorns.")
    chat.preview = True
    chat.calls.clear()
    result = chat.post("workspace", "Preview a correction. Arrival was dawn.", previous=prior)
    assert result["assistant_text"] == ("Which page should I search for the original passage?" if incomplete
        else "I couldn’t find the original account. Which page tells that story?")
    assert chat.calls == [("domain",), ("requested_work", "source_scope")]
    assert chat.read() == before
    assert result["user_question"]["mode"] == "preview_title"
    chat.calls.clear()
    follow = chat.post("build", "Mirathorn", previous=result)
    assert chat.calls == [("writer",)]
    assert chat.input["original_paragraph"] == OLD
    assert chat.input["user_utterance"] == "Preview a correction. Arrival was dawn."
    assert NEW in follow["user_question"]["preview"]
    assert chat.read() == before


@pytest.mark.parametrize("mode", ["save", "duplicate", "cancel", "preview", "other", "late", "unknown", "repeat"])
def test_passage_title_answer(chat, mode):
    instruction = "Correct the original. Arrival was dawn."
    chat.preview = mode == "preview"
    first = chat.post("workspace", instruction)
    card = first["user_question"]
    assert card["mode"] == ("preview_title" if chat.preview else "edit_title")
    assert library.read_active_messages(WORLD)["messages"][-1]["user_question"] == card
    chat.calls.clear()
    if mode == "other":
        chat.discuss(first, "What can go wrong at a bridge?")
        assert chat.read().markdown == OLD
        return
    if mode == "cancel":
        cancelled = chat.post("plan", "Cancel request", previous=first, answer=dict(action="cancel"))
        assert "user_question" not in cancelled and not chat.calls and chat.read().markdown == OLD
        return
    if mode == "duplicate":
        chat.add("Mira**thorn**", OTHER)
    if mode == "late":
        def competing():
            from application_state.agent_conversation.revision_output import Reassessment
            chat.add("Mira**thorn**", OTHER)
            return Reassessment(replacement=NEW, outcome="revised")
        chat.replacement = competing
    title = {"unknown": "Nowhere", "repeat": instruction}.get(mode, "mirathorn")
    result = chat.post("build", title, previous=first, answer=dict(action="text"))
    if mode in ("unknown", "repeat", "duplicate"):
        assert result["user_question"]["mode"] == "edit_title"
        assert not chat.calls and chat.read().markdown == OLD
        return
    assert chat.calls == ([("writer",)] if mode == "preview" else [("passage1",), ("writer",)])
    assert chat.input["user_utterance"] == instruction
    if mode == "late":
        assert "saved_passage" not in result and chat.read().markdown == OLD
        return
    if mode == "preview":
        assert result["user_question"]["mode"] == "preview" and chat.read().markdown == OLD
        result = chat.post("plan", "Apply", previous=result, answer=dict(action="apply"))
    assert result["saved_passage"]["document_id"] == chat.doc
    assert chat.read().markdown == NEW
    assert chat.post(repeat=True) == result
    chat.undo(result)
    assert chat.read().markdown == OLD


def test_passage_title_then_excerpt_preview(chat):
    original = OTHER + "\n\n" + OLD
    chat.save(original)
    chat.preview = True
    first = chat.post("workspace", "Preview a correction. Arrival was dawn.")
    assert first["user_question"]["mode"] == "preview_title"
    saved = chat.post("build", "Mirathorn", previous=first)
    choices = saved["user_question"]["choices"]
    assert {item["detail"] for item in choices} == {OTHER, OLD}
    chosen = next(item for item in choices if item["detail"] == OLD)
    label = " · ".join(chosen[k] for k in ("name", "kind", "detail"))
    preview = chat.post("plan", label, previous=saved, answer=dict(action="select", key=chosen["key"]))
    assert preview["user_question"]["mode"] == "preview"
    assert chat.read().markdown == original
    applied = chat.post("build", "Apply", previous=preview, answer=dict(action="apply"))
    assert chat.read().markdown == OTHER + "\n\n" + NEW
    chat.undo(applied)
    assert chat.read().markdown == original


def test_chat_undo_after_nested_title_edit_and_discussion(chat):
    neighbor = chat.read()
    title = "Mirathorn Prep"
    chat.vote = "write_document"
    chat.creation = dict(mode="compose", title=title, kind="lore", session=None, session_literal=None,
                         background_campaigns=[], campaign=None, markdown=OLD)
    created = chat.post("workspace", f"Create {title}. " + OLD)
    document = created["saved_document"]["document_id"]
    discussed = chat.discuss(created, f"How could we build tension in {title}?")
    chat.vote = "edit_document"
    chat.edit = dict(target="previous", title=title, operation="replace", original="dusk", replacement="dawn")
    changed = chat.post("build", "Change dusk to dawn in that page.", previous=discussed)
    assert changed["saved_document"]["document_id"] == document
    assert chat.read(document).markdown == NEW and chat.read() == neighbor
    discussed = chat.discuss(changed, f"What would happen next in {title}?")
    chat.vote = "undo_document"
    chat.reversal = dict(target="previous", title=None)
    undone = chat.post("play", "Undo that edit.", previous=discussed)
    assert undone["document_reversal"]["original"] == changed["turn_id"]
    assert chat.post(repeat=True)["document_reversal"] == undone["document_reversal"]
    assert chat.read(document).markdown == OLD and chat.read() == neighbor
    history = library.read_active_messages(WORLD)["messages"]
    assert history[-1]["turn_id"] == undone["turn_id"]
    saved = next(row["saved_document"] for row in history if row["turn_id"] == changed["turn_id"])
    assert saved["change"]["undo"] == undone["document_reversal"]["inverse"]
    assert not history[0]["saved_document"]["change"].get("undo")


@pytest.mark.parametrize("chat", ["plain"], indirect=True)
@pytest.mark.parametrize("message,operation", [
    ("Add an encounter at the end of Encounters in Mirathorn.", "section_end"),
    ("In Mirathorn, put another scene last under Encounters.", "section_end"),
    ("Insert a scene at the start of Encounters in Mirathorn.", "section_start"),
])
def test_section_boundary_edit(chat, message, operation, tmp_path):
    from tests.page_fixtures import page_text
    first = "### First\n\nFog.\n\n"
    prefix = "# Night\n\n## Encounters\n\n"
    suffix = "## Notes\n\nKeep."
    source = prefix + first + suffix
    chat.save(source)
    chat.vote = "edit_document"
    chat.edit = dict(target="named", title="Mirathorn", operation=operation, section_id="section2",
                     first_id=None, last_id=None, replacement="### Storm\n\nThunder.")
    saved = chat.post("workspace", message)
    assert chat.input["document"]["sections"]["section2"] == ["Night", "Encounters"]
    assert saved.get("saved_document"), saved["assistant_text"]
    storm = chat.edit["replacement"] + "\n\n"
    assert page_text(tmp_path, chat.doc) == prefix + (first + storm if operation == "section_end" else storm + first) + suffix
    assert chat.post(repeat=True)["turn_id"] == saved["turn_id"]
    location = chat.location(saved)
    start = 5 if operation == "section_start" else 9
    assert (location["start_line"], location["end_line"]) == (start, start + 2)
    chat.undo(saved)
    assert page_text(tmp_path, chat.doc) == source


def test_section_boundary_followup(chat):
    source = "## Encounters\n\nFog.\n\n## Notes\n\nKeep."
    chat.save(source)
    chat.vote = "edit_document"
    chat.edit = dict(target="named", title="Mirathorn", operation="replace", original="Fog", replacement="Rain",
                     section_id=None)
    prior = chat.post("workspace", "Replace Fog with Rain in Mirathorn.")
    assert prior["saved_document"]
    chat.edit = dict(target="previous", title="Mirathorn", operation="section_end", section_id="section1",
                     first_id=None, last_id=None, replacement="Storm.")
    result = chat.post("plan", "On that same page, add a storm at the end of Encounters.", previous=prior)
    assert result.get("saved_document"), result["assistant_text"]
    assert chat.read().markdown == source.replace("Fog.", "Rain.\n\nStorm.")
    chat.undo(result)
    assert chat.read().markdown == source.replace("Fog.", "Rain.")


@pytest.mark.parametrize("chat", ["plain"], indirect=True)
@pytest.mark.parametrize("instruction", ["Move that above the first encounter.", "Put what you just added before Fog."])
@pytest.mark.parametrize("final", [False, True])
def test_move_previous_before(chat, instruction, tmp_path, final):
    from tests.page_fixtures import page_text

    prefix, first, suffix = "## Encounters\n\n", "### Fog\n\nMist.\n\n", "## Notes\n\nKeep."
    if final:
        first, suffix = first.rstrip(), ""
    source = prefix + first + suffix
    chat.save(source)
    chat.vote = "edit_document"
    storm = "### Storm\n\nÉlan’s thunder. 🐦"
    chat.edit = dict(target="named", title="Mirathorn", operation="section_end", section_id="section1",
                     first_id=None, last_id=None, replacement=storm)
    saved = chat.post("workspace", "In Mirathorn add a storm at the end of Encounters.")
    assert saved["saved_document"]
    added = storm + "\n\n"
    inserted = source + "\n\n" + storm if final else prefix + first + added + suffix
    assert page_text(tmp_path, chat.doc) == inserted
    original = chat.location(saved)
    assert (original["start_line"], original["end_line"]) == (7, 9)
    chat.edit.update(operation="move_previous_before", target="previous", section_id="section2", replacement="")
    moved = chat.post("plan", instruction, previous=saved)
    assert chat.input["document"]["previous_insertion"] == (storm if final else added)
    assert moved.get("saved_document"), moved["assistant_text"]
    assert chat.post(repeat=True)["turn_id"] == moved["turn_id"]
    assert page_text(tmp_path, chat.doc) == prefix + added + first + suffix
    location = chat.location(moved)
    assert (location["start_line"], location["end_line"]) == (3, 5)
    assert location["document_id"] == str(chat.doc)
    chat.location(saved, 409)
    chat.undo(moved)
    chat.location(moved, 409)
    assert chat.location(saved) == original
    assert page_text(tmp_path, chat.doc) == inserted
    chat.undo(saved)
    assert page_text(tmp_path, chat.doc) == source


@pytest.mark.parametrize("mode", ["selection", "missing", "stale", "unknown_title", "clarify", "source_race", "adventure", "build_collision",
                                  "caret_replace", "caret_followup", "caret_overlap", "caret_repeated",
                                  "caret_missing", "caret_duplicate", "caret_unbound",
                                  "caret_fabricated", "caret_replace_stale", "caret_replace_dirty",
                                  "caret_eof", "caret_lf", "caret_extra_lf", "caret_dirty_lf",
                                  "caret_live", "caret_named", "caret_plan", "caret_collision", "caret_competing", "caret_mismatch", "caret_unknown", "caret_live_stale", "caret", "caret_stale", "caret_changed", "caret_structure", "caret_other_send", "caret_other_origin"])
def test_selected_build_source(chat, mode, tmp_path, monkeypatch):
    from hashlib import sha256
    from tests.test_plan_jev_harness import _build_placement_reply
    from tests.page_fixtures import page_text

    app, headers, resolver = chat.stream
    monkeypatch.setattr(agent, "_work_resolver", resolver)
    source = "Alpha. Private other paragraph."
    if mode == "caret_duplicate":
        source += " Alpha."
    page = create_page_fixture(tmp_path, world_id=WORLD, campaign_id=WORLD, title="Source",
        kind="worldbuilding_source", source_domain="worldbuilding", document_class=None,
        require_processing_intent=True, authority_state="draft", visibility_state="internal")
    saved = save_page(tmp_path, page.document_id, source)
    if mode == "stale":
        save_page(tmp_path, page.document_id, "Changed.")
    target = "## Encounters\n\nFog.\n\n## Notes\n\nKeep."
    chat.save(target)
    chat.vote = "edit_document"
    chat.edit = dict(target="named", title="Mirathorn", operation="section_end", section_id="section1",
                     first_id=None, last_id=None, replacement="Alpha appears.")
    key = str(uuid4())
    payload = dict(schema="dmb_agent_turn_request_v1", client_thread_id=key, turn_id=key,
        message="Use this as inspiration and add an encounter at the end of Encounters in Mirathorn.",
        surface=dict(surface_id="build", instance_id="example"), owner_scope=dict(kind="world", world_id=WORLD),
        origin_work=dict(text_selection=True, work=dict(kind="build", object_id=page.document_id,
            expected_revision=saved.revision, expected_content_sha256=sha256(source.encode()).hexdigest())),
        primary_work=None, working_text=None, client_work_state="none",
        conversation_baseline=dict(expected_active_conversation_id=None, expected_pointer_revision=0, observed_reply_id=None),
        graph_selection=None, graph_request=dict(mode="world", world_id=WORLD, campaign_id=None, revision_pin=None,
                                                focus=dict(kind="none", campaign_id=None, session_id=None)))
    if mode.startswith("caret"):
        from apps.live_control_server.services import conversation_document_edit as edits, conversation_placement
        from application_state.agent_conversation.document_caret import InlineInsert

        payload["origin_work"].pop("text_selection")
        payload["message"] = "Insert 'Bird' at my cursor."

        chat.edit = dict(target="cursor", title="", operation="insert_at_caret",
                         first_id=None, last_id=None, replacement="Bird")
        if mode in ("caret_replace", "caret_followup", "caret_overlap", "caret_repeated",
                    "caret_missing", "caret_duplicate", "caret_unbound",
                    "caret_fabricated", "caret_replace_stale", "caret_replace_dirty"):
            quote = "Absent." if mode == "caret_missing" else "Alpha."
            payload["message"] = f"Edit this Build page. Replace “{quote}” with “Beta.” Save it."
            chat.edit.update(target="open_page", operation="replace", page_reference="this Build page",
                             quote=quote, replacement="Beta.")
            if mode == "caret_replace":
                from apps.live_control_server.services import conversation_document, plan_jev_writer
                provider = plan_jev_writer.PlanWriterProvider

                def respond(request):
                    wire = json.loads(request.content)
                    chat.calls.append(("writer",))
                    assert "Private other paragraph" not in str(wire)
                    assert payload["message"] in json.loads(wire["input"][0]["content"]).values()
                    schema = wire["text"]["format"]["schema"]
                    assert "open_page" in schema["properties"]["target"]["enum"]
                    output = dict(chat.edit, requires_recap=False, campaign=None, session=None,
                                  session_literal=None, background_campaigns=[])
                    assert set(output) == set(schema["required"])
                    return httpx.Response(200, json=dict(id="resp_test", object="response", created_at=1,
                        status="completed", model=wire["model"], output=[dict(type="message", id="msg_test",
                        role="assistant", status="completed", content=[dict(type="output_text",
                        text=json.dumps(output), annotations=[])])], usage=dict(input_tokens=90,
                        output_tokens=32, total_tokens=122, input_tokens_details=dict(cached_tokens=0),
                        output_tokens_details=dict(reasoning_tokens=0))))

                monkeypatch.setattr(conversation_document, "resolve_arguments", chat.resolve)
                monkeypatch.setattr(plan_jev_writer, "PlanWriterProvider",
                    lambda **kw: provider(api_key="test", transport=httpx.MockTransport(respond), **kw))
            if mode == "caret_followup":
                previous = chat.discuss(None, "Help me think about the warning.")
                payload["conversation_baseline"].update(expected_active_conversation_id=previous["conversation_id"],
                    expected_pointer_revision=AgentConversationService().get_world_pointer(WORLD).revision,
                    observed_reply_id=previous["turn_id"])
                payload["message"] = "On the page I have open, swap 'Alpha.' for 'Beta.' now."
                chat.edit.update(page_reference="the page I have open")
            if mode in ("caret_overlap", "caret_repeated"):
                payload["message"] = "Replace ‘Alpha.’ with ‘this page’"
                chat.edit.update(page_reference="this page", replacement="page")
                if mode == "caret_repeated":
                    payload["message"] += " on this page."
                    chat.edit.update(replacement="this page")
            if mode == "caret_unbound":
                payload["message"] = "Replace “Alpha.” with “Beta.”"
            if mode == "caret_fabricated":
                chat.edit.update(replacement="Gamma.")
        if mode == "caret_named":
            payload["message"] = "On Source insert 'Bird' at my cursor."
        if mode == "caret_competing":
            payload["message"] = "Insert 'Bird' into Mirathorn."
        if mode == "caret_mismatch":
            chat.edit.update(title="Mirathorn")
        if mode == "caret_unknown":
            payload["message"] = "Insert 'Bird' in the missing destination."
            chat.edit.update(target="unresolved", operation="clarify", replacement="")
    if mode in ("caret", "caret_stale", "caret_structure", "caret_other_send", "caret_other_origin", "caret_changed"):
        async def prepare(adapter, turn, *args):
            pin = conversation_placement._basis(adapter, turn, intent=adapter.submitted_intent)
            capture = await conversation_placement._capture(adapter, turn, pin)
            with edits.checked_unit_of_work() as conn:
                version = edits.journal.Version.locked(conn, WORLD, UUID(page.document_id))
                token = edits.campaign(conn, version)
                working = edits.repository.get_working_copy_revision(conn, version.document_id)
            intent = adapter.submitted_intent
            if mode == "caret_other_send":
                capture = capture.model_copy(update={"idempotency_key": uuid4()})
            if mode == "caret_other_origin":
                intent = intent.model_copy(update={"surface_instance_id": "other"})
            insertion = InlineInsert(intent, capture, "**Bird**" if mode == "caret_structure" else "Bird")
            updated = f"Al{insertion.text}pha. Private other paragraph."
            if mode == "caret_stale":
                save_page(tmp_path, page.document_id, "Newer.")
            if mode == "caret_changed":
                updated += " Unexpected."
            return edits.journal.answer(version.title), (
                version, working, updated, None, "caret", None, token, None, None, insertion)

        monkeypatch.setattr(edits, "_prepare", prepare)
    if mode in ("adventure", "build_collision", "caret_plan", "caret_collision"):
        from application_state.content import service
        title = {"caret_plan": "Harbor", "caret_collision": "Source"}.get(mode, "Mirathorn")
        plan = service.create_world_plan(title=title, world_id=WORLD)
        plan_key = str(plan.work_object_id)
        adventure = ("<!-- dmb-playable-element:v2 kind=beat id=beat:coast beat_kind=spine -->\n## Encounters\n\n"
                     "<!-- dmb-playable-element:v2 kind=scene id=scene:gate -->\n### Gate\n\nA closed gate.")
        service.commit_plan(plan_key, adventure, expected_world_id=WORLD, expected_revision=plan.object_revision)
        if mode in ("caret_plan", "caret_collision"):
            if mode == "caret_plan":
                edit = chat.edit
                chat.edit = dict(destination="adventure", position="card1", card_title="Gull", target="named",
                                 title=title, operation="insert_card", first_id=None, last_id=None, replacement="Fog.")
                previous = chat.post("workspace", "Add Gull at the end of Encounters in Harbor Adventure.")
                assert previous["saved_document"]["document_id"] == plan_key
                adventure = service.snapshot_plan(plan_key).markdown
                chat.edit = edit
                payload["conversation_baseline"].update(expected_active_conversation_id=previous["conversation_id"],
                    expected_pointer_revision=AgentConversationService().get_world_pointer(WORLD).revision,
                    observed_reply_id=previous["turn_id"])
            else:
                payload["message"] = "On the Build page Source insert 'Bird' at my cursor."
            chat.edit.update(destination="build", position="", card_title="")
        elif mode == "adventure":
            payload["message"] = "Use this as inspiration and add an encounter card at the end of Encounters in the Mirathorn adventure."
            chat.edit.update(destination="adventure", position="card1", card_title="Bird", section_id=None,
                             operation="insert_card")
        else:
            payload["message"] = "Add this to Encounters on the Mirathorn Build page."
            chat.edit.update(destination="build", position="", card_title="")
    if mode == "unknown_title":
        payload["message"] = "Use this selection to add another encounter to my prep."
    if mode in ("clarify", "source_race"):
        chat.edit.update(operation="clarify", section_id=None, replacement="")
    events = []
    outcomes = []

    async def channel(scope, receive, send):
        async def forward(message):
            await send(message)
            data = message.get("body", b"")
            if not data.startswith(b"data: "):
                return
            row = json.loads(data[6:])
            if row["kind"] == "result":
                assert row["response"]["schema"] == "dmb_saved_discussion_terminal_v1"
                assert "answer" not in row["response"]
                outcomes.append(row["response"]["saved_turn"])
            events.append(row if row["kind"] == "error" else row["kind"])
            if row.pop("kind") != "draft_requested":
                return
            assert row.pop("world_id") == WORLD
            row.pop("schema")
            row.update(draft=None, build=_build_placement_reply(row, mode))
            if mode.startswith("caret"):
                prose = source + (" Unsaved." if mode in ("caret_dirty_lf", "caret_replace_dirty") else "")
                if mode in {"caret_eof", "caret_lf", "caret_extra_lf", "caret_dirty_lf"}:
                    draft = prose + ("\n\n" if mode == "caret_extra_lf" else "\n")
                    row["build"]["draft_markdown"] = draft
                    row["build"]["basis"]["draft_sha256"] = sha256(draft.encode()).hexdigest()
                editor = json.dumps({"type": "doc", "content": [{"type": "paragraph",
                    "content": [{"type": "text", "text": prose}]}]})
                if mode in ("caret_live_stale", "caret_replace_stale"):
                    save_page(tmp_path, page.document_id, "Newer.")
                if mode in ("caret_duplicate", "caret_replace_dirty"):
                    draft = prose
                    row["build"]["draft_markdown"] = draft
                    row["build"]["basis"]["draft_sha256"] = sha256(draft.encode()).hexdigest()
                row["build"]["boundary_editor_json"] = editor
                row["build"]["basis"].update(selection=None, caret=1 + len(source) if mode == "caret_eof" else 3,
                                            editor_sha256=sha256(editor.encode()).hexdigest())
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url=headers["Origin"],
                                         headers=headers) as client:
                result = await client.post(f"/api/live/agent/worlds/{WORLD}/conversation/draft-reply", json=row)
                assert result.status_code == 204, result.text
        await app(scope, receive, forward)

    async def run():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=channel), base_url=headers["Origin"],
                                     headers=headers) as client:
            response = await client.post("/api/live/agent/turn", json=payload, headers={"Prefer":"return=saved-turn",
                "Accept":"text/event-stream", "X-Buddy-Draft-Stream":"1", "X-Buddy-Reply-Stream":"1",
                "X-Buddy-Retrieval-Stream":"1", "X-Buddy-Saved-Discussion":"compact-v1"})
            assert response.status_code == 200, response.text[:300]
    asyncio.run(run())
    if mode in ("caret_competing", "caret_mismatch"):
        assert "draft_requested" not in events and not outcomes[0].get("saved_document")
        assert page_text(tmp_path, page.document_id) == source and chat.read().markdown == target
        return
    if mode == "caret_unknown":
        assert "draft_requested" not in events and outcomes[0]["user_question"]
        assert page_text(tmp_path, page.document_id) == source
        return
    if mode.startswith("caret"):
        assert events.count("draft_requested") == 1
        if mode in ("caret_live", "caret_named", "caret_live_stale"):
            assert chat.calls.count(("writer",)) == 1
            assert "insert_at_caret" in chat.instructions
        if mode in ("caret_plan", "caret_collision"):
            assert service.snapshot_plan(plan_key).markdown == adventure
            assert "insert_at_caret" in chat.instructions
        if mode in ("caret_replace", "caret_followup", "caret_repeated", "caret", "caret_eof", "caret_lf", "caret_live", "caret_named", "caret_plan", "caret_collision"):
            assert events[-1] == "result", events
            expected = source + "Bird" if mode == "caret_eof" else "AlBirdpha. Private other paragraph."
            if mode == "caret_repeated":
                expected = "this page Private other paragraph."
            if mode in ("caret_replace", "caret_followup"):
                assert chat.calls.count(("writer",)) == 1
                expected = "Beta. Private other paragraph."
            assert page_text(tmp_path, page.document_id) == expected
            assert outcomes[0]["saved_document"]["document_id"] == page.document_id
            chat.undo(outcomes[0])
        else:
            assert events[-1] == "result" and len(outcomes) == 1
            assert not outcomes[0].get("saved_document")
        assert page_text(tmp_path, page.document_id) == ("Newer." if mode in ("caret_stale", "caret_live_stale", "caret_replace_stale") else source)
        return
    assert events[-1] == "result", (events, chat.calls)
    assert events.count("draft_requested") == int(mode not in ("stale", "unknown_title"))
    assert page_text(tmp_path, page.document_id) == ("Changed." if mode == "stale" else source)
    if mode in ("clarify", "source_race"):
        asked = outcomes[0]
        assert asked["user_question"]["mode"] == "edit_location", asked
        assert not asked.get("saved_document")
        chat.answer = "place"
        chat.edit.update(operation="section_end", section_id="section1", replacement="Alpha appears.")
        if mode == "source_race":
            patch = chat.edit
            def race():
                save_page(tmp_path, page.document_id, "Later source.")
                return patch
            chat.edit = race
        reply = chat.post("workspace", "End of Encounters", previous=asked)
        if mode == "source_race":
            assert not reply.get("saved_document")
            assert chat.read().markdown == target
            assert page_text(tmp_path, page.document_id) == "Later source."
            return
        assert reply["saved_document"]["document_id"] == chat.doc
        assert chat.input["selected_source"] == "Alpha."
        assert "Private other paragraph" not in str(chat.input)
        assert "Alpha appears." in chat.read().markdown
        chat.undo(reply)
        assert chat.read().markdown == target
        return
    if mode == "unknown_title":
        assert outcomes[0]["assistant_text"].startswith("Select the passage again")
        assert not outcomes[0].get("user_question")
        assert not outcomes[0].get("saved_document")
    if mode in ("adventure", "build_collision"):
        assert chat.input["selected_source"] == "Alpha."
        assert "Private other paragraph" not in str(chat.input)
        assert chat.calls.count(("writer",)) == 1
        if mode == "adventure":
            assert chat.read().markdown == target
            assert "Alpha appears." in service.snapshot_plan(plan_key).markdown
            assert outcomes[0]["saved_document"]["document_id"] == plan_key
        else:
            assert service.snapshot_plan(plan_key).markdown == adventure
            assert "Alpha appears." in chat.read().markdown
        chat.undo(outcomes[0])
        assert service.snapshot_plan(plan_key).markdown == adventure and chat.read().markdown == target
    elif mode == "selection":
        assert chat.input["selected_source"] == "Alpha."
        assert "Private other paragraph" not in str(chat.input)
        assert chat.read().markdown == target.replace("Fog.", "Fog.\n\nAlpha appears.")
    else:
        assert (("writer",) in chat.calls) == (mode == "clarify")
        assert chat.read().markdown == target


def test_edit_location_repeated_paragraph_and_stale_page(chat):
    chat.save("First dusk.\n\nFirst dusk.")
    chat.vote = "edit_document"
    chat.edit = dict(target="named", title="Mirathorn", operation="replace",
                     first_id=5, last_id=5, replacement="dawn")
    saved = chat.post("build", "Replace the second dusk with dawn in Mirathorn.")
    location = chat.location(saved)
    assert (location["start_line"], location["end_line"]) == (3, 3)
    assert location["content_sha256"] == chat.read().content_sha256
    chat.save("Author note.\n\nFirst dusk.\n\nFirst dawn.")
    chat.location(saved, 409)


@pytest.mark.parametrize("updated", ["A", "A\n\nB\n\nB"])
def test_edit_location_no_false_final_line(chat, updated):
    chat.save("A\n\nB")
    chat.vote = "edit_document"
    chat.edit = dict(target="named", title="Mirathorn", operation="rewrite",
                     first_id=None, last_id=None, replacement=updated)
    saved = chat.post("build", "Rewrite the saved body of Mirathorn.")
    assert saved["saved_document"] and chat.read().markdown == updated
    chat.location(saved, 409)


@pytest.mark.parametrize("mode", ["buttons", "chat", "tampered", "stale", "named", "collision", "competing", "discussion"])
def test_scene_document_journal(chat, monkeypatch, mode):
    """Control the resolved argument handoff, exercise the real turn and journal."""
    from application_state.agent_conversation import scene_document as cards, document_journal as journal
    from application_state.agent_conversation.conversation_objective import actor_key
    from application_state.content import service, repository
    from application_state.unit_of_work import checked_unit_of_work
    from apps.live_control_server.services import conversation_document_edit as editor

    title = "Firelight" if mode == "named" else "Mirathorn"
    plan = service.create_world_plan(title=title, world_id=WORLD)
    key = plan.work_object_id
    start = ("<!-- dmb-playable-element:v2 kind=beat id=beat:coast beat_kind=spine -->\n## Coast\n\n"
             "<!-- dmb-playable-element:v2 kind=scene id=scene:gate -->\n### Gate\n\nA closed gate.")
    service.commit_plan(str(key), start, expected_world_id=WORLD, expected_revision=plan.object_revision)

    async def prepare(adapter, turn, *args):
        observed = adapter.request._admission.observed_reply_id
        actor = actor_key(adapter.native_principal.subject)
        move = turn.user_text.startswith("Move")
        selector = "previous" if move else "named"
        edit = cards.Move("scene:gate") if move else cards.Insert("beat:coast", "Bird", "A seabird calls.")
        with checked_unit_of_work() as conn:
            target = cards.PlanVersion.locked(conn, WORLD, key)
            working = repository.get_working_copy_revision(conn, key)
            _, body = cards.resolve(conn, turn, actor, observed, selector, target, edit)
        if mode == "tampered":
            body += "extra"
        if mode == "stale":
            service.autosave_plan(str(key), "Local draft", expected_world_id=WORLD,
                                  expected_revision=target.object_revision)
        return journal.answer(target.title), (target, working, body, None, selector, observed, None, None, edit)

    monkeypatch.setattr(editor, "_prepare", prepare)
    chat.vote = "edit_document"
    saved = chat.post("build", f"Add a card in {title} adventure.")
    assert chat.read().markdown == OLD
    def read():
        return service.snapshot_plan(str(key)).markdown
    if mode in ("tampered", "stale"):
        assert "saved_document" not in saved
        assert read() == ("Local draft" if mode == "stale" else start)
        return
    link = saved["saved_document"]
    inserted = read()
    assert inserted.startswith(start) and link["plan_scene_id"] in inserted
    if mode in ("named", "collision", "competing", "discussion"):
        service.create_world_plan(title="Tower", world_id=WORLD)
        prior = chat.discuss(saved, "What could happen in Tower?") if mode == "discussion" else saved
        chat.vote = "undo_document"
        named = mode in ("named", "collision")
        chat.reversal = dict(target="named", title=title) if named else dict(target="previous", title=None)
        prompt = f"Undo the edit to {title}." if named else ("Undo that in Tower." if mode == "competing" else "Undo that.")
        result = chat.post("workspace", prompt, previous=prior)
        assert bool(result.get("document_reversal")) == (mode == "named")
        assert read() == (start if mode == "named" else inserted)
        return
    moved = chat.post("workspace", "Move that before Gate.", previous=saved)
    assert moved["saved_document"]["plan_scene_id"] == link["plan_scene_id"]
    assert read().index("A seabird calls.") < read().index("A closed gate.")
    assert chat.post(repeat=True)["saved_document"] == moved["saved_document"]
    history = library.read_active_messages(WORLD)["messages"]
    assert [row["saved_document"] for row in history] == [link, moved["saved_document"]]
    if mode == "buttons":
        assert chat.undo(moved) == chat.undo(moved)
        assert read() == inserted
        chat.undo(saved)
    else:
        chat.vote = "undo_document"
        chat.reversal = dict(target="previous", title=None)
        undone = chat.post("play", "Undo that.", previous=moved)
        assert undone["document_reversal"]["original"] == moved["turn_id"]
        assert read() == inserted
        again = chat.post("workspace", "Undo the insertion too.", previous=undone)
        assert again["document_reversal"]["original"] == saved["turn_id"]
    assert read() == start and chat.read().markdown == OLD
    assert all(row["saved_document"]["change"]["undo"] for row in library.read_active_messages(WORLD)["messages"][:2])


@pytest.mark.parametrize("title", ["Mirathorn", "Harbor Prep"])
def test_adventure_card_writer(chat, title):
    from application_state.content import service
    plan = service.create_world_plan(title=title, world_id=WORLD)
    key = str(plan.work_object_id)
    start = ("<!-- dmb-playable-element:v2 kind=beat id=beat:coast beat_kind=spine -->\n## Coast\n\n"
             "<!-- dmb-playable-element:v2 kind=scene id=scene:gate -->\n### Gate\n\nA closed gate.")
    service.commit_plan(key, start, expected_world_id=WORLD, expected_revision=plan.object_revision)
    chat.vote = "edit_document"
    chat.edit = dict(destination="adventure", position="card1", card_title="Bird", target="named",
                     title=title, operation="insert_card", first_id=None, last_id=None, replacement="A gull calls.")
    saved = chat.post("build", f"Add a bird encounter card to the end of Coast in the {title} Adventure.")
    assert saved.get("saved_document"), saved["assistant_text"]
    assert "scene:gate" not in str(chat.input) and key not in str(chat.input)
    inserted = service.snapshot_plan(key).markdown
    assert inserted.startswith(start) and "A gull calls." in inserted
    chat.edit.update(operation="move_card_before", position="card2", target="previous", card_title="", replacement="")
    moved = chat.post("workspace", "Move that above the first encounter.", previous=saved)
    assert "move_card_before" in chat.operations and "move_card_before" in chat.instructions
    assert moved.get("saved_document"), moved["assistant_text"]
    assert chat.input["adventure"]["previous_card"] == "card3"
    assert chat.exported_document(saved) == saved["saved_document"]
    assert chat.exported_document(moved) == moved["saved_document"]
    current = service.snapshot_plan(key).markdown
    assert current.index("A gull calls.") < current.index("### Gate")
    chat.undo(moved)
    assert service.snapshot_plan(key).markdown == inserted
    assert chat.exported_document(moved)["change"]["undo"]
    assert chat.exported_document(saved) == saved["saved_document"]
    chat.undo(saved)
    assert service.snapshot_plan(key).markdown == start and chat.read().markdown == OLD



def test_named_adventure_after_build_save(chat):
    from application_state.content import service
    plan = service.create_world_plan(title="Harbor", world_id=WORLD)
    key = str(plan.work_object_id)
    service.commit_plan(key, "<!-- dmb-playable-element:v2 kind=beat id=beat:bay beat_kind=spine -->\n## Bay",
                        expected_world_id=WORLD, expected_revision=plan.object_revision)
    chat.vote = "edit_document"
    chat.edit = dict(target="named", title="Mirathorn", operation="replace", original="dusk", replacement="dawn")
    first = chat.post("plan", "Replace dusk with dawn in Mirathorn.")
    assert first["saved_document"]["document_id"] == str(chat.doc)
    before = chat.read()
    chat.edit = dict(destination="adventure", position="card1", card_title="Fog", target="named",
                     title="Harbor", operation="insert_card", first_id=None, last_id=None, replacement="Mist rolls in.")
    saved = chat.post("workspace", "Add a Fog card at the end of Bay in the Harbor adventure.", previous=first)
    assert saved["saved_document"]["document_id"] == key and chat.read() == before
    assert "document" not in chat.input


def test_build_edit_with_composed_adventure(chat):
    from application_state.content import service
    from tests.application_state.test_authored_pages_postgres import _presentation, PLAN_PRESENTATION_MARKDOWN
    plan = service.create_world_plan(title="Mirathorn", world_id=WORLD)
    key = str(plan.work_object_id)
    service.commit_plan(key, PLAN_PRESENTATION_MARKDOWN, page_presentation=_presentation(PLAN_PRESENTATION_MARKDOWN),
                        expected_world_id=WORLD, expected_revision=plan.object_revision)
    before = service.snapshot_plan(key)
    chat.vote = "edit_document"
    chat.edit = dict(destination="build", position="", card_title="", target="named", title="Mirathorn",
                     operation="replace", original="dusk", replacement="dawn")
    saved = chat.post("workspace", "Replace dusk with dawn on the Mirathorn Build page.")
    assert saved["saved_document"]["document_id"] == str(chat.doc)
    assert service.snapshot_plan(key) == before and chat.input["adventure"]["cards"] == {}


@pytest.mark.parametrize("mode", ["explicit", "topic", "cancel", "ambiguous", "stale", "during_write"])
def test_location_answer(chat, mode):
    source = "## Coast\n\n### Encounters\n\nFog.\n\n## Inland\n\n### Encounters\n\nRock."
    chat.save(source)
    chat.vote = "edit_document"
    chat.edit = dict(target="named", title="Mirathorn", operation="clarify", section_name="Encounters", section_id=None,
                     first_id=None, last_id=None, replacement="")
    original = "Add Rain at the end of Encounters in Mirathorn."
    asked = chat.post("build", original)
    assert asked["user_question"]["mode"] == "edit_location"
    assert "Coast › Encounters or Inland › Encounters" in asked["user_question"]["prompt"]
    assert library.read_active_messages(WORLD)["messages"][-1]["user_question"] == asked["user_question"]
    chat.calls.clear()
    if mode == "topic":
        chat.answer = "new"
        chat.discuss(asked)
    elif mode == "cancel":
        cancelled = chat.post("workspace", "Cancel request", previous=asked, answer=dict(action="cancel"))
        assert not cancelled.get("saved_document") and not chat.calls
    else:
        chat.answer = "unresolved" if mode == "ambiguous" else "place"
        patch = dict(chat.edit, section_name=None, operation="section_end", section_id="section2", replacement="Rain.")
        def write():
            if mode == "during_write":
                chat.save("Other edit.")
            return patch
        chat.edit = write
        if mode == "stale":
            chat.save("Other edit.")
        result = chat.post("workspace", "Under Coast" if mode != "ambiguous" else "Maybe",
                           previous=asked, answer=dict(action="text"))
        if mode == "explicit":
            assert result.get("saved_document"), result["assistant_text"]
            assert chat.input["pending_edit"] == original
            assert chat.read().markdown == source.replace("Fog.", "Fog.\n\nRain.")
            chat.undo(result)
        else:
            assert not result.get("saved_document")
            assert bool(result.get("user_question")) == (mode == "ambiguous")
            assert (("writer",) in chat.calls) == (mode == "during_write")
    assert chat.read().markdown == ("Other edit." if mode in ("stale", "during_write") else source)


def test_location_answer_cannot_convert_quoted_content_into_a_destination(chat):
    source = "## Encounters\n\nFog."
    chat.save(source)
    chat.vote = "edit_document"
    chat.edit = dict(target="named", title="Mirathorn", operation="clarify", section_id=None,
                     first_id=None, last_id=None, replacement="")
    asked = chat.post("build", "Add the exact text ‘See Mirathorn.’ to the prep document.")
    assert asked["user_question"]["mode"] == "edit_location"
    chat.answer = "place"
    chat.edit.update(operation="section_end", section_id="section1", replacement="See Mirathorn.")
    result = chat.post("workspace", "End of Encounters", previous=asked)
    assert not result.get("saved_document")
    assert chat.read().markdown == source


@pytest.mark.parametrize("mode", ["direct", "follow", "duplicate", "escape", "root", "plain"])
def test_create_peer(chat, mode):
    source = "## Outline\n\n### Start\n\nFog.\n\n## Notes\n\nKeep."
    if mode == "root":
        source = "# Prep\n\n" + source
    if mode == "plain":
        source = "Keep."
    if mode == "duplicate":
        source += "\n\n## Encounters\n\nRain."
    chat.save(source)
    chat.vote = "edit_document"
    chat.edit = dict(target="named", title="Mirathorn", operation="create_section",
                     section_name="Encounters", section_id=None, first_id=None, last_id=None,
                     replacement="## Escape" if mode == "escape" else "### Storm\n\nThunder.")
    if mode == "follow":
        patch = chat.edit
        chat.edit = dict(patch, operation="clarify", replacement="")
        asked = chat.post("build", "Add Storm to Encounters in Mirathorn.")
        assert "no “Encounters” section" in asked["user_question"]["prompt"]
        chat.edit = patch
        chat.answer = "place"
        reply = chat.post("workspace", "Create it at page end", previous=asked)
    else:
        reply = chat.post("workspace", "Create Encounters at the end of Mirathorn and add Storm.")
    if mode in ("duplicate", "escape"):
        assert not reply.get("saved_document")
    else:
        assert reply.get("saved_document"), reply["assistant_text"]
        assert chat.read().markdown == source + "\n\n## Encounters\n\n### Storm\n\nThunder."
        chat.undo(reply)
    assert chat.read().markdown == source


def test_create_peer_normalized_heading_question():
    from apps.live_control_server.services.conversation_document_edit import DocumentOutline, _location_prompt
    text = "## Coast\n\n### Major  Beats\n\n## Plains\n\n### Major\tBeats"
    outline = DocumentOutline.capture(uuid4(), 1, text)
    prompt = _location_prompt("Prep", outline, "major beats", markdown=text, instruction="In Major Beats")
    assert "Coast" in prompt and "Plains" in prompt and "create" not in prompt


@pytest.mark.parametrize("mode", ["heading", "paragraph", "unrelated", "same_parent", "substring", "preamble"])
def test_location_answer_without_model_label(chat, mode):
    source = "## Coast\n\nFog.\n\n## Inland\n\nFog."
    message = "Insert a clue after “Fog.” in Mirathorn."
    if mode == "heading":
        source = source.replace("Fog.", "### Encounters\n\nFog.")
        message = "Add a clue to Encounters in Mirathorn."
    if mode == "unrelated":
        message = "Add a clue to Mirathorn."
    if mode == "substring":
        source = source.replace("Fog.", "### Act")
        message = "Add a clue to Actors in Mirathorn."
    if mode == "preamble":
        source = "Fog.\n\n" + source
    if mode == "same_parent":
        source = "## Coast\n\nFog.\n\nFog."
    chat.save(source)
    chat.vote = "edit_document"
    chat.edit = dict(target="named", title="Mirathorn", operation="clarify", section_name=None,
                     section_id=None, first_id=None, last_id=None, replacement="")
    result = chat.post("build", message)
    prompt = result["user_question"]["prompt"]
    if mode == "heading":
        assert "Coast › Encounters or Inland › Encounters" in prompt
    elif mode == "paragraph":
        assert "Coast or Inland" in prompt
    else:
        assert "Name the parent heading" in prompt
    assert not result.get("saved_document") and chat.read().markdown == source


def test_section_boundary_list_receipt(chat):
    source = "## Coast\n\n### First\n\n- Gull\n- Tide\n\n## Notes\n\nKeep."
    chat.save(source)
    chat.vote = "edit_document"
    chat.edit = dict(target="named", title="Mirathorn", operation="section_end", section_id="section2",
                     first_id=None, last_id=None, replacement="\n- **Clue**")
    saved = chat.post("build", "Add a clue at the end of First in Mirathorn.")
    assert saved.get("saved_document"), saved["assistant_text"]
    inserted = source.replace("## Notes", "- **Clue**\n\n## Notes")
    assert chat.read().markdown == inserted
    location = chat.location(saved)
    assert (location["start_line"], location["end_line"]) == (8, 8)
    chat.edit.update(target="previous", operation="move_previous_before", section_id="section2", replacement="")
    moved = chat.post("workspace", "Move that above First.", previous=saved)
    assert moved.get("saved_document"), moved["assistant_text"]
    assert chat.read().markdown == source.replace("### First", "- **Clue**\n\n### First")
    chat.undo(moved)
    assert chat.read().markdown == inserted
    chat.undo(saved)
    assert chat.read().markdown == source


@pytest.mark.parametrize("mode", ["before", "after", "follow", "stale", "unknown", "mixed", "heading"])
def test_paragraph_destination(chat, mode):
    prefix = "## Côte\nFog here.\n\n## Inland\n\n"
    suffix = "1. Keep\n2. Stay"
    paragraph = "Fog here.\n\n"
    source = prefix + paragraph + suffix
    chat.save(source)
    chat.vote = "edit_document"
    side = "before" if mode == "before" else "after"
    instruction = f"Insert a clue {side} ‘Fog here.’ in Mirathorn"
    patch = dict(target="named", title="Mirathorn", operation=side, paragraph_id="paragraph2",
                 section_id=None, section_name=None, first_id=None, last_id=None, replacement="Clue.")
    asked = None
    if mode in ("follow", "stale"):
        chat.edit = dict(patch, operation="clarify", paragraph_id=None, replacement="")
        asked = chat.post("build", instruction)
        assert "Côte or Inland" in asked["user_question"]["prompt"]
        assert chat.read().markdown == source
        chat.answer = "place"
        if mode == "stale":
            chat.save("Different.")
    if mode == "unknown":
        patch.update(paragraph_id="paragraph3")
    if mode == "mixed":
        patch.update(section_id="section2")
    if mode == "heading":
        patch.update(replacement="## Hijacked")
    chat.edit = patch
    saved = chat.post("workspace", "Under Inland" if asked else instruction + " under Inland.", previous=asked)
    if mode in ("unknown", "mixed", "stale", "heading"):
        assert not saved.get("saved_document")
        assert chat.read().markdown == ("Different." if mode == "stale" else source)
        return
    assert chat.input["document"]["paragraphs"] == {
        "paragraph1": dict(text="Fog here.", heading_path=["Côte"]),
        "paragraph2": dict(text="Fog here.", heading_path=["Inland"])}
    assert saved.get("saved_document"), saved["assistant_text"]
    clue = "Clue.\n\n"
    assert chat.read().markdown == prefix + (clue + paragraph if side == "before" else paragraph + clue) + suffix
    line = 6 if side == "before" else 8
    assert chat.location(saved)["start_line"] == line
    chat.undo(saved)
    assert chat.read().markdown == source


@pytest.mark.parametrize("mode", ["title", "title_follow", "same_section", "same_path"])
def test_paragraph_destination_requires_independent_proof(chat, mode):
    title = mode.startswith("title")
    text = "See Mirathorn." if title else "Fog."
    second = {"same_section": "", "same_path": "## COAST\n\n"}.get(mode, "## Inland\n\n")
    source = f"## Coast\n\n{text}\n\n{second}{text}"
    chat.save(source)
    chat.vote = "edit_document"
    patch = dict(target="named", title="Mirathorn", operation="after", paragraph_id="paragraph2",
                 section_id=None, first_id=None, last_id=None, replacement="Clue.")
    instruction = f"Insert a clue after ‘{text}’ in " + ("my prep." if title else "Mirathorn.")
    previous = None
    if mode == "title_follow":
        chat.edit = dict(patch, operation="clarify", paragraph_id=None, replacement="")
        previous = chat.post("build", instruction)
        assert previous["user_question"]["mode"] == "edit_location"
        chat.answer = "place"
    chat.edit = patch
    reply = chat.post("workspace", "Under Inland" if previous else instruction, previous=previous)
    assert "paragraph2" in chat.input["document"]["paragraphs"]
    assert not reply.get("saved_document") and chat.read().markdown == source


@pytest.mark.parametrize("mode", ["same_title", "stale", "wrong_card", "repeat_title", "move_after_rename"])
def test_adventure_card_writer_existing_fields(chat, mode):
    from application_state.content import service
    plan = service.create_world_plan(title="Mirathorn", world_id=WORLD)
    key = str(plan.work_object_id)
    start = ("<!-- dmb-playable-element:v2 kind=beat id=beat:coast beat_kind=spine -->\n## Coast\n\n"
             "<!-- dmb-playable-element:v2 kind=scene id=scene:gate -->\n### Gate\n\nA closed gate.\n\n"
             "<!-- dmb-playable-element:v2 kind=scene id=scene:bay -->\n### Bay\n\nA closed gate.")
    service.commit_plan(key, start, expected_world_id=WORLD, expected_revision=plan.object_revision)
    chat.vote = "edit_document"
    chat.edit = dict(destination="adventure", position="card2", card_title="Arch", target="named",
                     title="Mirathorn", operation="rename_card", first_id=None, last_id=None, replacement="")
    if mode == "repeat_title":
        chat.edit["card_title"] = "Mirathorn"
    saved = chat.post("build", f"In Mirathorn Adventure rename Gate under Coast to ‘{chat.edit['card_title']}’.")
    assert saved["saved_document"]["plan_scene_id"] == "scene:gate"
    first = start.replace("### Gate", "### " + chat.edit["card_title"])
    if mode == "move_after_rename":
        chat.edit.update(target="previous", operation="move_card_before", position="card3", card_title="")
        refused = chat.post("workspace", "Move that before Bay.", previous=saved)
        assert not refused.get("saved_document")
        assert "move_card_before" not in chat.operations and "move_card_before" not in chat.instructions
        assert "replace_card_body" in chat.operations
        assert service.snapshot_plan(key).markdown == first
        return
    assert service.snapshot_plan(key).markdown == first
    chat.edit.update(target="previous", operation="replace_card_body", card_title="", replacement="A gull calls.")
    if mode == "stale":
        first += " Peer edit."
        service.commit_plan(key, first, expected_world_id=WORLD,
                            expected_revision=service.snapshot_plan(key).work_object.object_revision)
    if mode == "wrong_card":
        chat.edit["position"] = "card3"
    edited = chat.post("workspace", "Replace just its body with A gull calls.", previous=saved)
    assert chat.read().markdown == OLD
    if mode in ("stale", "wrong_card"):
        assert not edited.get("saved_document")
        assert service.snapshot_plan(key).markdown == first
        return
    assert edited["saved_document"]["plan_scene_id"] == "scene:gate"
    assert service.snapshot_plan(key).markdown == first.replace("A closed gate.", "A gull calls.", 1)
    assert chat.exported_document(edited) == edited["saved_document"]
    chat.undo(edited)
    assert service.snapshot_plan(key).markdown == first
    chat.undo(saved)
    assert service.snapshot_plan(key).markdown == start


@pytest.mark.parametrize("mode", ["duplicate_path", "title", "body", "substring"])
def test_adventure_card_writer_ambiguous(chat, mode):
    from application_state.content import service
    plan = service.create_world_plan(title="Harbor Prep", world_id=WORLD)
    key = str(plan.work_object_id)
    start = ("<!-- dmb-playable-element:v2 kind=beat id=beat:coast beat_kind=spine -->\n## Coast\n\n"
             "<!-- dmb-playable-element:v2 kind=scene id=scene:gate -->\n### Gate\n\nA closed gate.")
    if mode == "substring":
        start = start.replace("### Gate", "### Harbor Preppers Gate")
    if mode == "duplicate_path":
        start += "\n\n" + start.replace("beat:coast", "beat:bay").replace("scene:gate", "scene:arch")
    service.commit_plan(key, start, expected_world_id=WORLD, expected_revision=plan.object_revision)
    before = service.snapshot_plan(key)
    chat.vote = "edit_document"
    chat.edit = dict(destination="adventure", position="card2", target="named", title="Harbor Prep",
                     operation="rename_card", first_id=None, last_id=None, replacement="", card_title="Arch")
    question = "Rename Gate under Coast in the Harbor Prep adventure to Arch."
    if mode == "substring":
        chat.edit.update(card_title="Harbor Prep")
        question = "Rename Harbor Preppers Gate to ‘Harbor Prep’."
    if mode == "title":
        chat.edit.update(card_title="Return to Harbor Prep")
        question = "Rename Gate to ‘Return to Harbor Prep’."
    if mode == "body":
        chat.edit.update(card_title="", operation="replace_card_body", replacement="Return to Harbor Prep")
        question = "Replace Gate’s body with ‘Return to Harbor Prep’."
    reply = chat.post("workspace", question)
    assert not reply.get("saved_document")
    assert service.snapshot_plan(key) == before and chat.read().markdown == OLD


@pytest.mark.parametrize("manual", [None, "fresh", "stale"])
def test_draft_edit_journey(chat, manual):
    from evals.buddy_benchmark.build_targeting import DRAFT_REQUESTS
    service = AgentConversationService()
    chat.vote = "editable_chat_drafts"
    previous = chat.discuss(None, "Give me two editable drafts.")
    scope = dict(world_id=WORLD, conversation_id=UUID(previous["conversation_id"]),
                 turn_id=UUID(previous["turn_id"]), draft_number=2)
    original = "## Encounters\n\n### Gate\n\nA bell."
    service.edit_conversation_draft(**scope, expected_revision=2, markdown=original)
    chat.vote = "edit_document"
    chat.destination = "answer1_draft2"
    paragraph = "The water drains. Who goes down first?"
    def placement():
        doc = chat.input["document"]
        section, gate = doc["sections"]
        moving = "previous_insertion" in doc
        return dict(title="Draft 2", target="previous" if moving else "named",
                    operation="move_previous_before" if moving else "section_end",
                    first_id=None, last_id=None, section_name=None, section_id=gate if moving else section,
                    replacement="" if moving else paragraph)
    chat.edit = placement
    first = chat.post("build", DRAFT_REQUESTS[0], previous=previous)
    assert "numbered chat draft" in chat.menu["edit_document"]
    assert first["saved_document"]["producer_turn_id"] == previous["turn_id"]
    assert chat.input["document"]["markdown"] == original
    inserted = original + "\n\n" + paragraph
    assert service.open_conversation_draft(**scope)["markdown"] == inserted
    chat.destination = "previous_edit"
    if manual:
        service.edit_conversation_draft(**scope, expected_revision=4, markdown=OLD)
        if manual == "fresh":
            chat.destination = "answer1_draft2"
            chat.edit = dict(target="named", title="Draft 2", operation="replace", original="dusk", replacement="dawn")
            fresh = chat.post("workspace", "Replace dusk with dawn in draft 2.", previous=first)
            assert fresh["saved_document"]["revision"] == 6
            assert service.open_conversation_draft(**scope)["markdown"] == NEW
        else:
            stale = chat.post("workspace", DRAFT_REQUESTS[1], previous=first)
            assert not stale.get("saved_document")
            assert service.open_conversation_draft(**scope)["markdown"] == OLD
        assert chat.read().markdown == OLD
        return
    second = chat.post("workspace", DRAFT_REQUESTS[1], previous=first)
    assert chat.offered[chat.destination]["previous_edit"]
    assert second["saved_document"]["revision"] == 5
    assert chat.exported_document(second) == second["saved_document"]
    assert service.open_conversation_draft(**scope)["markdown"] == "## Encounters\n\n"+paragraph+"\n\n### Gate\n\nA bell."
    chat.undo(second)
    assert service.open_conversation_draft(**scope)["markdown"] == inserted
    chat.undo(first)
    assert service.open_conversation_draft(**scope)["markdown"] == original
    assert chat.read().markdown == OLD


@pytest.mark.parametrize("choice", ["unclear", "document", "answer1_draft2"])
def test_draft_edit_distinct_sets(chat, choice):
    service = AgentConversationService()
    chat.vote = "editable_chat_drafts"
    first = chat.discuss(None, "Give me two editable drafts.")
    latest = chat.discuss(first, "Give me another two drafts.")
    def read(turn):
        return service.open_conversation_draft(world_id=WORLD, conversation_id=UUID(turn["conversation_id"]),
                                               turn_id=UUID(turn["turn_id"]), draft_number=2)["markdown"]
    service.edit_conversation_draft(world_id=WORLD, conversation_id=UUID(first["conversation_id"]),
                                    turn_id=UUID(first["turn_id"]), draft_number=2, expected_revision=2, markdown=OLD)
    sibling = read(latest)
    chat.vote = "edit_document"
    chat.destination = choice
    title = "Draft 2" if choice == "answer1_draft2" else "Mirathorn"
    chat.edit = dict(target="named", title=title, operation="replace", original="dusk", replacement="dawn")
    question = {"unclear": "Change draft 3.", "document": "Replace dusk with dawn in Mirathorn.",
                "answer1_draft2": "In the first set of drafts, replace dusk with dawn in draft 2."}
    result = chat.post("workspace", question[choice], previous=latest)
    assert set(chat.offered) == {f"answer{i}_draft{j}" for i in (1, 2) for j in (1, 2)}
    assert bool(result.get("saved_document")) == (choice != "unclear"), result["assistant_text"]
    assert read(first) == (NEW if choice == "answer1_draft2" else OLD)
    assert read(latest) == sibling
    assert chat.read().markdown == (NEW if choice == "document" else OLD)


@pytest.mark.parametrize("field", ["scene_note", "closing_reflections"])
@pytest.mark.parametrize("mode", ["edit", "stale", "page", "competing"])
def test_play_field_edit(chat, field, mode):
    from application_state.content import service
    from application_state.play.authored_field import PlayField, replace_field
    from application_state.play.service import create_world_play_run
    from application_state.play.session_review import commit_review, ReviewCommand
    from application_state.unit_of_work import unit_of_work
    from tests.application_state.session_encounter_helpers import session_request
    from tests.application_state.play_runtime_helpers import V2_SOURCE_MARKDOWN
    from evals.buddy_benchmark.play_targeting import REQUESTS, NOTE, CORRECTION

    scene = field == "scene_note"
    plan = service.create_world_plan(title="Harbor Prep", world_id=WORLD)
    key = str(plan.work_object_id)
    plan, rev = service.commit_plan(key, V2_SOURCE_MARKDOWN.replace("The Gate", "Immediate aftermath"),
        expected_world_id=WORLD, expected_revision=plan.object_revision)
    run = uuid4()
    request = session_request(world_id=WORLD, playable_artifact_id=plan.work_object_id,
        expected_playable_revision=rev.revision_n, expected_playable_content_sha256=rev.content_sha256)
    create_world_play_run(world_id=WORLD, run_id=run, request=request)
    address = PlayField(world_id=WORLD, run_id=run, field=field, scene_id="scene:gate" if scene else None)
    original = NOTE+" Earlier."
    if scene:
        with unit_of_work() as conn:
            replace_field(conn, address.read(conn)[0], text=original, command_id=uuid4())
    else:
        commit_review(world_id=WORLD, run_id=str(run), command_id=str(uuid4()), request=ReviewCommand(
            action="end", expected_revision=0, expected_run_revision=1,
            expected_content_sha256=rev.content_sha256, final_thoughts=original))

    def current():
        with unit_of_work() as conn:
            return address.read(conn)

    before = current()
    chat.play_origin = dict(work=dict(kind="run", object_id=str(run), expected_revision=before[0].run_revision,
        play_content_basis=dict(edition_revision=0, content_sha256=before[0].content_sha256)),
        play_target=dict(beat_id="beat:arrival", scene_id="scene:gate"),
        play_field=dict(field=field, review_revision=before[0].review_revision + (mode=="stale")))
    chat.vote = "edit_document"
    chat.destination = "current_play"
    title = "Scene notes" if scene else "Closing reflections"
    chat.edit = dict(title=title, target="named", operation="append", replacement=NOTE, first_id=None, last_id=None)
    if mode == "page":
        chat.destination = "document"
        chat.edit = dict(title="Mirathorn", target="named", operation="replace", original="dusk", replacement="dawn")
        chat.post("play", "Replace dusk with dawn in Mirathorn.")
        assert chat.read().markdown == NEW and current() == before
        return
    previous = None
    if mode == "competing":
        chat.vote = "editable_chat_drafts"
        previous = chat.discuss(None, "Give me two editable drafts.")
        chat.vote = "edit_document"
        scope = dict(world_id=WORLD, conversation_id=UUID(previous["conversation_id"]),
                     turn_id=UUID(previous["turn_id"]), draft_number=2)
        drafts = AgentConversationService()
        untouched = drafts.open_conversation_draft(**scope)
    first = chat.post("play", REQUESTS[field][0], previous=previous)
    assert "saved scene notes or closing reflections" in chat.menu["edit_document"]
    assert chat.offered == {"current_play":field}
    if mode == "stale":
        assert not first.get("saved_document") and current() == before and "document" not in chat.input
        return
    assert chat.input["document"]["current_scene_title"] == ("Immediate aftermath" if scene else None)
    assert first["saved_document"]["field"] == field
    assert chat.exported_document(first) == first["saved_document"]
    assert current()[1] == original+"\n"+NOTE
    chat.destination = "previous_play"
    def correct():
        anchors = chat.input["document"]["anchors"]
        first = max(int(i) for i, word in anchors.items() if word == "Ask")
        return dict(title=title, target="previous", operation="replace", replacement=CORRECTION,
                    first_id=first, last_id=len(anchors))
    chat.edit = correct
    if mode == "competing":
        other = uuid4()
        create_world_play_run(world_id=WORLD, run_id=other, request=request)
        if not scene:
            commit_review(world_id=WORLD, run_id=str(other), command_id=str(uuid4()), request=ReviewCommand(
                action="end", expected_revision=0, expected_run_revision=1,
                expected_content_sha256=rev.content_sha256, final_thoughts="Other session"))
        sibling = address.model_copy(update={"run_id":other})
        with unit_of_work() as conn:
            protected = sibling.read(conn)
        chat.play_origin["work"].update(object_id=str(other), expected_revision=1)
    second = chat.post("play" if mode=="competing" else "workspace", REQUESTS[field][1], previous=first)
    if mode == "competing":
        assert chat.offered == {"current_play":field, "previous_play":field}
        assert chat.draft_choices == {"answer1_draft1", "answer1_draft2"}
        assert drafts.open_conversation_draft(**scope) == untouched
        with unit_of_work() as conn:
            assert sibling.read(conn) == protected
    else:
        assert chat.offered == {"previous_play":field}
    assert "saved scene notes or closing reflections" in chat.menu["edit_document"]
    assert current()[1] == original+"\n"+CORRECTION
    assert chat.post(repeat=True)["saved_document"] == second["saved_document"]
    chat.undo(second)
    assert current()[1] == original+"\n"+NOTE
    chat.undo(first)
    assert current()[1] == original and chat.read().markdown == OLD


@pytest.mark.parametrize("manual", [False, True])
@pytest.mark.parametrize("mode", ["edit", "alternate", "duplicate", "missing", "page", "competing_page", "duplicate_title", "row_prefix", "title_prefix", "row_prefix_history", "title_prefix_history"])
def test_combat_field_edit(chat, manual, mode):
    with_history = mode.endswith("_history")
    mode = mode.removesuffix("_history")
    from tests.test_live_combat_encounters import _prepared_note
    from application_state.unit_of_work import unit_of_work
    from evals.buddy_benchmark.combat_targeting import requests, NOTE, FIX

    _, field = _prepared_note(manual, WORLD, distinct=mode != "duplicate", title="O’Brien’s gate")
    _, other = _prepared_note(manual, WORLD, distinct=True, title="Harbor")
    def current(address=field):
        with unit_of_work() as conn:
            return address.read(conn)

    protected = current(other)
    before = current()
    chat.vote = "edit_document"
    if mode == "duplicate_title":
        _prepared_note(manual, WORLD, distinct=True, title="O’Brien’s gate")
    if mode in ("page", "competing_page"):
        chat.destination = dict(destination="document", encounter=None, participant=None)
        chat.edit = dict(title="Mirathorn", target="named", operation="replace", original="dusk", replacement="dawn")
        chat.post("workspace", "Replace dusk with dawn in Mirathorn." +
                  (" Leave Harbor alone." if mode == "competing_page" else ""))
        assert hasattr(chat, "combat_options") == (mode == "competing_page")
        assert chat.read().markdown == NEW and current() == before
        return
    name = "Guard" if mode == "duplicate" else "Guard 2"
    message, correction = requests("O’Brien’s gate", name)
    if mode == "alternate":
        message = f'Give Guard 2 one more line in their O’Brien’s gate participant notes. “{NOTE}”'
    if mode == "row_prefix":
        message = requests("O’Brien’s gate", "Guard 20")[0]
    if mode == "title_prefix":
        message = requests("O’Brien’s gatehouse", name)[0]
    chat.destination = dict(destination="combat_note", encounter="O’Brien’s gate",
                            participant="Guard 1" if mode == "missing" else name)
    chat.edit = dict(title="Participant notes", target="named", operation="append",
                     replacement=NOTE, first_id=None, last_id=None)
    previous = None
    if with_history:
        chat.vote = "discuss"
        previous = chat.discuss(None, "What could Guard 2 at O’Brien’s gate notice?")
        chat.vote = "edit_document"
    first = chat.post("workspace", message, previous=previous)
    assert "named prepared encounter" in chat.menu["edit_document"]
    if mode in ("duplicate", "missing", "duplicate_title", "row_prefix", "title_prefix"):
        assert not first.get("saved_document") and current() == before
        assert "document" not in chat.input
        return
    assert first["saved_document"]["participant_id"] == "west"
    assert chat.exported_document(first) == first["saved_document"]
    assert current()[1] == "west\n" + NOTE
    chat.destination = dict(destination="previous_combat", encounter=None, participant=None)
    def correct():
        anchors = chat.input["document"]["anchors"]
        start = next(int(i) for i, word in anchors.items() if word == "Ask")
        return dict(title="Participant notes", target="previous", operation="replace",
                    replacement=FIX, first_id=start, last_id=len(anchors))
    chat.edit = correct
    second = chat.post("workspace", correction, previous=first)
    assert "named prepared encounter" in chat.menu["edit_document"]
    assert chat.combat_options["previous_edit"] and current()[1] == "west\n" + FIX
    assert chat.post(repeat=True)["saved_document"] == second["saved_document"]
    chat.undo(second)
    assert current()[1] == "west\n" + NOTE
    chat.undo(first)
    assert current()[0].equivalent(before[0]) and current(other) == protected and chat.read().markdown == OLD


@pytest.mark.parametrize("draft", [False, True])
@pytest.mark.parametrize("mode", ["duplicate", "before", "after", "create_section"])
@pytest.mark.parametrize("prefix", ["\n", "---\ntitle: Côte\n---\n\n"])
def test_leading_gap_target_and_undo(chat, draft, mode, prefix):
    service = AgentConversationService()
    source = prefix + "Fog.\n\n" + ("Fog." if mode == "duplicate" else "## Notes\n\nFog.")
    previous = None
    if draft:
        chat.vote = "editable_chat_drafts"
        previous = chat.discuss(None, "Give me two editable drafts.")
        scope = dict(world_id=WORLD, conversation_id=UUID(previous["conversation_id"]),
                     turn_id=UUID(previous["turn_id"]), draft_number=2)
        service.edit_conversation_draft(**scope, expected_revision=2, markdown=source)
        chat.destination = "answer1_draft2"
        def read():
            assert chat.read().markdown == OLD
            return service.open_conversation_draft(**scope)["markdown"]
    else:
        chat.save(source)
        def read():
            return chat.read().markdown

    title = "Draft 2" if draft else "Mirathorn"
    chat.vote = "edit_document"
    creating = mode == "create_section"
    side = "after" if mode == "duplicate" else mode
    chat.edit = dict(target="named", title=title, operation=side, section_id=None,
                     section_name="Encounters" if creating else None,
                     first_id=None, last_id=None, replacement="Clue.")
    if creating:
        instruction = f"Add a new Encounters section to {title}."
    else:
        instruction = f"Insert a clue {side} the first ‘Fog.’ in {title}."
        chat.edit["paragraph_id"] = "paragraph1"
    saved = chat.post("workspace", instruction, previous=previous)
    if not creating:
        assert list(chat.input["document"]["paragraphs"]) == ["paragraph1", "paragraph2"]
    if mode == "duplicate":
        assert not saved.get("saved_document") and read() == source
        return
    assert saved.get("saved_document"), saved.get("assistant_text")
    if creating:
        assert read() == source + "\n\n## Encounters\n\nClue."
    else:
        addition = "Clue.\n\n"
        position = len(prefix) + (0 if mode == "before" else len("Fog.\n\n"))
        assert read() == source[:position] + addition + source[position:]
    chat.undo(saved)
    assert read() == source


def test_edit_front_matter_guard():
    from apps.live_control_server.services.conversation_document_edit import _unsafe_edit

    prefix = "---\ntitle: Côte\n---\n\n"
    original = prefix + "Fog."
    assert not _unsafe_edit(original, prefix + "Mist.")
    assert _unsafe_edit("Fog.", original)
    assert _unsafe_edit(original, "Fog.")
    assert _unsafe_edit(original, original.replace("Côte", "Lake"))
    assert _unsafe_edit(original, original.replace("---", "----"))
    assert _unsafe_edit(original, prefix + "Mist.\n\n---\n")
    assert _unsafe_edit(original, prefix + "<b>Mist.</b>")


@pytest.mark.parametrize("selector", ["previous", "named"])
def test_create_playable_adventure(chat, selector):
    from application_state.agent_conversation.document_receipt import PlanVersion, Version
    from application_state.unit_of_work import checked_unit_of_work
    from apps.live_control_server.services.plan_scene_location import outline
    from uuid import UUID

    chat.vote = "write_document"
    chat.creation = dict(mode="compose", title="Day Shift", kind="document", session=None, session_literal=None,
                        background_campaigns=[], campaign=None, markdown=OLD)
    first = chat.post("workspace", "Save the outline as Day Shift. " + OLD)
    doc = first["saved_document"]["document_id"]
    chat.creation.update(mode="from_outline", outline_title="Day Shift" if selector == "named" else None, title="On Duty", kind="adventure", markdown="")
    chat.scenes = dict(scenes=[dict(title=t, prose="Watch the crowd.") for t in ("Opening", "Choice", "Fight", "Ritual")])
    source = "Day Shift" if selector == "named" else "that outline"
    saved = chat.post("workspace", f"Turn {source} into a playable Adventure called On Duty.", previous=first)
    assert saved["assistant_text"] == "Created “On Duty”."
    assert chat.source_outline == dict(title="Day Shift", markdown=OLD)
    link = saved["saved_document"]
    assert link["document_id"] != doc
    with checked_unit_of_work() as conn:
        plan = PlanVersion.locked(conn, WORLD, UUID(link["document_id"]))
        cards = outline(plan.history(conn)[0].markdown)
    from application_state.agent_conversation import adventure_creation
    from application_state.errors import ApplicationStateConflictError
    from application_state.agent_conversation.document_journal import read_receipts
    with checked_unit_of_work() as conn:
        source = Version.locked(conn, WORLD, UUID(doc))
        assert adventure_creation.document_id(UUID(saved["turn_id"]), source) == plan.document_id
        with pytest.raises(ApplicationStateConflictError):
            with conn.transaction():
                conn.execute("""UPDATE agent.passage_receipt SET payload=jsonb_set(payload,
                    '{source,content_sha256}',to_jsonb(%s::text)) WHERE turn_id=%s AND NOT inverse""",
                    ("0" * 64, saved["turn_id"]))
                read_receipts(conn, WORLD, UUID(saved["conversation_id"]),
                              {UUID(saved["turn_id"]): saved["assistant_text"]})
    assert cards[1].identity == link["plan_scene_id"]
    assert [card.title for card in cards[1:]] == ["Opening", "Choice", "Fight", "Ritual"]
    assert chat.post(repeat=True)["saved_document"] == link
    assert library.read_active_messages(WORLD)["messages"][-1]["saved_document"] == link
    assert chat.undo(saved) == chat.undo(saved)
    with checked_unit_of_work() as conn:
        source = Version.locked(conn, WORLD, UUID(doc))
        assert str(source.work_revision_id) == first["saved_document"]["work_revision_id"]
        assert source.history(conn)[0].markdown == OLD


@pytest.mark.parametrize("case", ["missing", "changed", "marker", "empty"])
def test_reject_unbound_adventure(chat, monkeypatch, case):
    from apps.live_control_server.services import adventure_from_outline as creator
    from application_state.content import repository
    chat.vote = "write_document"
    chat.creation = dict(mode="from_outline", outline_title="Mirathorn", kind="adventure", title="On Duty", session=None,
                         session_literal=None, background_campaigns=[], campaign=None, markdown="")
    chat.scenes = dict(scenes=[] if case == "empty" else [dict(title="Watch", prose=(
        "<!-- dmb-playable-element:v2 kind=scene id=scene:extra -->" if case == "marker" else OLD))])
    original = creator.resolve_arguments

    async def changed(*args, **kwargs):
        result = await original(*args, **kwargs)
        chat.save(NEW)
        return result

    if case == "changed":
        monkeypatch.setattr(creator, "resolve_arguments", changed)
    source = "Absent" if case == "missing" else "Mirathorn"
    saved = chat.post("workspace", f"Create Adventure On Duty from {source}.")
    assert "saved_document" not in saved
    with pages.page_read_snapshot() as conn:
        assert not list(repository.list_world_plan_options(conn, world_id=WORLD))


@pytest.mark.parametrize("op", ["insert_card", "rename_card", "replace_card_body", "wrong", "duplicate", "named_wrong"])
def test_edit_just_created_adventure(chat, op):
    from application_state.content import service

    chat.vote = "write_document"
    chat.creation = dict(mode="from_outline", outline_title="Mirathorn", kind="adventure", title="On Duty", session=None,
                         session_literal=None, background_campaigns=[], campaign=None, markdown="")
    chat.scenes = dict(scenes=[dict(title=t, prose="Watch the crowd.") for t in ("Opening", "Ritual")])
    if op == "duplicate":
        chat.scenes["scenes"][0]["title"] = "Ritual"
    saved = chat.post("workspace", "Create Adventure On Duty from Mirathorn.")
    key = saved["saved_document"]["document_id"]
    before = service.snapshot_plan(key).markdown
    chat.vote = "edit_document"
    chat.edit = dict(destination="adventure", position="card1" if op == "insert_card" else "card3",
                     card_title="" if op == "replace_card_body" else "Lanterns", target="previous",
                     title="On Duty", operation=op, first_id=None, last_id=None,
                     replacement="" if op == "rename_card" else "The lanterns glow.")
    request = {"insert_card":"Add a Lanterns scene at the end of that Adventure.",
               "rename_card":"Rename Ritual to Lanterns in that Adventure.",
               "replace_card_body":"Replace Ritual in that Adventure with The lanterns glow."}
    if op in ("wrong", "duplicate", "named_wrong"):
        chat.edit.update(position="card2", operation="rename_card", replacement="")
        instruction = request["rename_card"]
        if op == "named_wrong":
            chat.edit.update(target="named")
            instruction = "Rename Ritual to Lanterns in On Duty."
        rejected = chat.post("build", instruction, previous=saved)
        assert "saved_document" not in rejected
        assert service.snapshot_plan(key).markdown == before
        return
    edited = chat.post("build", request[op], previous=saved)
    assert edited["saved_document"]["document_id"] == key
    after = service.snapshot_plan(key).markdown
    assert "lanterns" in after.lower() and after.split("### Opening")[1].startswith("\n\nWatch the crowd.")
    assert chat.undo(edited)
    assert service.snapshot_plan(key).markdown == before


@pytest.mark.parametrize("mode", ["supported", "ragged", "aligned"])
def test_outline_table_to_adventure(chat, mode):
    schedule = "| Time | Scene |\n|---|---|\n| 0–20 | Opening |\n| 20–180 | Ritual |"
    if mode == "ragged":
        schedule += "\n| missing |"
    if mode == "aligned":
        schedule = schedule.replace("---", ":---")
    chat.vote = "write_document"
    chat.creation = dict(mode="compose", title="River", kind="document", session=None, session_literal=None,
                         background_campaigns=[], campaign=None, markdown=schedule)
    first = chat.post(message="Save the outline as River with a schedule.")
    if mode != "supported":
        assert not first.get("saved_document")
        return
    doc = first["saved_document"]["document_id"]
    chat.vote = "edit_document"
    chat.edit = dict(target="previous", title="River", operation="append", original="", replacement=OLD)
    edited = chat.post("plan", "Add the courier to that outline.", previous=first)
    assert edited["saved_document"]["document_id"] == doc
    chat.vote = "write_document"
    chat.creation.update(mode="from_outline", title="On Duty", kind="adventure", markdown="")
    chat.scenes = dict(scenes=[dict(title="Ritual", prose=OLD)])
    result = chat.post("workspace", "Make that outline a playable Adventure.", previous=edited)
    assert result["saved_document"]["plan_scene_id"].startswith("scene:")
    assert chat.source_outline["markdown"].startswith(schedule)
    assert chat.source_outline["markdown"].endswith(OLD)


@pytest.mark.parametrize("source", [None, "Shift", "On Duty", "Unknown", "collision"])
def test_adventure_after_declined_outline_edit(chat, source):
    chat.vote = "write_document"
    chat.creation = dict(mode="compose", title="Shift", kind="document", session=None, session_literal=None,
                         background_campaigns=[], campaign=None, markdown=OLD)
    first = chat.post(message="Save my outline as Shift.")
    chat.vote = "edit_document"
    chat.edit = dict(target="previous", title="Shift", operation="clarify", original="", replacement="")
    declined = chat.post(message="Add a World connection to that document.", previous=first)
    assert "Which passage" in declined["assistant_text"]
    chat.vote = "write_document"
    if source == "collision":
        chat.add("On Duty", "Unrelated document")
    chat.creation.update(mode="from_outline", kind="adventure", title="On Duty",
                         outline_title=None if source == "collision" else source, markdown="")
    chat.scenes = dict(scenes=[dict(title="Gate", prose=OLD)])
    reply = chat.post(message="Turn the finished outline into a playable Adventure named On Duty.", previous=declined)
    if source in ("On Duty", "Unknown", "collision"):
        assert "saved_document" not in reply and not hasattr(chat, "source_outline")
    else:
        assert reply["saved_document"]["plan_scene_id"]
        assert chat.source_outline == dict(title="Shift", markdown=OLD)


@pytest.mark.parametrize("mode", ["outline", "ordinary_edit", "suggestion", "preview", "other_action",
                                  "incomplete", "proposal", "saved", "cited", "partial", "missing",
                                  "wrong_claim", "pending", "cited_edit", "unverified", "other_effect"])
def test_outline_after_grounded_build_discussion(monkeypatch, mode):
    from types import SimpleNamespace
    from application_state.agent_conversation import document_destination, repository, saved_outcome, types
    from application_state.agent_conversation.native_retrieval import NativeRetrievalSelectedV1
    from application_state.agent_conversation.surface_action_catalog import BUILD_EDIT_WITH_SOURCE

    opening = NativeRetrievalSelectedV1.model_construct(
        world_action=BUILD_EDIT_WITH_SOURCE if mode != "other_action" else "edit_document",
        operation="discover_more", selected_handles=[])
    finish = NativeRetrievalSelectedV1.model_construct(operation="finish_retrieval", selected_handles=[])
    action = SimpleNamespace(intent=types.WorldQuestionIntentV1.model_construct())
    events = [opening] if mode == "incomplete" else [opening, finish]
    prior = types.Turn.model_construct(graph_context_execution=SimpleNamespace(
        events=events, policy=SimpleNamespace(action=action)))
    monkeypatch.setattr(repository, "get_turn", lambda *_: prior)
    result = {"attachments": [{"kind": "completion"}]}
    if mode == "suggestion":
        result["attachments"].append({"kind": "action", "family": "build_authoring", "action_id": str(uuid4())})
    if mode in ("preview", "saved"):
        result["accent_preview" if mode == "preview" else "saved_document"] = {"id": "other"}
    monkeypatch.setattr(saved_outcome, "project_saved_turn", lambda *a, **k: result)
    segments = [{"kind": "proposal" if mode == "proposal" else "discussion"}]
    context = "discussion"
    if mode in {"cited", "partial", "missing", "wrong_claim", "pending", "cited_edit", "unverified", "other_effect"}:
        context = "source_grounded_partial" if mode == "partial" else "source_grounded"
        segments = [{"kind": "source_passage_claim"}, {"kind": "proposal"}]
        if mode == "partial":
            segments.append({"kind": "limitation"})
        result["build_chat_only"] = mode != "unverified"
        result["citation_preview"] = {"status": "ready", "native_body_citations": [
            {"segment_index": 0, "source_name": "Orchard"}]}
        if mode != "missing":
            result["attachments"].append({"kind": "citation", "family": "native_body_excerpt",
                                          "citation_index": 0, "segment_index": int(mode == "wrong_claim")})
        if mode == "pending":
            result["attachments"].append({"kind": "action"})
        if mode == "other_effect":
            result["saved_document"] = {"id": "other"}
    pins = document_destination._discussion(None, WORLD, uuid4(), context, segments,
                                            outline=mode not in {"ordinary_edit", "cited_edit"})
    if mode in {"cited", "partial"}:
        assert pins.sources == {"orchard"}
    else:
        assert pins == ([] if mode == "outline" else None)
