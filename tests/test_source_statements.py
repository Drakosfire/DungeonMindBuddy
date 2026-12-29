"""Actual pinned Core/WK and authenticated routes, never a full-ingestion score."""

import hashlib
import os
from copy import deepcopy
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest
from dungeonmind.application.vnext import initialize_empty_knowledge_space
from dungeonmind.application.vnext.builder import NATIVE_AUDIENCE_GRAPH_SCHEMA
from dungeonmind.contracts.vnext.knowledge import PublishKnowledgeRevisionCommand
from dungeonmind.infrastructure.memory.vnext_sources import (
    InMemoryNativeSourceEvidenceRepository,
)
from fastapi import FastAPI
from fastapi.testclient import TestClient
from worldkeeper.application import contracts as wk

from apps.live_control_server.integrations.worldkeeper import (
    registry_standing_consumer as transport,
)
from apps.live_control_server.integrations.worldkeeper import (
    source_statements as mapping,
)
from apps.live_control_server.models.source_statements import (
    ConfirmStatement,
    StatementSelection,
)
from apps.live_control_server.services import source_statements as service
from apps.live_control_server.services.agent_graph_auth import NativeGraphPrincipal
from graph_memory.vnext.domain_runtime import (
    CAMPAIGN_SCOPE_AXIS,
    GM_LABEL,
    dungeonbuddy_dnd5e_custom_predicate_profile,
    dungeonbuddy_world_domain_contract,
)
from tests.test_demo_j1_native_world_source_admission import (
    _admit,
    _committed_source,
)
from tests.test_demo_j1_native_world_source_admission import (
    native as sources,
)
from tests.test_native_recap_source_admission import native_core_dsn as native_core_dsn

NOW = datetime(2026, 10, 29, tzinfo=UTC)
GM = NativeGraphPrincipal("operator", "gm", "local_operator")
BODY = "A reports that B fled; uncertain.\nAnother source-local episode.\n"


@pytest.fixture
def lane(application_state_dsn, tmp_path, monkeypatch):
    return make_lane(tmp_path, monkeypatch)


@pytest.fixture
def postgres_lane(application_state_dsn, native_core_dsn, tmp_path, monkeypatch, request):
    monkeypatch.setattr(service.native.config, "world_graph_authority_database_url", lambda: native_core_dsn)
    repo = service.native.repository()
    return make_lane(tmp_path, monkeypatch, repo=repo, **getattr(request, "param", {}))


def convert_statement_lane(lane):
    from tests.test_record_statement_write import convert_lane

    space = lane.world.world_id
    convert_lane(lane.repo.record_database, space, lane.repo.get_head(space).head_revision_id)
    return lane


@pytest.fixture
def record_lane(postgres_lane):
    return convert_statement_lane(postgres_lane)


def make_lane(tmp_path, monkeypatch, *, repo=None, narrow=False, multiple=False,
              source_classification="dungeonbuddy.source:worldbuilding", publish_last_passage=False, workspace_origin=False,
              recap_session=None, historical_page_writer=True):
    from tests.historical_saved_page import install_historical_page_writer

    if historical_page_writer:
        install_historical_page_writer(monkeypatch)
    monkeypatch.setenv("DMB_GRAPH_REVIEW_PREPARE_BINDING_KEY", "statement-tests")
    repo = repo if repo is not None else InMemoryNativeSourceEvidenceRepository()
    monkeypatch.setattr(sources, "_repository", lambda: repo)
    from apps.live_control_server.services.world_container_registry import (
        create_world_container,
    )
    world = create_world_container(name="Statement fixture " + uuid4().hex)
    world, record = _committed_source(tmp_path, markdown=BODY, world=world)
    revision = record.revision
    if recap_session is not None:
        from application_state.content import pages
        saved = pages.update_page(record.document_id, world_id=world.world_id, expected_revision=revision,
                                  recap_campaign_id=world.world_id, recap_session=recap_session)
        revision = saved.page.object_revision
    domain = dungeonbuddy_world_domain_contract()
    profile = dungeonbuddy_dnd5e_custom_predicate_profile()
    initialize_empty_knowledge_space(
        repository=repo,
        space_id=world.world_id,
        initialization_id="statement-fixture",
        created_at=NOW,
        domain_contract=domain,
        semantic_profile=profile,
    )
    if narrow or multiple:
        from dungeonmind.application.vnext import publish_native_text_source_evidence
        from dungeonmind.contracts.vnext.native_source import (
            NativeTextSourceAdmissionV1,
        )
        size = len(BODY.splitlines(keepends=True)[0].encode())
        spans = [{"client_ref": "first", "evidence_role": "support", "start_byte": 0,
                  "end_byte": size, "expected_slice_sha256": hashlib.sha256(BODY.encode()[:size]).hexdigest()}]
        if multiple:
            spans.append({"client_ref": "second", "evidence_role": "support", "start_byte": size,
                          "end_byte": len(BODY.encode()), "expected_slice_sha256": hashlib.sha256(BODY.encode()[size:]).hexdigest()})
        if publish_last_passage:
            spans[-1]['domain_metadata'] = [dict(schema_term='dungeonbuddy.domain_metadata:world_context_v1',
                payload={'context_type': 'recap_passage', 'planned': False})]
        if source_classification == 'dungeonbuddy.source:session_recap':
            from apps.live_control_server.integrations.dungeonmind.native_recap_source_admission import _recap_source_spans

            raw = BODY.encode()
            spans.append(_recap_source_spans(BODY, raw, hashlib.sha256(raw).hexdigest())[0])
        root = publish_native_text_source_evidence(
            repository=repo, domain_contract=domain, semantic_profile=profile,
            request=NativeTextSourceAdmissionV1(
                space_id=world.world_id, admission_id="source:narrow",
                expected_parent_revision_id=repo.get_head(world.world_id).head_revision_id,
                created_at=NOW, body_text=BODY,
                expected_body_sha256=hashlib.sha256(BODY.encode()).hexdigest(),
                source_classification=source_classification,
                authority="primary", visibility={"kind": "labels_any", "labels": [GM_LABEL]},
                origin=({"namespace": "dungeonbuddy.workspace-document-registry", "object_id": record.document_id,
                         "revision_id": f"registry-revision:{revision}"} if workspace_origin else
                        {"namespace": "test.document", "object_id": record.document_id, "revision_id": "1"}),
                spans=spans,
            ),
        )
        source = SimpleNamespace(admission_id=root.admission_id, evidence_ref_id=root.bindings[0].evidence_ref_id)
    else:
        source = _admit(tmp_path, record.document_id)
    meta = wk.AssertionMetadata(
        scope=(wk.ScopeBinding(CAMPAIGN_SCOPE_AXIS, "c1"),),
        visibility=wk.Visibility("labels_any", (GM_LABEL,)),
        epistemic_basis="asserted",
        claim_mode="dungeonbuddy.claim:fact",
        standing="established",
        evidence_ref_ids=(source.evidence_ref_id,),
        temporal_scope=wk.TemporalScope(kind="unknown"),
    )
    operations = tuple(
        wk.CreateObject(
            name,
            (
                wk.CreateFact(
                    name + ":name", "dnd5e:name", wk.LiteralFactValue(name), meta
                ),
            ),
        )
        for name in ("A", "B")
    )
    runtime = transport.runtime(
        repo, domain, profile, now=NOW, operation_id="fixture-endpoints"
    )
    result = runtime.commit_prepared_change(
        runtime.prepare_change(
            wk.WorldChangeIntent(world.world_id, "fixture", operations)
        ),
        confirmed_by=GM.subject,
    )
    ids = {r.client_op_id: r.durable_object_id for r in result.object_results}
    bound = {
        "managed_world_id": world.world_id,
        "native_world_id": world.world_id,
        "binding_version": 1,
    }
    monkeypatch.setattr(service.native, "repository", lambda *, verification_cache=None: repo)
    monkeypatch.setattr(service.native, "binding", lambda _: bound.copy())
    clause = BODY.splitlines(keepends=True)[0].encode()
    selection = StatementSelection(
        managed_world_id=world.world_id,
        campaign_id="c1",
        expected_parent_revision_id=result.child_revision_id,
        source_admission_id=source.admission_id,
        evidence_ref_id=source.evidence_ref_id,
        source_sha256=hashlib.sha256(BODY.encode()).hexdigest(),
        start_byte=0,
        end_byte=len(clause),
        clause_sha256=hashlib.sha256(clause).hexdigest(),
        meaning="B fled",
        mode="reported",
        reporter=ids["A"],
        referents=[ids["B"]],
        uncertainty=["uncertain"],
        qualifications={"source_local": "report only"},
        episode="episode-1",
        source_order=[],
    )
    return SimpleNamespace(
        repo=repo, world=world, selection=selection, ids=ids, meta=meta
    )


def historical_statement(lane, *, committed):
    """Create archived fixture data without an application writer."""
    request, repo = lane.selection, lane.repo
    space, revision = lane.world.world_id, request.expected_parent_revision_id
    _, access, domain, profile = service._context(repo, space, revision, request.campaign_id)
    payload = service._payload(request, repo, space, access)
    operation = service.mapping.publication_id(payload["clause"])
    now = datetime.now(UTC)
    runtime = service.transport.runtime(repo, domain, profile, now=now, operation_id=operation)
    plan = runtime.prepare_change(service.mapping.intent(
        space, payload, request.evidence_ref_id,
        audience_schema=access.parsed.graph_schema == NATIVE_AUDIENCE_GRAPH_SCHEMA,
    ))
    parent = repo.get_revision(space, revision)
    assert parent is not None

    def authority(ref, name):
        return {
            "authority_id": getattr(ref, f"{name}_id"),
            "revision": getattr(ref, f"{name}_revision"),
            "descriptor_sha256": ref.descriptor_sha256,
        }

    context = {
        "space_id": space,
        "revision_id": revision,
        "graph_sha256": parent.graph_payload_sha256,
        "domain_ref": authority(parent.revision.domain_contract_ref, "domain"),
        "profile_ref": authority(parent.revision.semantic_profile_ref, "profile"),
    }
    service.transport.verify_prepared_parent(plan, context)
    encoded = service.transport.encode_prepared(plan)
    envelope = {
        "schema": service.PURPOSE, "purpose": service.PURPOSE, "principal": GM.subject,
        "binding": service.native.binding(request.managed_world_id), "payload": payload,
        "parent_context": context, "prepared_digest": service.transport.digest(encoded),
        "expires_at": (now + timedelta(hours=1)).isoformat(),
    }
    packet = ConfirmStatement(
        envelope=envelope, prepared=encoded, token=service.sign_publication_intent(envelope),
    )
    if not committed:
        return packet, None
    receipt = runtime.commit_prepared_change(plan, confirmed_by=GM.subject)
    assert receipt.verification.exact_child_read_back
    saved = service._recover(repo, space, payload)
    assert saved is not None
    return packet, {"status": "committed", "recovered": False, "result": saved}


def packet(lane):
    staged = service.prepare(lane.selection, GM)
    return ConfirmStatement(**{k: staged[k] for k in ("envelope", "prepared", "token")})


def commit(lane):
    """Seed historical data for the read and provenance tests."""
    return historical_statement(lane, committed=True)


def _commit_record(lane):
    prepared = packet(lane)
    return prepared, service.confirm(prepared, GM)


def _advance_record(lane):
    from dungeonmind.contracts.vnext.native_source import NativeTextSourceAdmissionV1
    from dungeonmind.infrastructure.postgres.record_source import RecordSourceCommand

    space = lane.world.world_id
    key = str(uuid4())
    digest = hashlib.sha256(BODY.encode()).hexdigest()
    request = NativeTextSourceAdmissionV1(
        space_id=space, admission_id=f"source:statement-{key}",
        expected_parent_revision_id=lane.repo.get_head(space).head_revision_id,
        created_at=NOW, body_text=BODY, expected_body_sha256=digest,
        source_classification="test:authored_text", authority="primary",
        visibility={"kind": "public"},
        origin={"namespace": "test.document", "object_id": key, "revision_id": "1"},
        spans=[{"client_ref": "body", "evidence_role": "support", "start_byte": 0,
                "end_byte": len(BODY.encode()), "expected_slice_sha256": digest}],
    )
    writer = RecordSourceCommand(
        request, dungeonbuddy_world_domain_contract(), dungeonbuddy_dnd5e_custom_predicate_profile(),
        lambda *_: True,
    )
    db = lane.repo.record_database
    writer.dispatch(db, writer.prepare(db))
    return lane.repo.get_head(space).head_revision_id


def advance(lane):
    head = lane.repo.get_head(lane.world.world_id)
    old = lane.repo.get_revision(lane.world.world_id, head.head_revision_id)
    return lane.repo.publish_revision(
        PublishKnowledgeRevisionCommand(
            space_id=lane.world.world_id,
            parent_revision_id=head.head_revision_id,
            expected_parent_revision_id=head.head_revision_id,
            operation_ids=[str(uuid4())],
            graph_schema=old.revision.graph_schema,
            graph_payload=old.graph_payload,
            domain_contract_ref=old.revision.domain_contract_ref,
            semantic_profile_ref=old.revision.semantic_profile_ref,
            created_at=NOW,
        )
    )


def read(lane, revision, principal=GM, campaign="c1"):
    return service.read_subject(
        managed_world_id=lane.world.world_id,
        campaign_id=campaign,
        revision_id=revision,
        entity_id=lane.ids["B"],
        principal=principal,
    )


def test_atomic_publish_discovery_and_no_event_fact(record_lane):
    lane = record_lane
    prepared, result = _commit_record(lane)
    output = read(lane, result["result"]["receipt"]["published_revision_id"])
    assert output["status"] == "complete" and len(output["statements"]) == 1
    bundle = output["statements"][0]
    assert bundle["payload"] == prepared.envelope["payload"]
    assert bundle["payload"]["embedded_content_factive"] is False
    assert len(bundle["assertion_ids"]) == 3
    assert service.confirm(prepared, GM)["result"] == result["result"]
    # Read begins from B; no pre-known statement ID is supplied.
    assert bundle["statement_id"] != lane.ids["B"]
    for principal, campaign in ((replace(GM, role="player"), "c1"), (GM, "c2")):
        hidden = read(lane, output["revision_id"], principal, campaign)
        assert hidden["status"] == "no_visible_statements" and not hidden["statements"]
        assert hidden["universal_absence_claimed"] is False


@pytest.mark.parametrize(
    "field",
    ["meaning", "episode", "reporter", "referents", "uncertainty", "qualifications"],
)
def test_same_clause_changed_meaning_conflicts_not_duplicate(record_lane, field):
    lane = record_lane
    _commit_record(lane)
    _advance_record(lane)
    head = lane.repo.get_head(lane.world.world_id)
    changes = {
        "meaning": "B attacked A",
        "episode": "episode-2",
        "reporter": lane.ids["B"],
        "referents": [lane.ids["A"]],
        "uncertainty": [],
        "qualifications": {"different": "meaning"},
    }
    request = lane.selection.model_copy(
        update={
            field: changes[field],
            "expected_parent_revision_id": head.head_revision_id,
        }
    )
    with pytest.raises(service.StatementError, match="different reviewed meaning") as e:
        service.prepare(request, GM)
    assert e.value.code == "statement_semantic_conflict"
    assert lane.repo.get_head(lane.world.world_id) == head


def test_recover_after_descendant_before_current_head_and_actor_is_not_identity(
    record_lane, monkeypatch,
):
    lane = record_lane
    prepared, result = _commit_record(lane)
    _advance_record(lane)
    head = lane.repo.get_head(lane.world.world_id)
    monkeypatch.setattr(
        service,
        "_head_matches",
        lambda *_: pytest.fail("recovery consulted current head"),
    )
    assert service.confirm(prepared, GM)["result"] == result["result"]
    other = service.prepare(lane.selection, replace(GM, subject="another-gm"))
    assert other["recovered"] and other["result"] == result["result"]
    with pytest.raises(service.StatementError, match="authentication"):
        service.confirm(prepared, replace(GM, subject="another-gm"))
    assert lane.repo.get_head(lane.world.world_id) == head


@pytest.mark.parametrize(
    "changes",
    [
        {"source_sha256": "0" * 64},
        {"clause_sha256": "0" * 64},
        {"end_byte": 9999},
        {"referents": ["ent:missing"]},
        {"evidence_ref_id": "ev:missing"},
    ],
)
def test_invalid_source_or_endpoint_never_publishes(record_lane, changes):
    lane = record_lane
    head = lane.repo.get_head(lane.world.world_id)
    with pytest.raises(service.StatementError):
        service.prepare(lane.selection.model_copy(update=changes), GM)
    assert lane.repo.get_head(lane.world.world_id) == head


@pytest.mark.parametrize(
    "bad",
    ["missing_summary", "malformed_summary", "hidden_reporter", "partial_native_read"],
)
def test_incomplete_discovered_bundle_is_partial_not_flattened(lane, monkeypatch, bad):
    _, result = commit(lane)
    original = service.EntityReadService.get_complete_entity
    statement_id = result["result"]["bundle"]["statement_id"]

    def incomplete(self, context, entity_id):
        value = original(self, context, entity_id)
        if entity_id == statement_id:
            assertions = value.assertions
            if bad == "missing_summary":
                assertions = tuple(
                    a for a in assertions if a.predicate != "dnd5e:summary"
                )
            if bad == "hidden_reporter":
                assertions = tuple(
                    a for a in assertions if a.predicate != mapping.REPORTED_BY
                )
            if bad == "malformed_summary":
                assertions = tuple(
                    replace(a, value=replace(a.value, value="{}"))
                    if a.predicate == "dnd5e:summary"
                    else a
                    for a in assertions
                )
            value = replace(value, assertions=assertions)
            if bad == "partial_native_read":
                value = replace(value, completeness=SimpleNamespace(status="partial"))
        return value

    monkeypatch.setattr(service.EntityReadService, "get_complete_entity", incomplete)
    output = read(lane, result["result"]["receipt"]["published_revision_id"])
    assert output["status"] == "partial" and not output["statements"]
    assert output["gap_codes"] == ["statement_bundle_unavailable"]


def test_authenticated_routes_and_strict_selection(record_lane):
    lane = record_lane
    from apps.live_control_server.routes.source_statements import router, source_statement_subject_principal
    from apps.live_control_server.services.agent_graph_auth import (
        authenticate_native_graph_principal,
        native_graph_gm_dependency,
    )

    app = FastAPI()
    app.include_router(router)
    from apps.live_control_server.services.hosted_native_graph_access import native_graph_explorer_dependency
    app.dependency_overrides[native_graph_explorer_dependency] = lambda: GM
    app.dependency_overrides[native_graph_gm_dependency] = lambda: GM
    app.dependency_overrides[authenticate_native_graph_principal] = lambda: GM
    app.dependency_overrides[source_statement_subject_principal] = lambda: GM
    with TestClient(app) as client:
        bad = lane.selection.model_dump()
        bad["embedded_content_factive"] = True
        assert (
            client.post("/api/live/source-statements/prepare", json=bad).status_code
            == 422
        )
        staged = client.post(
            "/api/live/source-statements/prepare", json=lane.selection.model_dump()
        )
        assert staged.status_code == 200, staged.text
        body = {k: staged.json()[k] for k in ("envelope", "prepared", "token")}
        delivered = client.post("/api/live/source-statements/confirm", json=body)
        assert delivered.status_code == 200, delivered.text
        revision = delivered.json()["result"]["receipt"]["published_revision_id"]
        response = client.get(
            f"/api/live/source-statements/{lane.world.world_id}/subjects/{lane.ids['B']}",
            params={"campaign_id": "c1", "revision_id": revision},
        )
        assert response.status_code == 200 and response.json()["status"] == "complete"


def test_concurrent_preparations_share_original_publication(record_lane):
    lane = record_lane
    first = packet(lane)
    second = packet(lane)
    one = service.confirm(first, GM)
    two = service.confirm(second, GM)
    assert one["result"] == two["result"] and two["recovered"]


def test_actual_native_missing_payload_is_partial(lane):
    # Actual native read: a new visible about edge points to an entity whose
    # summary was not published. Native read completeness must not become
    # qualified bundle completeness.
    domain = dungeonbuddy_world_domain_contract()
    profile = dungeonbuddy_dnd5e_custom_predicate_profile()
    runtime = transport.runtime(
        lane.repo, domain, profile, now=NOW, operation_id="incomplete-native-bundle"
    )
    change = wk.WorldChangeIntent(
        lane.world.world_id,
        "independent-fixture",
        (
            wk.CreateObject("incomplete", ()),
            wk.CreateRelationship(
                "index",
                wk.ResultOf("incomplete"),
                mapping.ABOUT,
                wk.DurableObjectRef(lane.ids["B"]),
                lane.meta,
            ),
        ),
    )
    result = runtime.commit_prepared_change(
        runtime.prepare_change(change), confirmed_by=GM.subject
    )
    output = read(lane, result.child_revision_id)
    assert output["status"] == "partial" and output["statements"] == []
    assert output["universal_absence_claimed"] is False


def test_tampered_prepared_packet_or_player_cannot_publish(record_lane):
    lane = record_lane
    prepared = packet(lane)
    head = lane.repo.get_head(lane.world.world_id)
    tampered = deepcopy(prepared.prepared)
    tampered["parent"]["admission_sha256"] = "0" * 64
    with pytest.raises(service.StatementError):
        service.confirm(prepared.model_copy(update={"prepared": tampered}), GM)
    from fastapi import HTTPException

    with pytest.raises(HTTPException):
        service.prepare(lane.selection, replace(GM, role="player"))
    assert lane.repo.get_head(lane.world.world_id) == head


def test_reviewed_source_byte_order_preserved_without_fictional_chronology(record_lane, monkeypatch):
    lane = record_lane
    first = BODY.splitlines(keepends=True)[0].encode()
    second = BODY.encode()[len(first) :]
    order = {
        "before_start": 0,
        "before_end": len(first),
        "before_sha256": hashlib.sha256(first).hexdigest(),
        "after_start": len(first),
        "after_end": len(BODY.encode()),
        "after_sha256": hashlib.sha256(second).hexdigest(),
    }
    request = StatementSelection.model_validate(
        {**lane.selection.model_dump(), "source_order": [order]}
    )
    open_text = service.open_admitted_native_text
    reads = []

    def count(access, key):
        reads.append(key)
        return open_text(access, key)

    monkeypatch.setattr(service, "open_admitted_native_text", count)
    staged = service.prepare(request, GM)
    assert reads == [request.evidence_ref_id]
    result = service.confirm(
        ConfirmStatement(**{k: staged[k] for k in ("envelope", "prepared", "token")}),
        GM,
    )
    assert result["result"]["bundle"]["payload"]["source_order"] == [order]
    assert result["result"]["bundle"]["payload"]["embedded_content_factive"] is False

    reads.clear()
    observed = read(lane, result["result"]["receipt"]["published_revision_id"])
    assert observed["status"] == "complete"
    assert [bundle["payload"]["source_order"] for bundle in observed["statements"]] == [[order]]
    assert reads == [request.evidence_ref_id]
    for changed in (
        {
            **order,
            "before_start": len(first),
            "before_end": len(BODY.encode()),
            "after_start": 0,
            "after_end": len(first),
        },
    ):
        with pytest.raises(ValueError):
            StatementSelection.model_validate(
                {**request.model_dump(), "source_order": [changed]}
            )
    with pytest.raises(ValueError):
        StatementSelection.model_validate(
            {**request.model_dump(), "source_order": [order, order]}
        )
    with pytest.raises(ValueError):
        service.prepare(
            StatementSelection.model_validate(
                {
                    **request.model_dump(),
                    "source_order": [{**order, "after_sha256": "0" * 64}],
                }
            ),
            GM,
        )


@pytest.mark.parametrize("hidden_component", ["summary", "reporter"])
def test_actual_cross_scope_dependency_is_partial(lane, hidden_component):
    _, access, domain, profile = service._context(
        lane.repo, lane.world.world_id, lane.selection.expected_parent_revision_id, "c1"
    )
    payload = service._payload(lane.selection, lane.repo, lane.world.world_id, access)
    change = mapping.intent(
        lane.world.world_id, payload, lane.selection.evidence_ref_id, audience_schema=False
    )
    operations = list(change.operations)
    c2 = replace(lane.meta, scope=(wk.ScopeBinding(CAMPAIGN_SCOPE_AXIS, "c2"),))
    if hidden_component == "summary":
        operations[0] = replace(
            operations[0], facts=(replace(operations[0].facts[0], metadata=c2),)
        )
    else:
        operations[-1] = replace(operations[-1], metadata=c2)
    runtime = transport.runtime(
        lane.repo,
        domain,
        profile,
        now=NOW,
        operation_id="mixed-scope-" + hidden_component,
    )
    result = runtime.commit_prepared_change(
        runtime.prepare_change(replace(change, operations=tuple(operations))),
        confirmed_by=GM.subject,
    )
    output = read(lane, result.child_revision_id)
    assert output["status"] == "partial" and output["statements"] == []


@pytest.fixture
def extension_lane(application_state_dsn, tmp_path, monkeypatch, request):
    repo = None
    if getattr(request, "param", "memory") == "postgres":
        from urllib.parse import urlsplit

        from dungeonmind.infrastructure.postgres import (
            PostgresDatabase,
            PostgresNativeSourceEvidenceRepository,
        )
        dsn = os.environ.get("DMB_NATIVE_SOURCE_EXTENSION_TEST_DATABASE_URL")
        if not dsn:
            pytest.skip("requires an owned disposable migrated native PostgreSQL database")
        assert urlsplit(dsn).path.removeprefix("/").startswith("test_native_extension_")
        repo = PostgresNativeSourceEvidenceRepository(PostgresDatabase(dsn))
    return make_lane(tmp_path, monkeypatch, repo=repo, narrow=True)


def extension_request(lane):
    from apps.live_control_server.models.source_statements import ExtendSourceEvidence

    root = lane.repo.get_native_source_admission_receipt(lane.world.world_id, lane.selection.source_admission_id)
    start = len(BODY.splitlines(keepends=True)[0].encode())
    return ExtendSourceEvidence(
        managed_world_id=lane.world.world_id, extension_id="extension:second-clause",
        original_admission_id=root.admission_id,
        source_artifact_id=root.source_artifact_id, source_revision_id=root.source_revision_id,
        expected_body_sha256=lane.selection.source_sha256,
        expected_parent_revision_id=lane.repo.get_head(lane.world.world_id).head_revision_id,
        expected_source_authority_epoch=lane.repo.open_native_source_view(lane.world.world_id).epoch,
        created_at=NOW.isoformat(),
        spans=[{"client_ref": "second", "evidence_role": "support", "start_byte": start,
                "end_byte": len(BODY.encode()),
                "expected_slice_sha256": hashlib.sha256(BODY.encode()[start:]).hexdigest()}],
    )


def extension_selection(lane, receipt):
    from apps.live_control_server.models.source_statements import StatementSelection

    start = len(BODY.splitlines(keepends=True)[0].encode())
    data = lane.selection.model_dump()
    data.update(source_admission_id=None, source_evidence_extension_id=receipt["extension_id"],
                evidence_ref_id=receipt["bindings"][0]["evidence_ref_id"],
                expected_parent_revision_id=receipt["publication_receipt"]["published_revision_id"],
                start_byte=start, end_byte=len(BODY.encode()),
                clause_sha256=hashlib.sha256(BODY.encode()[start:]).hexdigest(),
                meaning="Another source-local episode", mode="narrator", reporter=None,
                episode="episode-2", uncertainty=[], qualifications={"source_local": "only the second clause"})
    return StatementSelection(**data)


@pytest.mark.parametrize("change", ["both", "neither", "unknown"])
def test_explicit_proof_choice_is_closed(lane, change):
    from pydantic import ValidationError

    data = lane.selection.model_dump(exclude_none=True)
    if change == "both":
        data["source_evidence_extension_id"] = "extension:wrong"
    elif change == "neither":
        del data["source_admission_id"]
    else:
        data["source_proof_alias"] = "anything"
    with pytest.raises(ValidationError):
        StatementSelection(**data)


@pytest.mark.parametrize("change", ["root", "publication", "membership", "source", "origin", "body", "outside", "slice", "original-id-alias"])
def test_extension_proof_tamper_refuses_before_publication(extension_lane, monkeypatch, change):
    lane = extension_lane
    request = extension_request(lane)
    receipt = service.extend_source_evidence(request, GM)["receipt"]
    lane.selection = extension_selection(lane, receipt)
    head = lane.repo.get_head(lane.world.world_id)
    if change in {"root", "publication", "membership", "source", "origin"}:
        original = lane.repo.get_native_source_evidence_extension_receipt
        def tampered(*args):
            value = original(*args)
            if value is None:
                return value
            update = {
                "root": {"original_admission_sha256": "0" * 64},
                "publication": {"publication_receipt": value.publication_receipt.model_copy(update={"publication_id": "wrong"})},
                "membership": {"bindings": []},
                "source": {"source_revision_id": "wrong"},
                "origin": {"origin": None},
            }[change]
            return value.model_copy(update=update)
        monkeypatch.setattr(lane.repo, "get_native_source_evidence_extension_receipt", tampered)
    else:
        changes = {
            "body": {"source_sha256": "0" * 64},
            "outside": {"start_byte": 0},
            "slice": {"clause_sha256": "0" * 64},
            "original-id-alias": {"source_admission_id": request.extension_id, "source_evidence_extension_id": None},
        }[change]
        lane.selection = lane.selection.model_copy(update=changes)
    with pytest.raises(service.StatementError):
        _, access, _, _ = service._context(
            lane.repo, lane.world.world_id, lane.selection.expected_parent_revision_id, lane.selection.campaign_id,
        )
        service._payload(lane.selection, lane.repo, lane.world.world_id, access)
    assert lane.repo.get_head(lane.world.world_id) == head


def extension_client(principal=GM):
    from apps.live_control_server.routes.source_statements import router, source_statement_subject_principal
    from apps.live_control_server.services.agent_graph_auth import (
        authenticate_native_graph_principal,
    )
    app = FastAPI()
    app.include_router(router)
    if principal is not None:
        app.dependency_overrides[authenticate_native_graph_principal] = lambda: principal
        from apps.live_control_server.services.hosted_native_graph_access import native_graph_explorer_dependency
        app.dependency_overrides[native_graph_explorer_dependency] = lambda: principal
        app.dependency_overrides[source_statement_subject_principal] = lambda: principal
    return TestClient(app, client=("127.0.0.1", 50000))


@pytest.mark.parametrize("role", ["anonymous", "player", "wrong-world"])
def test_http_extension_authority_refusal_before_core_io(extension_lane, monkeypatch, role):
    from fastapi import HTTPException
    lane = extension_lane
    request = extension_request(lane)
    monkeypatch.setenv("DMB_AUTH_MODE", "local_operator")
    monkeypatch.setenv("DMB_DEPLOYMENT_ENVIRONMENT", "local")
    monkeypatch.setenv("DMB_AGENT_GRAPH_AUTH_MODE", "local_operator")
    monkeypatch.setenv("DMB_AGENT_GRAPH_AUTH_ENVIRONMENT", "local")
    monkeypatch.setenv("DMB_AGENT_GRAPH_LOCAL_OPERATOR_TOKEN", "x" * 40)
    monkeypatch.setattr(service.native, "repository", lambda: pytest.fail("unauthorized Core I/O"))
    if role == "wrong-world":
        def refused(_):
            raise HTTPException(404, "managed World has no native binding")
        monkeypatch.setattr(service.native, "binding", refused)
    principal = None if role == "anonymous" else replace(GM, role="player") if role == "player" else GM
    with extension_client(principal) as client:
        response = client.post("/api/live/source-statements/extend-evidence", json=request.model_dump())
        assert response.status_code == {"anonymous": 401, "player": 403, "wrong-world": 404}[role]


def test_http_extension_unknown_outcome_preserves_exact_recovery_key(extension_lane, monkeypatch):
    from dungeonmind.application.vnext.errors import (
        KnowledgePublicationOutcomeUnknownError,
    )
    lane = extension_lane
    request = extension_request(lane)
    publish = service.publish_native_source_evidence_extension
    def lost(**kwargs):
        result = publish(**kwargs)
        raise KnowledgePublicationOutcomeUnknownError(
            space_id=result.space_id, publication_id=result.extension_id,
            expected_published_revision_id=result.publication_receipt.published_revision_id,
            reason="synthetic lost acknowledgement",
        )
    monkeypatch.setattr(service, "publish_native_source_evidence_extension", lost)
    with extension_client() as client:
        failed = client.post("/api/live/source-statements/extend-evidence", json=request.model_dump())
        assert failed.status_code == 409
        assert failed.json()["detail"]["retry_original_packet"] is True
        assert failed.json()["detail"]["recovery"]["action"] == "retry_exact_request"
        assert failed.json()["detail"]["recovery"]["publication_id"] == request.extension_id
        monkeypatch.setattr(service, "publish_native_source_evidence_extension", publish)
        recovered = client.post("/api/live/source-statements/extend-evidence", json=request.model_dump())
        assert recovered.status_code == 200
        assert recovered.json()["receipt"]["extension_id"] == request.extension_id


@pytest.mark.parametrize("change", ["both", "neither", "body", "authority"])
def test_http_closed_requests_refuse_before_repository(extension_lane, monkeypatch, change):
    lane = extension_lane
    if change in {"both", "neither"}:
        body = lane.selection.model_dump(exclude_none=True)
        if change == "both":
            body["source_evidence_extension_id"] = "extension:wrong"
        else:
            del body["source_admission_id"]
        url = "/api/live/source-statements/prepare"
    else:
        body = extension_request(lane).model_dump()
        body["body_text" if change == "body" else "authority"] = "untrusted"
        url = "/api/live/source-statements/extend-evidence"
    monkeypatch.setattr(service.native, "repository", lambda: pytest.fail("invalid request reached Core"))
    with extension_client() as client:
        assert client.post(url, json=body).status_code == 422


def test_extension_selected_clause_must_not_split_utf8(tmp_path, monkeypatch):
    import sys
    monkeypatch.setattr(sys.modules[__name__], "BODY", "A reports that B fled; uncertain.\nÉpisode local.\n")
    lane = make_lane(tmp_path, monkeypatch, narrow=True)
    request = extension_request(lane)
    receipt = service.extend_source_evidence(request, GM)["receipt"]
    selection = extension_selection(lane, receipt)
    selection = selection.model_copy(update={"end_byte": selection.start_byte + 1})
    head = lane.repo.get_head(lane.world.world_id)
    with pytest.raises(service.StatementError, match="splits UTF8"):
        _, access, _, _ = service._context(
            lane.repo, lane.world.world_id, selection.expected_parent_revision_id, selection.campaign_id,
        )
        service._payload(selection, lane.repo, lane.world.world_id, access)
    assert lane.repo.get_head(lane.world.world_id) == head


@pytest.mark.parametrize("postgres_lane", [{"narrow": True}], indirect=True)
def test_original_signed_statement_recovers_unchanged_after_extension(record_lane):
    lane = record_lane
    prepared, result = _commit_record(lane)
    original_payload = deepcopy(prepared.envelope["payload"])
    service.extend_source_evidence(extension_request(lane), GM, accept_record=True)
    head = lane.repo.get_head(lane.world.world_id)
    assert service.confirm(prepared, GM)["result"] == result["result"]
    assert service.prepare(lane.selection, GM)["result"] == result["result"]
    assert prepared.envelope["payload"] == original_payload
    assert lane.repo.get_head(lane.world.world_id) == head

pytestmark = pytest.mark.usefixtures("application_state_dsn")


@pytest.mark.parametrize('fault', ['missing-field', 'wrong-tag', 'foreign-codec', 'primitive-operation'])
def test_current_prepared_transport_keeps_closed_types(lane, fault):
    archived, _ = historical_statement(lane, committed=False)
    value = deepcopy(archived.prepared)
    if fault == 'missing-field':
        value['value']['fields'].pop('_domain_contract_json')
    elif fault == 'wrong-tag':
        value['value']['fields']['prepared_operations']['items'][0]['type'] = 'CreateRelationship'
    elif fault == 'foreign-codec':
        value['schema'] = 'unrecognized-prepared-codec'
    else:
        value['value']['fields']['prepared_operations']['items'][0] = 'not-an-operation'
    with pytest.raises(ValueError):
        transport.decode_prepared(value)


@pytest.mark.parametrize("migrated", [False, True])
def test_report_publication_reopens_with_attribution_on_both_schemas(migrated, monkeypatch):
    from dungeonmind.application.vnext import publish_native_text_source_evidence
    from dungeonmind.application.vnext.audience_migration import publish_audience_graph_migration
    from dungeonmind.contracts.vnext.native_source import NativeTextSourceAdmissionV1

    from graph_memory.vnext.domain_runtime import PLAYER_LABEL
    from tests import test_governed_native_source_publication_adoption as fixture

    case = fixture.setup()
    text = "Witness reports the bridge is closed."
    sha = hashlib.sha256(text.encode()).hexdigest()
    root = publish_native_text_source_evidence(
        repository=case.repo, domain_contract=case.domain, semantic_profile=case.profile,
        request=NativeTextSourceAdmissionV1(
            space_id=case.space, admission_id="report:test",
            expected_parent_revision_id=case.repo.get_head(case.space).head_revision_id,
            created_at=fixture.NOW, body_text=text, expected_body_sha256=sha,
            source_classification="dungeonbuddy.source:worldbuilding", authority="primary",
            visibility={"kind": "labels_any", "labels": [GM_LABEL]},
            origin={"namespace": "test.document", "object_id": "report", "revision_id": "1"},
            spans=[{"client_ref": "whole", "evidence_role": "support", "start_byte": 0,
                    "end_byte": len(text), "expected_slice_sha256": sha}],
        ),
    )
    evidence = root.bindings[0].evidence_ref_id
    metadata = wk.AssertionMetadata(
        scope=(wk.ScopeBinding(CAMPAIGN_SCOPE_AXIS, "c1"),),
        visibility=wk.Visibility("labels_any", (GM_LABEL,)), epistemic_basis="asserted",
        claim_mode="dungeonbuddy.claim:fact", standing="established",
        evidence_ref_ids=(evidence,), temporal_scope=wk.TemporalScope(kind="unknown"),
    )
    runtime = transport.runtime(case.repo, case.domain, case.profile, now=fixture.NOW, operation_id="reporter")
    change = wk.WorldChangeIntent(case.space, "test:reporter", (
        wk.CreateObject("reporter", (wk.CreateFact(
            "name", "dnd5e:name", wk.LiteralFactValue("Witness"), metadata,
        ),)),
    ))
    result = runtime.commit_prepared_change(runtime.prepare_change(change), GM.subject)
    reporter = result.object_results[0].durable_object_id
    if migrated:
        publish_audience_graph_migration(
            case.repo, space_id=case.space, expected_parent_revision_id=result.child_revision_id,
            domain_contract=case.domain, publication_id="report-migration",
            created_at=fixture.NOW, gm_label=GM_LABEL, player_label=PLAYER_LABEL,
        )
    monkeypatch.setenv("DMB_GRAPH_REVIEW_PREPARE_BINDING_KEY", "statement-tests")
    monkeypatch.setattr(service.native, "repository", lambda: case.repo)
    monkeypatch.setattr(service.native, "binding", lambda _: {
        "native_world_id": case.space, "managed_world_id": "test-world", "binding_version": 1,
    })
    selection = StatementSelection(
        managed_world_id="test-world", campaign_id="c1",
        expected_parent_revision_id=case.repo.get_head(case.space).head_revision_id,
        source_admission_id=root.admission_id, evidence_ref_id=evidence, source_sha256=sha,
        start_byte=0, end_byte=len(text), clause_sha256=sha, meaning="The bridge is closed",
        mode="reported", reporter=reporter, referents=[reporter], uncertainty=["uncertain"],
        qualifications={"source_local": "report only"}, episode="episode-1", source_order=[],
    )
    archived = SimpleNamespace(selection=selection, repo=case.repo, world=SimpleNamespace(world_id=case.space))
    staged, committed = historical_statement(archived, committed=True)
    assert staged.prepared["schema"] == (transport.AUDIENCE_CODEC if migrated else transport.CODEC)
    reopened = service._bundle(
        case.repo, case.space, case.repo.get_head(case.space).head_revision_id, "c1",
        committed["result"]["bundle"]["statement_id"],
    )
    assert reopened["payload"]["quote"] == text
    assert reopened["payload"]["reporter"] == reporter
    assert reopened["payload"]["uncertainty"] == ["uncertain"]
    assert reopened["payload"]["embedded_content_factive"] is False
    assert service._recover(case.repo, case.space, staged.envelope["payload"]) == committed["result"]
