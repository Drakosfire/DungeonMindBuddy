"""Source-only reads on a converted World keep the original selection and current access."""

from hashlib import sha256
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from application_state.agent_conversation.authored_graph_references import (
    AuthoredReferencesV2, AuthoredSourceReferenceV1,
)
from apps.live_control_server.integrations.dungeonmind import native_corpus_source as owner
from apps.live_control_server.routes.native_source_inspection import router
from apps.live_control_server.services import managed_world_graph_projection as projection
from apps.live_control_server.services.hosted_native_graph_access import native_graph_explorer_dependency
from apps.live_control_server.services.native_play_graph_owner import prepare_authored_sources
from tests.test_native_plan_statements import BODY, GM, bound
from tests.test_record_graph_discovery import _forbid_export
from tests.test_record_statement_read import converted as converted, native_core_dsn as native_core_dsn

PATH = "/api/live/native-source-inspection"


@pytest.mark.parametrize("converted", ["native"], indirect=True)
def test_inspection_decodes_only_the_pinned_evidence_or_source(converted, monkeypatch):
    from dungeonmind.contracts.vnext.native_source import NativeTextSourceAdmissionV1
    from dungeonmind.infrastructure.postgres import record_source_catalog
    from dungeonmind.infrastructure.postgres.record_source import RecordSourceCommand

    from apps.live_control_server.integrations.dungeonmind.native_recap_source_admission import (
        _recap_source_spans,
    )
    from graph_memory.vnext.domain_runtime import (
        dungeonbuddy_dnd5e_custom_predicate_profile,
        dungeonbuddy_world_domain_contract,
    )
    from tests.test_source_statements import NOW

    lane, _, _, advance = converted
    world = lane.world.world_id
    body = "Préface.\n\nÉphanna repaired the bridge.\n\nA later unrelated detail.\n"
    raw = body.encode("utf-8")
    digest = sha256(raw).hexdigest()
    recap_source = RecordSourceCommand(
        NativeTextSourceAdmissionV1(
            space_id=world, admission_id="source:inspection-recap",
            expected_parent_revision_id=lane.repo.get_head(world).head_revision_id,
            created_at=NOW, body_text=body, expected_body_sha256=digest,
            source_classification="dungeonbuddy.source:session_recap",
            authority="primary", visibility={"kind": "public"},
            spans=_recap_source_spans(body, raw, digest),
        ),
        dungeonbuddy_world_domain_contract(), dungeonbuddy_dnd5e_custom_predicate_profile(),
        lambda *_: True,
    )
    database = lane.repo.record_database
    prepared = recap_source.prepare(database)
    recap_source.dispatch(database, prepared)
    receipt = recap_source.read(database, prepared)
    assert receipt is not None and len(receipt.bindings) > 1
    binding = bound(lane)
    binding.provisioning_id = "test:source"
    monkeypatch.setattr(projection, "resolve_managed_source_identity", lambda _: binding)
    _forbid_export(monkeypatch, lane)

    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[native_graph_explorer_dependency] = lambda: GM
    client = TestClient(app)
    listing = client.post(PATH + "/catalog", json={"managed_world_id": world})
    assert listing.status_code == 200, listing.text
    packet = listing.json()
    assert len(packet["catalogue"]["sources"]) >= 3
    assert advance("after-pin") != packet["scope"]["revision_id"]

    first = receipt.bindings[0].evidence_ref_id
    refs = [entry.evidence_ref_id for entry in receipt.bindings]
    request = {
        "scope": packet["scope"], "evidence_ref_id": first,
        "source_artifact_id": receipt.source_artifact_id,
        "source_revision_id": receipt.source_revision_id,
    }
    parsed = []
    original = record_source_catalog._parse_evidence

    def count(evidence):
        parsed.append(evidence.evidence_ref_id)
        return original(evidence)

    monkeypatch.setattr(record_source_catalog, "_parse_evidence", count)
    opened = client.post(PATH + "/read", json=request)
    assert opened.status_code == 200, opened.text
    assert opened.json()["source"]["body_text"] == body
    assert parsed == [first]

    parsed.clear()
    recap = client.post(PATH + "/read", json={**request, "include_recap_passages": True})
    assert recap.status_code == 200, recap.text
    assert recap.json()["source"] == opened.json()["source"]
    passages = recap.json()["authored_recap_passages"]
    assert passages and all(entry["evidence_ref_id"] in refs[1:] for entry in passages)
    assert {entry["evidence_ref_id"] for entry in passages} <= set(parsed)
    assert sorted(parsed) == sorted(refs)

    parsed.clear()
    wrong = client.post(PATH + "/read", json={
        **request, "include_recap_passages": True, "source_artifact_id": "foreign",
    })
    assert wrong.status_code == 409
    assert wrong.json()["detail"]["code"] == "native_source_inspection_selection_unavailable"
    assert parsed == []

    document_request = {"scope": {"managed_world_id": world}, "source_revision_id": receipt.source_revision_id}
    document = client.post(PATH + "/document", json=document_request)
    assert document.status_code == 200, document.text
    assert document.headers["cache-control"] == "no-store"
    assert document.json()["source"]["body_text"] == body
    assert document.json()["source"]["body_sha256"] == digest
    assert document.json()["scope"]["revision_id"] == lane.repo.get_head(world).head_revision_id
    assert document.json()["title"] == "Unnamed document"
    assert sorted(parsed) == sorted(refs)

    parsed.clear()
    missing = client.post(PATH + "/document", json={**document_request, "source_revision_id": "missing"})
    assert missing.status_code == 409 and parsed == []

    from apps.live_control_server.services import native_source_inspection

    display = native_source_inspection.source_display_metadata

    def withdraw_before_release(items, world_id):
        result = display(items, world_id)
        lane.repo.withdraw_native_source(
            space_id=world_id, source_artifact_id=receipt.source_artifact_id,
            source_revision_id=receipt.source_revision_id,
        )
        return result

    monkeypatch.setattr(native_source_inspection, "source_display_metadata", withdraw_before_release)
    denied = client.post(PATH + "/document", json=document_request)
    assert denied.status_code == 409 and "repaired the bridge" not in denied.text
    assert client.post(PATH + "/document", json=document_request).status_code == 409


@pytest.mark.parametrize("converted", ["saved", "native", "record-v2"], indirect=True)
def test_inspection_and_play_keep_the_selected_source_across_edits(converted, monkeypatch):
    lane, _, _, advance = converted
    world = lane.world.world_id
    binding = bound(lane)
    binding.provisioning_id = "test:source"
    monkeypatch.setattr(projection, "resolve_managed_source_identity", lambda _: binding)
    _forbid_export(monkeypatch, lane)
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[native_graph_explorer_dependency] = lambda: GM
    client = TestClient(app)
    response = client.post(PATH + "/catalog", json={"managed_world_id": world})
    assert response.status_code == 200, response.text
    packet = response.json()
    pin = packet["scope"]
    evidence = lane.selection.evidence_ref_id
    item, = (row for row in packet["catalogue"]["sources"] if evidence in row["evidence_ref_ids"])
    ids = dict(source_artifact_id=item["source_artifact"]["source_artifact_id"],
               source_revision_id=item["source_revision"]["source_revision_id"])
    current = advance("recent")
    assert pin["revision_id"] != current
    request = dict(scope=pin, evidence_ref_id=evidence, **ids)
    opened = client.post(PATH + "/read", json=request)
    assert opened.status_code == 200, opened.text
    assert opened.json()["scope"] == pin
    assert opened.json()["source"]["body_text"] == BODY
    reference = AuthoredSourceReferenceV1(
        managed_world_id=world, native_world_id=world, binding_version=1, knowledge_revision=pin["revision_id"],
        evidence_ref_id=evidence, content_sha256=opened.json()["source"]["body_sha256"],
        selection_kind="full_document", label="Original", **ids,
    )
    play = SimpleNamespace(
        surface=SimpleNamespace(surface_id="play"), owner_scope=SimpleNamespace(world_id=world),
        authored_references=AuthoredReferencesV2(references=(reference,)),
    )
    selected = prepare_authored_sources(play, GM)
    assert selected.context.authority.revision_id == current
    assert selected.reads[0].excerpt.text == BODY
    catalog = selected.reads[0].catalog
    assert catalog.source.revision.source_revision_id == reference.source_revision_id
    context = owner.prepare_native_source_context(managed_world_id=world, principal=GM, revision_id=current)
    assert context.record_catalog
    assert owner.read_native_corpus_member(
        authority=catalog.authority, member=catalog.source, principal=GM, prepared=context,
    ) == BODY
    missing = dict(request, scope=dict(pin, revision_id="revision:missing"))
    assert client.post(PATH + "/read", json=missing).status_code == 409
    from apps.live_control_server.services import native_source_inspection

    original = native_source_inspection.open_admitted_native_text

    def withdraw_after_read(*args, **kwargs):
        result = original(*args, **kwargs)
        assert result.body_text == BODY
        lane.repo.withdraw_native_source(space_id=world, **ids)
        return result

    with monkeypatch.context() as fault:
        fault.setattr(native_source_inspection, "open_admitted_native_text", withdraw_after_read)
        interrupted = client.post(PATH + "/read", json=request)
        assert interrupted.status_code == 409 and "A reports" not in interrupted.text
    denied = client.post(PATH + "/read", json=request)
    assert denied.status_code == 409 and "A reports" not in denied.text
    with pytest.raises(ValueError):
        prepare_authored_sources(play, GM)


@pytest.mark.parametrize("replay", [False, True])
def test_play_discards_the_entire_selection_if_first_source_is_withdrawn(converted, monkeypatch, replay):
    from uuid import uuid4

    from application_state.agent_conversation.native_corpus import NativeAuthoredSourceReadV1

    lane, _, _, advance = converted
    world = lane.world.world_id
    binding = bound(lane)
    binding.provisioning_id = "test:play"
    monkeypatch.setattr(projection, "resolve_managed_source_identity", lambda _: binding)
    revision = advance("more")
    _forbid_export(monkeypatch, lane)
    context = owner.prepare_native_source_context(managed_world_id=world, principal=GM)
    refs = tuple(AuthoredSourceReferenceV1(
        managed_world_id=world, native_world_id=world, binding_version=1, knowledge_revision=revision,
        source_artifact_id=row.source_artifact.source_artifact_id,
        source_revision_id=row.source_revision.source_revision_id,
        evidence_ref_id=row.evidence_ref_ids[0], content_sha256=row.source_revision.content_sha256,
        selection_kind="full_document", label="Selected",
    ) for row in context.admitted_source_metadata[:2])
    assert len(refs) == 2
    request = SimpleNamespace(
        surface=SimpleNamespace(surface_id="play"), owner_scope=SimpleNamespace(world_id=world),
        authored_references=AuthoredReferencesV2(references=refs),
    )
    selected = prepare_authored_sources(request, GM)
    events = tuple(NativeAuthoredSourceReadV1(
        event_id=uuid4(), capture_event_id=uuid4(), sequence=index + 1, reference_index=index,
        catalog=row.catalog, excerpt=row.excerpt,
    ) for index, row in enumerate(selected.reads))
    turn = SimpleNamespace(graph_context_receipt=SimpleNamespace(authored_source_context=selected.context),
                           graph_context_execution=SimpleNamespace(events=events))
    step = "read_native_corpus_member" if replay else "read_authored_source"
    read = getattr(owner, step)
    completed = []

    def interrupted(*args, **kwargs):
        result = read(*args, **kwargs)
        if not completed:
            lane.repo.withdraw_native_source(
                space_id=world, source_artifact_id=refs[0].source_artifact_id,
                source_revision_id=refs[0].source_revision_id,
            )
        completed.append(result)
        return result

    monkeypatch.setattr(owner, step, interrupted)
    with pytest.raises(ValueError, match="authority changed during the read"):
        prepare_authored_sources(request, GM, existing_turn=turn if replay else None)
    assert len(completed) == 2
