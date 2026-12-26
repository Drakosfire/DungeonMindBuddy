"""Exercise explicit opportunity effects through Buddy's mounted Pi conversation."""

import asyncio
import json
from uuid import UUID, uuid4

import httpx
import pytest

from application_state.content import service as content
from application_state.agent_conversation import AgentConversationService
from application_state.agent_conversation import loose_end_action as conversation
from application_state.loose_ends import scene_pins, service
from application_state.play.service import create_world_play_run, get_world_play_run_aggregate
from application_state.unit_of_work import checked_unit_of_work
from apps.live_control_server.services import conversation_loose_ends
from apps.live_control_server.services import hosted_native_graph_access, plan_jev_writer, provider_transcript
from tests.application_state.session_encounter_helpers import session_request
from tests.application_state.test_conversation_passage import WORLD, chat
from tests.application_state.test_play_runtime_world_runs_postgres import _create_world_plan


@pytest.mark.parametrize("surface,action,stale", [
    ("play", "pin", False), ("plan", "track", False), ("plan", "pin", True), ("plan", "deny", False),
])
def test_buddy_suggests_then_applies_only_an_explicit_private_choice(chat, monkeypatch, surface, action, stale):
    with checked_unit_of_work() as conn:
        conn.execute("UPDATE workspace.managed_world SET owner_subject = 'owner' WHERE world_id = %s", (WORLD,))
    document, revision = _create_world_plan(WORLD)
    run = uuid4()
    prepared = create_world_play_run(world_id=WORLD, run_id=run, request=session_request(
        world_id=WORLD, playable_artifact_id=document.work_object_id,
        expected_playable_revision=revision.revision_n, expected_playable_content_sha256=revision.content_sha256,
    ))
    before = prepared.aggregate
    chat.play_origin = dict(
        work=dict(kind="run", object_id=str(run), expected_revision=before.run.run_revision,
                  play_content_basis=dict(edition_revision=0, content_sha256=revision.content_sha256)),
        play_target=dict(beat_id="beat:arrival", scene_id="scene:gate"),
    )
    chat.plan_origin = dict(
        work=dict(kind="plan", object_id=str(document.work_object_id), expected_revision=document.object_revision,
                  expected_revision_n=revision.revision_n, expected_content_sha256=revision.content_sha256),
        playable_target=dict(schema="dmb_plan_playable_target_v1", kind="scene", id="scene:gate"),
    )
    title = "A lantern at the gate"
    offered = []

    def respond(request):
        wire = json.loads(request.content)
        name = wire["text"]["format"]["name"]
        packet = json.loads(wire["input"][0]["content"])
        assert str(request.url) == "https://api.openai.com/v1/responses"
        assert wire["tools"] == [] and wire["text"]["format"]["strict"]
        assert packet["scene_preparation"]["title"] == "The Gate"
        assert str(run) not in str(packet) and str(document.work_object_id) not in str(packet)
        offered.append(name)
        if name == "search_loose_ends":
            assert set(packet) == {"adventure_focus", "scene_preparation"}
            response = {"terms": ["lantern"]}
            if action == "deny":
                monkeypatch.setattr(hosted_native_graph_access.catalog, "get_world_owner", lambda _: "peer")
        else:
            assert name == "suggest_loose_ends"
            assert packet["recap_observations"] == packet["tracked_work"] == []
            response = {"suggestions": [{
                "title": title, "why_now": "The gate is the next saved scene.",
                "idea": "Ask the players whether they want to light a lantern.", "evidence_ids": [], "tracked_id": None,
            }]}
        return httpx.Response(200, json=dict(
            id="resp_fixture", object="response", created_at=1, status="completed", model=wire["model"],
            output=[dict(type="message", id="msg_fixture", role="assistant", status="completed",
                         content=[dict(type="output_text", text=json.dumps(response), annotations=[])])],
            usage=dict(input_tokens=90, output_tokens=32, total_tokens=122,
                       input_tokens_details=dict(cached_tokens=0), output_tokens_details=dict(reasoning_tokens=0)),
        ))

    arguments = conversation_loose_ends.resolve_arguments
    accounting = []

    async def recorded(context, *args, **kwargs):
        result = await arguments(context, *args, **kwargs)
        accounting.append(dict(context.calls[-1]))
        return result

    provider = plan_jev_writer.PlanWriterProvider
    monkeypatch.setattr(plan_jev_writer, "PlanWriterProvider",
                        lambda **kwargs: provider(api_key="test", transport=httpx.MockTransport(respond), **kwargs))
    monkeypatch.setattr(conversation_loose_ends, "resolve_arguments", recorded)
    chat.vote = conversation.KEY
    chat.domain = "imagine"
    if action == "deny":
        chat.post(surface, "What little callback could we try in this scene?", status=403)
        assert offered == ["search_loose_ends"]
        assert service.list_threads(WORLD, owner_subject=None) == []
        return
    first = chat.post(surface, "What little callback could we try in this scene?")
    assert "Prep idea:" in first["assistant_text"]
    assert offered == ["search_loose_ends", "suggest_loose_ends"]
    assert [item["usage"] for item in accounting] == [
        {"status": "reported", "input_tokens": 90, "output_tokens": 32},
    ] * 2
    trace, = AgentConversationService().list_context_trace_attempts(world_id=WORLD, turn_id=UUID(first["turn_id"]))
    captured = provider_transcript.read_transcript(trace)["calls"]
    assert [json.loads(item["request"])["text"]["format"]["name"] for item in captured[-2:]] == offered
    assert service.list_threads(WORLD, owner_subject=None) == []
    assert scene_pins.list_ideas(WORLD, "prep", document.work_object_id, "scene:gate", owner_subject=None) == []
    choices = first["user_question"]["choices"]
    assert {choice["kind"] for choice in choices} == {"Pin to card", "Track in ledger"}
    kind = "Pin to card" if action == "pin" else "Track in ledger"
    choice = next(item for item in choices if item["kind"] == kind)
    if stale:
        content.commit_plan(str(document.work_object_id), revision.markdown.replace("The Gate", "The Changed Gate"),
                            expected_world_id=WORLD, expected_revision=document.object_revision)
    applied = chat.post(surface, f"{title} · {kind}", previous=first, answer={"action": "select", "key": choice["key"]})
    if stale:
        assert "saved card changed" in applied["assistant_text"]
        assert "saved_loose_end" not in applied
        assert scene_pins.list_ideas(WORLD, "prep", document.work_object_id, "scene:gate", owner_subject=None) == []
        return
    assert applied["assistant_text"].startswith("Pinned" if action == "pin" else "Added")
    assert applied["saved_loose_end"]["action"] == action
    assert chat.post(surface, repeat=True) == applied
    assert offered == ["search_loose_ends", "suggest_loose_ends"]

    async def history_receipt():
        app, headers, _ = chat.stream
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                     base_url=headers["Origin"], headers=headers) as client:
            result = await client.get(f"/api/live/agent/worlds/{WORLD}/conversations/active/messages")
            assert result.status_code == 200
            row = next(item for item in result.json()["messages"] if item["turn_id"] == applied["turn_id"])
            return row["saved_loose_end"]

    assert asyncio.run(history_receipt()) == applied["saved_loose_end"]
    effect_id = UUID(applied["turn_id"])
    if action == "pin":
        cue, = scene_pins.list_ideas(WORLD, "prep", document.work_object_id, "scene:gate", owner_subject=None)
        assert cue.title == title and cue.cue_id == effect_id
        assert service.list_threads(WORLD, owner_subject=None) == []
    else:
        record = service.read_thread(WORLD, effect_id, owner_subject=None)
        assert record.thread.status == "open" and record.thread.title == title
        assert scene_pins.list_ideas(WORLD, "run", run, "scene:gate", owner_subject=None) == []
    assert get_world_play_run_aggregate(world_id=WORLD, run_id=run) == before

    undo = chat.undo(applied)
    assert chat.undo(applied) == undo
    assert asyncio.run(history_receipt())["change"]["undo"] == undo
    if action == "pin":
        assert scene_pins.list_ideas(WORLD, "run", run, "scene:gate", owner_subject=None) == []
    else:
        record = service.read_thread(WORLD, effect_id, owner_subject=None)
        assert record.thread.status == "dismissed"
        assert [decision.action for decision in record.history] == ["create", "dismiss"]
    assert get_world_play_run_aggregate(world_id=WORLD, run_id=run) == before
