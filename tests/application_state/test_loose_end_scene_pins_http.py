"""Private scene cues follow admitted card identity between Prep and Run."""

from contextlib import closing
from uuid import UUID, uuid4

import psycopg

from application_state.content.service import commit_plan_in_connection
from application_state.play.lifecycle import set_world_play_session_trash
from application_state.play.service import get_world_play_run_aggregate
from application_state.unit_of_work import checked_unit_of_work
from tests.application_state.session_encounter_helpers import historical_world_run
from tests.application_state.test_loose_ends_http import OWNER, WORLD, _change, _client, _seed
from tests.application_state.test_play_runtime_world_runs_postgres import _create_world_plan


def test_private_pins_follow_an_exact_world_card_without_changing_decisions(application_state_dsn, monkeypatch):
    _seed(application_state_dsn)
    client = _client(monkeypatch)
    world = "lantern-reach"
    document, revision = _create_world_plan(world)
    unrelated, _ = _create_world_plan(world)
    run_id = str(uuid4())
    historical_world_run(
        world_id=world, run_id=run_id, playable_artifact_id=document.work_object_id,
        expected_playable_revision=revision.revision_n,
        expected_playable_content_sha256=revision.content_sha256,
    )
    baseline_run = get_world_play_run_aggregate(world_id=world, run_id=run_id)
    thread_id = str(uuid4())
    _change(client, {"action": "create", "thread_id": thread_id, "title": "Ask about the lantern"})
    prep_path = f"{WORLD}/scene-pins/prep/{document.work_object_id}/scene%3Agate"
    run_path = f"{WORLD}/scene-pins/run/{run_id}/scene%3Agate"
    other_path = f"{WORLD}/scene-pins/prep/{unrelated.work_object_id}/scene%3Agate"
    missing_path = f"{WORLD}/scene-pins/prep/{document.work_object_id}/scene%3Amissing"
    foreign_path = prep_path.replace("lantern-reach", "river-reach")
    pin = {"thread_id": thread_id, "pinned": True, "cue": "Ask when there is a quiet moment."}

    denied = {"Origin": OWNER["Origin"], "X-Test-Subject": "player"}
    for path in (prep_path, run_path):
        assert client.get(path, headers=denied).status_code == 403
        assert client.post(path, headers=denied, json=pin).status_code == 403
        assert client.get(path, headers=OWNER).json() == []
    assert client.post(foreign_path, headers=OWNER, json=pin).status_code == 404
    assert client.post(missing_path, headers=OWNER, json=pin).status_code == 404

    expected = [{"thread_id": thread_id, "title": "Ask about the lantern", "cue": pin["cue"]}]
    response = client.post(prep_path, headers=OWNER, json=pin)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == expected
    assert client.post(prep_path, headers=OWNER, json=pin).json() == expected

    closed = _change(client, {"action": "close", "thread_id": thread_id, "version": 1, "reason": "Verified already"})
    client.close()
    client = _client(monkeypatch)
    assert client.get(run_path, headers=OWNER).json() == expected
    assert client.get(other_path, headers=OWNER).json() == []
    assert client.post(run_path, headers=OWNER, json={"thread_id": thread_id, "pinned": False}).json() == []
    assert client.get(prep_path, headers=OWNER).json() == []
    assert client.get(f"{WORLD}/{thread_id}", headers=OWNER).json() == closed
    assert get_world_play_run_aggregate(world_id=world, run_id=run_id) == baseline_run


    set_world_play_session_trash(
        world_id=world, run_id=UUID(run_id), expected_revision=baseline_run.run.run_revision,
        expected_content_revision=0, restore=False,
    )
    assert client.get(run_path, headers=OWNER).status_code == 409
    foreign_run = run_path.replace("lantern-reach", "river-reach")
    assert client.get(foreign_run, headers=OWNER).status_code == 404

    delete_base = f"/api/live/world-workspace/adventures/{unrelated.work_object_id}"
    preview_path = delete_base + "/deletion?world_id=" + world
    delete_path = delete_base + "/delete?world_id=" + world
    preview = client.get(preview_path, headers=OWNER)
    assert preview.status_code == 200, preview.text
    assert preview.json()["scene_pin_count"] == 0
    assert client.post(other_path, headers=OWNER, json=pin).status_code == 200
    stale = client.post(delete_path, headers=OWNER, json={"confirmation": preview.json()["confirmation"]})
    assert stale.status_code == 409
    next_preview = client.get(preview_path, headers=OWNER).json()
    assert next_preview["scene_pin_count"] == 1
    removed = client.post(delete_path, headers=OWNER, json={"confirmation": next_preview["confirmation"]})
    assert removed.status_code == 200, removed.text
    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute("SELECT count(*) FROM loose_ends.scene_pin").fetchone()[0] == 0
    assert client.get(f"{WORLD}/{thread_id}", headers=OWNER).json() == closed


def test_prep_cue_reads_use_the_committed_adventure_while_a_save_holds_its_lock(application_state_dsn, monkeypatch):
    _seed(application_state_dsn)
    world = "lantern-reach"
    document, revision = _create_world_plan(world)
    thread_id = str(uuid4())
    pin = {"thread_id": thread_id, "title": "Ask about the lantern", "cue": "Wait for a quiet moment."}
    idea = {"cue_id": str(uuid4()), "title": "Light in the window", "cue": "Offer it if the party returns."}
    pins_path = f"{WORLD}/scene-pins/prep/{document.work_object_id}/scene%3Agate"
    ideas_path = pins_path + "/ideas"
    player = {**OWNER, "X-Test-Subject": "player"}

    with closing(_client(monkeypatch)) as client:
        _change(client, {"action": "create", "thread_id": thread_id, "title": pin["title"]})
        assert client.post(pins_path, headers=OWNER, json={
            "thread_id": thread_id, "pinned": True, "cue": pin["cue"],
        }).json() == [pin]
        assert client.post(ideas_path, headers=OWNER, json=idea).json() == [idea]
        # Bound a regression that tries to take the row lock already held by this test.
        monkeypatch.setenv("PGOPTIONS", "-c lock_timeout=500ms")
        with checked_unit_of_work() as conn:
            commit_plan_in_connection(
                conn, str(document.work_object_id), revision.markdown.replace("id=scene:gate", "id=scene:hall"),
                expected_revision=document.object_revision, expected_world_id=world,
            )
            for path, expected in ((pins_path, pin), (ideas_path, idea)):
                response = client.get(path, headers=OWNER)
                assert response.status_code == 200, response.text
                assert response.headers["cache-control"] == "no-store"
                assert response.json() == [expected]
                assert client.get(path, headers=player).status_code == 403

        for path in (pins_path, ideas_path):
            assert client.get(path, headers=OWNER).status_code == 404
            assert client.get(path.replace("scene%3Agate", "scene%3Ahall"), headers=OWNER).json() == []
