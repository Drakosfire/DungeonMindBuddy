"""Authenticated source statement writes in a disposable, converted Core database."""

import hashlib
import re
from copy import deepcopy
from dataclasses import replace

import pytest
from dungeonmind.contracts.vnext.native_source import NativeTextSourceAdmissionV1
from dungeonmind.infrastructure.postgres import vnext_knowledge
from dungeonmind.infrastructure.postgres.record_conversion import convert_record_history
from dungeonmind.infrastructure.postgres.record_import import import_record_history
from dungeonmind.infrastructure.postgres.record_source import RecordSourceCommand

from apps.live_control_server.integrations.dungeonmind import native_registry_source as native
from graph_memory.vnext.domain_runtime import (
    dungeonbuddy_dnd5e_custom_predicate_profile,
    dungeonbuddy_world_domain_contract,
)
from tests.test_native_recap_source_admission import native_core_dsn as native_core_dsn
from tests.test_source_statements import (
    BODY, GM, NOW, extension_client, historical_statement, make_lane,
)

EXTEND = "/api/live/source-statements/extend-evidence"
RECORD = {"Accept": "application/json;profile=dm_native_source_evidence_extension_receipt_v2, application/json"}
PREPARE = "/api/live/source-statements/prepare"
CONFIRM = "/api/live/source-statements/confirm"


def convert_lane(db, space, parent):
    pin = dict(space_id=space, expected_head_revision_id=parent)
    with db.transaction() as conn:
        # Only the function-scoped synthetic database created by native_core_dsn.
        if not re.fullmatch(r"dmb_recap_source_test_[a-f0-9]{12}", conn.info.dbname):
            pytest.fail("requires an isolated Core fixture")
    report = import_record_history(db, **pin)
    assert convert_record_history(db, **pin) == report


@pytest.fixture
def converted(native_core_dsn, application_state_dsn, tmp_path, monkeypatch, request):
    scenario = getattr(request, "param", "native")
    monkeypatch.setattr(native.config, "world_graph_authority_database_url", lambda: native_core_dsn)
    repo = native.repository()
    db = repo.record_database
    if scenario == "saved-recap":
        lane = make_lane(tmp_path, monkeypatch, repo=repo, narrow=True,
                         source_classification="dungeonbuddy.source:session_recap")
        clause = BODY.split(";", 1)[0].encode()
        lane.selection = lane.selection.model_copy(update={
            "end_byte": len(clause), "clause_sha256": hashlib.sha256(clause).hexdigest(),
        })
        scenario = "saved"
    else:
        lane = make_lane(tmp_path, monkeypatch, repo=repo, narrow=True)
    if scenario == "unrelated-epoch":
        with monkeypatch.context() as other_patch:
            other = make_lane(tmp_path, other_patch, repo=repo, narrow=True)
            lane.other_root = repo.get_native_source_admission_receipt(
                other.world.world_id, other.selection.source_admission_id,
            )
        scenario = "writer-v1"
    space = lane.world.world_id
    admission = lane.selection.source_admission_id
    original = lane.selection
    first_end = lane.selection.end_byte
    if scenario.startswith("extension-"):
        from tests.test_source_statements import extension_request, extension_selection

        lane.extension_request = extension_request(lane).model_dump(mode="json")
        with extension_client() as api:
            old = api.post(EXTEND, json=lane.extension_request)
            assert old.status_code == 200, old.text
            lane.extra = old.json()["receipt"]
        lane.selection = extension_selection(lane, lane.extra)
        scenario = scenario.removeprefix("extension-")
    parent = lane.selection.expected_parent_revision_id
    if scenario == "pending":
        with extension_client() as api:
            unavailable = api.post(PREPARE, json=lane.selection.model_dump())
        assert unavailable.status_code == 409, unavailable.text
        assert unavailable.json()["detail"]["code"] == "statement_storage_unavailable"
        assert repo.get_head(space).head_revision_id == parent
    if scenario in ("pending", "saved"):
        lane.before, lane.saved = historical_statement(lane, committed=scenario == "saved")
        if lane.saved is not None:
            parent = lane.saved["result"]["receipt"]["published_revision_id"]
        else:
            with extension_client() as api:
                refused = api.post(CONFIRM, json=lane.before.model_dump(mode="json"))
            assert refused.status_code == 409, refused.text
            assert refused.json()["detail"]["code"] == "statement_storage_unavailable"
            assert repo.get_head(space).head_revision_id == parent
    convert_lane(db, space, parent)

    raw = BODY.encode()
    end = first_end
    request = NativeTextSourceAdmissionV1(
        space_id=space, admission_id="source:statement", expected_parent_revision_id=parent, created_at=NOW,
        body_text=BODY, expected_body_sha256=lane.selection.source_sha256, source_classification="test:authored_text",
        authority="primary", visibility={"kind": "public"},
        origin={"namespace": "test.document", "object_id": "second", "revision_id": "2"},
        spans=[dict(client_ref=key, evidence_role="support", start_byte=start, end_byte=stop,
                    expected_slice_sha256=hashlib.sha256(raw[start:stop]).hexdigest())
               for key, start, stop in (("first", 0, end), ("second", end, len(raw)))],
    )
    source = RecordSourceCommand(request, dungeonbuddy_world_domain_contract(),
                                 dungeonbuddy_dnd5e_custom_predicate_profile(), lambda *_: True)

    def advance(key):
        other = request.model_copy(update=dict(
            admission_id="source:" + key, expected_parent_revision_id=repo.get_head(space).head_revision_id,
            origin=request.origin.model_copy(update=dict(object_id=key)),
        ))
        step = replace(source, request=other)
        step.dispatch(db, step.prepare(db))
        return repo.get_head(space).head_revision_id

    publish = scenario.startswith("record-")
    scenario = scenario.replace("writer-", "record-")
    if scenario.startswith("record-"):
        from tests.test_source_statements import extension_request

        extra = extension_request(lane)
    if scenario == "record-v2":
        request = request.model_copy(update={"spans": request.spans[:1]})
        source = replace(source, request=request)
    if scenario in ("native", "record-v2"):
        intent = source.prepare(db)
        source.dispatch(db, intent)
        receipt = source.read(db, intent)
        lane.selection = lane.selection.model_copy(update={
            "expected_parent_revision_id": advance("between"), "source_admission_id": request.admission_id,
            "evidence_ref_id": receipt.bindings[0].evidence_ref_id,
        })
    else:
        receipt = repo.get_native_source_admission_receipt(space, admission)
        if scenario == "later":
            lane.selection = lane.selection.model_copy(update={"expected_parent_revision_id": advance("between")})
    if scenario.startswith("record-"):
        parent = repo.get_head(space).head_revision_id
        values = extra.model_dump(mode="json")
        values.update(
            original_admission_id=receipt.publication_receipt.publication_id,
            source_artifact_id=receipt.source_artifact_id, source_revision_id=receipt.source_revision_id,
            expected_parent_revision_id=parent, expected_source_authority_epoch=repo.open_native_source_view(space).epoch,
        )
        lane.extension_request = values
    with monkeypatch.context() as guard, extension_client() as api:
        guard.setattr(repo, "_read_record_graph", lambda *_: pytest.fail("whole record graph"))
        for name in ("_read_revision", "_reconstruct", "_insert_revision", "_insert_artifact"):
            guard.setattr(vnext_knowledge, name, lambda *_a, **_k: pytest.fail("snapshot path"))
        lane.allow_catalog_reads = guard.undo
        if publish:
            from tests.test_source_statements import extension_selection

            response = api.post(EXTEND, json=lane.extension_request, headers=RECORD)
            assert response.status_code == 200, response.text
            lane.extra = response.json()["receipt"]
            lane.original = original
            lane.extraction = lane.selection
            lane.selection = extension_selection(lane, lane.extra)
            if scenario == "record-v2":
                later = advance("after-extension")
                lane.selection = lane.selection.model_copy(update={"expected_parent_revision_id": later})
        yield lane, receipt, api, advance


def _packet(api, body):
    response = api.post(PREPARE, json=body)
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "prepared"
    return {key: response.json()[key] for key in ("envelope", "prepared", "token")}


def test_save_replay_and_withdrawal(converted):
    lane, receipt, api, advance = converted
    space = lane.world.world_id
    body = lane.selection.model_dump()
    parent = body["expected_parent_revision_id"]
    for change in (dict(evidence_ref_id=receipt.bindings[1].evidence_ref_id),
                   dict(referents=["ent:missing"]), dict(source_sha256="0" * 64)):
        assert api.post(PREPARE, json={**body, **change}).status_code == 409
    packet = _packet(api, body)
    other = _packet(api, body)
    assert packet["prepared"]["parent"]["header_sha256"] != receipt.publication_receipt.header_sha256
    altered = deepcopy(packet)
    altered["envelope"]["payload"]["meaning"] = "different"
    assert api.post(CONFIRM, json=altered).status_code == 409
    assert lane.repo.get_head(space).head_revision_id == parent
    reply = api.post(CONFIRM, json=packet)
    assert reply.status_code == 200, reply.text
    saved = reply.json()
    assert saved["status"] == "committed" and not saved["recovered"]
    result = saved["result"]
    assert result["bundle"]["payload"] == packet["envelope"]["payload"]
    assert len(result["bindings"]) == 4
    child = result["receipt"]["published_revision_id"]
    assert lane.repo.get_head(space).head_revision_id == child
    later = advance("later")
    for url, request in ((CONFIRM, packet), (CONFIRM, other), (PREPARE, body)):
        replay = api.post(url, json=request)
        assert replay.status_code == 200, replay.text
        assert replay.json() == {**saved, "recovered": True}
    assert api.post(PREPARE, json={**body, "meaning": "different"}).status_code == 409
    assert lane.repo.get_head(space).head_revision_id == later
    lane.repo.withdraw_native_source(space_id=space, source_artifact_id=receipt.source_artifact_id,
                                     source_revision_id=receipt.source_revision_id)
    unavailable = api.post(CONFIRM, json=packet)
    assert unavailable.status_code == 409 and body["meaning"] not in unavailable.text


@pytest.mark.parametrize("converted", ["native", "extension-later", "record-v2"], indirect=True)
def test_changed_parent_blocks_dispatch(converted):
    lane, _, api, advance = converted
    packet = _packet(api, lane.selection.model_dump())
    current = advance("concurrent")
    assert api.post(CONFIRM, json=packet).status_code == 409
    assert lane.repo.get_head(lane.world.world_id).head_revision_id == current


def test_one_person_in_both_roles_recovers_after_lost_result(converted, monkeypatch):
    from dungeonmind.domain.errors import PersistenceUnavailableError
    from apps.live_control_server.services import record_statement_write as writer

    lane, _, api, _ = converted
    body = lane.selection.model_dump()
    body["referents"] = [body["reporter"]]
    packet = _packet(api, body)
    with extension_client(replace(GM, subject="other")) as other:
        assert other.post(CONFIRM, json=packet).status_code == 409
    assert lane.repo.get_head(lane.world.world_id).head_revision_id == body["expected_parent_revision_id"]
    recover = writer._recover

    def interrupt(repo, review, saved=None):
        if saved is not None:
            raise PersistenceUnavailableError("lost response")
        return recover(repo, review)

    with monkeypatch.context() as patch:
        patch.setattr(writer, "_recover", interrupt)
        failed = api.post(CONFIRM, json=packet)
        assert failed.status_code == 409 and failed.json()["detail"]["retry_original_packet"]
    child = lane.repo.get_head(lane.world.world_id).head_revision_id
    assert child != body["expected_parent_revision_id"]
    monkeypatch.setattr(writer.WorldChangeCommitter, "commit_prepared_change",
                        lambda *_: pytest.fail("repeated dispatch"))
    saved = api.post(CONFIRM, json=packet)
    assert saved.status_code == 200 and saved.json()["recovered"], saved.text
    assert saved.json()["result"]["receipt"]["published_revision_id"] == child


def test_target_withdrawal_after_review_blocks_dispatch(converted):
    lane, _, api, _ = converted
    space = lane.world.world_id
    packet = _packet(api, lane.selection.model_dump())
    names = lane.repo.get_native_source_admission_receipt(space, "source:narrow")
    lane.repo.withdraw_native_source(space_id=space, source_artifact_id=names.source_artifact_id,
                                     source_revision_id=names.source_revision_id)
    assert api.post(CONFIRM, json=packet).status_code == 409
    assert api.post(PREPARE, json=lane.selection.model_dump()).status_code == 409
    assert lane.repo.get_head(space).head_revision_id == lane.selection.expected_parent_revision_id


@pytest.mark.parametrize("converted", ["native", "record-v1", "record-v2"], indirect=True)
def test_epoch_change_between_dispatch_and_worldkeeper_readback(converted, monkeypatch):
    from worldkeeper.integrations.dungeonmind.record_commit import DungeonMindRecordCommitAuthority

    lane, _, api, advance = converted
    packet = _packet(api, lane.selection.model_dump())
    witness = DungeonMindRecordCommitAuthority._read_witness
    committed = []

    def change_epoch(self, prepared, intent, readback):
        child = lane.repo.get_head(lane.world.world_id).head_revision_id
        if child == intent.expected_published_revision_id:
            committed.append(child)
            advance("after-dispatch")
        return witness(self, prepared, intent, readback)

    with monkeypatch.context() as patch:
        patch.setattr(DungeonMindRecordCommitAuthority, "_read_witness", change_epoch)
        reply = api.post(CONFIRM, json=packet)
        assert reply.status_code == 409 and reply.json()["detail"]["retry_original_packet"]
        assert lane.selection.meaning not in reply.text
    recovered = api.post(CONFIRM, json=packet)
    assert recovered.status_code == 200 and recovered.json()["recovered"], recovered.text
    assert committed == [recovered.json()["result"]["receipt"]["published_revision_id"]]


@pytest.mark.parametrize("converted", ["record-v1", "record-v2"], indirect=True)
def test_subject_omits_unverifiable_extension_without_exposing_details(converted, monkeypatch):
    from dungeonmind.domain.errors import PersistenceIntegrityError
    from dungeonmind.infrastructure.postgres import record_extension_passage

    lane, _, api, _ = converted
    packet = _packet(api, lane.selection.model_dump())
    saved = api.post(CONFIRM, json=packet)
    assert saved.status_code == 200, saved.text
    revision = saved.json()["result"]["receipt"]["published_revision_id"]
    url = f"/api/live/source-statements/{lane.world.world_id}/subjects/{lane.ids['B']}"
    params = {"revision_id": revision, "campaign_id": lane.selection.campaign_id}
    opened = api.get(url, params=params)
    assert opened.status_code == 200 and opened.json()["status"] == "complete"
    assert opened.json()["statements"][0]["payload"] == packet["envelope"]["payload"]

    for error in (PermissionError, PersistenceIntegrityError):
        def refuse(*args, failure=error, **kwargs):
            raise failure("private extension proof details")

        monkeypatch.setattr(record_extension_passage, "read_record_extension_passage", refuse)
        response = api.get(url, params=params)
        assert response.status_code == 200 and response.json()["status"] == "partial"
        assert response.json()["gap_codes"] == ["statement_bundle_unavailable"]
        assert response.json()["statements"] == []
        assert "private extension proof details" not in response.text
        assert lane.selection.meaning not in response.text
        assert packet["envelope"]["payload"]["quote"] not in response.text


def test_integrity_details_do_not_escape_routes(converted, monkeypatch):
    from dungeonmind.domain.errors import PersistenceIntegrityError
    from apps.live_control_server.services import record_statement_write as writer

    lane, _, api, _ = converted
    body = lane.selection.model_dump()
    packet = _packet(api, body)

    def corrupt(*args, **kwargs):
        raise PersistenceIntegrityError("internal proof details")

    monkeypatch.setattr(writer, "open_record_passage_if_active", corrupt)
    for route, request in ((PREPARE, body), (CONFIRM, packet)):
        response = api.post(route, json=request)
        assert response.status_code == 409
        assert "internal proof details" not in response.text
        assert body["meaning"] not in response.text
    assert lane.repo.get_head(lane.world.world_id).head_revision_id == body["expected_parent_revision_id"]


@pytest.mark.parametrize("window", ["after_head", "after_lookup"])
def test_concurrent_winner_recovered_before_stale_refusal(converted, monkeypatch, window):
    from apps.live_control_server.services import record_statement_write as writer

    lane, _, api, _ = converted
    packet = _packet(api, lane.selection.model_dump())
    original = writer.read_record_allocation_if_active
    winner = []

    def race(*args, **kwargs):
        monkeypatch.setattr(writer, "read_record_allocation_if_active", original)
        if window == "after_lookup":
            absent = original(*args, **kwargs)
            assert absent.publication is None
        with extension_client() as concurrent:
            response = concurrent.post(CONFIRM, json=packet)
            assert response.status_code == 200, response.text
            winner.append(response.json()["result"])
        monkeypatch.setattr(writer.WorldChangeCommitter, "commit_prepared_change",
                            lambda *_: pytest.fail("duplicate dispatch"))
        return absent if window == "after_lookup" else original(*args, **kwargs)

    monkeypatch.setattr(writer, "read_record_allocation_if_active", race)
    response = api.post(CONFIRM, json=packet)
    assert response.status_code == 200 and response.json()["recovered"], response.text
    assert winner == [response.json()["result"]]


@pytest.mark.parametrize("converted", ["original", "later", "extension-original", "extension-later"], indirect=True)
def test_use_original_passage_without_republishing(converted):
    lane, receipt, api, advance = converted
    space = lane.world.world_id
    body = lane.selection.model_dump()
    parent = body["expected_parent_revision_id"]
    packet = _packet(api, body)
    proof = packet["prepared"]["parent"]
    if hasattr(lane, "extra"):
        from dungeonmind.domain.canonical import canonical_sha256

        assert packet["prepared"]["schema"] == "dmb_statement_converted_extension_v1"
        assert proof["extension_id"] == lane.extra["extension_id"]
        assert proof["extension_sha256"] == canonical_sha256(lane.extra)
        assert packet["envelope"]["payload"]["proof"] == {
            "source_evidence_extension_id": proof["extension_id"],
            "evidence_ref_id": lane.selection.evidence_ref_id,
        }
        for field, value in (("extension_id", "other"), ("extension_sha256", "0" * 64)):
            changed = deepcopy(packet)
            changed["prepared"]["parent"][field] = value
            assert api.post(CONFIRM, json=changed).status_code == 409
    else:
        assert packet["prepared"]["schema"] == "dmb_statement_converted_passage_v1"
    assert proof["publication_id"] == receipt.admission_id
    assert proof["parent_revision_id"] == parent
    assert packet["envelope"]["parent_context"]["converted_parent_sha256"] == proof["parent_envelope_sha256"]
    assert "source_header_sha256" not in proof
    changed = deepcopy(packet)
    changed["prepared"]["parent"]["admission_sha256"] = "0" * 64
    assert api.post(CONFIRM, json=changed).status_code == 409
    assert lane.repo.get_head(space).head_revision_id == parent
    response = api.post(CONFIRM, json=packet)
    assert response.status_code == 200, response.text
    saved = response.json()
    assert not saved["recovered"]
    result = saved["result"]
    assert result["bundle"]["payload"] == packet["envelope"]["payload"]
    assert result["receipt"]["expected_parent_revision_id"] == parent
    assert result["receipt"]["schema_version"] == "dm_knowledge_publication_receipt_v2"
    with lane.repo.record_database.transaction() as conn:
        rows = conn.execute(
            """SELECT kind, count(*) AS n FROM dungeonmind.knowledge_record_versions
               WHERE space_id=%s AND start_at=(SELECT event_id FROM dungeonmind.knowledge_head_events
               WHERE space_id=%s AND target_revision_id=%s) GROUP BY kind""",
            (space, space, result["receipt"]["published_revision_id"]),
        )
        assertions = 1 + len(body["referents"]) + int(body["reporter"] is not None)
        assert {row["kind"]: row["n"] for row in rows} == {"entities": 1, "assertions": assertions}
    latest = advance("latest")
    for url, request in ((CONFIRM, packet), (PREPARE, body)):
        replay = api.post(url, json=request)
        assert replay.status_code == 200, replay.text
        assert replay.json() == {**saved, "recovered": True}
    assert lane.repo.get_head(space).head_revision_id == latest
    assert lane.repo.get_native_source_admission_receipt(space, receipt.admission_id) == receipt
    lane.repo.withdraw_native_source(space_id=space, source_artifact_id=receipt.source_artifact_id,
                                     source_revision_id=receipt.source_revision_id)
    refused = api.post(CONFIRM, json=packet)
    assert refused.status_code == 409 and body["meaning"] not in refused.text


@pytest.mark.parametrize("converted", ["saved", "extension-saved"], indirect=True)
def test_original_statement_recovered_after_conversion(converted):
    lane, _, api, advance = converted
    latest = advance("after")
    response = api.post(PREPARE, json=lane.selection.model_dump())
    assert response.status_code == 200, response.text
    assert response.json() == {**lane.saved, "recovered": True}
    assert lane.repo.get_head(lane.world.world_id).head_revision_id == latest

    retry = api.post(CONFIRM, json=lane.before.model_dump(mode="json"))
    assert retry.status_code == 200, retry.text
    assert retry.json() == response.json()
    assert lane.repo.get_head(lane.world.world_id).head_revision_id == latest


@pytest.mark.parametrize("converted", ["pending", "extension-pending"], indirect=True)
def test_snapshot_packet_cannot_write_after_conversion(converted):
    lane, _, api, _ = converted
    refused = api.post(CONFIRM, json=lane.before.model_dump(mode="json"))
    assert refused.status_code == 409 and refused.json()["detail"]["code"] == "statement_parent_stale"
    assert lane.repo.get_head(lane.world.world_id).head_revision_id == lane.selection.expected_parent_revision_id
    fresh = _packet(api, lane.selection.model_dump())
    delivered = api.post(CONFIRM, json=fresh)
    assert delivered.status_code == 200 and not delivered.json()["recovered"], delivered.text
    replay = api.post(CONFIRM, json=lane.before.model_dump(mode="json"))
    assert replay.status_code == 200, replay.text
    assert replay.json() == {**delivered.json(), "recovered": True}


@pytest.mark.parametrize("converted", ["saved", "original", "later", "native", "extension-saved", "extension-later", "record-v1", "record-v2"], indirect=True)
def test_withdrawal_during_child_readback_never_discloses_text(converted, monkeypatch):
    from apps.live_control_server.services import source_statements as service

    lane, receipt, api, _ = converted
    snapshot = hasattr(lane, "before")
    packet = lane.before.model_dump(mode="json") if snapshot else _packet(api, lane.selection.model_dump())
    bundle = service._checked_bundle
    opened = []

    def withdraw(*args, **kwargs):
        result = bundle(*args, **kwargs)
        opened.append(result["payload"]["quote"])
        lane.repo.withdraw_native_source(
            space_id=lane.world.world_id, source_artifact_id=receipt.source_artifact_id,
            source_revision_id=receipt.source_revision_id,
        )
        return result

    monkeypatch.setattr(service, "_checked_bundle", withdraw)
    refused = api.post(CONFIRM, json=packet)
    assert opened == [packet["envelope"]["payload"]["quote"]]
    assert refused.status_code == 409
    assert opened[0] not in refused.text and lane.selection.meaning not in refused.text
    if not snapshot:
        assert refused.json()["detail"]["retry_original_packet"]
    retry = api.post(CONFIRM, json=packet)
    assert retry.status_code == 409 and opened[0] not in retry.text
    assert len(opened) == 1


@pytest.mark.parametrize("converted", ["extension-original", "record-v1", "record-v2"], indirect=True)
def test_extension_cannot_reuse_the_original_span_or_another_proof(converted):
    from apps.live_control_server.services import source_statements as service

    lane, root, api, _ = converted
    body = lane.selection.model_dump()
    for change in (
        dict(evidence_ref_id=root.bindings[0].evidence_ref_id),
        dict(source_evidence_extension_id="missing"),
        dict(source_evidence_extension_id=None, source_admission_id=root.publication_receipt.publication_id),
    ):
        assert api.post(PREPARE, json={**body, **change}).status_code == 409
    packet = _packet(api, body)
    for change in ("codec", "proof", "payload", "epoch"):
        # Authenticate the test envelope so that the inner proof checks actually run.
        altered = deepcopy(packet)
        if change == "codec":
            altered["prepared"]["schema"] = "dmb_statement_converted_passage_v1"
        elif change == "epoch":
            altered["envelope"]["parent_context"]["source_epoch"] = root.source_authority_epoch
        elif change == "proof":
            proof = altered["prepared"]["parent"]
            proof["extension_id" if "extension_id" in proof else "source_publication_id"] = "other"
        else:
            altered["envelope"]["payload"]["proof"]["source_evidence_extension_id"] = "other"
        envelope = altered["envelope"]
        envelope["prepared_digest"] = service.transport.digest(altered["prepared"])
        altered["token"] = service.sign_publication_intent(envelope)
        assert api.post(CONFIRM, json=altered).status_code == 409
    assert lane.repo.get_head(lane.world.world_id).head_revision_id == body["expected_parent_revision_id"]


@pytest.mark.parametrize("converted", ["record-v1", "record-v2"], indirect=True)
def test_save_from_record_extension_and_reopen_at_original_child(converted):
    lane, root, api, advance = converted
    space = lane.world.world_id
    body = lane.selection.model_dump()
    packet = _packet(api, body)
    proof = packet["prepared"]["parent"]
    extra = lane.extra
    assert proof["source_publication_id"] == extra["extension_id"] != root.publication_receipt.publication_id
    assert proof["source_header_sha256"] == extra["publication_receipt"]["header_sha256"]
    assert proof["source_command_sha256"] == extra["publication_receipt"]["command_sha256"]
    assert packet["envelope"]["payload"]["proof"] == {
        "source_evidence_extension_id": extra["extension_id"],
        "evidence_ref_id": body["evidence_ref_id"],
    }
    epoch = lane.repo.open_native_source_view(space).epoch
    response = api.post(CONFIRM, json=packet)
    assert response.status_code == 200, response.text
    saved = response.json()
    assert not saved["recovered"]
    assert saved["result"]["bundle"]["payload"] == packet["envelope"]["payload"]
    assert lane.repo.open_native_source_view(space).epoch == epoch
    later = advance("later")
    for url, request in ((CONFIRM, packet), (PREPARE, body)):
        replay = api.post(url, json=request)
        assert replay.status_code == 200, replay.text
        assert replay.json() == {**saved, "recovered": True}
    assert lane.repo.get_head(space).head_revision_id == later
    lane.repo.withdraw_native_source(space_id=space, source_artifact_id=root.source_artifact_id,
                                     source_revision_id=root.source_revision_id)
    refused = api.post(CONFIRM, json=packet)
    assert refused.status_code == 409 and packet["envelope"]["payload"]["quote"] not in refused.text


@pytest.mark.parametrize("converted, wrong_root", [
    ("record-v1", False), ("record-v2", False), ("record-v2", True),
], indirect=["converted"])
def test_review_proposal_from_exact_admission_after_record_extension(converted, wrong_root, monkeypatch):
    from types import SimpleNamespace

    from tests.test_source_statement_proposals import Wire, client, produce, review_body, review_url, url

    lane, root, _, advance = converted
    space = lane.world.world_id
    # Proposal acquisition still assembles the authorized name catalog.
    lane.allow_catalog_reads()
    source = lane.original if wrong_root else lane.extraction
    assert source.source_sha256 == lane.selection.source_sha256
    wire = Wire()
    with client(monkeypatch, wire) as api:
        req, record = produce(api, SimpleNamespace(selection=source))
        assert record["state"] == "completed" and len(wire.requests) == 1
        decision = review_body(lane, record)
        parent = lane.repo.get_head(space)
        response = api.post(review_url(req), json=decision)
        assert lane.repo.get_head(space) == parent
        if wrong_root:
            assert response.status_code == 409 and "another original source" in response.text
            assert api.get(url(req)).json()["reviews"] == []
            assert len(wire.requests) == 1
            return
        assert response.status_code == 200, response.text
        packet = response.json()["prepared_packet"]
        assert packet["status"] == "prepared"
        assert packet["prepared"]["parent"]["source_publication_id"] == lane.extra["extension_id"]
        confirmation = {key: packet[key] for key in ("prepared", "envelope", "token")}
        saved = api.post(CONFIRM, json=confirmation)
        assert saved.status_code == 200, saved.text
        latest = advance("after-review")
        assert api.post(review_url(req), json=decision).json() == response.json()
        assert api.post(CONFIRM, json=confirmation).json() == {**saved.json(), "recovered": True}
        assert lane.repo.get_head(space).head_revision_id == latest
        lane.repo.withdraw_native_source(space_id=space, source_artifact_id=root.source_artifact_id,
                                         source_revision_id=root.source_revision_id)
        refused = api.post(review_url(req), json=decision)
        assert refused.status_code == 409 and packet["envelope"]["payload"]["quote"] not in refused.text
        assert len(wire.requests) == 1


@pytest.mark.parametrize("converted", ["writer-v1", "writer-v2"], indirect=True)
def test_extension_negotiation_and_exact_replay(converted, monkeypatch):
    from dungeonmind.infrastructure.postgres.record_extension import RecordExtensionCommand

    lane, root, api, advance = converted
    body = lane.extension_request
    space = lane.world.world_id
    parent = lane.repo.get_head(space)
    epoch = lane.repo.open_native_source_view(space).epoch
    for value in ("*/*", "application/json", RECORD["Accept"].replace(", ", ";q=0, ")):
        refused = api.post(EXTEND, json=body, headers={"Accept": value})
        assert refused.status_code == 409, refused.text
        assert refused.json()["detail"]["code"] == "statement_extension_profile_required"
    assert lane.repo.get_head(space) == parent and lane.repo.open_native_source_view(space).epoch == epoch
    response = api.post(EXTEND, json=body, headers=RECORD)
    assert response.status_code == 200, response.text
    receipt = response.json()["receipt"]
    assert receipt["schema_version"] == "dm_native_source_evidence_extension_receipt_v2"
    assert receipt["source_authority_epoch"] == epoch + 1
    assert receipt["original_admission_id"] == root.publication_receipt.publication_id
    assert receipt["body_sha256"] == body["expected_body_sha256"]
    assert receipt["publication_receipt"]["published_revision_id"] == lane.repo.get_head(space).head_revision_id
    later = advance("after-extension")
    monkeypatch.setattr(RecordExtensionCommand, "dispatch", lambda *_: pytest.fail("repeated dispatch"))
    assert api.post(EXTEND, json=body, headers=RECORD).json() == response.json()
    altered = deepcopy(body)
    altered["spans"][0]["client_ref"] = "different"
    conflict = api.post(EXTEND, json=altered, headers=RECORD)
    assert conflict.status_code == 409
    assert conflict.json()["detail"]["code"] == "knowledge_publication_idempotency_conflict"
    assert lane.repo.get_head(space).head_revision_id == later
    lane.repo.withdraw_native_source(space_id=space, source_artifact_id=root.source_artifact_id,
                                     source_revision_id=root.source_revision_id)
    refused = api.post(EXTEND, json=body, headers=RECORD)
    assert refused.status_code == 409 and "receipt" not in refused.json()


@pytest.mark.parametrize("converted", ["extension-later"], indirect=True)
def test_extension_retry_across_conversion_returns_the_original_v1_receipt(converted):
    lane, _, api, _ = converted
    head = lane.repo.get_head(lane.world.world_id)
    for headers in ({}, RECORD):
        replay = api.post(EXTEND, json=lane.extension_request, headers=headers)
        assert replay.status_code == 200, replay.text
        assert replay.json() == {"status": "committed", "receipt": lane.extra}
        assert lane.extra["schema_version"] == "dm_native_source_evidence_extension_receipt_v1"
    assert lane.repo.get_head(lane.world.world_id) == head


@pytest.mark.parametrize("converted", ["unrelated-epoch"], indirect=True)
def test_extension_conflict_when_an_unrelated_world_advances_epoch(converted):
    lane, _, api, _ = converted
    body = lane.extension_request
    space = lane.world.world_id
    head = lane.repo.get_head(space)
    other = lane.other_root
    assert other.space_id != space
    lane.repo.withdraw_native_source(space_id=other.space_id, source_artifact_id=other.source_artifact_id,
                                     source_revision_id=other.source_revision_id)
    epoch = lane.repo.open_native_source_view(space).epoch
    assert epoch > body["expected_source_authority_epoch"]
    refused = api.post(EXTEND, json=body, headers=RECORD)
    assert refused.status_code == 409, refused.text
    detail = refused.json()["detail"]
    assert detail["code"] == "knowledge_stale_source_epoch"
    assert detail["retry_original_packet"] is False and "recovery" not in detail
    assert lane.repo.get_head(space) == head
    assert lane.repo.open_native_source_view(space).epoch == epoch
    fresh = dict(body, expected_source_authority_epoch=epoch, extension_id="extension:reviewed")
    saved = api.post(EXTEND, json=fresh, headers=RECORD)
    assert saved.status_code == 200, saved.text
    assert saved.json()["receipt"]["extension_id"] == fresh["extension_id"]


@pytest.mark.parametrize("converted", ["writer-v1"], indirect=True)
@pytest.mark.parametrize("failure", ["lost", "offline", "mismatch", "withdrawn", "app_unavailable"])
def test_extension_verifies_independent_readback_after_lost_reply(converted, monkeypatch, failure):
    from dungeonmind.domain.errors import PersistenceUnavailableError
    from dungeonmind.infrastructure.postgres.record_extension import RecordExtensionCommand

    lane, root, api, _ = converted
    body = lane.extension_request
    space = lane.world.world_id
    dispatch, read = RecordExtensionCommand.dispatch, RecordExtensionCommand.read
    sent = []

    def lose_reply(command, database, intent):
        dispatch(command, database, intent)
        sent.append(intent)
        raise PersistenceUnavailableError("internal lost reply details")

    def check(command, database, intent):
        assert sent == [intent]
        if failure == "offline":
            raise PersistenceUnavailableError("internal read details")
        result = read(command, database, intent)
        if failure == "mismatch":
            return result.model_copy(update={"extension_id": "other"})
        if failure == "app_unavailable":
            from application_state.errors import ApplicationStateUnavailableError
            from apps.live_control_server.services import record_statement_extension as adapter

            def unavailable(*_):
                raise ApplicationStateUnavailableError("internal access details")

            patch.setattr(adapter, "document_support_restrictions", unavailable)
        if failure == "withdrawn":
            lane.repo.withdraw_native_source(space_id=space, source_artifact_id=root.source_artifact_id,
                                             source_revision_id=root.source_revision_id)
        return result

    with monkeypatch.context() as patch:
        patch.setattr(RecordExtensionCommand, "dispatch", lose_reply)
        patch.setattr(RecordExtensionCommand, "read", check)
        response = api.post(EXTEND, json=body, headers=RECORD)
    intent, = sent
    assert lane.repo.get_head(space).head_revision_id == intent.expected_published_revision_id
    if failure == "lost":
        assert response.status_code == 200
        assert response.json()["receipt"]["extension_id"] == body["extension_id"]
    else:
        assert response.status_code == 409
        assert "internal" not in response.text and "receipt" not in response.json()
        detail = response.json()["detail"]
        assert detail["retry_original_packet"]
        assert detail["recovery"]["publication_id"] == body["extension_id"]
        assert detail["recovery"]["expected_published_revision_id"] == intent.expected_published_revision_id
    monkeypatch.setattr(RecordExtensionCommand, "dispatch", lambda *_: pytest.fail("duplicate write"))
    retry = api.post(EXTEND, json=body, headers=RECORD)
    if failure == "withdrawn":
        assert retry.status_code == 409 and "receipt" not in retry.json()
    else:
        assert retry.status_code == 200, retry.text
        assert retry.json()["receipt"]["publication_receipt"]["published_revision_id"] == intent.expected_published_revision_id


@pytest.mark.parametrize("converted", ["writer-v2"], indirect=True)
@pytest.mark.parametrize("change", ["parent", "binding", "source"])
def test_extension_rechecks_current_authority_at_dispatch(converted, monkeypatch, change):
    from dungeonmind.infrastructure.postgres.record_extension import RecordExtensionCommand
    from apps.live_control_server.integrations.dungeonmind import native_document_support as documents

    lane, _, api, advance = converted
    space = lane.world.world_id
    body = lane.extension_request
    dispatch = RecordExtensionCommand.dispatch
    before = []

    def interrupt(command, database, intent):
        if change == "parent":
            advance("winner")
        elif change == "binding":
            bound = native.binding(space)
            monkeypatch.setattr(native, "binding", lambda _: {**bound, "binding_version": 999})
        else:
            monkeypatch.setattr(documents, "document_support_restrictions",
                                lambda _, sources: tuple(False for _ in sources))
        before.append((lane.repo.get_head(space), lane.repo.open_native_source_view(space).epoch))
        return dispatch(command, database, intent)

    monkeypatch.setattr(RecordExtensionCommand, "dispatch", interrupt)
    refused = api.post(EXTEND, json=body, headers=RECORD)
    assert refused.status_code == 409, refused.text
    assert "receipt" not in refused.json()
    assert before == [(lane.repo.get_head(space), lane.repo.open_native_source_view(space).epoch)]


@pytest.mark.parametrize("converted", ["writer-v2"], indirect=True)
def test_concurrent_extension_retries_share_one_verified_result(converted, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    from dungeonmind.infrastructure.postgres.record_extension import RecordExtensionCommand

    lane, _, _, _ = converted
    body = lane.extension_request
    dispatch = RecordExtensionCommand.dispatch
    barrier = Barrier(2, timeout=20)

    def overlap(command, database, intent):
        barrier.wait()
        return dispatch(command, database, intent)

    def attempt():
        with extension_client() as client:
            return client.post(EXTEND, json=body, headers=RECORD)

    monkeypatch.setattr(RecordExtensionCommand, "dispatch", overlap)
    with ThreadPoolExecutor(max_workers=2) as workers:
        pending = [workers.submit(attempt) for _ in range(2)]
        first, other = [future.result() for future in pending]
    assert first.status_code == other.status_code == 200, (first.text, other.text)
    assert first.json() == other.json()
    saved = first.json()["receipt"]
    assert lane.repo.get_head(lane.world.world_id).head_revision_id == saved["publication_receipt"]["published_revision_id"]
    assert lane.repo.open_native_source_view(lane.world.world_id).epoch == body["expected_source_authority_epoch"] + 1
