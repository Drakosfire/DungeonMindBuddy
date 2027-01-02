"""Separate conversation restoration from intentional recall across chats."""

import asyncio
import json
from uuid import uuid4

import pytest

from application_state.agent_conversation.types import ConversationCommand, ReopenCommand
from application_state.world_catalog.service import create_world
from apps.live_control_server.services import pi_world_loop
from tests.test_native_corpus_source_access import lane as source_lane  # noqa: F401
from tests.test_plan_jev_harness import _world_discussion


def test_cold_conversation_boundary(application_state_dsn, monkeypatch, tmp_path, request):
    monkeypatch.setenv("DMB_DEPLOYMENT_ENVIRONMENT", "local")
    monkeypatch.setenv("DMB_AUTH_MODE", "local_operator")
    create_world(name="Managed")
    exchanges = [
        ("Give me two ideas for the festival.", "One, a bronze kite. Two, a singing lantern."),
        ("Keep the second. Drop the kite. Who made it is still open.", "A singing lantern, maker unknown."),
        ("Correction, it hums instead of singing.", "The lantern hums. Its maker remains open."),
    ]
    probe = "Give me the next festival beat."

    workers = []
    original_init = pi_world_loop._Worker.__init__

    def observe_worker(worker):
        original_init(worker)
        workers.append(worker.process)

    monkeypatch.setattr(pi_world_loop._Worker, "__init__", observe_worker)

    def send(question, reply, surface, switch=None):
        pi_world_loop._shutdown()
        assert all(proc.poll() is not None for proc in workers)
        count = len(workers)

        def inspect(service, world, capture_pointer, post, wire, decisions, **_):
            if switch:
                pointer = service.get_world_pointer(world)
                args = dict(world_id=world, command_id=uuid4(),
                            expected_pointer_revision=pointer.revision,
                            expected_active_conversation_id=pointer.active_conversation_id)
                if switch == "new":
                    service.new_conversation(ConversationCommand(**args))
                else:
                    service.reopen_conversation(ReopenCommand(**args, conversation_id=switch))
            result = asyncio.run(post(stream=True, overrides=dict(conversation_baseline=capture_pointer())))
            assert result.status_code == 200
            active = service.get_world_pointer(world).active_conversation_id
            rows = service.list_turns(world, active)
            assert (rows[-1].user_text, rows[-1].assistant_text) == (question, reply)
            domain, action = [json.loads(item.content) for item in decisions.provider_requests]
            writer, = wire.calls
            assert len(workers) > count
            if switch == "new":
                for payload in (domain, action, json.loads(writer.content)):
                    for pair in exchanges:
                        for text in pair:
                            assert text not in json.dumps(payload, ensure_ascii=False)
            messages = json.loads(writer.content)["input"]
            assert json.loads(messages[2]["content"])["user_question"] == question
            pairs = domain["state"].get("completed_exchanges", [])
            assert pairs == action["state"].get("completed_exchanges", [])
            history = json.loads(messages[0]["content"])["dialogue_reference"]
            assert history == [dict(role=role, content=pair[key]) for pair in pairs
                               for role, key in (("user", "earlier_request"), ("assistant", "earlier_reply"))]
            return active, [(p["earlier_request"], p["earlier_reply"]) for p in pairs]

        with monkeypatch.context() as patch:
            return _world_discussion(application_state_dsn, patch, tmp_path, surface, "direct", request,
                                     retry_probe=inspect, message_override=question,
                                     writer_segments=[dict(kind="discussion", text=reply)])

    for index, (question, reply) in enumerate(exchanges):
        original, history = send(question, reply, "build")
        assert history == exchanges[:index]
    other, fresh = send(probe, "A crowd gathers.", "workspace", "new")
    assert other != original and not fresh
    reopened, restored = send(probe, "The market opens.", "workspace", original)
    assert reopened == original and restored == exchanges


@pytest.mark.parametrize("case", ["grounded", "grounded_outage", "correct", "withdraw", "delete", "unrelated", "disabled", "tie", "trashed_tie", "reclaim", "revoked",
                                  "withdraw_adoption", "withdraw_correction", "ambiguous", "optional", "lookup",
                                  "optional_reclaim", "optional_revoked", "exclude", "other_scene",
                                  "manual", "manual_undo", "manual_forget", "manual_exclude", "manual_elsewhere", "http", "http_undo",
                                  "build_lore", "build_unrelated", "build_recap", "build_public",
                                  "build_reclaim", "build_revoked", "derived_valid", "derived_correct", "derived_forget", "derived_delete", "derived_later"])
def test_cold_choice(application_state_dsn, monkeypatch, tmp_path, request, case):
    """The only prior material sent is the current GM choice at the final writer."""
    monkeypatch.setenv("DMB_DEPLOYMENT_ENVIRONMENT", "local")
    monkeypatch.setenv("DMB_AUTH_MODE", "local_operator")
    create_world(name="Managed")
    profile = dict(version="world_experiment_v1", creative_decisions=True)
    offer = "Give me two decorations for the harbor festival."
    initial = dict(adopted="singing lantern", rejected=["bronze kite"], unresolved=["maker"])
    revised = dict(initial, adopted="humming lantern")
    question = "At the harbor festival, suggest a complication."

    def send(message, reply, *, change=None, fresh=False, expected=None, start=False, reference=0):
        pi_world_loop._shutdown()
        origin = None
        if fresh and case.startswith("build_"):
            from hashlib import sha256
            from tests.page_fixtures import create_page_fixture, save_page
            from application_state.content import pages as content_pages

            page = create_page_fixture(tmp_path, world_id="managed", campaign_id="managed", title="Market",
                kind="worldbuilding_source", source_domain="worldbuilding", document_class="lore",
                authority_state="draft", visibility_state="player_safe" if case == "build_public" else "internal")
            page_text = "The harbor festival opens tomorrow.\n\n## Wharf\n\nThe secret password is albatross."
            saved = save_page(tmp_path, page.document_id, page_text)
            revision = saved.revision
            if case == "build_recap":
                revision = content_pages.update_page(page.document_id, world_id="managed", expected_revision=revision,
                    recap_campaign_id="managed", recap_session=19).page.object_revision
            origin = dict(work=dict(kind="build", object_id=str(page.document_id),
                expected_revision=revision, expected_content_sha256=sha256(page_text.encode()).hexdigest()))
        source_offer = case.startswith("grounded") and message == offer
        lookup = (fresh and case == "lookup") or source_offer
        optional = fresh and case.startswith("optional")
        packets = []
        pages = []
        if lookup:
            from tests.page_fixtures import create_page_fixture, save_page
            page = create_page_fixture(tmp_path, world_id="managed", campaign_id="managed", title="Canals",
                kind="worldbuilding_source", source_domain="worldbuilding", document_class="lore",
                authority_state="draft", visibility_state="internal")
            text = "Névé hid the [silver bell](/build?documentId=22222222-2222-4222-8222-222222222222)." + "\n\n" + "Irrelevant background. " * 20
            pages.append((save_page(tmp_path, page.document_id, text), text))

        def answer(body, response):
            if change:
                operation, choice = change
                response["creative_decision"] = dict(operation=operation, offer_exchange=reference, choice=choice)
            elif "creative_decision" in body["text"]["format"]["schema"]["properties"]:
                response["creative_decision"] = None
            return response

        def inspect(service, world, capture_pointer, post, wire, decisions, **_):
            if fresh or start:
                pointer = service.get_world_pointer(world)
                service.new_conversation(ConversationCommand(world_id=world, command_id=uuid4(),
                    expected_pointer_revision=pointer.revision,
                    expected_active_conversation_id=pointer.active_conversation_id))
            if fresh and case == "trashed_tie":
                from application_state.agent_conversation.types import ConversationTrashCommand
                pointer = service.get_world_pointer(world)
                service.set_conversation_trash(ConversationTrashCommand(world_id=world, command_id=uuid4(),
                    expected_pointer_revision=pointer.revision,
                    expected_active_conversation_id=pointer.active_conversation_id,
                    conversation_id=duplicate), restore=False)
            if fresh and case == "delete":
                from application_state.agent_conversation.types import ConversationDeleteCommand
                pointer = service.get_world_pointer(world)
                service.delete_conversation(ConversationDeleteCommand(world_id=world, command_id=uuid4(),
                    expected_pointer_revision=pointer.revision,
                    expected_active_conversation_id=pointer.active_conversation_id,
                    conversation_id=original))
            overrides = dict(conversation_baseline=capture_pointer())
            continuation = None
            if fresh and case.removeprefix("optional_").removeprefix("build_") in ("reclaim", "revoked"):
                from tests.test_plan_jev_writer import interrupt_unstarted_writer
                from apps.live_control_server.services.build_construction_stream import reply_sink
                token = reply_sink.set(lambda *_: None)
                try:
                    lost = interrupt_unstarted_writer(monkeypatch, application_state_dsn,
                        lambda: asyncio.run(post(overrides=overrides)))
                finally:
                    reply_sink.reset(token)
                grant = lost.graph_context_execution.events[-1]
                assert grant.creative_recall and not packets
                assert bool(grant.first_read_offer) == optional
                continuation = dict(conversation_id=str(lost.conversation_id), turn_id=str(lost.turn_id),
                                    revision=lost.revision)
                if case == "build_revoked":
                    save_page(tmp_path, page.document_id, "Changed before recovery.")
                if case in ("revoked", "optional_revoked"):
                    from application_state.agent_conversation.types import ConversationDeleteCommand
                    pointer = service.get_world_pointer(world)
                    service.delete_conversation(ConversationDeleteCommand(world_id=world, command_id=uuid4(),
                        expected_pointer_revision=pointer.revision,
                        expected_active_conversation_id=pointer.active_conversation_id, conversation_id=original))
            result = asyncio.run(post(stream=True, overrides=overrides, continuation=continuation))
            if optional and continuation:
                # The answer-only lease cannot resume a tool-capable dispatch.
                assert not packets and "turn_continuation_unavailable" in result.text
                return
            if fresh and case in ("revoked", "build_revoked"):
                assert not wire.calls and (result.status_code in (409,503) or '"kind": "error"' in result.text)
                return
            assert result.status_code == 200, result.text[-400:]
            current = service.get_world_pointer(world).active_conversation_id
            rows = service.list_turns(world, current)
            if source_offer:
                assert "silver bell" in rows[-1].assistant_text
                return current
            if lookup:
                assert len(packets) == 3, ([json.loads(b)["text"]["format"]["name"] for b in packets], result.text[-600:])
                first, review, final = map(json.loads, packets)
                assert [tool["name"] for tool in first["tools"]] == ["read_source"]
                assert json.loads(first["input"][0]["content"])["creative_reference"] == dict(
                    kind="gm_creative_choice", **revised)
                assert review["text"]["format"]["name"] == "world_evidence_review"
                # A generated search detail can mention an idea. The private
                # reference itself is never an evidence or review input.
                for body in (review, final):
                    assert "creative_reference" not in str(body)
                    assert "gm_creative_choice" not in str(body)
                    assert "humming lantern" not in str(body)
                assert rows[-1].completion and rows[-1].assistant_text
                return
            assert rows[-1].assistant_text == reply, result.text[-400:]
            if fresh:
                assert len(rows) == 1 and len(decisions.provider_requests) == 2
                for item in decisions.provider_requests:
                    assert offer not in item.content.decode() and b"lantern" not in item.content
                writer, = wire.calls
                if continuation:
                    from hashlib import sha256
                    assert sha256(writer.content).hexdigest() == grant.envelope_sha256
                    assert grant in rows[-1].graph_context_execution.events
                payload = json.loads(writer.content)
                assert offer not in str(payload) and "singing lantern" not in str(payload)
                work = json.loads(payload["input"][0]["content"])
                assert work["dialogue_reference"] == []
                if origin:
                    assert work["page_context"]["title"] == "Market"
                    assert "The harbor festival opens tomorrow." in work["page_context"]["introduction_and_headings"]
                    assert "albatross" not in str(payload)
                from application_state.agent_conversation.creative_recall import EXCLUSION_GUIDANCE, GUIDANCE
                assert (EXCLUSION_GUIDANCE in payload["instructions"]) == (case in ("exclude", "manual_exclude"))
                assert (GUIDANCE in payload["instructions"]) == (bool(expected) and case not in ("exclude", "manual_exclude"))
                if case in ("exclude", "manual_exclude"):
                    assert work["creative_reference"] == dict(kind="gm_scene_exclusion", **exclusion)
                    assert "humming lantern" not in str(payload)
                else:
                    assert work.get("creative_reference") == (dict(kind="gm_creative_choice", **expected) if expected else None)
                assert ("creative_reference" in payload["instructions"]) == bool(expected)
                assert [tool["name"] for tool in payload["tools"]] == (["read_source"] if optional else [])
                if expected and not case.startswith("grounded"):
                    from application_state.agent_conversation import creative_recall
                    from application_state.errors import ApplicationStateConflictError
                    import psycopg
                    with psycopg.connect(application_state_dsn) as conn:
                        pin, _ = creative_recall.select(conn, rows[-1])
                        with pytest.raises(ApplicationStateConflictError):
                            creative_recall.verify(conn, rows[-1], pin.model_copy(
                                update={"reference_sha256": "0"*64}))
                        if origin:
                            creative_recall.verify(conn, rows[-1], pin)
                            with psycopg.connect(application_state_dsn, autocommit=True) as other:
                                for table in ("work_object", "page_metadata"):
                                    with pytest.raises(psycopg.errors.LockNotAvailable):
                                        other.execute(
                                            f"SELECT 1 FROM content.{table} WHERE work_object_id=%s FOR UPDATE NOWAIT",
                                            (page.document_id,),
                                        )
                    if origin:
                        save_page(tmp_path, page.document_id, "A changed page.")
                        with psycopg.connect(application_state_dsn) as conn:
                            assert creative_recall.select(conn, rows[-1]) is None
                            with pytest.raises(ApplicationStateConflictError):
                                creative_recall.verify(conn, rows[-1], pin)
                if case in ("http", "http_undo"):
                    _private_trace_reads(app, patch, api, user, rows[-1].turn_id, url, latest, case)
                if expected is None:
                    assert "lantern" not in str(payload)
            return current

        with monkeypatch.context() as patch:
            return _world_discussion(application_state_dsn, patch, tmp_path, "workspace" if source_offer or (fresh and not origin) else "build",
                "native_pages" if lookup else "direct", request, retry_probe=inspect, message_override=message,
                experiment=(profile, packets, None), creative_answer=answer,
                saved_origin=origin, real_saved_page=bool(origin), native_pages=pages, review_move="finish" if lookup else None,
                first_read="read" if lookup else "prose" if optional else None,
                writer_segments=None if lookup else [dict(kind="discussion", text=reply)])

    if case.startswith("grounded"):
        from types import SimpleNamespace
        import psycopg
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from apps.live_control_server.routes import agent, conversation_library as api
        from apps.live_control_server.integrations.dungeonmind import native_corpus_source
        lane = request.getfixturevalue("source_lane")
        monkeypatch.setattr(native_corpus_source, "turn_source_repository", lambda **kwargs: lane.repo)
        monkeypatch.setattr("apps.live_control_server.services.managed_world_graph_projection.resolve_managed_source_identity",
                            lambda world: lane.bound)
        offer = "At the harbor festival, what did Névé hide?"
        send(offer, "")
        initial = dict(adopted="silver bell procession", rejected=[], unresolved=[])
        if case == "grounded_outage":
            def outage(*args, **kwargs):
                raise psycopg.OperationalError("Core unavailable")
            with monkeypatch.context() as lost:
                lost.setattr(native_corpus_source, "cited_workspace_origin", outage)
                send("Use the silver bell.", "Agreed.", change=("adopt", initial))
            with psycopg.connect(application_state_dsn) as conn:
                assert conn.execute("SELECT count(*) FROM agent.creative_revision").fetchone() == (0,)
            send(question, "A crowd gathers.", fresh=True)
            return
        send("Use that silver bell in a procession.", "Agreed.", change=("adopt", initial))
        cold = send(question, "The bell rings.", fresh=True, expected=initial)
        with psycopg.connect(application_state_dsn) as conn:
            turn_id, = conn.execute("SELECT turn_id FROM agent.turn WHERE conversation_id=%s", (cold,)).fetchone()
        app = FastAPI()
        app.include_router(api.router)
        app.include_router(agent.router, prefix="/api/live")
        user = SimpleNamespace(subject="test", role="gm", auth_method="local_operator")
        for mod in (agent, api):
            monkeypatch.setattr(mod, "enforce_native_graph_gm", lambda _: user)
        path = f"/api/live/agent/worlds/managed/conversation/turns/{turn_id}/context-trace"
        listing = "/api/live/agent/worlds/managed/conversations/creative-decisions"
        with TestClient(app) as client:
            assert len(client.get(listing).json()["choices"]) == 1
            assert client.get(path).status_code == 200
            with psycopg.connect(application_state_dsn) as conn:
                conn.execute("UPDATE content.page_metadata SET visibility_state='player_safe'")
            assert client.get(listing).json()["choices"] == []
            assert client.get(path).status_code == 404
        send(question, "A crowd gathers.", fresh=True)
        return

    original = send(offer, "A bronze kite or a singing lantern.")
    send("Keep the second, drop the kite, leave the maker open.",
         "Agreed. Add a bell?" if case == "ambiguous" else "Agreed.", change=("adopt", initial))
    if case == "ambiguous":
        # The adoption also introduced another offer. An index alone cannot
        # distinguish the two decisions, so neither one may be withdrawn.
        send("Keep the bell too.", "Agreed.", change=("adopt", dict(
            adopted="bell", rejected=[], unresolved=[])), reference=1)
        send("Drop the idea.", "Which one?", change=("withdraw", None), reference=1)
        import psycopg
        with psycopg.connect(application_state_dsn) as conn:
            assert conn.execute("""SELECT count(*) FROM agent.creative_revision
                WHERE NOT superseded AND payload->'choice' <> 'null'::jsonb""").fetchone() == (2,)
        return
    send("Make it hum instead.", "It hums.", change=("correct", revised))
    if case.startswith("derived_"):
        import psycopg
        from application_state.agent_conversation.creative_library import entries
        from application_state.agent_conversation.creative_management import Edit, apply
        from application_state.agent_conversation.creative_capture import authorized_pair
        from application_state.agent_conversation.creative_decisions import Decision, Choice
        from application_state.agent_conversation.native_statement_input import digest

        derived = dict(adopted="lantern parade at the footbridge", rejected=[], unresolved=[])
        send("At the harbor festival, suggest a footbridge parade.", "March with the humming lantern.",
             fresh=True, expected=revised)
        if case == "derived_later":
            send("What about the procession?", "Take the humming lantern over the footbridge.")
        send("Keep the lantern parade.", "Agreed.", change=("adopt", derived),
             reference=1 if case == "derived_later" else 0)
        with psycopg.connect(application_state_dsn) as conn:
            raw, = conn.execute("SELECT payload::text FROM agent.creative_revision WHERE NOT superseded AND "
                                "payload->'choice'->>'adopted'='humming lantern'").fetchone()
            parent = Decision.model_validate_json(raw)
            scope = parent.sources[0].scope
            def authorize(owner, row):
                return authorized_pair(conn, owner, row)

            assert len(entries(conn, scope, authorize)) == 2
            if case in ("derived_correct", "derived_forget", "derived_later"):
                forget = case != "derived_correct"
                apply(conn, scope, parent.sources[1].turn, authorize,
                      Edit(expected=digest(parent), operation="forget" if forget else "correct",
                           replacement=None if forget else Choice(adopted="mirror", rejected=(), unresolved=())))
                assert len(entries(conn, scope, authorize)) == (0 if forget else 1)
        if case == "derived_delete":
            case = "delete"
        third = send("Complicate the footbridge parade.", "A crowd gathers.", fresh=True,
                     expected=derived if case == "derived_valid" else None)
        if case == "derived_valid":
            from types import SimpleNamespace
            from fastapi import FastAPI
            from apps.live_control_server.routes import conversation_library as api

            app = FastAPI()
            app.include_router(api.router)
            user = SimpleNamespace(subject="test", role="gm", auth_method="local_operator")
            with psycopg.connect(application_state_dsn) as conn:
                latest, = [e.model_dump(mode="json") for e in entries(conn, scope, authorize)
                           if e.adoption_id != parent.sources[1].turn]
                turn_id, = conn.execute("SELECT turn_id FROM agent.turn WHERE conversation_id=%s", (third,)).fetchone()
            url = f"/api/live/agent/worlds/managed/conversations/creative-decisions/{parent.sources[1].turn}"
            with monkeypatch.context() as patch:
                _private_trace_reads(app, patch, api, user, turn_id, url, latest, case,
                                     revoke_revision=digest(parent))
        return
    exclusion = dict(scene="harbor festival", avoid="lanterns")
    if case in ("exclude", "other_scene"):
        send("Drop that. No lanterns for this scene.", "Agreed.", change=("exclude", exclusion), reference=1)
        if case == "other_scene":
            question = "Give me decorations for the harbor market."
    if case.startswith("withdraw"):
        ref = {"withdraw": 0, "withdraw_adoption": 1, "withdraw_correction": 2}[case]
        send("Drop the idea.", "Done.", change=("withdraw", None), reference=ref)
    if case == "disabled":
        profile.pop("creative_decisions")
    if case in ("tie", "trashed_tie"):
        duplicate = send(offer, "An urn or a bell.", start=True)
        send("Keep the bell.", "Agreed.", change=("adopt", dict(adopted="bell", rejected=[], unresolved=[])))
    if case == "lookup":
        question = "At the harbor festival, what did Névé hide?"
    if case in ("unrelated", "build_unrelated"):
        question = "Create a desert encounter."
    expected = revised if case in ("correct", "trashed_tie", "reclaim", "optional", "build_lore", "build_recap", "build_reclaim") else None
    if case in ("http", "http_undo"):
        from types import SimpleNamespace
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from apps.live_control_server.routes import conversation_library as api

        app = FastAPI()
        app.include_router(api.router)
        path = "/api/live/agent/worlds/managed/conversations/creative-decisions"
        user = SimpleNamespace(subject="test", role="gm", auth_method="local_operator")
        with monkeypatch.context() as m, TestClient(app) as client:
            m.setattr(api, "enforce_native_graph_gm", lambda _: user)
            response = client.get(path)
            assert response.status_code == 200, response.text
            assert "no-store" in response.headers["cache-control"]
            [entry] = response.json()["choices"]
            assert entry["choice"] == revised and len(entry["origins"]) == 3
            assert offer not in response.text
            assert client.get(path + "?actor=test").status_code == 422
            url = path + "/" + entry["adoption_id"]
            expected = dict(revised, adopted="silver mirror")
            change = dict(operation="correct", expected=entry["revision_sha256"], replacement=expected)
            user.subject = "other"
            assert client.get(path).json()["choices"] == []
            assert client.post(url, json=change).status_code == 409
            user.subject = "test"
            assert client.post(url, json=dict(change, actor="test")).status_code == 422
            from apps.live_control_server.services.hosted_auth import MAX_WORLD_SCOPE_BODY_BYTES
            ambiguous = json.dumps(dict(expected=entry["revision_sha256"], operation="undo"))[:-1] + ',"operation":"forget"}'
            for raw in (ambiguous, json.dumps(change) + " " * MAX_WORLD_SCOPE_BODY_BYTES):
                assert client.post(url, content=raw, headers={"Content-Type": "application/json"}).status_code == 403
            with monkeypatch.context() as transfer:
                successor = SimpleNamespace(subject="successor", role="gm", auth_method="local_operator")
                checks = iter([user, successor])
                transfer.setattr(api, "enforce_native_graph_gm", lambda _: next(checks))
                assert client.post(url, json=change).status_code == 403
            assert client.get(path).json()["choices"] == [entry]
            saved = client.post(url, json=change)
            assert saved.status_code == 200, saved.text
            [latest] = saved.json()["choices"]
            assert latest["choice"] == expected and latest["can_undo"]
            assert client.post(url, json=change).status_code == 409
    if case.startswith("manual"):
        import psycopg
        from application_state.agent_conversation.creative_capture import authorized_pair
        from application_state.agent_conversation.creative_decisions import Choice, Decision, Exclusion
        from application_state.agent_conversation.creative_management import Edit, apply
        from application_state.agent_conversation.native_statement_input import digest
        with psycopg.connect(application_state_dsn) as conn:
            raw, = conn.execute("SELECT payload::text FROM agent.creative_revision WHERE NOT superseded").fetchone()
            original_decision = Decision.model_validate_json(raw)
            def update(previous, op, replacement=None):
                return apply(conn, previous.sources[0].scope, previous.sources[1].turn,
                             lambda owner, turn: authorized_pair(conn, owner, turn),
                             Edit(expected=digest(previous), operation=op, replacement=replacement))
            changed = dict(revised, adopted="bright mirror")
            edited = update(original_decision, "correct", Choice.model_validate_json(json.dumps(changed)))
            expected = changed
            if case == "manual_undo":
                update(edited, "undo")
                expected = revised
            elif case == "manual_forget":
                update(edited, "forget")
                expected = None
            elif case in ("manual_exclude", "manual_elsewhere"):
                update(edited, "supersede", Exclusion(**exclusion))
                expected = exclusion
                if case == "manual_elsewhere":
                    question = "Give me decorations for the harbor market."
                    expected = None
        if case in ("manual", "manual_undo"):
            # Only the chat is visible to the proposing model. A manual edit
            # owns the head even when Undo restored the original wording.
            send("Drop that.", "Understood.", change=("withdraw", None), reference=1)
    send(question, "A crowd gathers.", fresh=True, expected=exclusion if case == "exclude" else expected)



def _private_trace_reads(app, patch, api, user, turn_id, url, latest, case, *, revoke_revision=None):
    from fastapi.testclient import TestClient
    from apps.live_control_server.routes import agent

    app.include_router(agent.router, prefix="/api/live")
    patch.setattr(agent, "enforce_native_graph_gm", lambda _: user)
    patch.setattr(api, "enforce_native_graph_gm", lambda _: user)
    path = f"/api/live/agent/worlds/managed/conversation/turns/{turn_id}/context-trace"
    with TestClient(app) as reader:
        result = reader.get(path)
        assert result.status_code == 200, result.text[:200]
        attempt = result.json()["attempts"][0]
        trace = attempt["trace_id"]
        provider = [item["provider_attempt_id"] for item in attempt["observations"]
                    if item["kind"] == "prompt_reference"][-1]

        def reads():
            return [
                reader.get(path), reader.get(f"{path}/{trace}/export"),
                reader.get(f"{path}/{trace}/prompt/{provider}"),
                reader.post(path + "/prompts", json={"prompts": [
                    dict(trace_id=trace, provider_attempt_id=provider)]}),
            ]

        results = reads()
        assert [r.status_code for r in results] == [200] * 4
        assert all(latest["choice"]["adopted"] in r.text for r in results[1:])
        [recall] = attempt["exchange"]["creative_recalls"]
        assert recall["provider_attempt_id"] == provider
        assert recall["origins"] == latest["origins"]
        assert recall["decision_sha256"] == latest["revision_sha256"]
        assert recall["selection"] == "unique_brief_overlap_v1"
        assert results[1].json()["trace"]["exchange"]["creative_recalls"] == [recall]
        assert latest["choice"]["adopted"] not in str(recall)
        user.subject = "other"
        assert [r.status_code for r in reads()] == [404] * 4
        user.subject = "test"
        if case == "http_undo":
            corrected = reader.post(url, json=dict(
                operation="correct", expected=latest["revision_sha256"],
                replacement=dict(latest["choice"], adopted="blue lantern"),
            ))
            assert corrected.status_code == 200
            assert [r.status_code for r in reads()] == [404] * 4
            [current] = corrected.json()["choices"]
            undone = reader.post(url, json=dict(operation="undo", expected=current["revision_sha256"]))
            assert undone.status_code == 200
            [restored] = undone.json()["choices"]
            assert restored["choice"] == latest["choice"]
            assert restored["revision_sha256"] != latest["revision_sha256"]
            assert [r.status_code for r in reads()] == [404] * 4
            return
        forgotten = reader.post(url, json=dict(operation="forget", expected=revoke_revision or latest["revision_sha256"]))
        assert forgotten.status_code == 200
        assert [r.status_code for r in reads()] == [404] * 4


def test_hosted_choice_reclaim(application_state_dsn, monkeypatch, tmp_path, request):
    from hashlib import sha256
    from tests.hosted_world_discussion import hosted_discussion
    from tests.test_plan_jev_writer import interrupt_unstarted_writer
    from apps.live_control_server.services.build_construction_stream import reply_sink

    create_world(name="Managed")
    with hosted_discussion(monkeypatch) as boundary:
        for i, message in enumerate(("How should we decorate the harbor festival?", "Keep the lantern.")):
            def answer(body, response):
                if i:
                    response["creative_decision"] = dict(operation="adopt", offer_exchange=0,
                        choice=dict(adopted="lantern", rejected=[], unresolved=[]))
                return response

            def inspect(service, world, capture_pointer, post, wire, **_):
                overrides = dict(conversation_baseline=capture_pointer())
                continuation = None
                if i:
                    token = reply_sink.set(lambda *_: None)
                    try:
                        def lose_worker():
                            try:
                                asyncio.run(post(overrides=overrides))
                            except* RuntimeError as error:
                                # Hosted middleware also reports a missing HTTP response on worker loss.
                                if any(str(exc) != "No response returned." for exc in error.exceptions):
                                    raise
                        lost = interrupt_unstarted_writer(patch, application_state_dsn, lose_worker)
                    finally:
                        reply_sink.reset(token)
                    grant = lost.graph_context_execution.events[-1]
                    assert grant.pi_direct and not grant.creative_recall and not wire.calls
                    continuation = dict(conversation_id=str(lost.conversation_id),
                                        turn_id=str(lost.turn_id), revision=lost.revision)
                response = asyncio.run(post(stream=True, overrides=overrides, continuation=continuation))
                assert response.status_code == 200, response.text[-400:]
                assert len(wire.calls) == 1, response.text[-500:]
                writer, = wire.calls
                if i:
                    assert sha256(writer.content).hexdigest() == grant.envelope_sha256
                    assert "creative_decision" in json.loads(writer.content)["text"]["format"]["schema"]["properties"]
                rows = service.list_turns(world, service.get_world_pointer(world).active_conversation_id)
                assert rows[-1].status == "completed", response.text[-400:]

            with monkeypatch.context() as patch:
                _world_discussion(application_state_dsn, patch, tmp_path, "workspace", "direct", request,
                    hosted=boundary, message_override=message, retry_probe=inspect, creative_answer=answer,
                    writer_segments=[dict(kind="discussion", text="Agreed." if i else "A lantern.")])
