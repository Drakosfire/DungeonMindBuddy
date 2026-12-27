"""Draft review, exact confirmation and recovery on isolated PostgreSQL records."""

from datetime import UTC, datetime, timedelta
from hashlib import sha256
from types import SimpleNamespace

import pytest
from dungeonmind.infrastructure.postgres import PostgresDatabase

from apps.live_control_server.services import native_threat_creation as service
from tests import test_native_recap_preparation as recap
from tests.test_native_recap_source_admission import native_core_dsn as native_core_dsn
from tests.test_native_threat_creation import confirm, make_creature, prepare, signing
from tests.test_record_statement_write import convert_lane


@pytest.fixture
def snapshot(application_state_dsn, native_core_dsn, tmp_path, monkeypatch):
    repo = service.native._GraphRepository(PostgresDatabase(native_core_dsn))
    with monkeypatch.context() as seed:
        seed.setattr(recap, "InMemoryNativeSourceEvidenceRepository", lambda: repo)
        source = recap.lane.__wrapped__(monkeypatch, tmp_path, SimpleNamespace(param=None))
    case = make_creature(source, monkeypatch)
    space = case.bound["native_world_id"]
    case.head = lambda: repo.get_head(space).head_revision_id
    return case


@pytest.fixture
def lane(snapshot, monkeypatch):
    case = snapshot
    repo = case.lane.repo
    convert_lane(repo.record_database, case.bound["native_world_id"], case.head())

    def forbidden(*args, **kwargs):
        pytest.fail("draft creation opened a graph snapshot")

    monkeypatch.setattr(type(repo), "get_revision", forbidden)
    monkeypatch.setattr(service.native, "access_context", forbidden)
    return case


def historical_review(case, *, committed=False):
    """Seed a review that the former creature publisher could have persisted."""
    from dungeonmind.application.vnext import publish_native_text_source_evidence
    from dungeonmind.application.vnext.builder import NATIVE_AUDIENCE_GRAPH_SCHEMA
    from dungeonmind.contracts.vnext.native_source import NativeTextSourceOriginV1
    from apps.live_control_server.services.native_pdf_evidence import (
        register_pdf_regions, register_reviewed_region_text,
    )
    from apps.live_control_server.models.native_threat_creation import NativeThreatReview, PrepareNativeThreat

    repo, bound, draft = case.lane.repo, case.bound, case.draft
    space, draft_id = bound["native_world_id"], draft.draft_id
    request = PrepareNativeThreat.model_validate(case.request)
    text = service.body(draft)
    digest = sha256(text.encode()).hexdigest()
    origin = NativeTextSourceOriginV1(namespace=service.ORIGIN, object_id=draft_id,
                                     revision_id=f"draft-version:{draft.version}")
    source = service._draft_source(bound, draft, f"dmb-threat-source:{draft_id}:{draft.version}:{digest}",
                                   origin, digest, text, case.head())
    admitted = publish_native_text_source_evidence(
        repository=repo, domain_contract=case.lane.domain, semantic_profile=case.lane.profile, request=source,
    )
    context, access = service.native.access_context(repo, space)
    created = datetime.fromisoformat(draft.updated_at)
    context, access, pdf_ids, regions = register_pdf_regions(repo, space, request.pdf_regions, context, access, created)
    context, access, stored = register_reviewed_region_text(repo, space, regions, context, access, created)
    now = datetime.now(UTC)
    operation = service.publication_id(draft_id)
    review = NativeThreatReview(
        world_id=draft.world_id, draft_id=draft_id, draft_version=draft.version, label=draft.name,
        body_sha256=digest, binding=bound, publication_id=operation,
        source_evidence_id=admitted.bindings[0].evidence_ref_id, source_artifact_id=admitted.source_artifact_id,
        source_revision_id=admitted.source_revision_id, pdf_evidence_ids=pdf_ids, pdf_regions=regions,
        stored_region_evidence_ids=stored, prepared_digest="0" * 64,
        principal="local_operator", expires_at=now + timedelta(hours=1),
    )
    runtime = service.transport.runtime(repo, case.lane.domain, case.lane.profile, now=now, operation_id=operation)
    prepared = runtime.prepare_change(service.intent(review, audience_schema=access.parsed.graph_schema == NATIVE_AUDIENCE_GRAPH_SCHEMA))
    service.transport.verify_prepared_parent(prepared, context)
    packet = service.transport.encode_prepared(prepared)
    envelope = service.review_payload(review.model_copy(update={"prepared_digest": service.transport.digest(packet)}))
    saved = None
    if committed:
        runtime.commit_prepared_change(prepared, confirmed_by="local_operator")
        saved = service.published(bound, draft_id, repo.get_prospective_publication(space, operation), replayed=False)
    return {"review": envelope, "prepared": packet, "token": signing.sign_publication_intent(envelope)}, saved


def test_review_confirm_and_recover_creature(lane, monkeypatch):
    c = lane
    packet = prepare(c)
    parent = c.head()
    assert prepare(c)["review"]["source_evidence_id"] == packet["review"]["source_evidence_id"]
    assert c.head() == parent
    expiry = datetime.fromisoformat(packet["review"]["expires_at"]) + timedelta(seconds=1)

    class Late(datetime):
        @classmethod
        def now(cls, tz=None):
            return expiry

    with monkeypatch.context() as clock:
        clock.setattr(signing, "datetime", Late)
        assert confirm(c, packet).status_code == 409
    assert c.head() == parent
    from dungeonmind.domain.errors import PersistenceUnavailableError
    from dungeonmind.infrastructure.postgres.record_add import RecordAddCommand

    dispatch = RecordAddCommand.dispatch
    calls = []

    def lost(self, db, intent):
        calls.append(intent.publication_id)
        dispatch(self, db, intent)
        raise PersistenceUnavailableError("Lost reply after durable commit")

    monkeypatch.setattr(RecordAddCommand, "dispatch", lost)
    response = confirm(c, packet)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["state"] == "published" and result["node_id"] and not result["replayed"]
    child = c.head()
    assert child == result["published_revision_id"] and child != parent
    monkeypatch.setattr(signing, "datetime", Late)

    def forbidden(*args, **kwargs):
        pytest.fail("replay reopened mutable draft")

    with monkeypatch.context() as replay:
        replay.setattr(service, "owned_draft", forbidden)
        assert confirm(c, packet).json() == result | {"replayed": True}
    assert c.client.get(c.url + "?world_id=managed").json() == result | {"replayed": True}
    assert c.client.post(c.url + "/prepare", json=c.request).json() == result | {"replayed": True}
    assert c.head() == child

    assert calls == [result["publication_id"]]


def test_changed_draft_or_signed_review_refuses_first_commit(lane):
    from copy import deepcopy
    from tests.test_native_threat_creation import drafts, UpdateThreatDraftRequest

    c = lane
    packet = prepare(c)
    parent = c.head()
    changed = deepcopy(packet)
    changed["prepared"]["document"]["source_epoch"] += 1
    assert confirm(c, changed).status_code == 409
    drafts.update_threat_draft(c.lane.tmp_path, c.draft.draft_id, UpdateThreatDraftRequest(
        expected_version=c.draft.version, name=c.draft.name, threat_kind=c.draft.threat_kind,
        generation_intent=c.draft.generation_intent, graph_context_snapshot=c.draft.graph_context_snapshot,
        description="Changed draft",
    ))
    assert confirm(c, packet).status_code == 409
    assert c.head() == parent
    assert service.existing(c.lane.repo, c.bound, c.draft.draft_id) is None

@pytest.mark.parametrize("saved", [True, False])
def test_confirmation_across_conversion(snapshot, saved):
    c = snapshot
    before = c.head()
    refused = c.client.post(c.url + "/prepare", json=c.request)
    assert refused.status_code == 409, refused.text
    assert c.head() == before
    packet, original = historical_review(c, committed=saved)
    parent = c.head()
    refused = confirm(c, packet)
    assert refused.status_code == 409, refused.text
    assert c.head() == parent
    convert_lane(c.lane.repo.record_database, c.bound["native_world_id"], parent)
    retry = confirm(c, packet)
    assert c.head() == parent
    if saved:
        assert retry.status_code == 200, retry.text
        assert retry.json() == original | {"replayed": True}
    else:
        assert retry.status_code == 409
        fresh = prepare(c)
        assert fresh["review"]["source_evidence_id"] == packet["review"]["source_evidence_id"]
        assert c.head() == parent
        assert confirm(c, fresh).status_code == 200


def test_creature_pdf_support_must_not_be_dropped(lane):
    c = lane
    before = c.head()
    region = {"source_revision_id": "unavailable", "content_sha256": "a" * 64,
              "page": 1, "left": 0.1, "top": 0.1, "right": 0.9, "bottom": 0.9}
    result = c.client.post(c.url + "/prepare", json=c.request | {"pdf_regions": [region]})
    assert result.status_code == 409, result.text
    assert c.head() == before


def test_last_allocation_lookup_unavailable_preserves_confirmation(lane, monkeypatch):
    from dungeonmind.domain.errors import PersistenceUnavailableError
    from dungeonmind.infrastructure.postgres.record_add import RecordAddCommand

    c = lane
    packet = prepare(c)
    dispatch = RecordAddCommand.dispatch
    lookup = service.read_record_allocation_if_active
    calls = []

    def save(self, db, intent):
        dispatch(self, db, intent)
        calls.append(intent.publication_id)

    def unavailable(*args, **kwargs):
        if calls:
            raise PersistenceUnavailableError("Lost final allocation lookup")
        return lookup(*args, **kwargs)

    monkeypatch.setattr(RecordAddCommand, "dispatch", save)
    with monkeypatch.context() as patch:
        patch.setattr(service, "read_record_allocation_if_active", unavailable)
        response = confirm(c, packet)
        assert response.status_code == 503 and "keep the same review" in response.text
    child = c.head()
    recovered = confirm(c, packet)
    assert recovered.status_code == 200, recovered.text
    assert recovered.json()["replayed"]
    assert c.head() == child == recovered.json()["published_revision_id"]
    assert calls == [recovered.json()["publication_id"]]


def _region(c):
    from datetime import UTC
    from hashlib import sha256
    from io import BytesIO

    from dungeonmind.contracts.vnext.pdf_region import NativePdfSourceAdmissionV1
    from pypdf import PdfWriter

    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    stream = BytesIO()
    writer.write(stream)
    data = stream.getvalue()
    digest = sha256(data).hexdigest()
    revision = c.lane.repo.retain_native_pdf_source(
        NativePdfSourceAdmissionV1(
            space_id=c.bound["native_world_id"], admission_id="fixture:statblock",
            created_at=datetime.now(UTC), content_sha256=digest,
            source_classification="dungeonbuddy.source:worldbuilding",
            authority="primary", visibility={"kind": "public"},
        ),
        data,
    )
    region = dict(source_revision_id=revision.source_revision_id, content_sha256=digest,
                  page=1, left=0.1, top=0.1, right=0.9, bottom=0.9)
    c.request["pdf_regions"] = [region, region]
    return revision


@pytest.mark.parametrize("text", ["", "The guardian — reviewed."])
def test_exact_pdf_creature_and_recovery(lane, monkeypatch, text):
    from dungeonmind.domain.errors import PersistenceUnavailableError
    from dungeonmind.infrastructure.postgres import record_add
    from apps.live_control_server.services import build_pdf_region_render

    c = lane
    revision = _region(c)
    monkeypatch.setattr(build_pdf_region_render, "read_region_text", lambda *_, **kwargs: text)

    def probe(*args, **kwargs):
        pytest.fail("creature source repeated the source storage probe")

    monkeypatch.setattr(service.records, "metadata", probe)
    packet = prepare(c)
    review = packet["review"]
    assert len(review["pdf_regions"]) == len(review["pdf_evidence_ids"]) == 1
    assert len(review.get("stored_region_evidence_ids", [])) == int(bool(text))
    assert len(packet["prepared"]["passages"]) == 1 + int(bool(text))
    head = c.head()
    again = prepare(c)
    assert again["prepared"]["passages"] == packet["prepared"]["passages"]
    assert c.head() == head
    changed = packet | {"prepared": packet["prepared"] | {"passages": []}}
    assert confirm(c, changed).status_code == 409
    assert c.head() == head
    read = record_add.read_record_append

    def lost(database, **kwargs):
        result = read(database, **kwargs)
        if result is not None:
            raise PersistenceUnavailableError("reply lost")
        return result

    with monkeypatch.context() as failure:
        failure.setattr(record_add, "read_record_append", lost)
        response = confirm(c, packet)
        assert response.status_code == 503, response.text
    saved = c.head()
    assert saved != head
    result = confirm(c, packet)
    assert result.status_code == 200, result.text
    assert result.json()["published_revision_id"] == saved
    assert result.json()["replayed"] is True
    assert c.head() == saved
    c.lane.repo.withdraw_native_source(
        space_id=c.bound["native_world_id"], source_artifact_id=revision.source_artifact_id,
        source_revision_id=revision.source_revision_id,
    )
    denied = confirm(c, packet)
    assert denied.status_code in (409, 503) and result.json()["node_id"] not in denied.text
    assert c.head() == saved


def test_pdf_text_withdrawal_before_first_confirmation(lane, monkeypatch):
    from apps.live_control_server.services import build_pdf_region_render

    c = lane
    _region(c)
    monkeypatch.setattr(build_pdf_region_render, "read_region_text", lambda *_, **kwargs: "Extracted text")
    packet = prepare(c)
    parent = c.head()
    source = packet["prepared"]["passages"][1]
    c.lane.repo.withdraw_native_source(
        space_id=c.bound["native_world_id"], source_artifact_id=source["source_artifact_id"],
        source_revision_id=source["source_revision_id"],
    )
    denied = confirm(c, packet)
    assert denied.status_code == 409, denied.text
    assert c.head() == parent
    assert service.existing(c.lane.repo, c.bound, c.draft.draft_id) is None


def test_converted_pdf_passage_is_reused_without_extraction(snapshot, monkeypatch):
    from apps.live_control_server.services import build_pdf_region_render

    c = snapshot
    _region(c)
    monkeypatch.setattr(build_pdf_region_render, "read_region_text", lambda *_, **kwargs: "Extracted text")
    packet, _ = historical_review(c)
    parent = c.head()
    convert_lane(c.lane.repo.record_database, c.bound["native_world_id"], parent)

    def forbidden(*args, **kwargs):
        pytest.fail("existing reviewed source must not be re-extracted or load the full graph")

    monkeypatch.setattr(type(c.lane.repo), "get_revision", forbidden)
    monkeypatch.setattr(build_pdf_region_render, "read_region_text", forbidden)
    assert confirm(c, packet).status_code == 409
    new = prepare(c)
    for key in ("source_evidence_id", "pdf_evidence_ids", "stored_region_evidence_ids"):
        assert new["review"][key] == packet["review"][key]
    assert c.head() == parent
    saved = confirm(c, new)
    assert saved.status_code == 200, saved.text
    assert saved.json()["published_revision_id"] == c.head() != parent
    assert saved.json()["replayed"] is False


def test_withdrawn_during_extraction_cannot_persist_derived_text(lane, monkeypatch):
    from apps.live_control_server.services import build_pdf_region_render
    from apps.live_control_server.services.native_pdf_evidence import pdf_region_text_admission_id
    from dungeonmind.contracts.vnext.pdf_region import NativePdfRegionV1

    c = lane
    revision = _region(c)
    space = c.bound["native_world_id"]

    def withdraw(*args, **kwargs):
        c.lane.repo.withdraw_native_source(
            space_id=space, source_artifact_id=revision.source_artifact_id,
            source_revision_id=revision.source_revision_id,
        )
        return "Must not be persisted"

    monkeypatch.setattr(build_pdf_region_render, "read_region_text", withdraw)
    result = c.client.post(c.url + "/prepare", json=c.request)
    assert result.status_code == 409, result.text
    key = pdf_region_text_admission_id(NativePdfRegionV1.model_validate(c.request["pdf_regions"][0]))
    assert service.records.receipt(c.lane.repo, space, key, lambda: None) is None


@pytest.mark.parametrize("converted", [True, False])
def test_pdf_withdrawn_after_committed_readback_hides_result(snapshot, monkeypatch, converted):
    from apps.live_control_server.services import build_pdf_region_render
    from dungeonmind.infrastructure.postgres import record_add

    c = snapshot
    revision = _region(c)
    space = c.bound["native_world_id"]
    monkeypatch.setattr(build_pdf_region_render, "read_region_text", lambda *_, **kwargs: "Armor")
    if converted:
        packet, saved = historical_review(c, committed=True)
    else:
        convert_lane(c.lane.repo.record_database, space, c.head())
        packet = prepare(c)
        response = confirm(c, packet)
        assert response.status_code == 200, response.text
        saved = response.json()
    child = c.head()
    if converted:
        convert_lane(c.lane.repo.record_database, space, child)
        replay = confirm(c, packet)
        assert replay.status_code == 200, replay.text
        assert replay.json()["node_id"] == saved["node_id"]

    def withdraw():
        c.lane.repo.withdraw_native_source(
            space_id=space, source_artifact_id=revision.source_artifact_id,
            source_revision_id=revision.source_revision_id,
        )

    if converted:
        existing = service.existing
        calls = []

        def withdraw_at_lookup(*args):
            result = existing(*args)
            calls.append(result)
            if len(calls) == 2:
                withdraw()
            return result

        monkeypatch.setattr(service, "existing", withdraw_at_lookup)
    else:
        read = record_add.read_record_append

        def withdraw_after_readback(database, **kwargs):
            result = read(database, **kwargs)
            assert result is not None
            withdraw()
            return result

        monkeypatch.setattr(record_add, "read_record_append", withdraw_after_readback)
    refused = confirm(c, packet)
    assert refused.status_code == 409 and saved["node_id"] not in refused.text
    assert c.head() == child
