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


@pytest.mark.parametrize("case", ["first_rejection", "second_rejection", "later_pick", "drop_constraint", "first_exclusion", "no_rejection", "ordinary_readopt",
                                  "correct", "withdraw", "delete", "unrelated", "disabled", "tie", "trashed_tie", "reclaim", "revoked",
                                  "withdraw_adoption", "withdraw_correction", "ambiguous", "optional", "lookup",
                                  "optional_reclaim", "optional_revoked", "exclude", "other_scene"])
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
        lookup = fresh and case == "lookup"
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
            if fresh and case.removeprefix("optional_") in ("reclaim", "revoked"):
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
            if fresh and case == "revoked":
                assert not wire.calls and (result.status_code in (409,503) or '"kind": "error"' in result.text)
                return
            assert result.status_code == 200, result.text[-400:]
            current = service.get_world_pointer(world).active_conversation_id
            rows = service.list_turns(world, current)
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
                if case in ("first_rejection", "second_rejection"):
                    assert work["creative_reference"] == dict(kind="gm_creative_constraint", **expected)
                elif case in ("exclude", "first_exclusion"):
                    assert work["creative_reference"] == dict(kind="gm_scene_exclusion", **exclusion)
                    assert "humming lantern" not in str(payload)
                else:
                    assert work.get("creative_reference") == (dict(kind="gm_creative_choice", **expected) if expected else None)
                assert ("creative_reference" in payload["instructions"]) == bool(expected)
                assert [tool["name"] for tool in payload["tools"]] == (["read_source"] if optional else [])
                if expected:
                    from application_state.agent_conversation import creative_recall
                    from application_state.errors import ApplicationStateConflictError
                    import psycopg
                    with psycopg.connect(application_state_dsn) as conn:
                        pin, _ = creative_recall.select(conn, rows[-1])
                        with pytest.raises(ApplicationStateConflictError):
                            creative_recall.verify(conn, rows[-1], pin.model_copy(
                                update={"reference_sha256": "0"*64}))
                if expected is None:
                    assert "lantern" not in str(payload)
            return current

        with monkeypatch.context() as patch:
            return _world_discussion(application_state_dsn, patch, tmp_path, "workspace" if fresh else "build",
                "native_pages" if lookup else "direct", request, retry_probe=inspect, message_override=message,
                experiment=(profile, packets, None), creative_answer=answer,
                native_pages=pages, review_move="finish" if lookup else None,
                first_read="read" if lookup else "prose" if optional else None,
                writer_segments=None if lookup else [dict(kind="discussion", text=reply)])

    original = send(offer, "A bronze kite or a singing lantern.")
    if case == "first_exclusion":
        exclusion = dict(scene="harbor festival", avoid="kites")
        send("No kites at this festival.", "Understood.", change=("exclude", exclusion))
        send(question, "A crowd gathers.", fresh=True, expected=exclusion)
        return
    if case in ("first_rejection", "second_rejection", "later_pick", "drop_constraint", "no_rejection"):
        constraint = dict(rejected=["bronze kite"], unresolved=["maker"])
        if case == "no_rejection":
            constraint = dict(initial, rejected=[])
        send("Keep lanterns possible. Who made them is open." +
             ("" if case == "no_rejection" else " The kite never existed."),
             "Still open.", change=("correct" if case == "no_rejection" else "constrain", constraint))
        expected = None if case == "no_rejection" else constraint
        if case in ("later_pick", "second_rejection"):
            send("No drums either.", "Agreed.", change=("constrain", dict(
                rejected=["drums"], unresolved=[])))
            expected = dict(constraint, rejected=["bronze kite", "drums"])
        if case == "drop_constraint":
            send("Forget that.", "Understood.", change=("withdraw", None))
            expected = None
        if case in ("later_pick", "drop_constraint"):
            send("When does the parade start?", "At dusk.")
            send("Use the humming lantern.", "Agreed.", change=("adopt", dict(
                adopted="humming lantern", rejected=[], unresolved=[])))
            if case == "later_pick":
                expected = dict(revised, rejected=["bronze kite", "drums"])
        send(question, "A crowd gathers.", fresh=True, expected=expected)
        return
    send("Keep the second, drop the kite, leave the maker open.",
         "Agreed. Add a bell?" if case == "ambiguous" else "Agreed.", change=("adopt", initial))
    if case == "ordinary_readopt":
        send("Add a drum.", "Agreed.", change=("adopt", revised))
        import psycopg
        with psycopg.connect(application_state_dsn) as conn:
            assert conn.execute("SELECT payload->'choice' FROM agent.creative_revision").fetchall() == [(initial,)]
        return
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
    if case == "unrelated":
        question = "Create a desert encounter."
    expected = revised if case in ("correct", "trashed_tie", "reclaim", "optional") else None
    send(question, "A crowd gathers.", fresh=True, expected=exclusion if case == "exclude" else expected)
