"""One admitted source, a single receipt check and independently admitted spans."""

from dataclasses import replace

import pytest

from apps.live_control_server.integrations.dungeonmind import native_registry_source as native
from dungeonmind.application.vnext.record_revision import record_revision_id
from dungeonmind.contracts.vnext.native_source import NativeSourceAdmissionReceiptV2
from dungeonmind.contracts.vnext.publication import KnowledgePublicationReceiptV2
from dungeonmind.domain.errors import PersistenceIntegrityError
from tests.test_source_statement_proposals import (
    Wire,
    application_state_dsn as application_state_dsn,
    client,
    native_core_dsn as native_core_dsn,
    request_for,
    service,
    sibling_span_lane as sibling_span_lane,
    source_statements,
)
from tests.test_source_statements import GM


def _record_receipt(source):
    header = "a" * 64
    return NativeSourceAdmissionReceiptV2(
        schema_version="dm_native_source_admission_receipt_v2",
        publication_receipt=KnowledgePublicationReceiptV2(
            schema_version="dm_knowledge_publication_receipt_v2",
            space_id=source.space_id,
            publication_id=source.admission_id,
            expected_parent_revision_id=source.publication_receipt.expected_parent_revision_id,
            published_revision_id=record_revision_id(header),
            command_sha256="b" * 64,
            header_sha256=header,
            change_sha256="c" * 64,
            status="published",
        ),
        source_authority_epoch=source.source_authority_epoch,
        source_artifact_id=source.source_artifact_id,
        source_revision_id=source.source_revision_id,
        origin=source.origin,
        bindings=source.bindings,
    )


@pytest.fixture
def inspection(sibling_span_lane, monkeypatch):
    lane = sibling_span_lane
    req = request_for(lane)
    snapshot = lane.repo.get_native_source_admission_receipt(
        req.managed_world_id, req.source_admission_id
    )
    req = req.model_copy(update={"evidence_ref_id": snapshot.bindings[1].evidence_ref_id})
    _, _, expected, extents = service.source(req, GM, include_extent=True)
    pinned = source_statements._context(lane.repo, req.managed_world_id, req.read_revision_id, "c1")
    repo = native.GraphReadRepository(object())
    monkeypatch.setattr(repo, "open_native_source_view", lane.repo.open_native_source_view)
    monkeypatch.setattr(native, "repository", lambda: repo)
    monkeypatch.setattr(source_statements, "_context", lambda *_: pinned)
    monkeypatch.setattr(repo, "get_native_source_admission_receipt",
                        lambda *_: pytest.fail("record proof fell back to snapshot admission"))
    monkeypatch.setattr(repo, "get_publication_receipt",
                        lambda *_: pytest.fail("record proof fell back to snapshot publication"))
    return req, _record_receipt(snapshot), pinned[1], repo, expected, extents


def test_exact_record_selection_preserves_original_span_order(inspection, monkeypatch):
    req, receipt, access, repo, expected, extents = inspection
    lookups, batches = [], []
    batch = service.open_admitted_native_text_batch

    def verify(database, *, selection, authorize):
        assert database is repo.record_database
        assert selection == native.RecordAdmissionSelection(
            req.managed_world_id, req.read_revision_id, access.source_view.epoch,
            req.source_admission_id, req.evidence_ref_id, receipt.source_artifact_id,
            receipt.source_revision_id, req.source_sha256,
        )
        assert authorize(None, selection)
        for name in ("space_id", "revision_id", "admission_id", "evidence_ref_id",
                     "source_artifact_id", "source_revision_id", "body_sha256"):
            assert not authorize(None, replace(selection, **{name: "other"}))
        assert not authorize(None, replace(selection, source_epoch=selection.source_epoch + 1))
        lookups.append(selection)
        return receipt

    def siblings(context, ids):
        assert context is access
        batches.append(ids)
        return batch(context, ids)

    monkeypatch.setattr(native, "read_record_admission_if_active", verify)
    monkeypatch.setattr(service, "open_admitted_native_text_batch", siblings)
    _, _, actual, candidates = service.source(req, GM, include_extent=True)
    assert len(lookups) == 1
    assert batches == [(receipt.bindings[0].evidence_ref_id,)]
    assert actual == expected and candidates == extents
    assert [c["evidence_ref_id"] for c in candidates] == [b.evidence_ref_id for b in receipt.bindings]


@pytest.mark.parametrize("fault", [
    "denied", "damaged", "world", "admission", "artifact", "revision", "epoch",
    "origin", "missing_seed", "foreign_span", "hidden_sibling",
])
def test_invalid_record_source_never_claims_or_dispatches(inspection, monkeypatch, fault):
    req, receipt, access, _, _, _ = inspection
    wire = Wire()

    def observed(*args, **kwargs):
        if fault == "denied":
            raise PermissionError
        if fault == "damaged":
            raise PersistenceIntegrityError("sensitive proof details")
        if fault == "world":
            receipt.publication_receipt.space_id = "foreign"
        if fault == "admission":
            receipt.publication_receipt.publication_id = "foreign"
        if fault == "artifact":
            receipt.source_artifact_id = "foreign"
        if fault == "revision":
            receipt.source_revision_id = "foreign"
        if fault == "epoch":
            receipt.source_authority_epoch = access.source_view.epoch + 1
        if fault == "origin":
            receipt.origin = None
        if fault == "missing_seed":
            receipt.bindings.pop()
        if fault == "foreign_span":
            receipt.bindings[0].span_id = "foreign"
        return receipt

    if fault == "hidden_sibling":
        from dungeonmind.contracts.vnext.native_source import NativeTextSourceAccessV1

        monkeypatch.setattr(service, "open_admitted_native_text_batch",
                            lambda *_: (NativeTextSourceAccessV1(status="unavailable"),))
    monkeypatch.setattr(native, "read_record_admission_if_active", observed)
    with client(monkeypatch, wire) as c:
        response = c.post("/api/live/source-statements/proposals", json=req.model_dump(mode="json"))
    assert response.status_code == 409, response.text
    assert "sensitive proof details" not in response.text
    assert not wire.requests
    assert service.store.read(req.operation_id, GM.subject, req.managed_world_id) is None


@pytest.mark.parametrize("fault", ["seed_epoch", "sibling_epoch", "withdraw_during_read"])
def test_source_epoch_change_cannot_reach_writer(inspection, sibling_span_lane, monkeypatch, fault):
    req, receipt, _, _, _, _ = inspection
    monkeypatch.setattr(native, "read_record_admission_if_active", lambda *a, **kw: receipt)
    seed = service.open_admitted_native_text
    batch = service.open_admitted_native_text_batch

    def wrong_epoch(opened):
        return opened.model_copy(update={"source_authority_epoch": receipt.source_authority_epoch + 1})

    def siblings(*args):
        result, = batch(*args)
        if fault == "withdraw_during_read":
            sibling_span_lane.repo.withdraw_native_source(
                space_id=req.managed_world_id,
                source_artifact_id=receipt.source_artifact_id,
                source_revision_id=receipt.source_revision_id,
            )
        return (wrong_epoch(result) if fault == "sibling_epoch" else result,)

    if fault == "seed_epoch":
        monkeypatch.setattr(service, "open_admitted_native_text", lambda *args: wrong_epoch(seed(*args)))
    monkeypatch.setattr(service, "open_admitted_native_text_batch", siblings)
    wire = Wire()
    with client(monkeypatch, wire) as c:
        response = c.post("/api/live/source-statements/proposals", json=req.model_dump(mode="json"))
    assert response.status_code == 409, response.text
    assert not wire.requests
    assert service.store.read(req.operation_id, GM.subject, req.managed_world_id) is None


@pytest.mark.parametrize("fault", [
    None, "admission", "denied", "artifact", "epoch", "origin", "span", "other_passage",
])
def test_stored_statement_requires_the_selected_record_passage(inspection, monkeypatch, fault):
    req, receipt, access, repo, _, _ = inspection
    proof = {"source_admission_id": req.source_admission_id, "evidence_ref_id": req.evidence_ref_id}
    opened = source_statements._open_statement_passage(access, req.evidence_ref_id)
    assert opened is not None

    def verify(database, *, selection, authorize):
        assert database is repo.record_database
        assert authorize(None, selection)
        assert not authorize(None, replace(selection, revision_id="foreign"))
        assert not authorize(None, replace(selection, evidence_ref_id=receipt.bindings[0].evidence_ref_id))
        assert selection.evidence_ref_id == req.evidence_ref_id
        if fault == "denied":
            raise PermissionError
        if fault == "admission":
            receipt.publication_receipt.publication_id = "other"
        if fault == "artifact":
            receipt.source_artifact_id = "other"
        if fault == "epoch":
            receipt.source_authority_epoch = access.source_view.epoch + 1
        if fault == "origin":
            receipt.origin = None
        if fault == "span":
            receipt.bindings[1].span_id = "other"
        return receipt

    monkeypatch.setattr(native, "read_record_admission_if_active", verify)

    def read():
        record = native.statement_admission(repo, req.managed_world_id, access, proof, req.source_sha256)
        passage = opened
        if fault == "other_passage":
            passage = replace(opened, pin=opened.pin.model_copy(
                update={"evidence_ref_id": receipt.bindings[0].evidence_ref_id},
            ))
        logical, read_clause = source_statements._checked_source(
            repo, req.managed_world_id, access, proof, req.source_sha256,
            open_passage=lambda *_: passage, record_receipt=record,
        )
        return logical, read_clause(opened.pin.start_byte, opened.pin.end_byte, opened.pin.slice_sha256)

    if fault:
        with pytest.raises((PermissionError, ValueError)):
            read()
    else:
        logical, quote = read()
        assert quote == opened.text
        assert logical == {"namespace": receipt.origin.namespace, "object_id": receipt.origin.object_id}
