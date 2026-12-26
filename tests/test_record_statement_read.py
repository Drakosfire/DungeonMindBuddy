"""Subject discovery under the same no-snapshot guards as statement publication."""

from dataclasses import replace

import pytest

from apps.live_control_server.integrations.dungeonmind import native_document_support as documents
from apps.live_control_server.services import record_statement_read as reader
from tests.test_native_recap_source_admission import native_core_dsn as native_core_dsn
from tests.test_record_statement_write import CONFIRM, _packet, converted as converted
from tests.test_source_statements import GM, extension_client


def _save(lane, api):
    if hasattr(lane, "saved"):
        return lane.saved["result"]
    saved = api.post(CONFIRM, json=_packet(api, lane.selection.model_dump()))
    assert saved.status_code == 200, saved.text
    return saved.json()["result"]


def _get(lane, api, revision, campaign="c1"):
    url = f"/api/live/source-statements/{lane.world.world_id}/subjects/{lane.ids['B']}"
    return api.get(url, params={"revision_id": revision, "campaign_id": campaign})


@pytest.mark.parametrize("converted", [
    "saved", "extension-saved", "native", "record-v1", "record-v2",
], indirect=True)
def test_subject_pins_the_exact_admitted_statement(converted, monkeypatch):
    lane, root, api, advance = converted
    result = _save(lane, api)
    revision = result["receipt"]["published_revision_id"]
    latest = advance("later")
    bundle = result["bundle"]
    seen = []
    original = reader.open_record_object_if_active

    def traced(db, **options):
        assert options["expand_related"] is False
        seen.append((options["entity_id"], options["revision_id"]))
        return original(db, **options)

    monkeypatch.setattr(reader, "open_record_object_if_active", traced)
    for pin in (latest, revision):
        seen.clear()
        response = _get(lane, api, pin)
        assert response.status_code == 200, response.text
        assert response.json() == {
            "status": "complete", "space_id": lane.world.world_id, "campaign_id": "c1",
            "revision_id": pin, "entity_id": lane.ids["B"], "gap_codes": [],
            "statements": [{**bundle, "revision_id": pin}], "universal_absence_claimed": False,
        }
        assert seen == [(lane.ids["B"], pin), (bundle["statement_id"], pin)]

    seen.clear()
    with extension_client(replace(GM, role="player")) as player:
        for hidden in (_get(lane, player, revision), _get(lane, api, revision, "c2")):
            assert hidden.status_code == 200, hidden.text
            assert hidden.json()["status"] == "no_visible_statements"
            assert hidden.json()["statements"] == []
            assert not hidden.json()["universal_absence_claimed"]
    assert seen == [(lane.ids["B"], revision)] * 2

    lane.repo.withdraw_native_source(space_id=lane.world.world_id, source_artifact_id=root.source_artifact_id,
                                     source_revision_id=root.source_revision_id)
    for pin in (revision, latest):
        withdrawn = _get(lane, api, pin)
        assert withdrawn.status_code == 200, withdrawn.text
        assert not withdrawn.json()["statements"]
        assert bundle["payload"]["quote"] not in withdrawn.text


@pytest.mark.parametrize("converted", ["record-v1"], indirect=True)
@pytest.mark.parametrize("change", ["binding", "source", "document", "outage"])
def test_subject_rechecks_authority_after_bundle_verification(converted, monkeypatch, change):
    from application_state.errors import ApplicationStateUnavailableError

    lane, root, api, _ = converted
    result = _save(lane, api)
    original = reader.RecordStatements.bundle
    checked = []

    def interrupt(records, key):
        verified = original(records, key)
        checked.append(key)
        if change == "binding":
            monkeypatch.setattr(reader.native, "binding", lambda _: {**records.bound, "binding_version": 2})
        elif change == "source":
            lane.repo.withdraw_native_source(space_id=lane.world.world_id, source_artifact_id=root.source_artifact_id,
                                             source_revision_id=root.source_revision_id)
        elif change == "document":
            monkeypatch.setattr(documents, "document_support_restrictions", lambda _, pairs: (False,) * len(pairs))
        else:
            def unavailable(*_):
                raise ApplicationStateUnavailableError("private document outage")

            monkeypatch.setattr(documents, "document_support_restrictions", unavailable)
        return verified

    monkeypatch.setattr(reader.RecordStatements, "bundle", interrupt)
    response = _get(lane, api, result["receipt"]["published_revision_id"])
    assert checked == [result["bundle"]["statement_id"]]
    assert response.status_code == 409, response.text
    assert response.json()["detail"]["code"] == "statement_read_unavailable"
    assert "private" not in response.text and result["bundle"]["payload"]["quote"] not in response.text


@pytest.mark.parametrize("converted", ["record-v1"], indirect=True)
@pytest.mark.parametrize("broken", ["converted", "extension"])
def test_subject_keeps_verified_sibling_when_one_proof_fails(converted, monkeypatch, broken):
    from dungeonmind.domain.errors import PersistenceIntegrityError
    from dungeonmind.infrastructure.postgres import record_converted_passage, record_extension_passage

    lane, _, api, _ = converted
    extended = _save(lane, api)
    lane.selection = lane.original.model_copy(update={
        "expected_parent_revision_id": extended["receipt"]["published_revision_id"],
    })
    original = _save(lane, api)
    revision = original["receipt"]["published_revision_id"]
    monkeypatch.setattr(lane.repo, "get_publication_receipt", lambda *_: pytest.fail("legacy receipt fallback"))
    before = _get(lane, api, revision)
    assert before.status_code == 200 and len(before.json()["statements"]) == 2

    def unavailable(*_args, **_kwargs):
        raise PermissionError("private passage details")

    if broken == "converted":
        def damaged(*_args, **_kwargs):
            raise PersistenceIntegrityError("private receipt fingerprint")

        monkeypatch.setattr(record_converted_passage, "read_converted_passage", damaged)
        valid, omitted = extended, original
    else:
        monkeypatch.setattr(record_extension_passage, "read_record_extension_passage", unavailable)
        valid, omitted = original, extended
    after = _get(lane, api, revision)
    assert after.status_code == 200, after.text
    assert after.json()["status"] == "partial"
    assert after.json()["gap_codes"] == ["statement_bundle_unavailable"]
    assert after.json()["statements"] == [{**valid["bundle"], "revision_id": revision}]
    assert "private" not in after.text and omitted["bundle"]["payload"]["quote"] not in after.text
