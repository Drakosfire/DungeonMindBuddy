"""Check GM contextual evidence and private idea pins through mounted Adventure routes."""

from uuid import UUID, uuid4

from application_state.loose_ends.history_scan_types import HistoricalAnalysis, HistoricalLinkReview, RecapObservations
from application_state.loose_ends.opportunities import IdeaSelections, OpportunitySearch
from application_state.play.lifecycle import set_world_play_session_trash
from application_state.play.service import get_world_play_run_aggregate
from apps.live_control_server.routes import loose_ends
from tests.application_state.session_encounter_helpers import historical_world_run
from tests.application_state.test_loose_end_history_scope_http import _save
from tests.application_state.test_loose_ends_http import OWNER, WORLD, _change, _client, _seed
from tests.application_state.test_play_runtime_world_runs_postgres import _create_world_plan


def test_saved_scene_opportunity_preserves_recorded_evidence_and_gm_decisions(application_state_dsn, monkeypatch):
    _seed(application_state_dsn)
    client = _client(monkeypatch)
    world = "lantern-reach"
    document, revision = _create_world_plan(world)
    run_id = str(uuid4())
    historical_world_run(world_id=world, run_id=run_id, playable_artifact_id=document.work_object_id,
                         expected_playable_revision=revision.revision_n,
                         expected_playable_content_sha256=revision.content_sha256)
    unchanged = get_world_play_run_aggregate(world_id=world, run_id=run_id)
    recap, saved = _save(world, "demo", 1, "Market recap", "\n".join([
        "Rin won a paper kite.", "QUASAR SEAL.", "An attendant announced the win.",
        "Rin received the prize. The bell ended the fair.", "FUTURE.",
    ]))
    _save("river-reach", "demo", 1, "Foreign recap", "FOREIGN.")
    parked_id = str(uuid4())
    _change(client, {"action": "create", "thread_id": parked_id, "title": "PARKED IDEA"})
    parked = _change(client, {"action": "set_aside", "thread_id": parked_id, "version": 1})
    _change(client, {"action": "create", "thread_id": str(uuid4()), "title": "COSMOLOGY FORMULA"})
    offered = []

    def infer(schema, instructions, packet, *, authorize):
        authorize()
        assert all(marker not in str(packet) for marker in ("FUTURE.", "FOREIGN.", "PARKED IDEA"))
        if schema is RecapObservations:
            return RecapObservations(observations=[{
                "kind": "fulfilled", "statement": "Rin won a paper kite.", "lines": [1],
            }, {
                "kind": "related_event", "statement": "QUASAR SEAL.", "lines": [2],
            }, {
                "kind": "progress", "statement": "An attendant announced the win.", "lines": [3],
            }, {
                "kind": "fulfilled", "statement": "Rin received the prize.", "lines": [4],
            }]), {}
        if schema is HistoricalAnalysis:
            return HistoricalAnalysis(findings=[{
                "title": "Rin’s prize", "status": "fulfilled", "explanation": "Rin received the prize.",
                "onset": ["1.1"], "developments": ["1.2", "1.3", "1.4"],
            }]), {}
        if schema is HistoricalLinkReview:
            return HistoricalLinkReview(decisions=[{"finding": 1, "supported": True}]), {}
        if schema is OpportunitySearch:
            assert set(packet) == {"adventure_focus", "scene_preparation"}
            return OpportunitySearch(terms=["kite", "paper models"]), {}
        assert schema is IdeaSelections
        assert "question" not in packet
        assert "QUASAR SEAL" not in str(packet)
        assert "COSMOLOGY FORMULA" not in str(packet)
        assert packet["scene_preparation"]["title"]
        assert packet["tracked_work"] == []
        observation, announcement, payoff = packet["recap_observations"]
        assert observation["session"] == 1
        assert announcement["id"] == "1.3"
        assert payoff["id"] == "1.4"
        assert packet["related_historical_findings"][0]["status"] == "fulfilled"
        offered.append(packet)
        return IdeaSelections(suggestions=[{
            "title": "A kite at the gate", "why_now": "The group is meeting near the gate.",
            "idea": "Ask whether Rin still has the kite and wants to fly it.",
            "evidence_ids": [observation["id"]], "tracked_id": None,
        }]), {}

    monkeypatch.setattr(loose_ends, "infer_history", infer)
    scope = {
        "campaigns": [{"campaign_id": "demo", "first_session": 1, "last_session": 1}],
        "cutoff": {"document_id": str(recap.page.work_object_id), "work_revision_id": str(saved.work_revision_id),
                   "through": "The bell ended the fair."},
    }
    history = WORLD + "/history"
    review = client.post(history + "/review", headers=OWNER, json=scope).json()
    scan_id = str(uuid4())
    assert client.post(history + "/scans", headers=OWNER, json={
        "scan_id": scan_id, "scope": scope, "review_digest": review["review_digest"],
    }).status_code == 200
    step = f"{history}/scans/{scan_id}/advance"
    assert client.post(step, headers=OWNER).status_code == 200
    assert client.post(step, headers=OWNER).json()["findings"] is None
    assert client.post(step, headers=OWNER).json()["findings"][0]["status"] == "fulfilled"

    scene = {"surface": "prep", "work_id": str(document.work_object_id), "scene_id": "scene:gate",
             "source_revision": document.object_revision}
    body = {"focus": "Look for a chance to fly kites at the gate", "scene": scene}
    path = WORLD + "/opportunities"
    denied = {"Origin": OWNER["Origin"], "X-Test-Subject": "player"}
    assert client.post(path, headers=denied, json=body).status_code == 403
    assert client.post(path.replace(world, "river-reach"), headers=OWNER, json=body).status_code == 404
    assert client.post(path, headers=OWNER, json={"focus": "   "}).status_code == 422
    assert client.post(path, headers=OWNER, json={
        **body, "scene": {**scene, "source_revision": document.object_revision + 1},
    }).status_code == 409
    assert offered == []
    response = client.post(path, headers=OWNER, json=body)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    assert response.json()["reviewed_recaps"] == 1
    idea, = response.json()["suggestions"]
    assert idea["tracked_thread_id"] is None
    assert idea["evidence"][0]["excerpt"] == "Rin won a paper kite."
    assert idea["evidence"][0]["work_revision_id"] == str(saved.work_revision_id)
    assert "still has" in idea["idea"]

    prep_path = f"{WORLD}/scene-pins/prep/{document.work_object_id}/scene%3Agate/ideas"
    run_path = f"{WORLD}/scene-pins/run/{run_id}/scene%3Agate/ideas"
    cue = {"cue_id": str(uuid4()), "title": idea["title"], "cue": idea["idea"]}
    assert client.post(prep_path, headers=denied, json=cue).status_code == 403
    assert client.post(prep_path, headers=OWNER, json=cue).json() == [cue]
    assert client.post(prep_path, headers=OWNER, json=cue).json() == [cue]
    assert client.get(f"{WORLD}/{parked_id}", headers=OWNER).json() == parked
    assert len(client.get(WORLD, headers=OWNER).json()) == 2
    tracked = _change(client, {"action": "create", "thread_id": cue["cue_id"], "title": idea["title"]})
    linked = client.post(prep_path.removesuffix("/ideas"), headers=OWNER, json={
        "thread_id": cue["cue_id"], "pinned": True, "cue": "Check the distinct tracked record.",
    })
    assert linked.status_code == 200, linked.text
    assert client.get(prep_path, headers=OWNER).json() == [cue]

    client.close()
    client = _client(monkeypatch)
    assert client.get(run_path, headers=OWNER).json() == [cue]
    assert client.get(run_path, headers=denied).status_code == 403
    run_scene = {**scene, "surface": "run", "work_id": run_id,
                 "source_revision": str(revision.work_revision_id)}
    _change(client, {"action": "set_aside", "thread_id": cue["cue_id"], "version": tracked["thread"]["version"]})
    refreshed = client.post(path, headers=OWNER, json={**body, "scene": run_scene})
    assert refreshed.status_code == 200, refreshed.text
    assert refreshed.json() == response.json()
    assert client.delete(f"{run_path}/{cue['cue_id']}", headers=OWNER).json() == []
    assert client.get(prep_path, headers=OWNER).json() == []
    assert client.get(f"{WORLD}/{parked_id}", headers=OWNER).json() == parked
    assert client.get(prep_path.removesuffix("/ideas"), headers=OWNER).json() == linked.json()
    assert len(client.get(WORLD, headers=OWNER).json()) == 3
    assert get_world_play_run_aggregate(world_id=world, run_id=run_id) == unchanged
    set_world_play_session_trash(world_id=world, run_id=UUID(run_id), expected_revision=unchanged.run.run_revision,
                                 expected_content_revision=0, restore=False)
    assert client.post(path, headers=OWNER, json={**body, "scene": run_scene}).status_code == 409
    assert client.post(path.replace(world, "river-reach"), headers=OWNER,
                       json={**body, "scene": run_scene}).status_code == 404
