"""Exercise explicit opportunity effects through Buddy's mounted Pi conversation."""

from uuid import UUID, uuid4

import pytest

from application_state.loose_ends import conversation, opportunities, scene_pins, service
from application_state.play.service import create_world_play_run, get_world_play_run_aggregate
from apps.live_control_server.services import conversation_loose_ends
from tests.application_state.session_encounter_helpers import session_request
from tests.application_state.test_conversation_passage import WORLD, chat
from tests.application_state.test_play_runtime_world_runs_postgres import _create_world_plan


@pytest.mark.parametrize("action", ["pin", "track"])
def test_buddy_suggests_then_applies_only_an_explicit_private_choice(chat, monkeypatch, action):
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
    title = "A lantern at the gate"
    offered = []

    def suggest(world, request, *, owner_subject, authorize, infer):
        authorize()
        assert world == WORLD and owner_subject
        assert request.scene == opportunities.SceneContext(surface="run", work_id=run, scene_id="scene:gate",
                                                           source_revision=revision.work_revision_id)
        offered.append(request)
        return opportunities.Suggestions(scene_title="The Gate", reviewed_recaps=0, suggestions=[
            opportunities.Idea(title=title, why_now="The gate is the next saved scene.",
                               idea="Ask the players whether they want to light a lantern.", evidence=[],
                               tracked_thread_id=None),
        ])

    monkeypatch.setattr(conversation_loose_ends.opportunities, "suggest", suggest)
    chat.vote = conversation.KEY
    first = chat.post("play", "What little callback could we try in this scene?")
    assert "Prep idea:" in first["assistant_text"]
    assert len(offered) == 1
    assert service.list_threads(WORLD, owner_subject=None) == []
    assert scene_pins.list_ideas(WORLD, "prep", document.work_object_id, "scene:gate", owner_subject=None) == []
    choices = first["user_question"]["choices"]
    assert {choice["kind"] for choice in choices} == {"Pin to card", "Track in ledger"}
    kind = "Pin to card" if action == "pin" else "Track in ledger"
    choice = next(item for item in choices if item["kind"] == kind)
    applied = chat.post("play", f"{title} · {kind}", previous=first, answer={"action": "select", "key": choice["key"]})
    assert applied["assistant_text"].startswith("Pinned" if action == "pin" else "Added")
    assert chat.post("play", repeat=True) == applied
    assert len(offered) == 1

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
    if action == "pin":
        assert scene_pins.list_ideas(WORLD, "run", run, "scene:gate", owner_subject=None) == []
    else:
        record = service.read_thread(WORLD, effect_id, owner_subject=None)
        assert record.thread.status == "dismissed"
        assert [decision.action for decision in record.history] == ["create", "dismiss"]
    assert get_world_play_run_aggregate(world_id=WORLD, run_id=run) == before
