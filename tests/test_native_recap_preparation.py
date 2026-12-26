"""Authenticated review boundary and real WK/Core preparation, with read owners stubbed.

Core admission/extension/opening are real in memory; APP reads are stubbed. No DB/provider IO.
"""

from datetime import timedelta
from pathlib import Path
from pydantic import ValidationError
from apps.live_control_server.models.native_recap_preparation import (
    NativeRecapReviewEnvelope, RecordSelection, SelectedDescriptionExtent, SelectedFact,
)
from apps.live_control_server.services.graph_object_authoring_prepare import decode_publication_intent

import copy
import json
from hashlib import sha256
from types import SimpleNamespace
from uuid import uuid4
from datetime import UTC, datetime

from dungeonmind.application.vnext import publish_native_text_source_evidence, publish_native_source_evidence_extension
from dungeonmind.contracts.vnext.native_source import NativeTextSourceAdmissionV1, NativeSourceEvidenceExtensionV1
from dungeonmind.contracts.vnext.knowledge import PublishKnowledgeRevisionCommand
from dungeonmind.infrastructure.memory.vnext_sources import InMemoryNativeSourceEvidenceRepository

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from worldkeeper.application import CreateObject, CreateRelationship, DurableObjectRef, ResultOf, UseExisting

from apps.live_control_server.routes.extract_promote import router
from apps.live_control_server.services import native_recap_preparation as service
from apps.live_control_server.integrations.worldkeeper import registry_standing_consumer as transport
from application_state.source.service import get_source_markdown as read_actual_source
from graph_memory.candidate_graph_preview import NODE_TYPES
from graph_memory.source_span import build_source_span_index_for_text
# Preserve real owner functions before the older synthetic lane patches them.
from apps.live_control_server.services.native_recap_source_admission import inspect as _context_actual_inspect
from apps.live_control_server.services.graph_run_registry import load_reviewable_extraction_data as _context_actual_load
from tests.test_con_ready_play_worldkeeper_consumer import (
    _repository, SPACE_ID, CAMPAIGN_ID,
)

TOKEN = "synthetic-native-recap-review-operator-credential"
META = {
    "visibility": {"kind": "labels_any", "labels": ["dungeonbuddy.visibility:gm"]},
    "epistemic_basis": "asserted", "claim_mode": "dungeonbuddy.claim:fact",
    "standing": "provisional", "temporal_scope": {"kind": "timeless"},
}


def choice(identifier, kind="node", action="create", fields=("label", "node_type"), **extra):
    return dict(kind=kind, record_id=identifier, action=action,
                facts=[dict(field=f, metadata=copy.deepcopy(META)) for f in fields], **extra)


@pytest.fixture
def lane(monkeypatch, tmp_path, request):
    monkeypatch.setenv("DMB_AUTH_MODE", "local_operator")
    monkeypatch.setenv("DMB_DEPLOYMENT_ENVIRONMENT", "local")
    monkeypatch.setenv("DMB_AGENT_GRAPH_AUTH_MODE", "local_operator")
    monkeypatch.setenv("DMB_AGENT_GRAPH_AUTH_ENVIRONMENT", "local")
    monkeypatch.setenv("DMB_AGENT_GRAPH_LOCAL_OPERATOR_TOKEN", TOKEN)
    monkeypatch.setenv("DMB_GRAPH_REVIEW_PREPARE_BINDING_KEY", "synthetic-native-recap-review-key")
    seed = _repository(evidence=False, v3=getattr(request, "param", None) != "source_order_closed")
    snapshot = seed.get_revision(SPACE_ID, seed.get_head(SPACE_ID).head_revision_id)
    profile_ref = snapshot.revision.semantic_profile_ref
    if getattr(request, "param", None) in {"source_order_observation", "reviewed_observation"}:
        from graph_memory.vnext.domain_runtime import (
            DUNGEONBUDDY_OBSERVATION_PROFILE_DIGEST,
            DUNGEONBUDDY_OBSERVATION_PROFILE_REVISION,
        )

        profile_ref = profile_ref.model_copy(update={
            "profile_revision": DUNGEONBUDDY_OBSERVATION_PROFILE_REVISION,
            "descriptor_sha256": DUNGEONBUDDY_OBSERVATION_PROFILE_DIGEST,
        })
    if getattr(request, "param", None) in {"source_order_manual", "reviewed_observation_manual"}:
        from graph_memory.vnext.domain_runtime import (
            DUNGEONBUDDY_MANUAL_PROFILE_DIGEST,
            DUNGEONBUDDY_MANUAL_PROFILE_REVISION,
        )

        profile_ref = profile_ref.model_copy(update={
            "profile_revision": DUNGEONBUDDY_MANUAL_PROFILE_REVISION,
            "descriptor_sha256": DUNGEONBUDDY_MANUAL_PROFILE_DIGEST,
        })
    repo = InMemoryNativeSourceEvidenceRepository()
    repo.publish_revision(PublishKnowledgeRevisionCommand(
        space_id=SPACE_ID, operation_ids=["fixture-genesis"],
        graph_schema=snapshot.revision.graph_schema, graph_payload=snapshot.graph_payload,
        domain_contract_ref=snapshot.revision.domain_contract_ref,
        semantic_profile_ref=profile_ref,
        created_at=datetime(2026, 10, 31, tzinfo=UTC),
    ))
    bound = {"native_world_id": SPACE_ID, "binding_version": 3}
    source_id = "artifact:recap:v2:review-fixture"
    text = "A traveller met Pippa near the towér.\r\n\r\nThe traveller brought a lantern.\r\n\r\nAnother unrelated episode.\r\n"
    if getattr(request, "param", None) == "automatic_markdown":
        text = text.replace("A traveller met Pippa near the towér.", "A traveller met Pippa. Pippa is inside the towér.")
        text = text.replace("The traveller brought a lantern.", "At dusk a traveller met Pippa again.")
    source_order = getattr(request, "param", None) in {"source_order", "source_order_closed", "source_order_observation", "source_order_manual"}
    if source_order:
        text = ("An arrival happened. A discussion happened. Each occurred before a departure. "
                "Their relative order is not stated. Pippa is a person.\r\n\r\n"
                "The traveller brought a lantern.\r\n\r\nAnother unrelated episode.\r\n")
    digest = sha256(text.encode()).hexdigest()
    spans = build_source_span_index_for_text(source_artifact_id=source_id, content_sha256=digest, text=text)
    evidence = [dict(source_ref_id="source:fixture", source_artifact_id=source_id,
                     source_span_ref_id=spans.spans[0].source_span_id,
                     can_open_source=True, can_highlight_span=True,
                     evidence_role="source_evidence", anchor_quotes=[text.splitlines()[0] if source_order else "A traveller met Pippa"])]
    state = dict(canon_state="candidate_extraction", lifecycle_state="candidate",
                 evidence_role="source_evidence", authority_state="llm_generated", visibility_state="gm_private")
    def node(identifier, kind):
        return dict(node_id=identifier, label=identifier, node_type=kind, description="Exact saved description",
                    importance="high", semantic_state=state, evidence_refs=evidence,
                    proposed_action="create", confidence="high")
    payload = dict(
        schema="dmb_candidate_graph_preview_v0", version="0.1", preview_id="preview:fixture",
        campaign_id=CAMPAIGN_ID, session_id="session-8", source_artifact_ids=[source_id], status="preview",
        nodes=[node("new", "character"), node("existing", "location")],
        edges=[dict(edge_id="edge", from_node_id="new", to_node_id="existing", label="met",
                    relationship_type="met_at", semantic_state=state, evidence_refs=evidence,
                    proposed_action="create", confidence="high")],
        beats=[dict(beat_id="beat", title="A meeting", summary="A traveller met Pippa", order=1,
                    involved_node_ids=["new"], evidence_refs=evidence)],
        ignored_items=[dict(item_id="ignored", label="Aside", reason="not fact", evidence_refs=evidence)],
        deferred_items=[dict(item_id="deferred", label="Possibility", reason="unresolved", evidence_refs=evidence)],
        proposed_writes=[], diagnostics=dict(preview_only=True, extraction_performed=False, llm_used=False,
            runtime_connected=False, plan_connected=False, agent_interaction_connected=False,
            corpus_scanned=False, corpus_mutated=False, facts_promoted=False, canon_promoted=False,
            unresolved_evidence_refs=0, missing_evidence_objects=0, warning_count=0),
    )
    payload["nodes"][0].update(aliases=["Someone"], session_actions=["Met Pippa"],
        corpus_ref=dict(type="pc", ref_id="not-a-native-identity", resolution="resolved"))
    artifact = SimpleNamespace(source_artifact_id=source_id, content_sha256=digest, world_id=SPACE_ID,
                               source_domain="recap", campaign_id=CAMPAIGN_ID, session_id="session-8")
    source = SimpleNamespace(**vars(artifact), source_revision_id=uuid4(), media_type="text/markdown",
                             encoding="utf-8", markdown=text)
    run = SimpleNamespace(run_id="saved-run", revision=5, source_domain="recap", campaign_id=CAMPAIGN_ID,
                          session_id="session-8", lineage={"world_campaign_ingest_context": dict(
                              managed_world_id="managed", campaign_id=CAMPAIGN_ID, **bound)})
    data = SimpleNamespace(run=run, source_artifact=artifact, source_bytes=text.encode(), span_index=spans)
    domain, profile = service.native.descriptors(repo, SPACE_ID, repo.get_head(SPACE_ID).head_revision_id)
    def span(ref, role, start, end):
        return dict(client_ref=ref, evidence_role=role, start_byte=start, end_byte=end,
                    expected_slice_sha256=sha256(text.encode()[start:end]).hexdigest())
    now = datetime(2026, 10, 31, tzinfo=UTC)
    receipt = publish_native_text_source_evidence(
        repository=repo, domain_contract=domain, semantic_profile=profile,
        request=NativeTextSourceAdmissionV1(
            space_id=SPACE_ID, admission_id="fixture-source",
            expected_parent_revision_id=repo.get_head(SPACE_ID).head_revision_id,
            created_at=now, body_text=text, expected_body_sha256=digest,
            source_classification="dungeonbuddy.source:session_recap", authority="primary",
            visibility=META["visibility"],
            origin=dict(namespace="test.recap", object_id=source_id, revision_id=str(source.source_revision_id)),
            spans=[span("context", "context", 0, len(text.encode()))],
        ),
    )
    raw_lines = text.splitlines(keepends=True)
    first_end = len(raw_lines[0].encode())
    second_start = len(''.join(raw_lines[:2]).encode())
    second_end = len(''.join(raw_lines[:3]).encode())
    third_start = len(''.join(raw_lines[:4]).encode())
    extension = publish_native_source_evidence_extension(
        repository=repo, domain_contract=domain, semantic_profile=profile,
        audience_labels=("dungeonbuddy.visibility:gm",),
        request=NativeSourceEvidenceExtensionV1(
            space_id=SPACE_ID, extension_id="fixture-support",
            original_admission_id=receipt.admission_id,
            source_artifact_id=receipt.source_artifact_id, source_revision_id=receipt.source_revision_id,
            expected_body_sha256=digest, created_at=now,
            expected_parent_revision_id=repo.get_head(SPACE_ID).head_revision_id,
            expected_source_authority_epoch=repo.open_native_source_view(SPACE_ID).epoch,
            spans=[span("first", "support", 0, first_end),
                   span("second", "support", second_start, second_end),
                   span("unrelated", "support", third_start, len(text.encode())),
                   span("contradiction", "contradiction", 0, 1),
                   span("partial", "support", 0, 2)],
        ),
    )
    support_ids = {binding.client_ref: binding.evidence_ref_id for binding in extension.bindings}
    monkeypatch.setitem(META, "evidence_ref_ids", [support_ids["first"]])
    admitted = SimpleNamespace(state="admitted", opening=SimpleNamespace(state="verified"),
        app_source_artifact_id=source_id, app_source_revision_id=source.source_revision_id,
        app_body_sha256=digest, native_world_id=SPACE_ID, binding_version=3,
        evidence_ref_id=receipt.bindings[0].evidence_ref_id, admission_id=receipt.admission_id,
        source_artifact_id=receipt.source_artifact_id, source_revision_id=receipt.source_revision_id)
    monkeypatch.setenv("DMB_ARTIFACT_DATA_ROOT", str(tmp_path))
    monkeypatch.setattr(service, "load_reviewable_extraction_data", lambda *_: data)
    monkeypatch.setattr(service.sources, "get_source_markdown", lambda **_: source)
    monkeypatch.setattr(service.admission, "inspect", lambda *_: admitted)
    monkeypatch.setattr(service.native, "binding", lambda _: copy.deepcopy(bound))
    monkeypatch.setattr(service.native, "repository", lambda: repo)
    parent = repo.get_head(SPACE_ID).head_revision_id
    context, access = service.native.access_context(repo, SPACE_ID)
    import httpx
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", lambda *_: pytest.fail("provider HTTP forbidden"))
    app = FastAPI()
    app.include_router(router)
    client = TestClient(app, client=("127.0.0.1", 50000))
    body = dict(managed_world_id="managed", campaign_id=CAMPAIGN_ID, run_id="saved-run",
        expected_run_revision=5, source_admission_run_id="admitted-run",
        expected_parent_revision_id=parent, expected_source_authority_epoch=access.source_view.epoch, selections=[choice("new"),
            choice("existing", action="use_existing", entity_id="ent:pippa", fields=()),
            choice("beat", kind="beat", fields=("title", "node_type", "summary")),
            dict(kind="edge", record_id="edge", action="create", metadata=copy.deepcopy(META))])
    def refresh():
        data.candidate_bytes = json.dumps(payload).encode()
        body["candidate_sha256"] = sha256(data.candidate_bytes).hexdigest()
    refresh()
    def post(body_override=None):
        return client.post("/api/live/extract-promote/native-prepare", json=body_override or body,
                           headers={"Authorization": "Bearer " + TOKEN})
    return SimpleNamespace(**locals())


def test_ordinary_HTTP_exact_choices_real_WK_preparation_without_writes(lane):
    before = copy.deepcopy({key: value for key, value in lane.repo.__dict__.items() if key != "_lock"})
    response = lane.post()
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["publication"] == "not_performed" and result["status"] == "prepared"
    prepared = transport.decode_prepared(result["prepared"])
    operations = prepared.prepared_operations
    assert isinstance(operations[0], CreateObject)
    assert operations[0].facts[1].value.term == "dungeonbuddy:character"  # neither NPC nor PC
    assert isinstance(operations[1], UseExisting) and operations[1].durable_object_id == "ent:pippa"
    assert operations[2].facts[1].value.term == "dungeonbuddy:session_beat"
    assert len([op for op in operations if isinstance(op, CreateRelationship)]) == 1
    edge = operations[-1]
    assert edge.source == ResultOf("record:0") and edge.target == DurableObjectRef("ent:pippa")
    assert edge.predicate == "dungeonbuddy.custom:met_at"
    assert all(f.metadata.evidence_ref_ids == (lane.support_ids["first"],) for op in operations[:-1] for f in op.facts)
    assert operations[0].facts[0].metadata.standing == "provisional"
    assert len(result["records"]) == 6
    assert result["records"][0]["held_aliases"] == ["Someone"]
    assert "session_actions:0" in result["records"][0]["unselected_fields"]
    assert {key: value for key, value in lane.repo.__dict__.items() if key != "_lock"} == before


def historical_context(lane, history):
    if history == "absent":
        lane.run.lineage = {"generation": {"retained": True}}
    elif history == "older_binding":
        lane.run.lineage["world_campaign_ingest_context"]["binding_version"] -= 1
    elif history == "foreign_binding":
        lane.run.lineage["world_campaign_ingest_context"].update(
            managed_world_id="foreign-managed", native_world_id="foreign-native")


@pytest.mark.parametrize("history", ["current", "absent", "older_binding"])
@pytest.mark.parametrize("fault,expected", [
    ("revision", "candidate_run_changed"), ("digest", "candidate_bytes_changed"),
    ("uuid", "candidate_admission_mismatch"), ("scope", "candidate_source_mismatch"),
    ("binding", "candidate_admission_mismatch"), ("unavailable", "candidate_source_not_admitted"),
    ("source", "candidate_source_mismatch"), ("parent", "candidate_parent_stale"),
    ("quote", "run_not_promotable"), ("epoch", "candidate_source_authority_stale"), ("dangling", "selected_edge_endpoint_held"),
    ("source_world", "candidate_source_mismatch"),
    ("descriptor_world", "candidate_source_mismatch"),
    ("admission_world", "candidate_admission_mismatch"),
    ("admission_digest", "candidate_admission_mismatch"),
    ("source_digest", "candidate_source_mismatch"),
    ("session", "candidate_source_mismatch"),
    ("candidate_source", "candidate_document_scope_mismatch"),
    ("candidate_session", "candidate_document_scope_mismatch"),
])
def test_exact_owner_and_review_refusals(lane, fault, expected, history):
    historical_context(lane, history)
    generation_history = copy.deepcopy(lane.run.lineage)
    if fault == "revision":
        lane.body["expected_run_revision"] = 4
    elif fault == "digest":
        lane.body["candidate_sha256"] = "0" * 64
    elif fault == "uuid":
        lane.admitted.app_source_revision_id = uuid4()
    elif fault == "scope":
        lane.source.campaign_id = "foreign"
    elif fault == "binding":
        lane.bound["binding_version"] = 4
    elif fault == "unavailable":
        lane.admitted.opening.state = "unavailable"
    elif fault == "source":
        lane.source.markdown += "changed"
    elif fault == "parent":
        lane.body["expected_parent_revision_id"] = "rev:stale"
    elif fault == "epoch":
        lane.body["expected_source_authority_epoch"] += 1
    elif fault == "quote":
        lane.payload["nodes"][0]["evidence_refs"][0]["anchor_quotes"] = ["invented text"]
        lane.refresh()
    elif fault == "dangling":
        lane.body["selections"][1] = choice("existing", action="defer", fields=())
    elif fault == "source_world":
        lane.source.world_id = "foreign-world"
    elif fault == "descriptor_world":
        lane.artifact.world_id = "foreign-world"
    elif fault == "admission_world":
        lane.admitted.native_world_id = "foreign-world"
    elif fault == "admission_digest":
        lane.admitted.app_body_sha256 = "0" * 64
    elif fault == "source_digest":
        lane.source.content_sha256 = "0" * 64
    elif fault == "session":
        lane.source.session_id = "session-9"
    elif fault == "candidate_source":
        lane.payload["source_artifact_ids"] = ["artifact:foreign"]
        lane.refresh()
    elif fault == "candidate_session":
        lane.payload["session_id"] = "session-9"
        lane.refresh()
    before = copy.deepcopy({key: value for key, value in lane.repo.__dict__.items() if key != "_lock"})
    response = lane.post()
    assert response.status_code in (409, 422), response.text
    assert expected in response.text
    assert {key: value for key, value in lane.repo.__dict__.items() if key != "_lock"} == before
    assert lane.run.lineage == generation_history


def test_auth_and_closed_request_before_read_owners(lane, monkeypatch):
    monkeypatch.setattr(service, "load_reviewable_extraction_data", lambda *_: pytest.fail("unauthorized read"))
    assert lane.client.post("/api/live/extract-promote/native-prepare", json=lane.body).status_code == 401
    for mutate in (
        lambda b: b.update(evidence_ref_id="ev:forged"),
        lambda b: b["selections"].append(b["selections"][0]),
        lambda b: b["selections"][0]["facts"][0]["metadata"].update(scope=["caller-invented"]),
        lambda b: b["selections"][0].update(entity_id="ent:guessed"),
        lambda b: b["selections"][0]["facts"].append(b["selections"][0]["facts"][0]),
    ):
        body = copy.deepcopy(lane.body)
        mutate(body)
        assert lane.post(body).status_code == 422
    raw = json.dumps(lane.body).replace('"run_id": "saved-run"', '"run_id":"other","run_id":"saved-run"')
    assert lane.client.post("/api/live/extract-promote/native-prepare", content=raw,
        headers={"Authorization": "Bearer " + TOKEN, "Content-Type": "application/json"}).status_code == 422


@pytest.mark.parametrize("race", ["binding", "parent"])
def test_race_after_actual_preparation_refuses(lane, monkeypatch, race):
    runtime = transport.runtime
    def prepare_then_change(*args, **kwargs):
        actual = runtime(*args, **kwargs)
        class Racing:
            def prepare_change(self, intent):
                result = actual.prepare_change(intent)
                if race == "binding":
                    lane.bound["binding_version"] += 1
                else:
                    monkeypatch.setattr(lane.repo, "get_head", lambda *_: SimpleNamespace(head_revision_id="rev:new"))
                return result
        return Racing()
    monkeypatch.setattr(transport, "runtime", prepare_then_change)
    response = lane.post()
    assert response.status_code == 409
    assert ("candidate_binding_changed" if race == "binding" else "candidate_parent_stale") in response.text


def test_all_current_kinds_and_explicit_action_fact(lane):
    lane.body["selections"] = [choice("new")]
    for kind in sorted(NODE_TYPES):
        lane.payload["nodes"][0]["node_type"] = kind
        lane.refresh()
        response = lane.post()
        assert response.status_code == 200, response.text
        prepared = transport.decode_prepared(response.json()["prepared"])
        assert prepared.prepared_operations[0].facts[1].value.term.endswith(":" + kind)
    lane.payload["nodes"][0]["node_type"] = "invented_kind"
    lane.refresh()
    assert "unsupported_candidate_kind" in lane.post().text
    lane.payload["nodes"][0]["node_type"] = "character"
    lane.refresh()
    lane.body["selections"][0]["facts"] = [
        dict(field="session_actions", index=0, metadata=copy.deepcopy(META)),
        *choice("new", fields=("label",))["facts"],
    ]
    response = lane.post()
    assert response.status_code == 200, response.text
    fact = transport.decode_prepared(response.json()["prepared"]).prepared_operations[0].facts[0]
    assert fact.value.value == "Met Pippa"


def test_whole_115_record_inventory_and_no_automatic_acceptance(lane):
    node, edge, beat = (copy.deepcopy(lane.payload[k][0]) for k in ("nodes", "edges", "beats"))
    lane.payload["nodes"] = [dict(node, node_id=f"node:{i}") for i in range(51)]
    lane.payload["edges"] = [dict(edge, edge_id=f"edge:{i}", from_node_id="node:0", to_node_id="node:1") for i in range(46)]
    lane.payload["beats"] = [dict(beat, beat_id=f"beat:{i}", involved_node_ids=["node:0"], order=i+1) for i in range(12)]
    for kind in ("ignored_items", "deferred_items"):
        lane.payload[kind] = [dict(lane.payload[kind][0], item_id=f"{kind}:{i}") for i in range(3)]
    lane.refresh()
    lane.body["selections"] = []
    response = lane.post()
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["prepared"] is None and result["status"] == "held"
    assert len(result["records"]) == 115
    assert all(record["disposition"] == "held" for record in result["records"])


@pytest.mark.parametrize("kind,record_id,fields", [
    ("node", "new", ("node_type", "description")),
    ("beat", "beat", ("node_type", "summary")),
])
def test_recap_create_requires_selected_name(lane, kind, record_id, fields):
    lane.body["selections"] = [choice(record_id, kind=kind, fields=fields)]
    response = lane.post()
    assert response.status_code == 409 and "recap_create_name_required" in response.text
    assert lane.repo.get_head(SPACE_ID).head_revision_id == lane.parent


def test_nameless_legacy_packet_can_recover_but_cannot_first_commit(lane, monkeypatch):
    lane.body["selections"] = [choice("beat", kind="beat", fields=("node_type", "summary"))]
    with monkeypatch.context() as legacy:
        legacy.setattr(service, "_require_create_name", lambda _: None)
        packet = confirmation(lane)

    refused = confirm(lane, packet)
    assert refused.status_code == 409 and "recap_create_name_required" in refused.text
    assert lane.repo.get_head(SPACE_ID).head_revision_id == lane.parent

    with monkeypatch.context() as legacy:
        legacy.setattr(service, "_require_create_name", lambda _: None)
        published = confirm(lane, packet)
    assert published.status_code == 200, published.text
    replay = confirm(lane, packet)
    assert replay.status_code == 200, replay.text
    assert replay.json()["recovered"]
    assert replay.json()["result"] == published.json()["result"]


def test_reviewed_metadata_and_temporal_qualification_survive(lane):
    lane.body["selections"] = [choice("new", fields=("description", "label"))]
    metadata = lane.body["selections"][0]["facts"][0]["metadata"]
    metadata.update(claim_mode="dungeonbuddy.claim:belief", epistemic_basis="asserted",
        temporal_scope={"kind": "domain_ref", "schema_term": "dungeonbuddy.time:fictional_anchor_v1",
                        "payload": {"episode": "session-8", "qualified": True}},
        domain_metadata=[{"schema_term": "dungeonbuddy.domain_metadata:world_context_v1",
                          "payload": {"uncertain": ["who reported it"]}}])
    response = lane.post()
    assert response.status_code == 200, response.text
    fact = transport.decode_prepared(response.json()["prepared"]).prepared_operations[0].facts[0]
    from worldkeeper.application.contracts import thaw_json
    assert fact.metadata.claim_mode == "dungeonbuddy.claim:belief"
    assert thaw_json(fact.metadata.temporal_scope.payload) == {"episode": "session-8", "qualified": True}
    assert thaw_json(fact.metadata.domain_metadata[0].payload) == {"uncertain": ["who reported it"]}


def test_owner_unavailable_error_keeps_failure_status(lane, monkeypatch):
    from application_state.errors import ApplicationStateUnavailableError
    def unavailable(**_):
        raise ApplicationStateUnavailableError("synthetic owner unavailable")
    monkeypatch.setattr(service.sources, "get_source_markdown", unavailable)
    response = lane.post()
    assert response.status_code == 503 and "synthetic owner unavailable" in response.text


def test_native_contract_rejects_unknown_epistemic_basis(lane):
    lane.body["selections"] = [choice("new", fields=("description", "label"))]
    lane.body["selections"][0]["facts"][0]["metadata"]["epistemic_basis"] = "unregistered"
    response = lane.post()
    assert response.status_code == 409 and "malformed_semantic_contract" in response.text


@pytest.mark.parametrize('body', [b'{"a":1,"a":2}', b'{"a":NaN}', b'{"a":Infinity}', b'not-json'])
def test_shared_json_gate_refuses_before_review_owner_io(lane, monkeypatch, body):
    monkeypatch.setattr(service, 'load_reviewable_extraction_data',
                        lambda *_: pytest.fail('Malformed JSON reached source owner'))
    response = lane.client.post('/api/live/extract-promote/native-prepare', content=body,
        headers={'Authorization': 'Bearer ' + TOKEN, 'Content-Type': 'application/json'})
    assert response.status_code == 422
    assert response.json()['detail']['code'] == 'invalid_json'


def test_actual_app_retires_directory_standing_without_removing_native_consumers():
    from apps.live_control_server.main import create_app
    paths = {getattr(route, 'path', '') for route in create_app().routes}
    assert not any(path.startswith('/api/live/extract-promote/registry-standing') for path in paths)
    assert '/api/live/extract-promote/native-prepare' in paths
    assert '/api/live/source-statements/extend-evidence' in paths


@pytest.mark.parametrize("target", ["field", "edge"])
@pytest.mark.parametrize("bad", ["context", "contradiction", "unrelated", "partial", "missing"])
def test_only_selected_support_in_saved_record_witness_is_accepted(lane, target, bad):
    metadata = (lane.body["selections"][0]["facts"][0]["metadata"] if target == "field"
                else lane.body["selections"][-1]["metadata"])
    identifier = (lane.admitted.evidence_ref_id if bad == "context" else
                  "ev:absent" if bad == "missing" else lane.support_ids[bad])
    metadata["evidence_ref_ids"] = [identifier]
    before = copy.deepcopy({k: v for k, v in lane.repo.__dict__.items() if k != "_lock"})
    response = lane.post()
    expected = ("candidate_support_required" if bad in {"context", "contradiction", "missing"}
                else "candidate_support_outside_witness")
    assert response.status_code == 409 and expected in response.text, response.text
    assert {k: v for k, v in lane.repo.__dict__.items() if k != "_lock"} == before


@pytest.mark.parametrize("empty", [True, False])
def test_each_fact_requires_explicit_nonempty_support_selection(lane, empty):
    metadata = lane.body["selections"][0]["facts"][0]["metadata"]
    if empty:
        metadata["evidence_ref_ids"] = []
    else:
        metadata.pop("evidence_ref_ids")
    assert lane.post().status_code == 422


def test_available_same_bytes_from_another_admitted_source_cannot_support_candidate(lane):
    other = publish_native_text_source_evidence(
        repository=lane.repo, domain_contract=lane.domain, semantic_profile=lane.profile,
        request=NativeTextSourceAdmissionV1(
            space_id=SPACE_ID, admission_id="different-source",
            expected_parent_revision_id=lane.repo.get_head(SPACE_ID).head_revision_id,
            created_at=lane.now, body_text=lane.text, expected_body_sha256=lane.digest,
            source_classification="dungeonbuddy.source:session_recap", authority="primary",
            visibility=META["visibility"],
            origin=dict(namespace="test.recap", object_id="another-session", revision_id="1"),
            spans=[lane.span("foreign", "support", 0, lane.first_end)],
        ),
    )
    lane.body["expected_parent_revision_id"] = lane.repo.get_head(SPACE_ID).head_revision_id
    lane.body["expected_source_authority_epoch"] = lane.repo.open_native_source_view(SPACE_ID).epoch
    lane.body["selections"][0]["facts"][0]["metadata"]["evidence_ref_ids"] = [other.bindings[0].evidence_ref_id]
    response = lane.post()
    assert response.status_code == 409 and "candidate_support_source_mismatch" in response.text


def test_per_field_multi_span_choices_survive_actual_WK_materialization(lane):
    second = copy.deepcopy(lane.evidence[0])
    second.update(source_span_ref_id=lane.spans.spans[1].source_span_id,
                  anchor_quotes=["The traveller brought a lantern"])
    lane.payload["nodes"][0]["evidence_refs"].append(second)
    lane.payload["edges"][0]["evidence_refs"] = [second]
    lane.refresh()
    lane.body["selections"][0]["facts"][1]["metadata"]["evidence_ref_ids"] = [
        lane.support_ids["first"], lane.support_ids["second"]]
    lane.body["selections"][-1]["metadata"]["evidence_ref_ids"] = [lane.support_ids["second"]]
    before = lane.repo.get_head(SPACE_ID)
    response = lane.post()
    assert response.status_code == 200, response.text
    result = response.json()
    prepared = transport.decode_prepared(result["prepared"])
    assert prepared.prepared_operations[0].facts[0].metadata.evidence_ref_ids == (lane.support_ids["first"],)
    assert prepared.prepared_operations[0].facts[1].metadata.evidence_ref_ids == (
        lane.support_ids["first"], lane.support_ids["second"])
    assert prepared.prepared_operations[-1].metadata.evidence_ref_ids == (lane.support_ids["second"],)
    assert result["expected_source_authority_epoch"] == lane.body["expected_source_authority_epoch"]
    assert lane.repo.get_head(SPACE_ID) == before  # HTTP preparation never publishes.
    # Exercise the existing commit owner, not an invented HTTP confirmation path.
    runtime = transport.runtime(lane.repo, lane.domain, lane.profile,
                                now=prepared.prepared_at, operation_id=prepared.prepared_change_id)
    committed = runtime.commit_prepared_change(prepared, confirmed_by="fixture-operator")
    _, access = service.native.access_context(lane.repo, SPACE_ID)
    assert access.revision_id == committed.child_revision_id
    assert {w.evidence_ref_id for w in prepared.evidence_witnesses} == {
        lane.support_ids["first"], lane.support_ids["second"]}
    for row in committed.assertion_results:
        assertion = access.parsed.get_assertion(row.durable_assertion_id)
        assert assertion.metadata.evidence_ref_ids and set(assertion.metadata.evidence_ref_ids) <= {
            lane.support_ids["first"], lane.support_ids["second"]}


def test_source_epoch_race_after_preparation_refuses(lane, monkeypatch):
    original = transport.runtime
    def racing(*args, **kwargs):
        actual = original(*args, **kwargs)
        class Runtime:
            def prepare_change(self, intent):
                result = actual.prepare_change(intent)
                lane.repo._native_epoch += 1
                return result
        return Runtime()
    monkeypatch.setattr(transport, "runtime", racing)
    response = lane.post()
    assert response.status_code == 409 and "candidate_source_authority_changed" in response.text


def test_missing_owner_source_refuses_without_falling_back_to_APP_bytes(lane):
    lane.repo._native_records.clear()
    response = lane.post()
    assert response.status_code == 409 and "candidate_support_unavailable" in response.text


@pytest.mark.parametrize("unknown", ["record", "field"])
def test_support_does_not_authorize_unselected_candidate_content(lane, unknown):
    if unknown == "record":
        lane.body["selections"][0]["record_id"] = "not-in-saved-candidate"
        expected = "unknown_candidate_selection"
    else:
        lane.body["selections"][0]["facts"][0].update(field="session_actions", index=3)
        expected = "unknown_candidate_field"
    response = lane.post()
    assert response.status_code == 409 and expected in response.text


def confirmation(lane):
    response = lane.post()
    assert response.status_code == 200, response.text
    return {key: response.json()[key] for key in ("envelope", "prepared", "token")}


def confirm(lane, packet):
    return lane.client.post("/api/live/extract-promote/native-confirm", json=packet,
                           headers={"Authorization": "Bearer " + TOKEN})


@pytest.mark.parametrize("history", ["current", "absent", "older_binding", "foreign_binding"])
def test_ordinary_confirmation_commits_once_and_selected_query_opens_support(lane, history):
    historical_context(lane, history)
    def retained():
        return (vars(lane.run), vars(lane.source), vars(lane.artifact),
                lane.data.source_bytes, lane.data.candidate_bytes, lane.data.span_index)
    original = copy.deepcopy(retained())
    from apps.live_control_server.services.agent_graph_auth import NativeGraphPrincipal
    from apps.live_control_server.services.native_graph_reads import prepare_query, read_selected
    from application_state.agent_conversation.native_plan_assertions import NativePlanAssertionReadAuthorizedV1
    packet = confirmation(lane)
    before = len(lane.repo.head_events(SPACE_ID))
    response = confirm(lane, packet)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["status"] == "committed" and not result["recovered"]
    replay = confirm(lane, packet)
    assert replay.status_code == 200, replay.text
    assert replay.json()["recovered"] and replay.json()["result"] == result["result"]
    assert len(lane.repo.head_events(SPACE_ID)) == before + 1
    child = lane.repo.get_revision(SPACE_ID, result["result"]["child_revision_id"])
    assert len(child.graph_payload["assertions"]) == 6  # selected fields and exact edge only
    edge = next(a for a in child.graph_payload["assertions"] if a["predicate"] == "dungeonbuddy.custom:met_at")
    assert edge["value"] == {"kind": "entity_ref", "entity_id": "ent:pippa"}
    principal = NativeGraphPrincipal(subject="test:gm", role="gm", auth_method="local_operator")
    binding = SimpleNamespace(managed_world_id="managed", **lane.bound)
    context, query = prepare_query("managed", "new", principal, repository=lane.repo,
        resolve_binding=lambda _: binding, scope_mode="campaign", campaign_id=CAMPAIGN_ID)
    assert query.assertion_matches
    grant = NativePlanAssertionReadAuthorizedV1(event_id=uuid4(), sequence=0,
        provider_attempt_id=uuid4(), query_sha256=query.sha256,
        assertion_ids=tuple(match.assertion_id for match in query.assertion_matches))
    reads, unavailable = read_selected(context, grant, principal)
    assert reads and not unavailable
    assert all(r.spans[0].evidence_ref_id == lane.support_ids["first"] for r in reads)
    assert all(r.spans[0].text == lane.text.splitlines(keepends=True)[0] for r in reads)
    assert retained() == original


@pytest.mark.parametrize("fault", ["token", "digest", "principal", "packet", "purpose", "extra", "naive_expiry", "binding", "expiry", "parent", "epoch"])
def test_confirmation_refuses_invalid_authority_without_publication(lane, monkeypatch, fault):
    from datetime import timedelta
    packet = confirmation(lane)
    if fault == "token":
        packet["token"] += "x"
    elif fault == "digest":
        packet["envelope"]["prepared_digest"] = "0" * 64
    elif fault == "principal":
        packet["envelope"]["principal"] = "other:gm"
        packet["token"] = service.sign_publication_intent(packet["envelope"])
    elif fault == "packet":
        packet["prepared"]["value"]["fields"]["producer"] = "foreign"
    elif fault == "purpose":
        packet["envelope"]["purpose"] = "another_review"
    elif fault == "extra":
        packet["envelope"]["skip_checks"] = True
    elif fault == "naive_expiry":
        packet["envelope"]["expires_at"] = "2026-10-31T12:00:00"
    elif fault == "binding":
        lane.bound["binding_version"] += 1
    elif fault == "expiry":
        class Later(datetime):
            @classmethod
            def now(cls, tz):
                return datetime.now(tz) + timedelta(hours=2)
        monkeypatch.setattr(service, "datetime", Later)
    else:
        original = service.native.access_context
        def changed(*args):
            context, access = original(*args)
            context["revision_id" if fault == "parent" else "source_epoch"] = "rev:new" if fault == "parent" else context["source_epoch"] + 1
            return context, access
        monkeypatch.setattr(service.native, "access_context", changed)
    before = len(lane.repo.head_events(SPACE_ID))
    response = confirm(lane, packet)
    assert response.status_code in (409, 422), response.text
    expected = {"expiry": "candidate_review_expired", "binding": "candidate_binding_changed",
                "parent": "candidate_parent_stale", "epoch": "candidate_source_authority_stale"}
    if fault in expected:
        assert response.json()["detail"]["code"] == expected[fault]
    assert len(lane.repo.head_events(SPACE_ID)) == before
    assert lane.repo.get_publication_receipt(SPACE_ID, packet["envelope"]["prepared_change_id"]) is None


def test_confirmation_refuses_rebind_during_descriptor_read(lane, monkeypatch):
    packet = confirmation(lane)
    before = len(lane.repo.head_events(SPACE_ID))
    descriptors = service.native.descriptors

    def read_then_rebind(*args, **kwargs):
        result = descriptors(*args, **kwargs)
        lane.bound["binding_version"] += 1
        return result

    monkeypatch.setattr(service.native, "descriptors", read_then_rebind)
    response = confirm(lane, packet)
    assert response.status_code == 409, response.text
    assert response.json()["detail"]["code"] == "candidate_binding_changed"
    assert len(lane.repo.head_events(SPACE_ID)) == before
    assert lane.repo.get_publication_receipt(SPACE_ID, packet["envelope"]["prepared_change_id"]) is None


def test_confirmation_authentication_precedes_owner_io(lane, monkeypatch):
    from apps.live_control_server.services.agent_graph_auth import NativeGraphPrincipal
    from apps.live_control_server.services.hosted_native_graph_access import native_graph_explorer_dependency
    packet = confirmation(lane)
    monkeypatch.setattr(service.native, "repository", lambda: pytest.fail("unauthorized owner access"))
    assert lane.client.post("/api/live/extract-promote/native-confirm", json=packet).status_code == 401
    lane.app.dependency_overrides[native_graph_explorer_dependency] = lambda: NativeGraphPrincipal(
        subject="player", role="player", auth_method="local_operator")
    assert confirm(lane, packet).status_code == 403


@pytest.mark.parametrize("fault", ["missing", "corrupt", "epoch_race"])
def test_first_commit_requires_current_core_source_opening(lane, monkeypatch, fault):
    from dataclasses import replace
    packet = confirmation(lane)
    before = len(lane.repo.head_events(SPACE_ID))
    if fault == "missing":
        lane.repo._native_records.clear()
    elif fault == "corrupt":
        _, access = service.native.access_context(lane.repo, SPACE_ID)
        view_type = type(access.source_view)
        original = view_type.get_native_text_source
        def corrupt(self, *args, **kwargs):
            return replace(original(self, *args, **kwargs), body_bytes=b"tampered")
        monkeypatch.setattr(view_type, "get_native_text_source", corrupt)
    else:
        original = service.open_admitted_native_text
        def race(*args):
            opened = original(*args)
            view = lane.repo.open_native_source_view(SPACE_ID)
            monkeypatch.setattr(lane.repo, "open_native_source_view", lambda _: SimpleNamespace(epoch=view.epoch + 1))
            return opened
        monkeypatch.setattr(service, "open_admitted_native_text", race)
    response = confirm(lane, packet)
    assert response.status_code == 409, response.text
    assert ("candidate_support_unavailable" if fault == "missing" else
            "candidate_source_authority_changed" if fault == "epoch_race" else
            "native_text_source_access_integrity_error") in response.text
    assert len(lane.repo.head_events(SPACE_ID)) == before


@pytest.mark.parametrize("fixture", ["lane", "world_lane"])
def test_committed_recovery_survives_expiry_new_head_and_unavailable_sources(request, fixture, monkeypatch):
    lane = request.getfixturevalue(fixture)
    from datetime import timedelta
    packet = confirmation(lane)
    first = confirm(lane, packet)
    assert first.status_code == 200, first.text
    # Advance the service clock; replay the identical original signed packet.
    class Later(datetime):
        @classmethod
        def now(cls, tz):
            return datetime.now(tz) + timedelta(hours=2)
    monkeypatch.setattr(service, "datetime", Later)
    raw = b"A later unrelated source."
    publish_native_text_source_evidence(repository=lane.repo, domain_contract=lane.domain,
        semantic_profile=lane.profile, request=NativeTextSourceAdmissionV1(
            space_id=SPACE_ID, admission_id="later-source",
            expected_parent_revision_id=lane.repo.get_head(SPACE_ID).head_revision_id,
            created_at=datetime.now(UTC), body_text=raw.decode(), expected_body_sha256=sha256(raw).hexdigest(),
            source_classification="dungeonbuddy.source:session_recap", authority="primary",
            visibility=META["visibility"], spans=[dict(client_ref="context", evidence_role="context",
                start_byte=0, end_byte=len(raw), expected_slice_sha256=sha256(raw).hexdigest())]))
    lane.repo._native_records.clear()
    monkeypatch.setattr(service, "load_reviewable_extraction_data", lambda *_: pytest.fail("APP run reload"))
    monkeypatch.setattr(service.sources, "get_source_markdown", lambda **_: pytest.fail("APP source reload"))
    monkeypatch.setattr(service.native, "access_context", lambda *_: pytest.fail("current source view on recovery"))
    monkeypatch.setattr(service.world_admission, "get_native_world_source_status", lambda *a, **k: pytest.fail("APP workspace reload on recovery"))
    before = len(lane.repo.head_events(SPACE_ID))
    retry = confirm(lane, packet)
    assert retry.status_code == 200, retry.text
    assert retry.json()["recovered"] and retry.json()["result"] == first.json()["result"]
    assert len(lane.repo.head_events(SPACE_ID)) == before


def test_committed_child_unavailable_and_corrupt_never_report_success(lane, monkeypatch):
    from dungeonmind.domain.errors import PersistenceUnavailableError
    packet = confirmation(lane)
    first = confirm(lane, packet)
    assert first.status_code == 200, first.text
    child_id = first.json()["result"]["child_revision_id"]
    original = lane.repo.get_revision
    def unavailable(space, revision):
        if revision == child_id:
            raise PersistenceUnavailableError("fixture child offline")
        return original(space, revision)
    monkeypatch.setattr(lane.repo, "get_revision", unavailable)
    failed = confirm(lane, packet)
    assert failed.status_code == 503, failed.text
    assert failed.json()["detail"]["code"] == "native_recap_commit_verification_unavailable"
    assert failed.json()["detail"]["committed"] and failed.json()["detail"]["retry_original_packet"]
    monkeypatch.setattr(lane.repo, "get_revision", original)
    assert confirm(lane, packet).json()["result"] == first.json()["result"]
    # Receipt presence alone cannot establish successful exact-child verification.
    monkeypatch.setattr(lane.repo, "get_revision", lambda space, revision: None if revision == child_id else original(space, revision))
    failed = confirm(lane, packet)
    assert failed.status_code == 409, failed.text
    assert failed.json()["detail"]["code"] == "native_recap_committed_integrity_failure"
    assert failed.json()["detail"]["committed"] and not failed.json()["detail"]["retry_original_packet"]


def test_unknown_commit_outcome_retries_original_packet_without_second_effect(lane, monkeypatch):
    packet = confirmation(lane)
    publish = lane.repo.publish_prospective_publication
    lookup = lane.repo.get_prospective_publication
    state = {"written": False, "calls": 0}
    def interrupted(*args, **kwargs):
        state["calls"] += 1
        publish(*args, **kwargs)
        state["written"] = True
        raise TimeoutError("fixture lost acknowledgement")
    def unavailable(*args, **kwargs):
        if state["written"]:
            raise TimeoutError("fixture receipt temporarily unavailable")
        return lookup(*args, **kwargs)
    monkeypatch.setattr(lane.repo, "publish_prospective_publication", interrupted)
    monkeypatch.setattr(lane.repo, "get_prospective_publication", unavailable)
    before = len(lane.repo.head_events(SPACE_ID))
    failed = confirm(lane, packet)
    assert failed.status_code == 503, failed.text
    detail = failed.json()["detail"]
    assert detail["code"] == "native_recap_commit_outcome_unknown"
    assert detail["retry_original_packet"] and detail["committed"] is None
    assert detail["publication_id"] == packet["envelope"]["prepared_change_id"]
    monkeypatch.setattr(lane.repo, "get_prospective_publication", lookup)
    recovered = confirm(lane, packet)
    assert recovered.status_code == 200, recovered.text
    assert recovered.json()["recovered"] and state["calls"] == 2  # exact-ID replay, one durable effect
    assert len(lane.repo.head_events(SPACE_ID)) == before + 1


@pytest.mark.parametrize("fault,code", [
    ("producer", "candidate_review_invalid"), ("parent", "candidate_review_invalid"),
    ("meaning", "native_recap_prepared_invalid"),
])
def test_authenticated_packet_still_obeys_native_identity_and_WK_integrity(lane, fault, code):
    from dataclasses import replace
    packet = confirmation(lane)
    prepared = transport.decode_prepared(packet["prepared"])
    if fault == "producer":
        prepared = replace(prepared, producer="another:producer")
    elif fault == "parent":
        prepared = replace(prepared, expected_parent_revision_id="rev:foreign")
    else:
        op = prepared.prepared_operations[0]
        changed = replace(op.facts[0], value=service.wk.LiteralFactValue("changed meaning"))
        prepared = replace(prepared, prepared_operations=(replace(op, facts=(changed, *op.facts[1:])),
            *prepared.prepared_operations[1:]))
    packet["prepared"] = transport.encode_prepared(prepared)
    packet["envelope"]["prepared_digest"] = transport.digest(packet["prepared"])
    packet["token"] = service.sign_publication_intent(packet["envelope"])
    before = len(lane.repo.head_events(SPACE_ID))
    response = confirm(lane, packet)
    assert response.status_code == 409, response.text
    assert response.json()["detail"]["code"] == code
    assert len(lane.repo.head_events(SPACE_ID)) == before


def test_different_review_cannot_reuse_committed_publication_id(lane, monkeypatch):
    monkeypatch.setattr(service, "uuid4", lambda: "fixture-same-id")
    first = confirmation(lane)
    lane.body["selections"][0]["facts"].append(dict(field="description", metadata=copy.deepcopy(META)))
    second = confirmation(lane)
    assert first["envelope"]["prepared_change_id"] == second["envelope"]["prepared_change_id"]
    committed = confirm(lane, first)
    assert committed.status_code == 200, committed.text
    before = len(lane.repo.head_events(SPACE_ID))
    conflict = confirm(lane, second)
    assert conflict.status_code == 409, conflict.text
    assert conflict.json()["detail"]["code"] == "native_recap_commit_conflict"
    assert not conflict.json()["detail"]["retry_original_packet"]
    assert len(lane.repo.head_events(SPACE_ID)) == before


@pytest.fixture
def world_lane(lane, application_state_dsn, monkeypatch, request):
    """Real committed APP page/source + existing World admission owner + WK/Core."""
    from tests.test_demo_j1_native_world_source_admission import _committed_source
    from tests.application_state.world_catalog_fixtures import change_binding
    from apps.live_control_server.services.source_artifact_registry import create_source_artifact_from_workspace_document
    from apps.live_control_server.services.workspace_document_registry import get_committed_page_snapshot
    monkeypatch.setattr(service.sources, "get_source_markdown", read_actual_source)
    campaign = getattr(request, "param", None)
    world, record = _committed_source(lane.tmp_path, markdown=lane.text, campaign_id=campaign)
    change_binding(world.world_id, native_world_id=SPACE_ID, binding_version=3)
    artifact = create_source_artifact_from_workspace_document(lane.tmp_path,
        document_id=record.document_id, expected_revision=record.revision)
    source = read_actual_source(source_artifact_id=artifact.source_artifact_id,
                               content_sha256=artifact.content_sha256)
    lane.text = source.markdown
    lane.data.source_bytes = source.markdown.encode("utf-8")
    monkeypatch.setattr(service.world_admission, "_genesis_repository", lambda repo: repo)
    monkeypatch.setattr(service.world_admission, "_repository", lambda: lane.repo)
    admitted = service.world_admission.admit_native_world_source(lane.tmp_path,
        record.document_id, expected_revision=record.revision,
        expected_body_sha256=source.content_sha256, **({"expected_campaign_id": campaign} if campaign else {}))
    first_end = len(lane.text.splitlines(keepends=True)[0].encode())
    extension = publish_native_source_evidence_extension(
        repository=lane.repo, domain_contract=lane.domain, semantic_profile=lane.profile,
        audience_labels=("dungeonbuddy.visibility:gm",),
        request=NativeSourceEvidenceExtensionV1(
            space_id=SPACE_ID, extension_id="world-fixture-support",
            original_admission_id=admitted.admission_id,
            source_artifact_id=admitted.source_artifact_id,
            source_revision_id=admitted.source_revision_id,
            expected_body_sha256=admitted.body_sha256, created_at=datetime.now(UTC),
            expected_parent_revision_id=lane.repo.get_head(SPACE_ID).head_revision_id,
            expected_source_authority_epoch=lane.repo.open_native_source_view(SPACE_ID).epoch,
            spans=[dict(client_ref="first", evidence_role="support", start_byte=0,
                end_byte=first_end, expected_slice_sha256=sha256(lane.text.encode()[:first_end]).hexdigest())]))
    evidence_id = extension.bindings[0].evidence_ref_id
    lane.world, lane.record = world, record
    lane.source, lane.artifact, lane.world_admitted = source, artifact, admitted
    lane.data.source_artifact = artifact
    lane.run.source_domain, lane.run.campaign_id, lane.run.session_id = "worldbuilding", record.campaign_id, None
    lane.run.lineage = {"generation": {"historical": True}}
    spans = build_source_span_index_for_text(source_artifact_id=artifact.source_artifact_id,
                                            content_sha256=artifact.content_sha256, text=lane.text)
    lane.data.span_index = spans
    lane.payload.update(campaign_id=record.campaign_id, session_id=None,
                        source_artifact_ids=[artifact.source_artifact_id])
    for kind in ("nodes", "edges", "beats", "ignored_items", "deferred_items"):
        for row in lane.payload[kind]:
            for ref in row["evidence_refs"]:
                ref.update(source_artifact_id=artifact.source_artifact_id,
                           source_span_ref_id=spans.spans[0].source_span_id)
    lane.refresh()
    selections = copy.deepcopy(lane.body["selections"])
    selections = [s for s in selections if s["kind"] != "beat"]
    for selection in selections:
        for fact in selection.get("facts", []):
            fact["metadata"]["evidence_ref_ids"] = [evidence_id]
        if selection.get("metadata"):
            selection["metadata"]["evidence_ref_ids"] = [evidence_id]
    lane.body.update(managed_world_id=world.world_id,
        workspace_document_id=record.document_id, workspace_document_revision=record.revision,
        expected_parent_revision_id=lane.repo.get_head(SPACE_ID).head_revision_id,
        expected_source_authority_epoch=lane.repo.open_native_source_view(SPACE_ID).epoch,
        selections=selections)
    del lane.body["campaign_id"], lane.body["source_admission_run_id"]
    monkeypatch.setattr(service.admission, "inspect", lambda *_: pytest.fail("recap source owner used for World source"))
    lane.evidence_id = evidence_id
    lane.saved_page = get_committed_page_snapshot(lane.tmp_path, record.document_id)
    return lane


@pytest.mark.parametrize("lane", ["automatic_markdown"], indirect=True)
@pytest.mark.parametrize(("world_lane", "mode"), [
    (None, "normal"), ("fixture-campaign", "normal"), (None, "edit"), ("fixture-campaign", "edit"),
    (None, "rebind_prepared"), (None, "rebind_partial"), (None, "tagged_enrichment"),
    ("fixture-campaign", "recap"),
], indirect=["world_lane"])
def test_automatic_markdown_publishes_supported_fact_and_edge_and_replays(world_lane, monkeypatch, mode):
    from application_state.ingest.document_work import pending_document_work
    from application_state.ingest.document_publication import read_publication_candidates
    from apps.live_control_server.services import automatic_markdown_publication as publisher

    lane = world_lane
    if mode == "recap":
        from application_state.content import pages
        from tests.test_native_recap_event_placement import _declare_campaign

        _declare_campaign(lane, 1, alternate_timeline=True, campaign_id=lane.record.campaign_id)
        pages.update_page(
            lane.record.document_id, world_id=lane.world.world_id,
            expected_revision=lane.record.revision, recap_campaign_id=lane.record.campaign_id, recap_session=8,
        )
        saved_recap = pages.committed_page(lane.record.document_id, world_id=lane.world.world_id)
        lane.data.source_artifact = lane.data.source_artifact.model_copy(
            update={"world_id": SPACE_ID, "source_domain": "recap", "session_id": "session-8"},
        )
        lane.run.source_domain, lane.run.session_id = "recap", "session-8"
        lane.run.status = "reviewable"
        lane.payload["session_id"] = "session-8"
        lane.run.lineage["world_campaign_ingest_context"] = {
            "managed_world_id": lane.world.world_id, "native_world_id": SPACE_ID,
            "binding_version": 3, "campaign_id": lane.record.campaign_id,
        }

    def publish_current():
        if mode == "recap":
            return publisher.publish_recap_run(lane.tmp_path, work, lane.run, saved_recap, is_current=lambda: True)
        return publisher.publish_markdown_run(lane.tmp_path, work, lane.run, lane.record.revision, is_current=lambda: True)

    work, = [item for item in pending_document_work() if str(item.source_id) == lane.record.document_id]
    monkeypatch.setattr(publisher, "load_reviewable_extraction_data", lambda *_: lane.data)
    monkeypatch.setattr(publisher, "initialize_empty_world_graph", lambda world, *, authorize_world: authorize_world(world))
    lane.run.lineage["model_id"] = "test-source-assessor"
    def assess(_work, model, claims):
        assert model == ("gpt-5.4-mini" if mode == "recap" else "test-source-assessor")
        return ["not_supported" if (
            item["assertion"].get("description") == "Pippa commands a fleet."
            or item["assertion"].get("predicate") == "owns"
        ) else "entailed" for item in claims]
    monkeypatch.setattr(publisher, "assess_markdown_claims", assess)
    for row, label in zip(lane.payload["nodes"], ("Pippa", "towér"), strict=True):
        row.update(label=label, description=label)
        row.pop("corpus_ref", None)
        row["evidence_refs"] = [{**row["evidence_refs"][0], "anchor_quotes": ["Pippa is inside the towér"]}]
    if mode == "normal":
        # Both nodes and the edge reuse one passage. Each node also cites its own interval.
        lane.payload["nodes"][0]["evidence_refs"][0]["anchor_quotes"].append("A traveller met Pippa")
        lane.payload["nodes"][1]["evidence_refs"][0]["anchor_quotes"].append("towér")
        omitted = {**lane.payload["nodes"][0], "node_id": "omitted", "proposed_action": "ignore"}
        lane.payload["nodes"].append(omitted)
        lane.payload["version"] = "0.2"
        lane.payload["source_observations"] = [{
            "observation_id": "observation:omitted", "subject_candidate_node_id": "omitted",
            "title": "Encounter", "description": "A traveller met Pippa", "confidence": "high",
            "semantic_state": omitted["semantic_state"], "evidence_refs": omitted["evidence_refs"],
        }]
    if mode == "recap":
        planned = copy.deepcopy(lane.payload["nodes"][0])
        planned.update(node_id="planned", label="Unplayed voyage", node_type="event")
        planned["semantic_state"]["authority_state"] = "gm_prep"
        lane.payload["nodes"].append(planned)
        played = copy.deepcopy(lane.payload["nodes"][0])
        played.update(
            node_id="played", label="A meeting with Pippa", description="A traveller met Pippa", node_type="event",
        )
        played["evidence_refs"][0]["anchor_quotes"] = ["A traveller met Pippa"]
        lane.payload["nodes"].append(played)
        played_again = copy.deepcopy(played)
        played_again["node_id"] = "played-again"
        played_again["evidence_refs"][0].update(
            source_span_ref_id=lane.data.span_index.spans[1].source_span_id,
            anchor_quotes=["At dusk a traveller met Pippa again"],
        )
        lane.payload["nodes"].append(played_again)
    lane.payload["nodes"][0]["description"] = "Pippa commands a fleet."
    lane.payload["edges"][0]["relationship_type"] = "located_in"
    edge = lane.payload["edges"][0]
    edge["evidence_refs"] = [{**edge["evidence_refs"][0], "anchor_quotes": ["Pippa is inside the towér"]}]
    lane.payload["edges"].insert(0, {**edge, "edge_id": "unentailed", "relationship_type": "owns"})
    lane.payload["edges"].insert(0, {
        **edge, "edge_id": "reversed", "relationship_type": "located_in", "from_node_id": "existing", "to_node_id": "new",
    })
    lane.payload["beats"] = []
    lane.refresh()
    space = SPACE_ID
    if mode == "edit":
        from application_state.content import pages

        native_commit = publisher.commit_automatic_candidate

        def edit_then_commit(repository, candidate, *, binding, source_fence):
            document = lane.record.document_id
            snapshot = pages.snapshot_page(document, world_id=work.world_id)
            pages.commit_page(
                document, "This new revision replaces the lighthouse.\n", world_id=work.world_id,
                expected_revision=lane.record.revision, expected_working_copy_revision=snapshot.working_copy_revision,
            )
            return native_commit(repository, candidate, binding=binding, source_fence=source_fence)

        monkeypatch.setattr(publisher, "commit_automatic_candidate", edit_then_commit)
        with pytest.raises(publisher.sources.NativeWorldSourceAdmissionError, match="saved source changed"):
            publisher.publish_markdown_run(lane.tmp_path, work, lane.run, lane.record.revision, is_current=lambda: True)
        candidate, = read_publication_candidates(work.work_id).values()
        assert candidate.state == "prepared"
        prepared = transport.decode_prepared(candidate.payload["prepared"])
        assert lane.repo.get_publication_receipt(SPACE_ID, prepared.dungeonmind_publication_id) is None
        return
    if mode.startswith("rebind"):
        from dungeonmind.application.vnext import initialize_empty_knowledge_space
        from dungeonmind.application.vnext.builder import NATIVE_AUDIENCE_GRAPH_SCHEMA
        from tests.application_state.world_catalog_fixtures import change_binding

        native_commit = publisher.commit_automatic_candidate
        def interrupt(repository, candidate, *, binding, source_fence):
            if mode == "rebind_prepared" or candidate.candidate_id == "existing":
                raise TimeoutError("Worker stopped with a durable prepared packet")
            return native_commit(repository, candidate, binding=binding, source_fence=source_fence)

        with monkeypatch.context() as patch:
            patch.setattr(publisher, "commit_automatic_candidate", interrupt)
            with pytest.raises(TimeoutError, match="durable prepared packet"):
                publisher.publish_markdown_run(lane.tmp_path, work, lane.run, lane.record.revision, is_current=lambda: True)
        old_records = read_publication_candidates(work.work_id, binding_version=3)
        assert {row.state for row in old_records.values()} == (
            {"prepared", "published"} if mode == "rebind_partial" else {"prepared"}
        )
        old_head = lane.repo.get_head(SPACE_ID)
        space = "native-rebound-world"
        initialize_empty_knowledge_space(
            repository=lane.repo, space_id=space, initialization_id="fixture-c5-new-world",
            created_at=datetime.now(UTC), domain_contract=lane.domain, semantic_profile=lane.profile,
            graph_schema=NATIVE_AUDIENCE_GRAPH_SCHEMA,
        )
        change_binding(work.world_id, native_world_id=space, binding_version=4)
        lane.bound.update(native_world_id=space, binding_version=4)
    if mode == "recap":
        from apps.live_control_server.services import automatic_markdown_reader, automatic_recap_reader, managed_world_graph_projection

        assert work.is_recap
        native_binding = SimpleNamespace(native_world_id=SPACE_ID, binding_version=3)
        monkeypatch.setattr(automatic_recap_reader, "resolve_verified_recap_campaign", lambda **_: native_binding)
        monkeypatch.setattr(automatic_recap_reader, "resolve_managed_world_binding", lambda _: native_binding)
        monkeypatch.setattr(managed_world_graph_projection, "resolve_managed_world_binding", lambda _: native_binding)
        launched = []
        retained = {}

        def launch(_root, request, *, authorize, automatic):
            assert automatic
            authorize()
            assert request.campaign_id == work.campaign_id and request.session == 8
            assert request.expected_revision == saved_recap.page.object_revision
            assert request.expected_content_sha256 == work.content_sha256
            launched.append(request.request_id)
            attempt = len(launched)
            if attempt == 1:
                retained[attempt] = SimpleNamespace(status="failed", lineage={"failure_kind": "model"})
            else:
                lane.run.lineage["build_launch"] = {"request": request.model_dump(mode="json"), "automatic_recap": True}
                retained[attempt] = lane.run
            return retained[attempt]

        monkeypatch.setattr(automatic_recap_reader, "launch_build_recap", launch)
        def recover(_root, _work, binding_version, attempt):
            assert binding_version == 3
            return retained.get(attempt)

        monkeypatch.setattr(automatic_recap_reader, "recover_recap_reader_run", recover)
        monkeypatch.setattr(automatic_markdown_reader, "recover_recap_reader_run", recover)
        status = lambda: automatic_markdown_reader.current_markdown_reader_status(
            work.world_id, work.source_id, root=lane.tmp_path,
        )["state"]
        assert status() == "pending"
        assert not automatic_markdown_reader.read_markdown_import(lane.tmp_path, work)
        assert status() == "pending" and len(launched) == 1
        assert automatic_markdown_reader.read_markdown_import(lane.tmp_path, work)
        assert status() == "complete"
        assert not automatic_markdown_reader.read_markdown_import(lane.tmp_path, work)
        assert len(set(launched)) == 2
    else:
        assert publish_current()
    records = read_publication_candidates(work.work_id)
    expected_states = {
        ("node", "new"): "published", ("node", "existing"): "published", ("edge", "edge"): "published",
        ("edge", "reversed"): "rejected", ("edge", "unentailed"): "rejected",
    }
    if mode == "normal":
        expected_states.update({
            ("node", "omitted"): "rejected", ("source_observation", "observation:omitted"): "rejected",
        })
    if mode == "recap":
        expected_states["node", "planned"] = "rejected"
        expected_states["node", "played"] = "published"
        expected_states["node", "played-again"] = "published"
    assert {key: value.state for key, value in records.items()} == expected_states, {
        key: value.payload.get("reason") for key, value in records.items()
    }
    if mode == "recap":
        assert records["node", "planned"].payload["reason"] == "recap_preparation_not_played"
        publication = automatic_markdown_reader.current_markdown_reader_status(
            work.world_id, work.source_id, root=lane.tmp_path,
        )["publication"]
        assert publication["run_id"] == lane.run.run_id
        assert {
            "kind": "node", "state": "rejected", "reason": "recap_preparation_not_played", "count": 1,
        } in publication["decisions"]
        assert {
            "kind": "edge", "state": "rejected", "reason": "relationship_not_entailed", "count": 1,
        } in publication["decisions"]
        assert sum(row["count"] for row in publication["decisions"]) == len(records)
        with monkeypatch.context() as patch:
            bindings = iter((native_binding, SimpleNamespace(native_world_id="world:new", binding_version=4)))
            patch.setattr(managed_world_graph_projection, "resolve_managed_world_binding", lambda _: next(bindings))
            assert automatic_markdown_reader.current_markdown_reader_status(
                work.world_id, work.source_id, root=lane.tmp_path,
            ) == {"state": "none"}
    if mode == "normal":
        assert records["source_observation", "observation:omitted"].payload["reason"] == "observation_subject_rejected"
    assert records["edge", "reversed"].payload["reason"] == "endpoint_kind_not_admitted"
    assert records["edge", "unentailed"].payload["reason"] == "relationship_not_entailed"
    assert {item["client_op_id"] for item in records["node", "new"].payload["result"]["assertion_results"]} == {
        "new:name", "new:kind",
    }
    assert records["edge", "edge"].payload["result"]["assertion_results"]
    edge_id = records["edge", "edge"].payload["result"]["assertion_results"][0]["durable_assertion_id"]
    _, access = publisher.native.access_context(lane.repo, space)
    if mode == "normal":
        from contextlib import nullcontext

        from dungeonmind.application.vnext import open_admitted_native_text

        from apps.live_control_server.services.automatic_markdown_evidence import (
            AutomaticSupportRoleConflict, NativeTextEvidenceSpanRequestV1, register_candidate_support,
        )

        assertion = access.parsed.get_assertion(edge_id)
        support_id, = assertion.metadata.evidence_ref_ids
        support = open_admitted_native_text(access, support_id)
        source_ids = {
            ref.evidence_ref_id for ref in access.parsed.evidence_by_id.values()
            if ref.source_revision_id == support.source_revision_id and ref.evidence_role == "context"
        }
        context_id, = source_ids
        root = open_admitted_native_text(access, context_id)
        assert (root.span_start_byte, root.span_end_byte) == (0, len(lane.data.source_bytes))
        source = SimpleNamespace(
            space_id=space, source_artifact_id=root.source_artifact_id,
            source_revision_id=root.source_revision_id, body_sha256=root.body_sha256,
        )
        span = NativeTextEvidenceSpanRequestV1(
            client_ref="whole", evidence_role="support", start_byte=root.span_start_byte,
            end_byte=root.span_end_byte, expected_slice_sha256=root.span_sha256,
        )
        before = lane.repo.get_head(space)
        with pytest.raises(AutomaticSupportRoleConflict):
            register_candidate_support(lane.repo, source, (span,), source_fence=nullcontext)
        assert lane.repo.get_head(space) == before
    if mode == "recap":
        claimed = records["node", "played"].payload["result"]["assertion_results"]
        summary_id = next(row["durable_assertion_id"] for row in claimed if row["client_op_id"] == "played:summary")
        summary = publisher.native.assertion_contract(access.parsed.get_assertion(summary_id))
        assert summary.metadata.claim_mode == "dungeonbuddy.claim:observed_event"
        assert summary.metadata.temporal_scope.payload == {"start": {"session": 8}}
        occurrence = records["node", "played"].payload["result"]["object_results"][0]["durable_object_id"]
        repeated = records["node", "played-again"].payload["result"]["object_results"][0]["durable_object_id"]
        assert repeated != occurrence

        placement_id = next(row["durable_assertion_id"] for row in claimed if row["client_op_id"] == "played:placement")
        placement = publisher.native.assertion_contract(access.parsed.get_assertion(placement_id))
        assert placement.predicate == "dungeonbuddy.custom:on_timeline"
        assert placement.subject_entity_id == occurrence and placement.value.entity_id == "ent:location"
        assert placement.metadata.temporal_scope.payload == {"start": {"session": 8}}
    edge_scope = access.parsed.get_assertion(edge_id).metadata.scope
    expected_campaign = lane.record.campaign_id if lane.record.campaign_id != work.world_id else None
    assert [(part.axis, part.value) for part in edge_scope] == (
        [(publisher.CAMPAIGN_SCOPE_AXIS, expected_campaign)] if expected_campaign else []
    )
    head = lane.repo.get_head(space)
    assert publish_current()
    assert lane.repo.get_head(space) == head
    assert read_publication_candidates(work.work_id) == records
    if mode.startswith("rebind"):
        assert lane.repo.get_head(SPACE_ID) == old_head
        assert read_publication_candidates(work.work_id, binding_version=3) == old_records
    if mode in {"tagged_enrichment", "recap"}:
        from application_state.content import pages
        from apps.live_control_server.services.source_artifact_registry import create_source_artifact_from_workspace_document
        from apps.live_control_server.services.tagged_document_context import read_tagged_document_context

        pippa = records["node", "new"].payload["result"]["object_results"][0]["durable_object_id"]
        cases = [(work.campaign_id, pippa), ("another-campaign", None)] if mode == "recap" else [(work.world_id, pippa)]
        for campaign, explicit_pippa in cases:
            page = pages.create_page(
                world_id=work.world_id, title="Keeper history", campaign_id=campaign,
                metadata=pages.PageMetadata(document_class="lore"),
            )
            document = str(page.page.work_object_id)
            if mode == "recap":
                page = pages.update_page(
                    document, world_id=work.world_id, expected_revision=page.page.object_revision,
                    recap_campaign_id=campaign, recap_session=9,
                )
            subject = f"[Pippa](#dmb-ref:graph-node:{explicit_pippa})" if explicit_pippa else "Pippa"
            quote = f"{subject} keeps a ledger."
            initial = pages.snapshot_page(document, world_id=work.world_id)
            text = quote + ("\n\nA traveller met Pippa.\n" if mode == "recap" else "\n")
            saved, revision = pages.commit_page(
                document, text, world_id=work.world_id,
                expected_revision=page.page.object_revision, expected_working_copy_revision=initial.working_copy_revision,
            )
            next_work, = [item for item in pending_document_work(automatic_reader_only=True) if str(item.source_id) == document]
            assert next_work.authored_markdown and next_work.revision_id == revision.work_revision_id
            artifact = create_source_artifact_from_workspace_document(
                lane.tmp_path, document_id=document, expected_revision=saved.page.object_revision,
            )
            data = copy.copy(lane.data)
            data.run = copy.copy(lane.run)
            data.run.run_id = f"enrichment-{document}"
            if mode == "recap":
                artifact = artifact.model_copy(update={"world_id": SPACE_ID, "source_domain": "recap", "session_id": "session-9"})
                data.run.campaign_id, data.run.session_id = campaign, "session-9"
                data.run.lineage = {
                    **lane.run.lineage, "world_campaign_ingest_context": {
                        **lane.run.lineage["world_campaign_ingest_context"], "campaign_id": campaign,
                    },
                }
            data.source_artifact = artifact
            data.source_bytes = revision.markdown.encode()
            data.span_index = build_source_span_index_for_text(
                source_artifact_id=artifact.source_artifact_id, content_sha256=revision.content_sha256, text=revision.markdown,
            )
            payload = copy.deepcopy(lane.payload)
            payload.update(
                campaign_id=campaign, session_id=artifact.session_id, source_artifact_ids=[artifact.source_artifact_id],
                nodes=[payload["nodes"][0]], edges=[], beats=[], ignored_items=[], deferred_items=[],
            )
            payload["nodes"][0].update(description="Pippa keeps a ledger.", evidence_refs=[{
                **payload["nodes"][0]["evidence_refs"][0], "source_artifact_id": artifact.source_artifact_id,
                "source_span_ref_id": data.span_index.spans[0].source_span_id, "anchor_quotes": [quote],
            }])
            if mode == "recap":
                occurrence_candidate = copy.deepcopy(next(item for item in lane.payload["nodes"] if item["node_id"] == "played"))
                occurrence_candidate["evidence_refs"] = [{
                    **occurrence_candidate["evidence_refs"][0], "source_artifact_id": artifact.source_artifact_id,
                    "source_span_ref_id": data.span_index.spans[-1].source_span_id, "anchor_quotes": ["A traveller met Pippa"],
                }]
                payload["nodes"].append(occurrence_candidate)
            data.candidate_bytes = json.dumps(payload).encode()
            monkeypatch.setattr(publisher, "load_reviewable_extraction_data", lambda *_: data)
            if mode == "recap":
                saved_recap = pages.committed_page(document, world_id=work.world_id)
                assert publisher.publish_recap_run(lane.tmp_path, next_work, data.run, saved_recap, is_current=lambda: True)
            else:
                assert publisher.publish_markdown_run(
                    lane.tmp_path, next_work, data.run, saved.page.object_revision, is_current=lambda: True,
                )
            later_records = read_publication_candidates(next_work.work_id)
            if mode == "recap":
                later_occurrence = later_records["node", "played"].payload["result"]["object_results"][0]["durable_object_id"]
                assert later_occurrence != occurrence
            enrichment = later_records["node", "new"]
            if explicit_pippa:
                assert enrichment.payload["entity_id"] == pippa and enrichment.payload["result"]["object_results"] == []
                expected_id = pippa
            else:
                expected_id = enrichment.payload["result"]["object_results"][0]["durable_object_id"]
                assert expected_id != pippa
            claim_id = next(
                item["durable_assertion_id"] for item in enrichment.payload["result"]["assertion_results"]
                if item["client_op_id"] == "new:summary"
            )
            _, access = publisher.native.access_context(lane.repo, space)
            assertion = access.parsed.get_assertion(claim_id)
            assert assertion.subject_entity_id == expected_id and assertion.value.value == "Pippa keeps a ledger."
            assert assertion.metadata.evidence_ref_ids
            if mode != "recap":
                assert read_tagged_document_context(work.world_id, pippa) == [{"document_id": document, "title": "Keeper history"}]


def test_current_worldbuilding_review_uses_same_native_graph_and_world_scope(world_lane):
    from apps.live_control_server.services.native_graph_reads import prepare_query, read_selected
    from apps.live_control_server.services.agent_graph_auth import NativeGraphPrincipal
    from application_state.agent_conversation.native_plan_assertions import NativePlanAssertionReadAuthorizedV1
    from apps.live_control_server.services.workspace_document_registry import get_committed_page_snapshot
    x = world_lane
    before = copy.deepcopy({key: value for key, value in x.repo.__dict__.items() if key != "_lock"})
    event_count = len(x.repo.head_events(SPACE_ID))
    packet = confirmation(x)
    assert {key: value for key, value in x.repo.__dict__.items() if key != "_lock"} == before
    assert packet["envelope"]["producer"] == "dungeonbuddy:reviewed-worldbuilding"
    assert packet["envelope"]["purpose"] == "dmb_native_worldbuilding_confirm_v1"
    prepared = transport.decode_prepared(packet["prepared"])
    assert all(not f.metadata.scope for op in prepared.prepared_operations[:-1] for f in op.facts)
    assert not prepared.prepared_operations[-1].metadata.scope
    first = confirm(x, packet)
    assert first.status_code == 200, first.text
    assert confirm(x, packet).json()["result"] == first.json()["result"]
    assert len(x.repo.head_events(SPACE_ID)) == event_count + 1
    principal = NativeGraphPrincipal(subject="test:gm", role="gm", auth_method="local_operator")
    binding = SimpleNamespace(managed_world_id=x.world.world_id, **x.bound)
    context, query = prepare_query(x.world.world_id, "new", principal, repository=x.repo,
        resolve_binding=lambda _: binding, scope_mode="world")
    assert query.assertion_matches
    grant = NativePlanAssertionReadAuthorizedV1(event_id=uuid4(), sequence=0,
        provider_attempt_id=uuid4(), query_sha256=query.sha256,
        assertion_ids=tuple(match.assertion_id for match in query.assertion_matches))
    reads, unavailable = read_selected(context, grant, principal)
    assert reads and not unavailable
    assert all(r.spans[0].evidence_ref_id == x.evidence_id for r in reads)
    assert all(r.spans[0].text == x.text.splitlines(keepends=True)[0] for r in reads)
    assert get_committed_page_snapshot(x.tmp_path, x.record.document_id) == x.saved_page
    assert x.data.source_bytes == x.source.markdown.encode()


@pytest.mark.parametrize("fault,code", [
    ("old_revision", "source_revision_changed"),
    ("edited_page", "source_revision_changed"),
    ("unadmitted", "candidate_source_not_admitted"),
    ("source_world", "candidate_source_mismatch"),
    ("missing_document", "candidate_workspace_source_required"),
    ("candidate_bytes", "candidate_bytes_changed"),
    ("wrong_support", "candidate_support_source_mismatch"),
    ("parent", "candidate_parent_stale"),
    ("epoch", "candidate_source_authority_stale"),
])
def test_worldbuilding_review_refuses_without_mutation(world_lane, monkeypatch, fault, code):
    x = world_lane
    if fault == "old_revision":
        x.data.source_artifact = x.artifact.model_copy(update={"workspace_document_revision": x.record.revision - 1})
        x.body["workspace_document_revision"] -= 1
    elif fault == "edited_page":
        from apps.live_control_server.services.tiptap_markdown_write import (
            TiptapMarkdownWritePrepareRequest, TiptapMarkdownWriteCommitRequest,
            prepare_tiptap_markdown_write, commit_tiptap_markdown_write,
        )
        updated = x.source.markdown + "\nNew authored text must be preserved.\n"
        prepared = prepare_tiptap_markdown_write(root=x.tmp_path,
            request=TiptapMarkdownWritePrepareRequest(document_id=x.record.document_id,
                markdown=updated, expected_revision=x.record.revision, write_mode="authoring"))
        commit_tiptap_markdown_write(root=x.tmp_path,
            request=TiptapMarkdownWriteCommitRequest(document_id=x.record.document_id,
                markdown=updated, expected_revision=x.record.revision, write_mode="authoring",
                writer_confirm_token=prepared.writer_confirm_token))
    elif fault == "unadmitted":
        missing = x.world_admitted.model_copy(update={"state": "pending"})
        monkeypatch.setattr(service.world_admission, "get_native_world_source_status", lambda *a, **k: missing)
    elif fault == "source_world":
        x.data.source_artifact = x.artifact.model_copy(update={"world_id": "another-world"})
    elif fault == "missing_document":
        x.data.source_artifact = x.artifact.model_copy(update={"workspace_document_id": None})
    elif fault == "candidate_bytes":
        x.body["candidate_sha256"] = "0" * 64
    elif fault == "wrong_support":
        x.body["selections"][0]["facts"][0]["metadata"]["evidence_ref_ids"] = [x.support_ids["first"]]
    elif fault == "parent":
        x.body["expected_parent_revision_id"] = "rev:stale"
    elif fault == "epoch":
        x.body["expected_source_authority_epoch"] += 1
    before = x.repo.get_head(SPACE_ID)
    response = x.post()
    assert response.status_code == 409, response.text
    assert response.json()["detail"]["code"] == code
    assert x.repo.get_head(SPACE_ID) == before


@pytest.mark.parametrize("as_status", [True, False])
def test_world_source_owner_unavailability_preserves_failure_status(world_lane, monkeypatch, as_status):
    def unavailable(*args, **kwargs):
        if as_status:
            return world_lane.world_admitted.model_copy(update={"state": "pending",
                "code": "authority_unavailable", "message": "offline"})
        raise service.world_admission.NativeWorldSourceAdmissionError("authority_unavailable", "offline", status_code=503)
    monkeypatch.setattr(service.world_admission, "get_native_world_source_status", unavailable)
    response = world_lane.post()
    assert response.status_code == 503 and response.json()["detail"]["code"] == "authority_unavailable"


def test_recap_cannot_be_broadened_by_omitting_campaign(lane):
    del lane.body["campaign_id"], lane.body["source_admission_run_id"]
    lane.body.update(workspace_document_id="not-a-recap-selector", workspace_document_revision=1)
    before = lane.repo.get_head(SPACE_ID)
    response = lane.post()
    assert response.status_code == 409 and response.json()["detail"]["code"] == "candidate_scope_mismatch"
    assert lane.repo.get_head(SPACE_ID) == before


def test_worldbuilding_review_cannot_relabel_signed_recap_envelope(lane):
    packet = confirmation(lane)
    packet["envelope"]["producer"] = "dungeonbuddy:reviewed-worldbuilding"
    packet["envelope"]["purpose"] = "dmb_native_worldbuilding_confirm_v1"
    packet["token"] = service.sign_publication_intent(packet["envelope"])
    assert confirm(lane, packet).status_code == 422


def test_worldbuilding_request_cannot_inject_campaign_selector(world_lane):
    world_lane.body.update(campaign_id="foreign", source_admission_run_id="recap")
    assert world_lane.post().status_code == 422


@pytest.mark.parametrize("field,value", [("workspace_document_id", "another-document"),
                                          ("workspace_document_revision", 999)])
def test_worldbuilding_request_must_match_saved_typed_source(world_lane, field, value):
    world_lane.body[field] = value
    response = world_lane.post()
    assert response.status_code == 409 and response.json()["detail"]["code"] == "candidate_workspace_source_mismatch"


def test_worldbuilding_first_confirmation_refuses_edit_after_preparation(world_lane):
    from apps.live_control_server.services.tiptap_markdown_write import (
        TiptapMarkdownWritePrepareRequest, TiptapMarkdownWriteCommitRequest,
        prepare_tiptap_markdown_write, commit_tiptap_markdown_write,
    )
    from apps.live_control_server.services.workspace_document_registry import get_committed_page_snapshot
    x = world_lane
    packet = confirmation(x)
    updated = x.source.markdown + "\nNew authored text must be preserved.\n"
    edit = prepare_tiptap_markdown_write(root=x.tmp_path,
        request=TiptapMarkdownWritePrepareRequest(document_id=x.record.document_id,
            markdown=updated, expected_revision=x.record.revision, write_mode="authoring"))
    commit_tiptap_markdown_write(root=x.tmp_path,
        request=TiptapMarkdownWriteCommitRequest(document_id=x.record.document_id,
            markdown=updated, expected_revision=x.record.revision, write_mode="authoring",
            writer_confirm_token=edit.writer_confirm_token))
    current_page = get_committed_page_snapshot(x.tmp_path, x.record.document_id)
    head = x.repo.get_head(SPACE_ID)
    epoch = x.repo.open_native_source_view(SPACE_ID).epoch
    response = confirm(x, packet)
    assert response.status_code == 409 and response.json()["detail"]["code"] == "source_revision_changed"
    assert x.repo.get_head(SPACE_ID) == head and x.repo.open_native_source_view(SPACE_ID).epoch == epoch
    assert x.repo.get_publication_receipt(SPACE_ID, packet["envelope"]["prepared_change_id"]) is None
    assert get_committed_page_snapshot(x.tmp_path, x.record.document_id) == current_page


def test_existing_recap_envelope_wire_shape_has_no_new_world_fields(lane):
    packet = confirmation(lane)
    assert set(packet["envelope"]["review"]) == set(lane.body)
    assert "workspace_document_id" not in packet["envelope"]["review"]
    assert confirm(lane, packet).status_code == 200


# Exact retained-description selection through the existing publication boundary.
PREFIX = "  A traveller met Pippa near the towér."
DESCRIPTION = PREFIX + " The traveller then bought a castle."


def extent_fact(value=DESCRIPTION, start=0, end=None):
    end = len(PREFIX.encode()) if end is None else end
    metadata = copy.deepcopy(META)
    metadata.setdefault("evidence_ref_ids", ["ev:synthetic-selector-shape-test"])
    return {
        "field": "description",
        "extent": {"start_byte": start, "end_byte": end,
                   "expected_slice_sha256": sha256(value.encode()[start:end]).hexdigest()},
        "metadata": metadata,
    }


def select_extent(x):
    x.payload["nodes"][0]["description"] = DESCRIPTION
    x.refresh()
    fact = extent_fact()
    if hasattr(x, "evidence_id"):
        fact["metadata"]["evidence_ref_ids"] = [x.evidence_id]
        facts = [fact]
    else:
        facts = [fact, *choice("new", fields=("label",))["facts"]]
    x.body["selections"] = [{"kind": "node", "record_id": "new", "action": "create", "facts": facts}]


def test_old_and_new_selector_variants_are_unambiguous():
    fact = extent_fact()
    fact.pop("extent")
    whole = RecordSelection.model_validate({"kind": "node", "record_id": "new",
        "action": "create", "facts": [fact]})
    assert isinstance(whole.facts[0], SelectedFact)
    assert "extent" not in whole.model_dump()["facts"][0]
    partial = RecordSelection.model_validate({"kind": "node", "record_id": "new",
        "action": "create", "facts": [extent_fact()]})
    assert isinstance(partial.facts[0], SelectedDescriptionExtent)


@pytest.mark.parametrize("change", [
    {"start_byte": True}, {"end_byte": "4"}, {"start_byte": -1},
    {"start_byte": 5, "end_byte": 5}, {"end_byte": 0},
    {"unexpected": 1}, {"expected_slice_sha256": "not-a-digest"},
])
def test_invalid_extent_shape_is_refused(change):
    fact = extent_fact()
    fact["extent"].update(change)
    with pytest.raises(ValidationError):
        RecordSelection.model_validate({"kind": "node", "record_id": "new",
            "action": "create", "facts": [fact]})


@pytest.mark.parametrize("field", ["label", "node_type", "summary", "title", "session_actions"])
def test_extent_cannot_clip_other_fields(field):
    fact = extent_fact()
    fact["field"] = field
    with pytest.raises(ValidationError):
        RecordSelection.model_validate({"kind": "node", "record_id": "new",
            "action": "create", "facts": [fact]})


@pytest.mark.parametrize("kind", ["beat", "edge"])
def test_extent_requires_node_and_cannot_clip_source_beats(kind):
    with pytest.raises(ValidationError):
        RecordSelection.model_validate({"kind": kind, "record_id": "new",
            "action": "create", "facts": [extent_fact()]})


@pytest.mark.parametrize("second", ["whole", "same", "disjoint"])
def test_existing_duplicate_field_rule_limits_one_description_choice(second):
    fact = extent_fact()
    other = ({"field": "description", "metadata": extent_fact()["metadata"]} if second == "whole"
             else extent_fact(start=len(PREFIX.encode()) + 1, end=len(DESCRIPTION.encode()))
             if second == "disjoint" else copy.deepcopy(fact))
    with pytest.raises(ValidationError, match="duplicate selected field"):
        RecordSelection.model_validate({"kind": "node", "record_id": "new",
            "action": "create", "facts": [fact, other]})


@pytest.mark.parametrize("domain", ["recap", "worldbuilding"])
def test_prechange_signed_envelopes_normalize_exactly(domain, monkeypatch):
    fixture = json.loads((Path(__file__).parent / "fixtures" /
        "native_review_envelopes_before_description_extents.json").read_text())["cases"][domain]
    monkeypatch.setenv("DMB_GRAPH_REVIEW_PREPARE_BINDING_KEY",
                       "synthetic-description-extent-legacy-test-key")
    normalized = NativeRecapReviewEnvelope.model_validate(fixture["envelope"]).model_dump(mode="json")
    assert normalized == fixture["envelope"]
    assert decode_publication_intent(fixture["token"], allow_expired_recovery=True) == normalized


@pytest.mark.parametrize("fixture", ["lane", "world_lane"])
def test_extent_commits_exact_bytes_and_owner_trace_without_accepting_whole_field(request, fixture):
    x = request.getfixturevalue(fixture)
    select_extent(x)
    fact = x.body["selections"][0]["facts"][0]
    fact["metadata"]["domain_metadata"] = [{"schema_term": service.WORLD_CONTEXT,
        "payload": {"source_qualification": "Meeting only; no castle purchase is established."}}]
    original = copy.deepcopy(x.payload)
    before = len(x.repo.head_events(SPACE_ID))
    response = x.post()
    assert response.status_code == 200, response.text
    packet = response.json()
    assert len(x.repo.head_events(SPACE_ID)) == before
    record = packet["records"][0]
    assert record["selected_fields"] == (["label"] if fixture == "lane" else [])
    assert "description" in record["unselected_fields"]
    assert record["held_description_extents"] == [{"start_byte": len(PREFIX.encode()),
                                                   "end_byte": len(DESCRIPTION.encode())}]
    trace = record["selected_description_extent"]
    assert trace == {
        "schema_version": "dmb_candidate_description_extent_v1", "run_id": x.run.run_id,
        "run_revision": 5, "candidate_sha256": x.body["candidate_sha256"],
        "record_id": "new", "field": "description", "start_byte": 0,
        "end_byte": len(PREFIX.encode()), "slice_sha256": sha256(PREFIX.encode()).hexdigest(),
        "whole_field_selected": False,
    }
    prepared = service.transport.decode_prepared(packet["prepared"])
    assert len(prepared.prepared_operations) == 1
    prepared_fact = prepared.prepared_operations[0].facts[0]
    assert prepared_fact.value.value == PREFIX
    confirm_packet = {k: packet[k] for k in ["envelope", "prepared", "token"]}
    committed = confirm(x, confirm_packet)
    assert committed.status_code == 200, committed.text
    _, access = service.native.access_context(x.repo, SPACE_ID)
    added_id = committed.json()["result"]["assertion_results"][0]["durable_assertion_id"]
    actual = service.native.assertion_contract(access.parsed.assertions_by_id[added_id]).model_dump(mode="json")
    assert actual["predicate"] == "dnd5e:summary"
    assert actual["value"] == {"kind": "literal", "value": PREFIX}
    assert actual["metadata"]["domain_metadata"] == [{"schema": service.WORLD_CONTEXT, "payload": {
        "source_qualification": "Meeting only; no castle purchase is established.",
        service.DESCRIPTION_SELECTION: trace}}]
    assert x.payload == original
    assert confirm(x, confirm_packet).json()["result"] == committed.json()["result"]


@pytest.mark.parametrize("fault,code", [
    ("bounds", "candidate_description_extent_bounds"),
    ("unicode", "candidate_description_extent_invalid_utf8"),
    ("digest", "candidate_description_extent_digest_changed"),
    ("blank", "candidate_description_extent_blank"),
    ("whole", "candidate_description_extent_must_be_partial"),
])
def test_extent_resolution_refuses_without_writes_or_fallback(lane, fault, code):
    select_extent(lane)
    extent = lane.body["selections"][0]["facts"][0]["extent"]
    if fault == "bounds":
        extent["end_byte"] = len(DESCRIPTION.encode()) + 1
    elif fault == "unicode":
        extent["end_byte"] = DESCRIPTION.encode().index("é".encode()) + 1
    elif fault == "digest":
        extent["expected_slice_sha256"] = "f" * 64
    elif fault == "blank":
        extent.update(end_byte=2, expected_slice_sha256=sha256(b"  ").hexdigest())
    else:
        extent.update(end_byte=len(DESCRIPTION.encode()),
                      expected_slice_sha256=sha256(DESCRIPTION.encode()).hexdigest())
    before = copy.deepcopy({k: v for k, v in lane.repo.__dict__.items() if k != "_lock"})
    response = lane.post()
    assert response.status_code == 409 and code in response.text
    assert {k: v for k, v in lane.repo.__dict__.items() if k != "_lock"} == before


@pytest.mark.parametrize("extent", [True, False])
def test_caller_cannot_spoof_owner_provenance(lane, extent):
    select_extent(lane)
    fact = lane.body["selections"][0]["facts"][0]
    if not extent:
        fact.pop("extent")
    fact["metadata"]["domain_metadata"] = [{"schema_term": service.WORLD_CONTEXT,
        "payload": {service.DESCRIPTION_SELECTION: {"run_id": "forged"}}}]
    before = len(lane.repo.head_events(SPACE_ID))
    response = lane.post()
    assert response.status_code == 409 and "candidate_description_provenance_reserved" in response.text
    assert len(lane.repo.head_events(SPACE_ID)) == before


def test_extent_committed_recovery_survives_new_head_expiry_and_missing_APP(lane, monkeypatch):
    select_extent(lane)
    packet = lane.post().json()
    packet = {k: packet[k] for k in ["envelope", "prepared", "token"]}
    first = confirm(lane, packet)
    assert first.status_code == 200, first.text
    from tests.test_native_recap_preparation import choice as old_choice, confirmation
    lane.body["expected_parent_revision_id"] = first.json()["result"]["child_revision_id"]
    lane.body["selections"] = [old_choice("new", fields=("label",))]
    later = confirmation(lane)
    assert confirm(lane, later).status_code == 200
    class Later(datetime):
        @classmethod
        def now(cls, tz):
            return datetime.now(tz) + timedelta(hours=2)
    monkeypatch.setattr(service, "datetime", Later)
    monkeypatch.setattr(service, "load_reviewable_extraction_data", lambda *_: pytest.fail("APP reload"))
    monkeypatch.setattr(service.native, "access_context", lambda *_: pytest.fail("source reload"))
    replay = confirm(lane, packet)
    assert replay.status_code == 200, replay.text
    assert replay.json()["recovered"] and replay.json()["result"] == first.json()["result"]


@pytest.fixture
def description_native_core_dsn(monkeypatch):
    from tests.test_native_recap_source_admission import native_core_dsn
    yield from native_core_dsn.__wrapped__(monkeypatch)


def test_description_extent_postgres_prepare_confirm_and_fresh_readback(
    description_native_core_dsn, monkeypatch, tmp_path,
):
    """Real disposable Core persistence; APP run reads use the synthetic lane seam."""
    import sys
    from dungeonmind.infrastructure.postgres import (
        PostgresDatabase, PostgresNativeSourceEvidenceRepository,
    )
    repository = PostgresNativeSourceEvidenceRepository(
        PostgresDatabase(description_native_core_dsn))
    monkeypatch.setattr(sys.modules[__name__],
                        "InMemoryNativeSourceEvidenceRepository", lambda: repository)
    x = lane.__wrapped__(monkeypatch, tmp_path, SimpleNamespace(param=None))
    select_extent(x)
    response = x.post()
    assert response.status_code == 200, response.text
    packet = response.json()
    confirm_packet = {key: packet[key] for key in ("envelope", "prepared", "token")}
    committed = confirm(x, confirm_packet)
    assert committed.status_code == 200, committed.text
    fresh = PostgresNativeSourceEvidenceRepository(PostgresDatabase(description_native_core_dsn))
    _, access = service.native.access_context(fresh, SPACE_ID)
    identifier = committed.json()["result"]["assertion_results"][0]["durable_assertion_id"]
    actual = service.native.assertion_contract(
        access.parsed.assertions_by_id[identifier]).model_dump(mode="json")
    assert actual["value"] == {"kind": "literal", "value": PREFIX}
    context = next(item["payload"] for item in actual["metadata"]["domain_metadata"]
                   if item["schema"] == service.WORLD_CONTEXT)
    assert context[service.DESCRIPTION_SELECTION] == packet["records"][0]["selected_description_extent"]
    assert confirm(x, confirm_packet).json()["result"] == committed.json()["result"]



def _source_order_candidate(lane):
    template = lane.payload["nodes"][0]
    lane.payload["nodes"] = []
    lane.payload["beats"] = []  # The original fixture beat references its original nodes.
    for identifier in ("arrival", "discussion", "departure"):
        node = copy.deepcopy(template)
        node.update(node_id=identifier, label=identifier, node_type="event",
                    description=f"The {identifier} happened as described by this source.")
        lane.payload["nodes"].append(node)
    edge_template = lane.payload["edges"][0]
    lane.payload["edges"] = []
    for identifier in ("arrival", "discussion"):
        edge = copy.deepcopy(edge_template)
        edge.update(edge_id=f"before-{identifier}", from_node_id=identifier,
                    to_node_id="departure", relationship_type="precedes")
        lane.payload["edges"].append(edge)
    lane.body["selections"] = [choice(identifier, fields=("description", "label"))
                               for identifier in ("arrival", "discussion", "departure")]
    lane.body["selections"] += [dict(kind="edge", record_id=edge["edge_id"], action="create",
                                     metadata=copy.deepcopy(META)) for edge in lane.payload["edges"]]
    lane.refresh()
    document = service.classify_candidate_document_integrity(lane.payload)
    assert not document.is_document_integrity_failure, (document.parse_error, document.integrity_issues)


@pytest.mark.parametrize("lane", ["source_order", "source_order_observation", "source_order_manual"], indirect=True)
def test_source_order_named_events_publish_and_open_real_evidence(lane):
    _source_order_candidate(lane)
    from unittest.mock import patch

    with patch.object(service, "dungeonbuddy_publication_capabilities",
                      wraps=service.dungeonbuddy_publication_capabilities) as capabilities:
        packet = confirmation(lane)
        assert capabilities.call_count == 1  # Two independently selected precedence edges.
    prepared = transport.decode_prepared(packet["prepared"])
    assert len([op for op in prepared.prepared_operations if isinstance(op, CreateObject)]) == 3
    assert all(op.facts[0].predicate == "dnd5e:summary"
               for op in prepared.prepared_operations if isinstance(op, CreateObject))
    response = confirm(lane, packet)
    assert response.status_code == 200, response.text
    result = response.json()["result"]
    child = lane.repo.get_revision(SPACE_ID, result["child_revision_id"])
    order = [a for a in child.graph_payload["assertions"] if a["predicate"] == "dungeonbuddy.custom:precedes"]
    objects = {row["client_op_id"]: row["durable_object_id"] for row in result["object_results"]}
    assert {(a["subject_entity_id"], a["value"]["entity_id"]) for a in order} == {
        (objects["record:0"], objects["record:2"]),
        (objects["record:1"], objects["record:2"]),
    }
    # In particular, neither arrival/discussion direction was invented.
    from apps.live_control_server.services.agent_graph_auth import NativeGraphPrincipal
    from apps.live_control_server.services.native_graph_reads import prepare_query, read_selected
    from application_state.agent_conversation.native_plan_assertions import NativePlanAssertionReadAuthorizedV1
    principal = NativeGraphPrincipal(subject="test:gm", role="gm", auth_method="local_operator")
    binding = SimpleNamespace(managed_world_id="managed", **lane.bound)
    context, query = prepare_query("managed", "departure", principal, repository=lane.repo,
        resolve_binding=lambda _: binding, scope_mode="campaign", campaign_id=CAMPAIGN_ID)
    ids = tuple(match.assertion_id for match in query.assertion_matches)
    assert {a["assertion_id"] for a in order} <= set(ids)
    grant = NativePlanAssertionReadAuthorizedV1(event_id=uuid4(), sequence=0,
        provider_attempt_id=uuid4(), query_sha256=query.sha256, assertion_ids=ids)
    reads, unavailable = read_selected(context, grant, principal)
    assert reads and not unavailable
    assert all(row.spans[0].evidence_ref_id == lane.support_ids["first"] for row in reads)
    assert confirm(lane, packet).json()["result"] == result


@pytest.mark.parametrize("lane", ["source_order"], indirect=True)
@pytest.mark.parametrize("fault,code", [
    ("non_event", "precedence_requires_event_occurrence"),
    ("no_description", "precedence_requires_selected_description"),
    ("held", "selected_edge_endpoint_held"),
    ("canonical_self", "precedence_canonical_self"),
    ("reverse", "precedence_selected_cycle"),
    ("cycle", "precedence_selected_cycle"),
    ("wrong_evidence", "candidate_support_outside_witness"),
])
def test_source_order_selected_intent_refuses_without_publication(lane, fault, code):
    _source_order_candidate(lane)
    if fault == "non_event":
        lane.payload["nodes"][0]["node_type"] = "character"
    elif fault == "no_description":
        lane.body["selections"][0]["facts"] = [dict(field="label", metadata=copy.deepcopy(META))]
    elif fault == "held":
        lane.body["selections"][0] = choice("arrival", action="defer", fields=())
    elif fault == "canonical_self":
        for index in (0, 2):
            lane.body["selections"][index].update(action="use_existing", entity_id="ent:pippa")
    elif fault in {"reverse", "cycle"}:
        pairs = [("departure", "arrival")] if fault == "reverse" else [("departure", "discussion")]
        if fault == "cycle":
            lane.payload["edges"][1]["to_node_id"] = "arrival"
        for index, (earlier, later) in enumerate(pairs):
            edge = copy.deepcopy(lane.payload["edges"][0])
            edge.update(edge_id=f"extra:{index}", from_node_id=earlier, to_node_id=later)
            lane.payload["edges"].append(edge)
            lane.body["selections"].append(dict(kind="edge", record_id=edge["edge_id"], action="create", metadata=copy.deepcopy(META)))
    elif fault == "wrong_evidence":
        lane.body["selections"][-1]["metadata"]["evidence_ref_ids"] = [lane.support_ids["unrelated"]]
    lane.refresh()
    before = copy.deepcopy({key: value for key, value in lane.repo.__dict__.items() if key != "_lock"})
    response = lane.post()
    assert response.status_code == 409, response.text
    assert code in response.text
    assert {key: value for key, value in lane.repo.__dict__.items() if key != "_lock"} == before



@pytest.mark.parametrize("lane", ["source_order"], indirect=True)
@pytest.mark.parametrize("standing,refused", [("provisional", True), ("retracted", False)])
def test_precedence_identity_uses_core_admitted_classification(lane, standing, refused):
    from dungeonmind.contracts.vnext.domain import Assertion
    snapshot = lane.repo.get_revision(SPACE_ID, lane.repo.get_head(SPACE_ID).head_revision_id)
    payload = copy.deepcopy(snapshot.graph_payload)
    metadata = copy.deepcopy(META)
    metadata.update(standing=standing, scope=[{"axis": "dungeonbuddy.scope:campaign", "value": CAMPAIGN_ID}])
    classification = Assertion.model_validate({
        "assertion_id": "asrt:fixture-incompatible-kind", "subject_entity_id": "ent:pippa",
        "predicate": "dnd5e:classification", "value": {"kind": "term_ref", "term": "dnd5e:npc"},
        "metadata": metadata,
    })
    payload["assertions"].append(classification.model_dump(mode="json"))
    lane.repo.publish_revision(PublishKnowledgeRevisionCommand(
        space_id=SPACE_ID, parent_revision_id=snapshot.revision.revision_id,
        expected_parent_revision_id=snapshot.revision.revision_id,
        operation_ids=["fixture-incompatible-kind"], graph_schema=snapshot.revision.graph_schema,
        graph_payload=payload, domain_contract_ref=snapshot.revision.domain_contract_ref,
        semantic_profile_ref=snapshot.revision.semantic_profile_ref, created_at=datetime.now(UTC),
    ))
    lane.body["expected_parent_revision_id"] = lane.repo.get_head(SPACE_ID).head_revision_id
    _source_order_candidate(lane)
    lane.body["selections"][0].update(action="use_existing", entity_id="ent:pippa")
    before = lane.repo.get_head(SPACE_ID).head_revision_id
    response = lane.post()
    if refused:
        assert response.status_code == 409, response.text
        assert "precedence_incompatible_occurrence_identity" in response.text
    else:
        # An excluded standing cannot become an admission shortcut. This does
        # not establish this hypothetical identity's source-semantic correctness.
        assert response.status_code == 200, response.text
    assert lane.repo.get_head(SPACE_ID).head_revision_id == before



@pytest.mark.parametrize("lane", ["source_order_closed"], indirect=True)
def test_closed_native_profile_refuses_precedence_without_profile_migration(lane):
    _source_order_candidate(lane)
    before = lane.repo.get_head(SPACE_ID).head_revision_id
    response = lane.post()
    assert response.status_code == 409, response.text
    assert lane.repo.get_head(SPACE_ID).head_revision_id == before


def test_worldbuilding_native_intent_does_not_adopt_recap_precedence(world_lane):
    _source_order_candidate(world_lane)
    for selection in world_lane.body["selections"]:
        for fact in selection.get("facts", []):
            fact["metadata"]["evidence_ref_ids"] = [world_lane.evidence_id]
        if selection.get("metadata"):
            selection["metadata"]["evidence_ref_ids"] = [world_lane.evidence_id]
    response = world_lane.post()
    assert response.status_code == 409, response.text
    assert "precedence_requires_recap" in response.text


def test_source_order_postgres_confirm_and_fresh_readback(
    description_native_core_dsn, monkeypatch, tmp_path,
):
    """Persist the selected partial order and inspect it through a fresh Core reader."""
    import sys
    from dungeonmind.infrastructure.postgres import (
        PostgresDatabase, PostgresNativeSourceEvidenceRepository,
    )
    repository = PostgresNativeSourceEvidenceRepository(PostgresDatabase(description_native_core_dsn))
    monkeypatch.setattr(sys.modules[__name__], "InMemoryNativeSourceEvidenceRepository", lambda: repository)
    x = lane.__wrapped__(monkeypatch, tmp_path, SimpleNamespace(param="source_order"))
    _source_order_candidate(x)
    packet = confirmation(x)
    committed = confirm(x, packet)
    assert committed.status_code == 200, committed.text
    result = committed.json()["result"]
    fresh = PostgresNativeSourceEvidenceRepository(PostgresDatabase(description_native_core_dsn))
    child = fresh.get_revision(SPACE_ID, result["child_revision_id"])
    rows = [row for row in child.graph_payload["assertions"]
            if row["predicate"] == "dungeonbuddy.custom:precedes"]
    objects = {row["client_op_id"]: row["durable_object_id"] for row in result["object_results"]}
    assert {(row["subject_entity_id"], row["value"]["entity_id"]) for row in rows} == {
        (objects["record:0"], objects["record:2"]),
        (objects["record:1"], objects["record:2"]),
    }
    from apps.live_control_server.services.agent_graph_auth import NativeGraphPrincipal
    from apps.live_control_server.services.native_graph_reads import prepare_query, read_selected
    from application_state.agent_conversation.native_plan_assertions import NativePlanAssertionReadAuthorizedV1
    principal = NativeGraphPrincipal(subject="test:gm", role="gm", auth_method="local_operator")
    binding = SimpleNamespace(managed_world_id="managed", **x.bound)
    context, query = prepare_query("managed", "departure", principal, repository=fresh,
        resolve_binding=lambda _: binding, scope_mode="campaign", campaign_id=CAMPAIGN_ID)
    ids = tuple(match.assertion_id for match in query.assertion_matches)
    assert {row["assertion_id"] for row in rows} <= set(ids)
    grant = NativePlanAssertionReadAuthorizedV1(event_id=uuid4(), sequence=0,
        provider_attempt_id=uuid4(), query_sha256=query.sha256, assertion_ids=ids)
    reads, unavailable = read_selected(context, grant, principal)
    assert reads and not unavailable
    assert all(row.spans[0].evidence_ref_id == x.support_ids["first"] for row in reads)
    assert confirm(x, packet).json()["result"] == result


@pytest.fixture
def persistent_world_core(description_native_core_dsn, monkeypatch):
    from dungeonmind.infrastructure.postgres import (
        PostgresDatabase,
        PostgresNativeSourceEvidenceRepository,
    )

    repository = PostgresNativeSourceEvidenceRepository(PostgresDatabase(description_native_core_dsn))
    monkeypatch.setattr(
        __name__ + ".InMemoryNativeSourceEvidenceRepository", lambda: repository
    )
    return repository


def test_worldbuilding_postgres_confirmation_replays_one_head_advance(
    persistent_world_core, request,
):
    lane = request.getfixturevalue("world_lane")
    assert lane.repo is persistent_world_core
    parent = lane.repo.get_head(SPACE_ID)
    events = lane.repo.head_events(SPACE_ID)
    context = lane.client.post(
        "/api/live/extract-promote/native-worldbuilding-context",
        json={
            "managed_world_id": lane.body["managed_world_id"],
            "run_id": lane.body["run_id"],
            "source_artifact_id": lane.source.source_artifact_id,
            "source_sha256": lane.source.content_sha256,
        },
        headers={"Authorization": "Bearer " + TOKEN},
    )
    assert context.status_code == 200, context.text
    prepared = lane.post({
        **context.json()["prepare_coordinates"], "selections": lane.body["selections"],
    })
    assert prepared.status_code == 200, prepared.text
    packet = {key: prepared.json()[key] for key in ("envelope", "prepared", "token")}
    assert lane.repo.get_head(SPACE_ID) == parent
    assert lane.repo.head_events(SPACE_ID) == events

    first = confirm(lane, packet)
    assert first.status_code == 200, first.text
    result = first.json()["result"]
    child = lane.repo.get_head(SPACE_ID)
    assert child.head_revision_id == result["child_revision_id"]
    assert child != parent

    retry = confirm(lane, packet)
    assert retry.status_code == 200, retry.text
    assert retry.json()["result"] == result
    assert lane.repo.get_head(SPACE_ID) == child
    assert len(lane.repo.head_events(SPACE_ID)) == len(events) + 1


def test_worldbuilding_context_binds_saved_source_and_native_prepare(world_lane):
    x = world_lane
    path = "/api/live/extract-promote/native-worldbuilding-context"
    request = {
        "managed_world_id": x.body["managed_world_id"],
        "run_id": x.body["run_id"],
        "source_artifact_id": x.source.source_artifact_id,
        "source_sha256": x.source.content_sha256,
    }
    headers = {"Authorization": "Bearer " + TOKEN}
    assert x.client.post(path, json=request).status_code == 401
    before = x.repo.head_events(SPACE_ID)
    response = x.client.post(path, json=request, headers=headers)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["schema"] == "dmb_native_worldbuilding_review_context_v1"
    assert result["binding"] == x.bound
    assert result["prepare_coordinates"] == {
        key: value for key, value in x.body.items() if key != "selections"
    }
    supports = {row["evidence_ref_id"]: row for row in result["source_support"]}
    support = supports[x.evidence_id]
    assert support["text"].encode() == x.source.markdown.encode()[
        support["start_byte"]:support["end_byte"]
    ]
    records = {(row["kind"], row["record_id"]): row for row in result["records"]}
    for selection in x.body["selections"]:
        record = records[selection["kind"], selection["record_id"]]
        for fact in selection.get("facts", ()):
            field = fact["field"]
            if fact.get("index") is not None:
                field = f'{field}:{fact["index"]}'
            assert field in record["fields"]
    edges = [row for row in records.values() if row["kind"] == "edge"]
    assert edges
    assert all(
        ("node", row["from_record_id"]) in records
        and ("node", row["to_record_id"]) in records
        and row["relationship_type"]
        for row in edges
    )
    wrong = x.client.post(path, json={**request, "source_sha256": "0" * 64}, headers=headers)
    assert wrong.status_code == 409, wrong.text
    assert x.repo.head_events(SPACE_ID) == before

def _reviewed_observation_candidate(x):
    node = x.payload["nodes"][0]
    x.payload["version"] = "0.2"
    x.payload["source_observations"] = [{
        "observation_id": "observation:one",
        "subject_candidate_node_id": node["node_id"],
        "title": "Recorded encounter",
        "description": "A traveller met Pippa",
        "semantic_state": node["semantic_state"],
        "evidence_refs": node["evidence_refs"],
        "confidence": "high",
    }]
    x.refresh()
    x.body["selections"].append(dict(
        kind="source_observation", record_id="observation:one", action="create",
        metadata={**META, "evidence_ref_ids": [x.evidence_id]},
    ))


@pytest.mark.parametrize("lane", ["reviewed_observation", "reviewed_observation_manual"], indirect=True)
def test_worldbuilding_publishes_explicit_observation_with_exact_support(persistent_world_core, lane, request):
    x = request.getfixturevalue("world_lane")
    assert x.repo is persistent_world_core
    _reviewed_observation_candidate(x)
    before_context = x.repo.head_events(SPACE_ID)
    context_response = x.client.post("/api/live/extract-promote/native-worldbuilding-context", json={
        "managed_world_id": x.world.world_id, "run_id": x.body["run_id"],
        "source_artifact_id": x.source.source_artifact_id, "source_sha256": x.source.content_sha256,
    }, headers={"Authorization": "Bearer " + TOKEN})
    assert context_response.status_code == 200, context_response.text
    assert any(row["kind"] == "source_observation" and row["record_id"] == "observation:one"
               for row in context_response.json()["records"])
    assert x.repo.head_events(SPACE_ID) == before_context
    metadata = x.body["selections"][-1]["metadata"]
    metadata["domain_metadata"] = [{
        "schema_term": service.WORLD_CONTEXT,
        "payload": {service.OBSERVATION_PUBLICATION: "forged"},
    }]
    parent = x.repo.get_head(SPACE_ID)
    refused = x.post()
    assert refused.status_code == 409, refused.text
    assert "candidate_description_provenance_reserved" in refused.text
    assert x.repo.get_head(SPACE_ID) == parent
    del metadata["domain_metadata"]

    packet = confirmation(x)
    result = confirm(x, packet)
    assert result.status_code == 200, result.text
    child = x.repo.get_revision(SPACE_ID, result.json()["result"]["child_revision_id"])
    observation, = [row for row in child.graph_payload["assertions"]
                    if row["predicate"] == "dungeonbuddy:reviewed_source_observation"]
    assert observation["value"] == {"kind": "literal", "value": "A traveller met Pippa"}
    assert observation["metadata"]["evidence_ref_ids"] == [x.evidence_id]
    assert confirm(x, packet).json()["result"] == result.json()["result"]

    from dungeonmind.application.vnext.prospective import get_prospective_publication

    context, = [item["payload"] for item in observation["metadata"]["domain_metadata"]
                if item["schema"] == service.WORLD_CONTEXT]
    publication_id = context[service.OBSERVATION_PUBLICATION]
    publication = get_prospective_publication(SPACE_ID, publication_id, repository=x.repo)
    assert publication.publication_receipt.published_revision_id == child.revision.revision_id
    assert any(
        binding.result_kind == "assertion" and binding.durable_id == observation["assertion_id"]
        for binding in publication.prospective_result.results
    )

    from apps.live_control_server.routes.world_graph_retrieval import router

    x.monkeypatch.setattr(service.native, "read_repository", lambda **_kwargs: x.repo)
    x.monkeypatch.setenv("DMB_NATIVE_SEARCH_WORLD", x.world.world_id)
    x.client.app.include_router(router)
    base = "/api/live/world-graph/retrieval"
    headers = {"Authorization": "Bearer " + TOKEN}
    scope = {"worldId": x.world.world_id, "campaignId": x.world.world_id}
    searched = x.client.post(base + "/search", headers=headers, json={
        **scope, "schema": "dmb_world_graph_search_request_v1", "queryText": "traveller",
    })
    assert searched.status_code == 200, searched.text
    payload = searched.json()
    match, = payload["reviewedSourceObservationMatches"]
    assert match["publicationId"] == publication_id
    assert match["assertionId"] == observation["assertion_id"]
    assert match["publicationRevisionId"] == child.revision.revision_id
    anchor = next(row for row in payload["sourceAnchors"]
                  if observation["assertion_id"] in row["supportingAssertionIds"])
    opened = x.client.post(base + "/source-anchor/read", headers=headers, json={
        **scope, "schema": "dmb_world_graph_source_anchor_read_request_v1",
        "revisionPin": anchor["revisionId"], "anchorId": anchor["anchorId"],
    })
    assert opened.status_code == 200, opened.text
    assert opened.json()["content"] == x.text.splitlines(keepends=True)[0]


@pytest.mark.parametrize("decisions", ["missing", "fabricated_witness", "omitted_event"])
def test_cohort_prepare_refuses_unaccounted_relationships(lane, decisions):
    lane.payload["nodes"][0]["node_type"] = "event"
    lane.refresh()
    body = copy.deepcopy(lane.body)
    body["selections"] = [
        choice(record_id, action="use_existing", entity_id="ent:pippa", fields=())
        for record_id in ("new", "existing")
    ]
    edge_decisions = []
    if decisions == "fabricated_witness":
        edge_decisions.append(dict(
            edge_id="edge", decision="already_present", assertion_id="asrt:absent",
            subject_entity_id="ent:pippa", target_entity_id="ent:pippa",
            evidence_ref_ids=[lane.support_ids["first"]],
        ))
    body["cohort_edge_review"] = dict(
        event_ids=[] if decisions == "omitted_event" else ["new"],
        edge_decisions=edge_decisions,
        prepare_pin={key: value for key, value in body.items() if key != "selections"},
    )

    response = lane.post(body)

    assert response.status_code == 409, response.text
    assert "candidate_cohort_edge_review_invalid" in response.text
    assert lane.repo.get_head(SPACE_ID).head_revision_id == body["expected_parent_revision_id"]


def test_cohort_prepare_keeps_relationship_to_new_event(lane):
    from scripts.check_recap_cohort_edges import publish_cohort
    from tests.test_native_recap_event_placement import _declare_campaign

    lane.payload["nodes"][0]["node_type"] = "event"
    lane.refresh()
    _declare_campaign(lane, 1)
    body = copy.deepcopy(lane.body)
    body["selections"].pop()
    body["selections"].append({
        "kind": "placement", "record_id": "new", "action": "create",
        "metadata": copy.deepcopy(META) | {
            "claim_mode": "dungeonbuddy.claim:observed_event",
            "temporal_scope": {
                "kind": "domain_ref",
                "schema_term": "dungeonbuddy.time:fictional_anchor_v1",
                "payload": {"start": {"session": 8}},
            },
        },
    })
    manifest = dict(
        event_ids=["new"],
        placement_ids=["new"],
        edge_decisions=[dict(
            edge_id="edge", decision="publish", subject_candidate_node_id="new",
            target_entity_id="ent:pippa", evidence_ref_ids=META["evidence_ref_ids"],
            metadata=META,
        )],
        prepare_pin={key: value for key, value in body.items() if key != "selections"},
    )

    lane.client.headers["Authorization"] = "Bearer " + TOKEN
    with pytest.raises(ValueError, match="Missing decisions"):
        publish_cohort(lane.client, lane.payload, manifest | {"edge_decisions": []}, body)
    assert lane.repo.get_head(SPACE_ID).head_revision_id == body["expected_parent_revision_id"]

    result = publish_cohort(lane.client, lane.payload, manifest, body)
    child = lane.repo.get_revision(SPACE_ID, result["result"]["child_revision_id"])
    assertions = child.graph_payload["assertions"]
    relationship, = [
        assertion for assertion in assertions
        if assertion["predicate"] == "dungeonbuddy.custom:met_at"
    ]
    assert relationship["value"] == {"kind": "entity_ref", "entity_id": "ent:pippa"}
    assert relationship["metadata"]["evidence_ref_ids"] == [lane.support_ids["first"]]
    placement, = [
        assertion for assertion in assertions
        if assertion["predicate"] == "dungeonbuddy.custom:on_timeline"
    ]
    assert placement["subject_entity_id"] == relationship["subject_entity_id"]
    assert placement["value"] == {"kind": "entity_ref", "entity_id": "ent:pippa"}
    assert placement["metadata"]["temporal_scope"]["payload"] == {"start": {"session": 8}}
    assert any(
        assertion["subject_entity_id"] == relationship["subject_entity_id"]
        and assertion["value"].get("term") == "dungeonbuddy:event"
        for assertion in assertions
    )


def test_cohort_prepare_refuses_matching_witness_from_another_campaign(lane, monkeypatch):
    lane.payload["nodes"][0]["node_type"] = "event"
    lane.refresh()
    committed = confirm(lane, confirmation(lane))
    assert committed.status_code == 200, committed.text
    parent_id = committed.json()["result"]["child_revision_id"]
    parent = lane.repo.get_revision(SPACE_ID, parent_id)
    witness, = [a for a in parent.graph_payload["assertions"]
                if a["predicate"] == "dungeonbuddy.custom:met_at"]
    subject = witness["subject_entity_id"]
    target = witness["value"]["entity_id"]
    body = copy.deepcopy(lane.body)
    body["expected_parent_revision_id"] = parent_id
    body["selections"] = [
        choice("new", action="use_existing", entity_id=subject, fields=()),
        choice("existing", action="use_existing", entity_id=target, fields=()),
    ]
    body["cohort_edge_review"] = dict(
        event_ids=["new"],
        edge_decisions=[dict(
            edge_id="edge", decision="already_present", assertion_id=witness["assertion_id"],
            subject_entity_id=subject, target_entity_id=target,
            evidence_ref_ids=[lane.support_ids["first"]],
        )],
        prepare_pin={key: value for key, value in body.items() if key != "selections"},
    )
    accepted = lane.post(body)
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["prepared"] is None
    assert accepted.json()["publication"] == "not_performed"
    body["cohort_edge_review"]["edge_decisions"][0]["evidence_ref_ids"] = [lane.support_ids["second"]]
    wrong_evidence = lane.post(body)
    assert wrong_evidence.status_code == 409, wrong_evidence.text
    assert "candidate_cohort_edge_review_invalid" in wrong_evidence.text
    body["cohort_edge_review"]["edge_decisions"][0]["evidence_ref_ids"] = [lane.support_ids["first"]]
    assertion_contract = service.native.assertion_contract

    def foreign_campaign(parsed):
        assertion = assertion_contract(parsed)
        return assertion.model_copy(update={"metadata": assertion.metadata.model_copy(update={
            "scope": (SimpleNamespace(axis=service.CAMPAIGN_SCOPE_AXIS, value="another-campaign"),),
        })})

    monkeypatch.setattr(service.native, "assertion_contract", foreign_campaign)
    response = lane.post(body)

    assert response.status_code == 409, response.text
    assert "candidate_cohort_edge_review_invalid" in response.text
    assert lane.repo.get_head(SPACE_ID).head_revision_id == parent_id




@pytest.fixture
def recap_context_lane(lane, application_state_dsn, monkeypatch):
    """Real APP source/admission/extraction bytes; real in-memory Core, no providers."""
    from application_state.ingest.components import persist_component_payload
    from apps.live_control_server.services import graph_run_registry as registry
    from apps.live_control_server.services.source_artifact_registry import create_recap_source_artifact
    from apps.live_control_server.integrations.dungeonmind import native_recap_source_admission as bridge
    from graph_memory.ingestion.native_recap_source import SourceSelection
    from graph_memory.ingestion.extraction_run import ExtractionRunComponentRef, ExtractionRunStatus
    from graph_memory.source_span import source_span_index_to_dict

    monkeypatch.setattr(service.sources, "get_source_markdown", read_actual_source)
    monkeypatch.setattr(service.admission, "inspect", _context_actual_inspect)
    monkeypatch.setattr(service, "load_reviewable_extraction_data", _context_actual_load)
    from apps.live_control_server.services import managed_world_graph_projection

    monkeypatch.setattr(bridge, "resolve_managed_source_identity", lambda *a, **k: SimpleNamespace(**lane.bound))
    monkeypatch.setattr(managed_world_graph_projection, "resolve_managed_source_identity",
                        lambda *a, **k: SimpleNamespace(**lane.bound))
    monkeypatch.setattr(service.native, "read_repository", lambda: lane.repo)
    original = bridge.NativeRecapAuthority
    monkeypatch.setattr(service.admission, "NativeRecapAuthority",
                        lambda root, repository=None, **options: original(root, repository=repository or lane.repo, **options))
    campaign = "recap-context"
    artifact = create_recap_source_artifact(lane.tmp_path, world_id=SPACE_ID, campaign_id=campaign,
                                          session_id="session-8", recap_text=lane.text)
    source = read_actual_source(source_artifact_id=artifact.source_artifact_id, content_sha256=artifact.content_sha256)
    scope = dict(managed_world_id="managed", native_world_id=SPACE_ID, binding_version=3, campaign_id=campaign)
    # The source is genuinely saved; this public owner reserves/delivers/settles
    # its own distinct APP operation. Context itself may never do that.
    def admit():
        return service.admission.admit(lane.tmp_path, context=SimpleNamespace(**scope), session=8,
            selection=SourceSelection(source_artifact_id=source.source_artifact_id,
                source_revision_id=source.source_revision_id, content_sha256=source.content_sha256),
            actor="fixture-owner", authority_basis="local_gm")
    spans = build_source_span_index_for_text(source_artifact_id=artifact.source_artifact_id,
                                           content_sha256=artifact.content_sha256, text=lane.text)
    payload = copy.deepcopy(lane.payload)
    payload["source_artifact_ids"] = [artifact.source_artifact_id]
    payload["campaign_id"] = campaign
    # Use a real event so the publication inventory must expose placement too.
    payload["nodes"][0]["node_type"] = "event"
    def replace_refs(value):
        if isinstance(value, dict):
            if "source_artifact_id" in value:
                value["source_artifact_id"] = artifact.source_artifact_id
            if "source_span_ref_id" in value:
                value["source_span_ref_id"] = spans.spans[0].source_span_id
            for child in value.values():
                replace_refs(child)
        elif isinstance(value, list):
            for child in value:
                replace_refs(child)
    replace_refs(payload)
    candidate = json.dumps(payload).encode()
    span_bytes = json.dumps(source_span_index_to_dict(spans)).encode()
    refs = {kind: ExtractionRunComponentRef(kind=kind, uri="fixture:database-owned", sha256=sha256(raw).hexdigest())
            for kind, raw in (("source_artifact", lane.text.encode()), ("candidate_graph", candidate), ("source_span_index", span_bytes))}
    run = registry.create_extraction_run(lane.tmp_path, source_artifact_id=artifact.source_artifact_id,
        source_domain="recap", campaign_id=campaign, session_id="session-8", profile_id="fixture:review",
        status=ExtractionRunStatus.VALIDATED, components=refs, lineage={"world_campaign_ingest_context": scope})
    for kind, raw in (("candidate_graph", candidate), ("source_span_index", span_bytes)):
        persist_component_payload(run_id=run.run_id, expected_revision=run.revision, kind=kind, payload=raw)
    run = registry.update_extraction_run_status(lane.tmp_path, run.run_id, status=ExtractionRunStatus.REVIEWABLE,
                                               expected_revision=run.revision)
    body = dict(managed_world_id="managed", campaign_id=campaign, session_id="session-8", run_id=run.run_id,
        expected_run_revision=run.revision, candidate_sha256=sha256(candidate).hexdigest(),
        source_artifact_id=artifact.source_artifact_id, source_revision_id=str(source.source_revision_id),
        source_sha256=artifact.content_sha256)
    def post(body_override=None, headers=None):
        return lane.client.post("/api/live/extract-promote/native-recap-context", json=body_override or body,
                                headers={"Authorization": "Bearer " + TOKEN} if headers is None else headers)
    def snapshot():
        import psycopg
        from psycopg import sql
        with psycopg.connect(application_state_dsn) as conn:
            tables = conn.execute("SELECT table_schema,table_name FROM information_schema.tables WHERE table_schema IN ('ingest','source') AND table_type='BASE TABLE' ORDER BY 1,2").fetchall()
            rows = {(schema, table): sorted(json.dumps(row[0], sort_keys=True, default=str) for row in conn.execute(
                sql.SQL("SELECT to_jsonb(t) FROM {}.{} t").format(sql.Identifier(schema), sql.Identifier(table))).fetchall())
                for schema, table in tables}
        core = copy.deepcopy({key: value for key, value in lane.repo.__dict__.items() if key != "_lock"})
        return rows, core, lane.repo.open_native_source_view(SPACE_ID).epoch
    return SimpleNamespace(**locals())


def test_recap_context_real_APP_admission_not_extraction_no_mutation(recap_context_lane):
    case = recap_context_lane
    admitted = case.admit()
    assert admitted.state == "admitted" and admitted.opening.state == "verified"
    assert str(admitted.run_id) != case.run.run_id
    before = case.snapshot()
    response = case.post()
    assert response.status_code == 200, response.text
    packet = response.json()
    assert packet["publication"] == "not_performed"
    assert packet["prepare_coordinates"]["source_admission_run_id"] == str(admitted.run_id)
    assert packet["prepare_coordinates"]["run_id"] == case.run.run_id
    assert packet["prepare_coordinates"]["expected_run_revision"] == case.run.revision
    assert packet["prepare_coordinates"]["candidate_sha256"] == case.body["candidate_sha256"]
    assert packet["binding"]["native_world_id"] == SPACE_ID
    assert packet["campaign_id"] == case.campaign and packet["session_id"] == "session-8"
    assert packet["source_revision_id"] == str(case.source.source_revision_id)
    assert packet["native_source"] == {"admission_id":admitted.admission_id,
        "source_artifact_id":admitted.source_artifact_id,"source_revision_id":admitted.source_revision_id,
        "body_sha256":case.source.content_sha256}
    assert packet["native_source"]["source_artifact_id"] != packet["source_artifact_id"]
    assert {row["kind"] for row in packet["records"]} == {"node", "beat", "edge", "placement"}
    event = next(row for row in packet["records"] if row["kind"] == "node" and row["record_id"] == "new")
    assert {"field": "session_actions", "index": 0, "value": "Met Pippa"} in event["selectable_facts"]
    assert {row["kind"] for row in packet["held_records"]} == {"ignored", "deferred"}
    assert packet["source_support"] == []  # Real admission grants context, not claim support.
    assert case.snapshot() == before


def test_recap_context_missing_admission_never_reserves(recap_context_lane):
    before = recap_context_lane.snapshot()
    response = recap_context_lane.post()
    assert response.status_code == 409 and response.json()["detail"]["code"] == "candidate_source_not_admitted"
    assert recap_context_lane.snapshot() == before


@pytest.mark.parametrize("field,value", [("managed_world_id", "foreign"), ("campaign_id", "foreign"),
    ("session_id", "session-9"), ("source_artifact_id", "foreign"), ("source_revision_id", "00000000-0000-4000-8000-000000000001"), ("source_sha256", "f" * 64),
    ("candidate_sha256", "f" * 64), ("expected_run_revision", 99)])
def test_recap_context_exact_scope_refuses_without_mutation(recap_context_lane, field, value):
    case = recap_context_lane
    case.admit()
    before = case.snapshot()
    response = case.post({**case.body, field: value})
    assert response.status_code == 409, response.text
    assert case.snapshot() == before


def test_recap_context_auth_before_all_source_IO(lane, monkeypatch):
    for name in ("binding", "repository"):
        monkeypatch.setattr(service.native, name, lambda *a, **k: pytest.fail("unauthorized Core/binding IO"))
    monkeypatch.setattr(service, "load_reviewable_extraction_data", lambda *a: pytest.fail("unauthorized APP IO"))
    body = dict(managed_world_id="managed", campaign_id=CAMPAIGN_ID, session_id="session-8", run_id="saved-run",
        expected_run_revision=5, candidate_sha256="a" * 64, source_artifact_id="source", source_revision_id=str(uuid4()), source_sha256="b" * 64)
    path = "/api/live/extract-promote/native-recap-context"
    assert lane.client.post(path, json=body).status_code == 401
    assert lane.client.post(path, json=body, headers={"Authorization": "Bearer invalid"}).status_code == 401
    from apps.live_control_server.services.agent_graph_auth import NativeGraphPrincipal
    from apps.live_control_server.services.hosted_native_graph_access import native_graph_explorer_dependency

    lane.app.dependency_overrides[native_graph_explorer_dependency] = lambda: NativeGraphPrincipal(
        subject="player", role="player", auth_method="local_operator")
    assert lane.client.post(path, json=body, headers={"Authorization": "Bearer " + TOKEN}).status_code == 403


@pytest.mark.parametrize("drift,code", [("run", "candidate_run_changed"), ("candidate", "candidate_bytes_changed"),
    ("binding", "candidate_binding_changed"), ("head", "candidate_parent_stale"),
    ("epoch", "candidate_source_authority_stale")])
def test_recap_context_mid_read_drift_refuses_without_mutation(recap_context_lane, monkeypatch, drift, code):
    from dataclasses import replace

    case = recap_context_lane
    case.admit()
    before = case.snapshot()
    with monkeypatch.context() as patch:
        if drift in {"run", "candidate"}:
            original = service.load_reviewable_extraction_data
            reads = []
            def load(*args):
                data = original(*args)
                reads.append(data)
                if len(reads) == 2:
                    if drift == "run":
                        return replace(data, run=data.run.model_copy(update={"revision": data.run.revision + 1}))
                    return replace(data, candidate_bytes=data.candidate_bytes + b" ")
                return data
            patch.setattr(service, "load_reviewable_extraction_data", load)
        else:
            original = service._resolve_source
            reads = []
            def resolve(*args):
                result = original(*args)
                reads.append(result)
                if len(reads) == 2:
                    if drift == "binding":
                        patch.setattr(service.native, "binding", lambda *_: {**case.lane.bound, "binding_version": 4})
                    elif drift == "head":
                        patch.setattr(type(case.lane.repo), "get_head", lambda *_: SimpleNamespace(head_revision_id="rev:changed"))
                    else:
                        patch.setattr(type(case.lane.repo), "open_native_source_view", lambda *_: SimpleNamespace(epoch=before[2] + 1))
                return result
            patch.setattr(service, "_resolve_source", resolve)
        response = case.post()
        assert response.status_code == 409, response.text
        assert response.json()["detail"]["code"] == code
    assert case.snapshot() == before



def test_recap_context_opens_exact_native_support_UTF8_CRLF_without_writes(recap_context_lane):
    from dungeonmind.contracts.vnext.native_source import NativeTextEvidenceSpanRequestV1

    case = recap_context_lane
    admitted = case.admit()
    repo = case.lane.repo
    domain, profile = service.native.descriptors(repo, SPACE_ID, repo.get_head(SPACE_ID).head_revision_id)
    raw = case.source.markdown.encode("utf-8")
    end = raw.index(b"\r\n") + 2
    extended = publish_native_source_evidence_extension(
        repository=repo, domain_contract=domain, semantic_profile=profile,
        audience_labels=("dungeonbuddy.visibility:gm",),
        request=NativeSourceEvidenceExtensionV1(space_id=SPACE_ID, extension_id="recap-context-support",
            original_admission_id=admitted.admission_id, source_artifact_id=admitted.source_artifact_id,
            source_revision_id=admitted.source_revision_id, expected_body_sha256=case.source.content_sha256,
            expected_parent_revision_id=repo.get_head(SPACE_ID).head_revision_id,
            expected_source_authority_epoch=repo.open_native_source_view(SPACE_ID).epoch,
            created_at=datetime(2026, 11, 19, tzinfo=UTC), spans=[NativeTextEvidenceSpanRequestV1(
                client_ref="exact-prefix", evidence_role="support", start_byte=0, end_byte=end,
                expected_slice_sha256=sha256(raw[:end]).hexdigest())]))
    before = case.snapshot()
    response = case.post()
    assert response.status_code == 200, response.text
    assert response.json()["source_support"] == [{"evidence_ref_id":extended.bindings[0].evidence_ref_id,
        "start_byte":0,"end_byte":end,"text":raw[:end].decode("utf-8")}]
    assert case.snapshot() == before


def test_worldbuilding_observation_missing_capability_is_held_and_refused(world_lane):
    x = world_lane  # Existing exact profile2: custom relationships, no observation declaration.
    _reviewed_observation_candidate(x)
    before = (x.repo.get_head(SPACE_ID), x.repo.head_events(SPACE_ID),
              x.repo.open_native_source_view(SPACE_ID).epoch)
    context = x.client.post("/api/live/extract-promote/native-worldbuilding-context", json={
        "managed_world_id": x.world.world_id, "run_id": x.body["run_id"],
        "source_artifact_id": x.source.source_artifact_id, "source_sha256": x.source.content_sha256,
    }, headers={"Authorization": "Bearer " + TOKEN})
    assert context.status_code == 200, context.text
    assert not any(row["kind"] == "source_observation" for row in context.json()["records"])
    refused = x.post()
    assert refused.status_code == 409, refused.text
    assert "observation_profile_not_adopted" in refused.text
    assert (x.repo.get_head(SPACE_ID), x.repo.head_events(SPACE_ID),
            x.repo.open_native_source_view(SPACE_ID).epoch) == before


@pytest.mark.parametrize("lane", ["reviewed_observation_manual"], indirect=True)
def test_worldbuilding_capability_discovery_bounded_over_observation_rows(lane, request):
    from unittest.mock import patch

    x = request.getfixturevalue("world_lane")
    _reviewed_observation_candidate(x)
    for index in (2, 3):
        identifier = f"observation:{index}"
        row = copy.deepcopy(x.payload["source_observations"][0])
        row["observation_id"] = identifier
        x.payload["source_observations"].append(row)
        selection = copy.deepcopy(x.body["selections"][-1])
        selection["record_id"] = identifier
        x.body["selections"].append(selection)
    x.refresh()
    before = (x.repo.get_head(SPACE_ID), x.repo.head_events(SPACE_ID),
              x.repo.open_native_source_view(SPACE_ID).epoch)
    with patch.object(service, "dungeonbuddy_publication_capabilities",
                      wraps=service.dungeonbuddy_publication_capabilities) as capabilities:
        context = x.client.post("/api/live/extract-promote/native-worldbuilding-context", json={
            "managed_world_id": x.world.world_id, "run_id": x.body["run_id"],
            "source_artifact_id": x.source.source_artifact_id, "source_sha256": x.source.content_sha256,
        }, headers={"Authorization": "Bearer " + TOKEN})
        assert context.status_code == 200, context.text
        assert len([r for r in context.json()["records"] if r["kind"] == "source_observation"]) == 3
        assert capabilities.call_count == 1
        capabilities.reset_mock()
        packet = confirmation(x)
        assert capabilities.call_count == 1
    assert (x.repo.get_head(SPACE_ID), x.repo.head_events(SPACE_ID),
            x.repo.open_native_source_view(SPACE_ID).epoch) == before
    assert packet["prepared"]


@pytest.mark.parametrize("migrated", [False, True])
@pytest.mark.parametrize("audience", ["gm", "player"])
def test_recap_codec_commits_and_replays_the_exact_revision_policy(migrated, audience):
    from types import SimpleNamespace

    from dungeonmind.application.vnext.audience_migration import publish_audience_graph_migration
    from dungeonmind.application.vnext.native_source_access import NativeParsedRevisionCache
    from graph_memory.vnext.domain_runtime import GM_LABEL, PLAYER_LABEL
    from worldkeeper.application import contracts as wk

    from apps.live_control_server.integrations.dungeonmind.native_registry_source import assertion_contract
    from apps.live_control_server.integrations.worldkeeper import registry_standing_consumer as codec
    from apps.live_control_server.services.native_recap_preparation import _metadata
    from tests import test_governed_native_source_publication_adoption as fixture

    case = fixture.setup()
    if migrated:
        publish_audience_graph_migration(
            case.repo, space_id=case.space,
            expected_parent_revision_id=case.repo.get_head(case.space).head_revision_id,
            domain_contract=case.domain, publication_id="recap-codec-migration",
            created_at=fixture.NOW, gm_label=GM_LABEL, player_label=PLAYER_LABEL,
        )
    review = SimpleNamespace(
        visibility=wk.Visibility("labels_any", (GM_LABEL if audience == "gm" else PLAYER_LABEL,)),
        epistemic_basis="asserted",
        claim_mode="dungeonbuddy.claim:fact",
        standing=None,
        temporal_scope=SimpleNamespace(native=lambda: wk.TemporalScope("timeless")),
        domain_metadata=(),
    )
    metadata = _metadata(
        review, None, [case.root.bindings[0].evidence_ref_id], audience_schema=migrated,
    )
    fact = wk.CreateFact("name", "dnd5e:name", wk.LiteralFactValue("Witness"), metadata)
    intent = wk.WorldChangeIntent(case.space, "recap", (wk.CreateObject("object", (fact,)),))
    runtime = codec.runtime(case.repo, case.domain, case.profile,
                            now=fixture.NOW, operation_id="recap-codec-publication")
    prepared = runtime.prepare_change(intent)
    packet = codec.encode_prepared(prepared)
    assert packet["schema"] == (codec.AUDIENCE_CODEC if migrated else codec.CODEC)
    decoded = codec.decode_prepared(packet)
    assert codec.canonical(codec.encode_prepared(decoded)) == codec.canonical(packet)
    assert decoded == prepared
    first = runtime.commit_prepared_change(decoded, "recap-owner")
    assert runtime.commit_prepared_change(decoded, "recap-owner") == first
    stored = case.repo.get_revision(case.space, first.child_revision_id)
    parsed = NativeParsedRevisionCache().parse(stored)
    fact = assertion_contract(next(iter(parsed.assertions_by_id.values())))
    metadata = fact.model_dump(mode="json")["metadata"]
    if migrated:
        assert metadata["lifecycle"] == "active" and "standing" not in metadata
    else:
        assert metadata["standing"] == ("provisional" if audience == "gm" else "established")
        assert "lifecycle" not in metadata


def test_automatic_map_label_uses_native_writer_and_recovers_receipt(lane, application_state_dsn, monkeypatch):
    from application_state import media
    from application_state.graph_depictions import GraphDepictionTarget, save_graph_depiction, visual_region_id
    from application_state.map_publication import (
        MapRegionWork, map_origin_is_current, read_map_publication, retain_map_origin,
    )
    from application_state.unit_of_work import unit_of_work
    from application_state.visual_evidence import claim_visual_reading, settle_visual_reading
    from application_state.world_catalog.service import create_world
    from apps.live_control_server.services import automatic_map_publication as maps
    from graph_memory.identity_resolution import node_type_class
    from tests.integration.test_build_images_postgres import saved_image

    world = create_world(name="Map evidence ownership", owner_subject="map-gm").record.world_id
    space = lane.bound["native_world_id"]
    from worldkeeper.application import contracts as wk

    context, access = maps.native.access_context(lane.repo, space)
    support = next(evidence for evidence in META["evidence_ref_ids"])
    metadata = maps._metadata([support], None, access.parsed.graph_schema == maps.NATIVE_AUDIENCE_GRAPH_SCHEMA)
    domain, profile = maps.native.descriptors(lane.repo, space, context["revision_id"])
    place = wk.CreateObject("map-place", (
        wk.CreateFact("place-name", "dnd5e:name", wk.LiteralFactValue.from_json("Harrow Gate"), metadata),
        wk.CreateFact("place-kind", "dnd5e:classification", wk.TermRefFactValue("dnd5e:location"), metadata),
    ))
    intent = maps.compile_evidence_backed_group(space, (place,), frozenset({support}), producer="map-test-fixture")
    runtime = transport.runtime(lane.repo, domain, profile, now=datetime.now(UTC), operation_id="map-test-place")
    maps.commit_prepared_graph_write(lane.repo, runtime.prepare_change(intent), confirmed_by="map-test-fixture")
    head = lane.repo.get_head(space).head_revision_id
    with unit_of_work() as conn:
        native, version = conn.execute(
            """UPDATE workspace.world_native_binding
               SET native_world_id = %s, status = 'active', validated_at = clock_timestamp(),
                   validated_head_revision_id = %s, initialization_revision_id = %s
               WHERE world_id = %s RETURNING native_world_id, binding_version""",
            (space, head, head, world),
        ).fetchone()
    identities, _, _ = maps._current_identities(lane.repo, space, head, None, include_campaigns=True)
    row = next(item for item in identities if item.campaign_id is None and node_type_class(item.node_type) == "place")
    target = GraphDepictionTarget(world, native, version, row.entity_id)
    owner = f"hosted_world:{world}"
    asset = saved_image(owner)["asset_id"]
    digest = media.get_asset(asset, owner)["content_sha256"]
    with unit_of_work() as conn:
        retain_map_origin(conn, asset)
    save_graph_depiction(target, media_owner=owner, asset_id=asset, authorize=lambda _: None)
    job = claim_visual_reading()
    assert job.asset_id == asset
    region = {"kind": "visible_text", "text": row.names[0], "left": 0, "top": 0, "right": 2, "bottom": 2}
    assert settle_visual_reading(job, {"width": 4, "height": 4, "regions": [region]})
    work = MapRegionWork(target, asset, digest, visual_region_id(asset, digest, 4, 4, region), row.names[0])

    save = maps.save_map_publication

    def lose_settlement(work, state, parent, packet=None):
        if state == "published":
            raise ConnectionError("fixture lost App settlement")
        save(work, state, parent, packet)

    with monkeypatch.context() as patch:
        patch.setattr(maps, "save_map_publication", lose_settlement)
        with pytest.raises(ConnectionError, match="lost App settlement"):
            maps.publish_map_label(work)
    assert read_map_publication(work)[0] == "prepared"
    published = lane.repo.get_head(space).head_revision_id
    assert published != head
    maps.publish_map_label(work)
    state, _, packet = read_map_publication(work)
    assert state == "published" and lane.repo.get_head(space).head_revision_id == published
    assert map_origin_is_current(work)
    from application_state.map_publication import MAP_SOURCE_NAMESPACE, map_evidence_links
    from apps.live_control_server.integrations.dungeonmind.native_document_support import document_support_restrictions
    from graph_memory.vnext.domain_runtime import GM_LABEL
    origin = maps.NativeTextSourceOriginV1(
        namespace=MAP_SOURCE_NAMESPACE, object_id=work.origin_id, revision_id=work.content_sha256,
    )
    restrictions = document_support_restrictions(space, [(origin, "derived text digest")])
    assert restrictions[0].labels == [GM_LABEL]
    assert map_evidence_links(target) == {packet["evidence_ref_id"]: work.region_id}
    save_graph_depiction(target, media_owner=owner, previous_asset_id=asset, authorize=lambda _: None)
    assert not map_origin_is_current(work)
    assert map_evidence_links(target) == {}
    assert document_support_restrictions(space, [(origin, "derived text digest")]) == (False,)
    assert read_map_publication(work)[0] == "published"


@pytest.mark.parametrize("malformed", [False, True])
def test_new_manual_preparation_declines_exact_automatic_markdown_run(lane, malformed):
    from uuid import UUID

    from apps.live_control_server.services import build_worldbuilding_launch

    request = {"request_id": "0b2d9ff5-557a-4787-bac7-6b5ba802a2c2"}
    automatic_id = build_worldbuilding_launch._identity(UUID(request["request_id"]), automatic=True)
    lane.run.run_id = automatic_id
    lane.run.lineage["build_launch"] = {
        "schema": build_worldbuilding_launch._SCHEMA,
        "request": request,
        "request_sha256": build_worldbuilding_launch._request_digest(request),
    }
    if malformed:
        lane.run.lineage["build_launch"] = None
    before = lane.repo.get_head(SPACE_ID)
    denied = lane.post(lane.body | {"run_id": automatic_id})
    assert denied.status_code == 409, denied.text
    assert denied.json()["detail"]["code"] == "manual_prepare_requires_manual_run"
    assert lane.repo.get_head(SPACE_ID) == before


def test_first_world_preparation_declines_automatic_run_before_compile(monkeypatch):
    from apps.live_control_server.services import build_worldbuilding_launch, native_first_world_publication as first

    request = SimpleNamespace(run_id="exact-automatic-run")
    record = SimpleNamespace(run_id=request.run_id)
    monkeypatch.setattr(first, "resolve_promotable_ingest_run", lambda *_args, **_kwargs: SimpleNamespace(
        world_id="fixture-world", data=SimpleNamespace(run=record),
    ))
    monkeypatch.setattr(build_worldbuilding_launch, "build_review_authority", lambda run: "automatic")
    monkeypatch.setattr(first, "_load_worldbuilding_publication_input",
                        lambda *_args, **_kwargs: pytest.fail("Automatic run entered the retired compiler"))
    with pytest.raises(first.ExtractPromoteError, match="Automatic ingestion") as error:
        first.prepare_native_first_world(request, principal_subject="fixture-owner")
    assert error.value.code == "manual_prepare_requires_manual_run"
