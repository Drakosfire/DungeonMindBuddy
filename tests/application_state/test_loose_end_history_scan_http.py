"""Bound a resumable historical scan through the real GM API with a synthetic provider."""

from uuid import uuid4

from application_state.content import pages
from application_state.loose_ends.history_scan_types import HistoricalAnalysis, RecapObservations
from apps.live_control_server.routes import loose_ends
from tests.application_state.test_loose_end_history_scope_http import _save
from tests.application_state.test_loose_ends_http import OWNER, WORLD, _client, _seed

HISTORY = WORLD + "/history"


def test_history_scan_persists_steps_and_binds_later_evidence_before_the_cutoff(application_state_dsn, monkeypatch):
    _seed(application_state_dsn)
    client = _client(monkeypatch)
    world = "lantern-reach"
    _, early = _save(world, "old", 1, "Quay", "The porter promised a parcel and ongoing care.")
    final, later = _save(world, "new", 1, "Market", "The parcel arrived.\nThe summons came.\nSECRET LATER OUTCOME")
    other = _save(world, "new", 1, "Unsequenced note", "OTHER ACCOUNT AFTER UNKNOWN POINT.")
    _save(world, "new", 2, "Following day", "FUTURE SESSION CONTENT.")
    called = []

    def infer(schema, instructions, packet, *, authorize):
        authorize()
        called.append(packet)
        assert all(marker not in str(packet) for marker in (
            "SECRET LATER", "OTHER ACCOUNT", "FUTURE SESSION", str(later.work_revision_id), str(other[0].page.work_object_id),
        ))
        if schema is RecapObservations:
            statement = packet["lines"][0]["text"]
            kind = "progress" if "arrived" in statement else "commitment"
            return RecapObservations.model_validate({"observations": [
                {"kind":kind, "statement":statement, "lines":[1]},
            ]}), {"provider": "synthetic", "input_tokens": 1}
        assert schema is HistoricalAnalysis
        assert [item["campaign_order"] for item in packet["observations"]] == [1, 2]
        return HistoricalAnalysis.model_validate({"findings":[{
            "title":"The porter’s care obligation", "status":"partial",
            "explanation":"The parcel arrived. Further care remains open at the cutoff.",
            "onset":["1.1"], "developments":["2.1"],
        }]}), {"provider": "synthetic", "output_tokens": 1}

    monkeypatch.setattr(loose_ends, "infer_history", infer)
    scan_id = str(uuid4())
    create = {
        "scan_id": scan_id, "question": "What can the party do tomorrow?",
        "scope": {
            "campaigns": [{"campaign_id": key, "first_session": 1, "last_session": 1} for key in ("old", "new")],
            "cutoff": {"document_id": str(final.page.work_object_id), "work_revision_id": str(later.work_revision_id),
                       "through": "The summons came."},
        },
        "expected_revisions": [str(early.work_revision_id), str(later.work_revision_id)],
    }
    denied = {"Origin": OWNER["Origin"], "X-Test-Subject": "player"}
    start = HISTORY + "/scans"
    step = f"{start}/{scan_id}/advance"
    latest = HISTORY + "/latest"
    assert client.post(start, headers=denied, json=create).status_code == 403
    assert client.post(start, headers=OWNER, json={**create, "expected_revisions": []}).status_code == 409
    response = client.post(start, headers=OWNER, json=create)
    assert response.status_code == 200, response.text
    assert response.json()["progress"]["read"] == 0
    assert response.json()["scope"]["excluded_final_recaps"] == 1
    assert called == []
    assert client.post(step, headers=OWNER).json()["progress"]["read"] == 1

    client.close()
    client = _client(monkeypatch)
    assert client.get(latest, headers=denied).status_code == 403
    assert client.get(latest.replace("lantern-reach", "river-reach"), headers=OWNER).json() is None
    assert client.get(latest, headers=OWNER).json()["progress"]["read"] == 1
    assert client.post(start, headers=OWNER, json=create).json()["progress"]["read"] == 1
    assert client.post(step, headers=OWNER).json()["progress"]["read"] == 2
    finished = client.post(step, headers=OWNER)
    assert finished.status_code == 200, finished.text
    finding, = finished.json()["findings"]
    assert finding["status"] == "partial"
    assert finding["evidence"][0]["excerpt"] == "The porter promised a parcel and ongoing care."
    assert finding["later_evidence"][0]["excerpt"] == "The parcel arrived."
    assert finding["later_evidence"][0]["work_revision_id"] == str(later.work_revision_id)
    assert client.post(step, headers=OWNER).json() == finished.json()
    assert len(called) == 3
    assert client.get(WORLD, headers=OWNER).json() == []

    pages.update_page(str(final.page.work_object_id), world_id=world, expected_revision=final.page.object_revision,
                      status="discarded")
    blocked = client.get(latest, headers=OWNER)
    assert blocked.status_code == 409
    assert "The parcel arrived." not in blocked.text
