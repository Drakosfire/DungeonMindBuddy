"""Durable Build Worldbuilding launches through document and run owners."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Lock
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from tests.test_build_recap_source import source  # noqa: F401
from apps.live_control_server.main import create_app
from apps.live_control_server.models.build_worldbuilding_launch import BuildWorldbuildingLaunchRequest
from apps.live_control_server.services import build_worldbuilding_launch as service
from apps.live_control_server.services.graph_run_registry import GraphRunRegistryError

pytestmark = pytest.mark.usefixtures('application_state_dsn')

@pytest.fixture
def body(source):
    record, _, _, digest = source
    return BuildWorldbuildingLaunchRequest(request_id=uuid4(), document_id=record.document_id,
        managed_world_id='managed-a', expected_revision=record.revision, expected_content_sha256=digest,
        profile_id='worldbuilding_shepherds_flock_v0', profile_version='0.1')

@pytest.mark.parametrize('profile,version', [('worldbuilding_shepherds_flock_v0','0.1'), ('worldbuilding_gazetteer_v1','1.10')])
def test_reservation_survives_lost_response_without_reexecution(tmp_path, body, monkeypatch, profile, version):
    from apps.live_control_server.services import graph_preview_runner, worldbuilding_ge_execution
    body=body.model_copy(update={'profile_id':profile,'profile_version':version})
    calls=[]
    def interrupted(**kwargs):
        reserved=kwargs['reserved_run']; calls.append(reserved.run_id)
        assert service.recover_build_worldbuilding_launch(request_id=body.request_id,document_id=body.document_id,
            managed_world_id=body.managed_world_id).run_id==reserved.run_id
        raise RuntimeError('simulated interrupted response')
    monkeypatch.setattr(graph_preview_runner,'run_worldbuilding_production_extraction',interrupted)
    monkeypatch.setattr(worldbuilding_ge_execution,'run_gazetteer_with_generation_engine',interrupted)
    with pytest.raises(RuntimeError): service.launch_build_worldbuilding(tmp_path,body)
    recovered=service.launch_build_worldbuilding(tmp_path,body)
    assert recovered.status.value=='draft' and calls==[recovered.run_id]
    for change in ({'expected_revision':body.expected_revision+1},{'profile_version':'1.10','profile_id':'worldbuilding_gazetteer_v1'} if profile!='worldbuilding_gazetteer_v1' else {'expected_content_sha256':'b'*64}, {'managed_world_id':'managed-b'}):
        with pytest.raises(GraphRunRegistryError):service.launch_build_worldbuilding(tmp_path,body.model_copy(update=change))


def test_concurrent_same_request_dispatches_once(tmp_path,body,monkeypatch):
    from apps.live_control_server.services import graph_preview_runner
    barrier=Barrier(2); original=service.create_source_artifact_from_workspace_document; calls=[]; lock=Lock()
    def capture(*args,**kwargs):
        result=original(*args,**kwargs);barrier.wait(timeout=10);return result
    def dispatch(**kwargs):
        with lock: calls.append(kwargs['reserved_run'].run_id)
        return SimpleNamespace(run=kwargs['reserved_run'])
    monkeypatch.setattr(service,'create_source_artifact_from_workspace_document',capture)
    monkeypatch.setattr(graph_preview_runner,'run_worldbuilding_production_extraction',dispatch)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(lambda _:service.launch_build_worldbuilding(tmp_path,body),range(2)))
    assert results[0].run_id==results[1].run_id and calls==[results[0].run_id]


def test_authorized_http_recovery_and_wrong_world_denial(tmp_path,body,monkeypatch):
    from apps.live_control_server.services import graph_preview_runner
    monkeypatch.setattr(graph_preview_runner,'run_worldbuilding_production_extraction',lambda **kw:SimpleNamespace(run=kw['reserved_run']))
    monkeypatch.setattr('apps.live_control_server.routes.build_extraction.repo_root',lambda:tmp_path)
    monkeypatch.setenv('DMB_DEPLOYMENT_ENVIRONMENT','local');monkeypatch.setenv('DMB_AUTH_MODE','local_operator')
    monkeypatch.setenv('DMB_AGENT_GRAPH_AUTH_MODE','local_operator');monkeypatch.setenv('DMB_AGENT_GRAPH_AUTH_ENVIRONMENT','local')
    monkeypatch.setenv('DMB_AGENT_GRAPH_LOCAL_OPERATOR_TOKEN','test-build-recap-local-operator-token')
    with TestClient(create_app(),client=('127.0.0.1',50000),headers={'Authorization':'Bearer test-build-recap-local-operator-token'}) as client:
        base='/api/live/graph-preview/build-worldbuilding-launches'
        first=client.post(base,json=body.model_dump(mode='json'));assert first.status_code==200,first.text
        params={'document_id':str(body.document_id),'managed_world_id':body.managed_world_id}
        recovered=client.get(f'{base}/{body.request_id}',params=params)
        assert recovered.status_code==200 and recovered.json()==first.json()
        assert client.get(f'{base}/{body.request_id}',params={**params,'managed_world_id':'managed-b'}).status_code==409
        assert client.get(f'{base}/{body.request_id}?document_id={body.document_id}&managed_world_id=managed-a&managed_world_id=managed-b').status_code==400


def test_reserved_run_enters_real_controller_without_leaking_binding_to_model(tmp_path,body,monkeypatch):
    from apps.live_control_server.services import graph_preview_runner as wrapper
    from tests.test_graph_preview_runner import FixtureClient, _first_paragraph_span_id
    real=wrapper.run_worldbuilding_production_extraction
    seen=[]
    prompts=[]
    class Capture(FixtureClient):
        def run_pass(self,pass_name,**kwargs):
            serialized=kwargs['instructions']+'\n'+kwargs['user_content']
            prompts.append(serialized)
            seen.append(pass_name)
            return super().run_pass(pass_name,**kwargs)
    def execute(**kwargs):
        source=wrapper._normalized_from_registered(tmp_path,kwargs['source_artifact_id'])
        kwargs['category_client']=Capture(span_ref=_first_paragraph_span_id(source))
        return real(**kwargs)
    monkeypatch.setattr(wrapper,'run_worldbuilding_production_extraction',execute)
    first=service.launch_build_worldbuilding(tmp_path,body)
    assert seen and first.status.value=='failed'
    assert 'unknown source evidence handle' in first.diagnostics.errors
    for forbidden in (str(body.request_id),str(body.document_id),body.managed_world_id,body.expected_content_sha256):
        assert all(forbidden not in prompt for prompt in prompts)
    assert first.lineage['build_launch']['request']==body.model_dump(mode='json')
    assert service.launch_build_worldbuilding(tmp_path,body).run_id==first.run_id


def test_automatic_reader_recovers_interrupted_attempt_without_duplicate_allocation(tmp_path, source, monkeypatch):
    from application_state.ingest.document_work import pending_document_work
    from application_state.unit_of_work import unit_of_work
    from apps.live_control_server.services import automatic_markdown_reader as reader
    from graph_memory.ingestion.extraction_run import ExtractionRunStatus as Status

    record, _, _, _ = source
    with unit_of_work() as conn:
        conn.execute(
            "UPDATE ingest.document_revision_work SET markdown_import = true WHERE source_id = %s",
            (record.document_id,),
        )
    work, = pending_document_work(markdown_import_only=True)
    assert reader.current_markdown_reader_status(work.world_id, work.source_id)["state"] == "pending"
    manual, _ = service.reserve_build_worldbuilding(
        tmp_path, BuildWorldbuildingLaunchRequest(
            request_id=reader.markdown_reader_request_id(work, 1), document_id=work.source_id,
            managed_world_id=work.world_id, expected_revision=record.revision,
            expected_content_sha256=work.content_sha256,
            profile_id="worldbuilding_gazetteer_v1", profile_version="1.10",
        ),
    )
    dispatched = []

    def interrupted(root, body, reserved):
        dispatched.append(reserved.run_id)
        reader.update_extraction_run_status(
            root, reserved.run_id, status=Status.PREPARED, expected_revision=reserved.revision,
        )
        raise RuntimeError("simulated stopped reader")

    monkeypatch.setattr(reader, "execute_reserved_build_worldbuilding", interrupted)
    with pytest.raises(RuntimeError, match="stopped reader"):
        reader.read_markdown_import(tmp_path, work)
    assert pending_document_work(markdown_import_only=True) == [work]
    assert not reader.read_markdown_import(tmp_path, work)
    original = service.recover_build_worldbuilding_launch(
        request_id=reader.markdown_reader_request_id(work, 1), document_id=work.source_id,
        managed_world_id=work.world_id, automatic=True,
    )
    assert original.run_id == dispatched[0] and original.status == Status.FAILED
    assert original.run_id != manual.run_id
    assert reader.current_markdown_reader_status(work.world_id, work.source_id)["state"] == "pending"
    assert original.lineage["failure_kind"] == "interrupted_reader"

    def failed_provider(root, body, reserved):
        dispatched.append(reserved.run_id)
        return reader.update_extraction_run_status(
            root, reserved.run_id, status=Status.FAILED, expected_revision=reserved.revision,
            lineage={**reserved.lineage, "failure_kind": "model"},
        )

    monkeypatch.setattr(reader, "execute_reserved_build_worldbuilding", failed_provider)
    assert not reader.read_markdown_import(tmp_path, work)
    assert not reader.read_markdown_import(tmp_path, work)
    assert reader.read_markdown_import(tmp_path, work)
    assert not reader.read_markdown_import(tmp_path, work)
    assert len(set(dispatched)) == len(dispatched) == reader.MAX_READER_ATTEMPTS
    assert pending_document_work(markdown_import_only=True) == []
    assert reader.current_markdown_reader_status(work.world_id, work.source_id)["state"] == "failed"


def test_automatic_and_manual_reader_retain_equivalent_candidate_spans_and_usage(tmp_path, source, monkeypatch):
    import json
    import re

    from application_state.ingest.components import get_component_bytes
    from application_state.ingest.document_work import pending_document_work
    from application_state.unit_of_work import unit_of_work
    from apps.live_control_server.services import automatic_markdown_reader as reader, graph_preview_runner
    from apps.live_control_server.services import automatic_markdown_publication as publication
    from apps.live_control_server.services.graph_run_registry import get_extraction_run

    published = []

    def capture_publication(root, work, run, revision, *, is_current):
        assert is_current()
        published.append((work.work_id, run.run_id, revision))
        return True

    monkeypatch.setattr(publication, "publish_markdown_run", capture_publication)

    class Provider:
        def run_pass(self, pass_name, **request):
            parsed = {"observation_edges": []} if pass_name == "edge_pass" else {"observation_nodes": []}
            if pass_name == "edge_pass":
                parsed["observation_edges"] = [{
                    "edge_id": "broken", "from_node_id": "missing-subject", "to_node_id": "missing-object",
                    "label": "Points to a missing destination", "relationship_type": "located_in", "evidence_refs": [],
                }]
            if pass_name == "location_pass":
                handle = re.search(r"\bS[0-9a-f]+_1\b", request["user_content"]).group()
                parsed["observation_nodes"] = [{
                    "node_id": "place-1", "label": "Mirathorn", "node_type": "location",
                    "description": "Mirathorn appears in the source.", "importance": "medium",
                    "evidence_refs": [{"source_span_ref_id": handle, "anchor_quotes": ["Mirathorn"]}],
                }]
            return {
                "parsed": parsed, "cost_usd": 0.002, "usage": {"input_tokens": 19, "output_tokens": 5},
                "elapsed_ms": 1, "response_id": pass_name, "returned_model_id": "fixture-reader",
            }

    run_reader = graph_preview_runner.run_worldbuilding_production_extraction
    monkeypatch.setattr(
        graph_preview_runner, "run_worldbuilding_production_extraction",
        lambda **options: run_reader(**options, category_client=Provider()),
    )
    record, _, _, digest = source
    with unit_of_work() as conn:
        conn.execute(
            "UPDATE ingest.document_revision_work SET markdown_import = true WHERE source_id = %s",
            (record.document_id,),
        )
    work, = pending_document_work(markdown_import_only=True)
    assert reader.read_markdown_import(tmp_path, work)
    status = reader.current_markdown_reader_status(work.world_id, work.source_id)
    assert status["state"] == "complete"
    automatic = get_extraction_run(status["run_id"])
    assert published == [(work.work_id, automatic.run_id, record.revision)]
    manual = service.launch_build_worldbuilding(tmp_path, BuildWorldbuildingLaunchRequest(
        request_id=uuid4(), document_id=work.source_id, managed_world_id=work.world_id,
        expected_revision=record.revision, expected_content_sha256=digest,
        profile_id=reader.WORLDBUILDING_PROFILE_ID, profile_version=reader.WORLDBUILDING_PROFILE_VERSION,
    ))
    assert automatic.status == manual.status == "reviewable"
    assert automatic.run_id != manual.run_id and automatic.source_artifact_id == manual.source_artifact_id
    assert not reader.read_markdown_import(tmp_path, work)

    def payload(run, key):
        ref = run.components[key]
        return json.loads(get_component_bytes(run_id=run.run_id, kind=ref.kind, content_sha256=ref.sha256))

    assert payload(automatic, "source_span_index") == payload(manual, "source_span_index")
    nodes = payload(automatic, "candidate_graph")["nodes"]
    assert nodes == payload(manual, "candidate_graph")["nodes"]
    assert any(node["label"] == "Mirathorn" and node["evidence_refs"] for node in nodes)
    assert payload(automatic, "consolidation_diagnostics")["rejected_world_edge_endpoints"] == [
        {"ordinal": 1, "reason": "unknown_candidate_endpoint"},
    ]
    telemetry = payload(automatic, "pass_telemetry")
    assert telemetry == payload(manual, "pass_telemetry")
    assert telemetry["requested_model_id"] == automatic.lineage["model_id"]
    assert telemetry["total_cost_usd"] > 0
    assert telemetry["passes"]["location_pass"]["usage"]["input_tokens"] == 19
    assert telemetry["passes"]["location_pass"]["returned_model_id"] == "fixture-reader"

    monkeypatch.setenv("DMB_DEPLOYMENT_ENVIRONMENT", "local")
    monkeypatch.setenv("DMB_AUTH_MODE", "local_operator")
    monkeypatch.setenv("DMB_AGENT_GRAPH_AUTH_MODE", "local_operator")
    monkeypatch.setenv("DMB_AGENT_GRAPH_AUTH_ENVIRONMENT", "local")
    monkeypatch.setenv("DMB_AGENT_GRAPH_LOCAL_OPERATOR_TOKEN", "test-build-reader-local-operator-token")
    client = TestClient(
        create_app(), client=("127.0.0.1", 50000),
        headers={"Authorization": "Bearer test-build-reader-local-operator-token"},
    )
    path = "/api/live/graph-preview/automatic-markdown-reader"
    params = {"document_id": str(work.source_id), "managed_world_id": work.world_id}
    response = client.get(path, params=params)
    assert response.status_code == 200, response.text
    assert response.json() == status
    assert client.get(path, params={**params, "unexpected": "other"}).status_code == 400

    from application_state.content.pages import committed_page, update_page

    page = committed_page(record.document_id, world_id=work.world_id)
    changed = update_page(
        record.document_id, world_id=work.world_id,
        expected_revision=page.page.object_revision, title="Same exact imported source",
    )
    assert client.get(path, params=params).json() == {
        **status, "document_revision": changed.page.object_revision,
    }

    from tests.page_fixtures import save_page

    save_page(tmp_path, record.document_id, "The imported lore was revised.\n")
    edited_status = client.get(path, params=params).json()
    assert edited_status["state"] == "pending" and edited_status["run_id"] is None
    assert edited_status["document_revision"] > status["document_revision"]
    assert edited_status["source_content_sha256"] != status["source_content_sha256"]


def test_exact_run_projection_recognizes_automatic_root_and_derived_run(body, source, monkeypatch):
    from apps.live_control_server.routes.build_extraction import _build_extraction_context

    request = body.model_dump(mode="json")
    launch = {"schema": service._SCHEMA, "request": request, "request_sha256": service._request_digest(request)}
    automatic_id = service._identity(body.request_id, automatic=True)
    manual_id = service._identity(body.request_id)
    artifact = SimpleNamespace(
        workspace_document_id=str(body.document_id), workspace_document_revision=body.expected_revision,
        content_sha256=body.expected_content_sha256, source_artifact_id="artifact:build",
    )
    automatic = SimpleNamespace(
        run_id=automatic_id, source_artifact_id=artifact.source_artifact_id, source_domain="worldbuilding",
        lineage={"build_launch": launch},
    )
    automatic.model_dump = lambda **_: {"run_id": automatic_id, "lineage": automatic.lineage}
    assert _build_extraction_context(automatic, artifact)["run"]["review_authority"] == "automatic"
    manual = SimpleNamespace(**{**vars(automatic), "run_id": manual_id})
    assert service.build_review_authority(manual) == "manual"
    monkeypatch.setattr(service, "get_extraction_run", lambda _: automatic)
    child = SimpleNamespace(
        run_id=str(uuid4()), source_artifact_id=artifact.source_artifact_id, source_domain="worldbuilding",
        lineage={"parent_run_id": automatic_id},
    )
    assert service.build_review_authority(child) == "automatic"
    child.source_artifact_id = "artifact:foreign"
    assert service.build_review_authority(child) == "unavailable"


def test_reader_status_shares_initial_snapshot_and_rechecks_after_recovery(source, monkeypatch):
    from application_state import unit_of_work
    from application_state.ingest.document_work import pending_document_work
    from apps.live_control_server.services import automatic_markdown_reader as reader

    record, _, _, _ = source
    with unit_of_work.unit_of_work() as conn:
        conn.execute(
            "UPDATE ingest.document_revision_work SET markdown_import = true WHERE source_id = %s",
            (record.document_id,),
        )
    work, = pending_document_work(markdown_import_only=True)
    connect = unit_of_work.connect
    connections = []

    def track(*args, **kwargs):
        conn = connect(*args, **kwargs)
        connections.append(conn)
        return conn

    def recover(job, attempt):
        assert job == work and attempt == 1
        assert all(conn.closed for conn in connections)
        return None

    monkeypatch.setattr(unit_of_work, "connect", track)
    monkeypatch.setattr(reader, "_recover", recover)
    assert reader.current_markdown_reader_status(work.world_id, work.source_id)["state"] == "pending"
    assert len(connections) == 2
    assert reader.current_markdown_reader_status("foreign", work.source_id) == {"state": "none"}
    assert len(connections) == 3

    def save_during_recovery(job, attempt):
        from application_state.content import pages

        page = pages.committed_page(str(job.source_id), world_id=job.world_id)
        pages.commit_page(
            str(job.source_id), "Changed lore.", world_id=job.world_id,
            expected_revision=page.page.object_revision,
            expected_working_copy_revision=page.working_copy_revision,
        )

    monkeypatch.setattr(reader, "_recover", save_during_recovery)
    assert reader.current_markdown_reader_status(work.world_id, work.source_id) == {"state": "none"}
    assert reader.current_markdown_reader_input(work.world_id, work.source_id, pending=work) is None
