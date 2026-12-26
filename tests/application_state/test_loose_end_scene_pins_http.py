"""Private scene cues follow admitted card identity between Prep and Run."""

from uuid import uuid4

from application_state.play.service import get_world_play_run_aggregate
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
