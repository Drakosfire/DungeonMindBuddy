from __future__ import annotations

from tests.application_state.world_catalog_fixtures import world_snapshot

from pathlib import Path
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from application_state.content.service import (
    commit_plan,
    commit_runbook,
    create_world_plan,
    create_world_runbook,
    update_plan_metadata,
    update_runbook_metadata,
)
from apps.live_control_server.config import MANAGED_WORLD_DATA_ROOT_ENV
from apps.live_control_server.routes.play_runs import router as play_runs_router
from apps.live_control_server.services.world_container_registry import create_world_container
from tests.application_state.play_runtime_helpers import (
    V2_SOURCE_MARKDOWN as SOURCE_MARKDOWN,
    V2_SURVIVING_TARGET_MARKDOWN as SURVIVING_TARGET_MARKDOWN,
    corrupt_play_run_manifest_document,
    fetch_play_runtime_state,
    gate_progress,
)

pytest_plugins = ["tests.application_state.conftest"]

TEST_OPERATOR_TOKEN = "synthetic-world-play-test-operator-credential"
WORLD_RUN_ID = "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee"
WORLD_RUN_ID_2 = "ffffffff-ffff-4fff-8fff-ffffffffffff"


@pytest.fixture(autouse=True)
def current_session_admission(monkeypatch):
    monkeypatch.setenv("DMB_DEPLOYMENT_ENVIRONMENT", "local")
    monkeypatch.setenv("DMB_AUTH_MODE", "local_operator")
    monkeypatch.setenv("DMB_AGENT_GRAPH_AUTH_MODE", "local_operator")
    monkeypatch.setenv("DMB_AGENT_GRAPH_AUTH_ENVIRONMENT", "local")
    monkeypatch.setenv("DMB_AGENT_GRAPH_LOCAL_OPERATOR_TOKEN", TEST_OPERATOR_TOKEN)
    # These tests own APP/HTTP identity; managed World admission has separate tests.
    monkeypatch.setattr('apps.live_control_server.routes.play_runs._verified_play_world', lambda world_id: world_id)


def gm_client(app):
    from apps.live_control_server.services.agent_graph_auth import authenticate_native_graph_principal, NativeGraphPrincipal
    app.dependency_overrides[authenticate_native_graph_principal] = lambda: NativeGraphPrincipal('test-gm', 'gm', 'local_session')
    return TestClient(app, client=("127.0.0.1", 50000), headers={"Authorization": f"Bearer {TEST_OPERATOR_TOKEN}"})


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    from apps.live_control_server.main import create_app

    monkeypatch.setattr(
        "apps.live_control_server.routes.play_runs.repo_root",
        lambda: tmp_path,
    )
    return gm_client(create_app())


@pytest.fixture
def world_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    from apps.live_control_server.main import create_app

    for module in (
        "apps.live_control_server.routes.play_runs",
        "apps.live_control_server.routes.workspace_documents",
        "apps.live_control_server.routes.live",
    ):
        monkeypatch.setattr(f"{module}.repo_root", lambda: tmp_path)
    return gm_client(create_app())


@pytest.fixture
def split_root_world_client(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> tuple[TestClient, Path, Path]:
    from apps.live_control_server.main import create_app

    code_root = tmp_path / "code"
    managed_root = tmp_path / "operator-data"
    code_root.mkdir()
    managed_root.mkdir()
    monkeypatch.setenv(MANAGED_WORLD_DATA_ROOT_ENV, str(managed_root))
    for module in (
        "apps.live_control_server.routes.play_runs",
        "apps.live_control_server.routes.workspace_documents",
        "apps.live_control_server.routes.live",
    ):
        monkeypatch.setattr(f"{module}.repo_root", lambda: code_root)
    return gm_client(create_app()), code_root, managed_root


@pytest.fixture
def play_runs_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setattr(
        "apps.live_control_server.routes.play_runs.repo_root",
        lambda: tmp_path,
    )
    app = FastAPI()
    app.include_router(play_runs_router)
    return gm_client(app)


def _create_world_runbook(world_id: str, *, markdown: str = SOURCE_MARKDOWN):
    created = create_world_runbook(title=f"Runbook {world_id}", world_id=world_id)
    work_object, revision = commit_runbook(
        str(created.work_object_id),
        markdown,
        expected_revision=created.object_revision,
    )
    return work_object, revision


def _create_body(work_object, revision) -> dict[str, object]:
    from tests.application_state.session_encounter_helpers import session_request
    return session_request(world_id=work_object.world_id, playable_artifact_id=work_object.work_object_id,
        expected_playable_revision=revision.revision_n,
        expected_playable_content_sha256=revision.content_sha256).model_dump(mode='json')


def test_world_plan_http_run_reopens_exact_pin_after_save_and_discard(
    application_state_dsn: str, client: TestClient
) -> None:
    world_id = "world-plan-http-pin"
    plan = create_world_plan(title="World Plan", world_id=world_id)
    plan, pinned_revision = commit_plan(
        str(plan.work_object_id),
        SOURCE_MARKDOWN,
        expected_world_id=world_id,
        expected_revision=plan.object_revision,
    )
    path = f"/api/live/world-play-runs/v2/{WORLD_RUN_ID}"
    created = client.put(
        path, params={"world_id": world_id}, json=_create_body(plan, pinned_revision)
    )
    assert created.status_code == 200, created.text
    pinned_run = created.json()["run"]
    assert pinned_run["playable_work_revision_id"] == str(
        pinned_revision.work_revision_id
    )
    manifest_path = f"{path}/opening"
    initial_manifest = client.get(manifest_path, params={"world_id": world_id})
    assert initial_manifest.status_code == 200, initial_manifest.text
    assert initial_manifest.json()["source_kind"] == "plan"
    assert (
        initial_manifest.json()["manifest"]["playable_content_sha256"]
        == pinned_revision.content_sha256
    )

    plan, _new_revision = commit_plan(
        str(plan.work_object_id),
        SURVIVING_TARGET_MARKDOWN,
        expected_world_id=world_id,
        expected_revision=plan.object_revision,
    )
    update_plan_metadata(
        str(plan.work_object_id),
        status="discarded",
        expected_revision=plan.object_revision,
    )
    assert client.get(path, params={"world_id": world_id}).json() == pinned_run
    reopened_manifest = client.get(manifest_path, params={"world_id": world_id})
    assert reopened_manifest.status_code == 200, reopened_manifest.text
    assert reopened_manifest.json() == initial_manifest.json()
    replayed = client.put(
        path, params={"world_id": world_id}, json=_create_body(plan, pinned_revision)
    )
    assert replayed.status_code == 200, replayed.text
    assert replayed.json()["run"] == pinned_run


def test_world_v2_create_and_get_return_initial_opening_beat(
    application_state_dsn: str, play_runs_client: TestClient
) -> None:
    world_id = f"world-v2-http-opening-{uuid4()}"
    run_id = str(uuid4())
    markdown = "\n".join(
        [
            "<!-- dmb-playable-element:v2 kind=beat id=beat:z-optional beat_kind=optional -->",
            "## Optional first in document order",
            "",
            "<!-- dmb-playable-element:v2 kind=beat id=beat:a-spine beat_kind=spine -->",
            "## Opening spine beat",
        ]
    )
    plan = create_world_plan(title="V2 opening", world_id=world_id)
    plan, revision = commit_plan(
        str(plan.work_object_id),
        markdown,
        expected_world_id=world_id,
        expected_revision=plan.object_revision,
    )
    path = f"/api/live/world-play-runs/v2/{run_id}"
    created = play_runs_client.put(
        path,
        params={"world_id": world_id},
        json=_create_body(plan, revision),
    )
    assert created.status_code == 200, created.text
    record = created.json()["run"]
    assert record["run_revision"] == 1
    assert record["progress"] == {
        "current_scene_id": None,
        "current_beat_id": "beat:a-spine",
        "resolved_beat_ids": [],
        "selections": {},
        "notes_by_element_id": {},
    }

    before_get = fetch_play_runtime_state(application_state_dsn, run_id)
    reopened = play_runs_client.get(path, params={"world_id": world_id})
    assert reopened.status_code == 200, reopened.text
    assert reopened.json() == record
    assert reopened.json()["run_revision"] == 1
    assert fetch_play_runtime_state(application_state_dsn, run_id) == before_get


def test_world_runbook_checks_scope_before_reading_body_once(
    application_state_dsn, world_client, monkeypatch,
):
    from application_state.content import service

    owner = create_world_container(name="Owner").world_id
    other = create_world_container(name="Other").world_id
    runbook = create_world_runbook(title="Session", world_id=owner)
    plan = create_world_plan(title="Plan", world_id=owner)
    campaign = service.create_runbook(title="Campaign", campaign_id=owner)
    reads = []
    original = service._snapshot_body

    def tracked(conn, obj):
        reads.append(obj.work_object_id)
        return original(conn, obj)

    monkeypatch.setattr(service, "_snapshot_body", tracked)
    for suffix in ("", "/snapshot"):
        def read(obj, world):
            return world_client.get(
                f"/api/live/workspace-documents/world-runbooks/{obj.work_object_id}{suffix}",
                params={"world_id": world},
            )

        for obj, world in ((runbook, other), (plan, owner), (campaign, owner)):
            assert read(obj, world).status_code == 404
            assert reads == []
        assert read(runbook, owner).status_code == 200
        assert reads == [runbook.work_object_id]
        reads.clear()


def test_world_runbook_revision_reads_one_snapshot(application_state_dsn, world_client, monkeypatch):
    import psycopg
    from application_state.content import service

    owner = create_world_container(name="Owner").world_id
    other = create_world_container(name="Other").world_id
    book, first = _create_world_runbook(owner)
    ident = str(book.work_object_id)
    _, latest = commit_runbook(ident, "Second")
    plan = create_world_plan(title="Wrong kind", world_id=owner)
    service.autosave_runbook(ident, first.markdown)
    queries = []
    execute = psycopg.Cursor.execute

    def track(cursor, query, *args, **kwargs):
        if isinstance(query, str) and "from content." in query.lower():
            queries.append((cursor.connection, query.lower()))
        return execute(cursor, query, *args, **kwargs)

    monkeypatch.setattr(psycopg.Cursor, "execute", track)
    for pin in (None, latest, first):
        suffix = f"/{pin.revision_n}" if pin else ""
        selectors = {"expected_sha256": pin.content_sha256} if pin else {}

        def read(document, world):
            queries.clear()
            return world_client.get(
                f"/api/live/workspace-documents/world-runbooks/{document}/committed-revision{suffix}",
                params={"world_id": world, **selectors},
            )

        for document, world in [(ident, other), (plan.work_object_id, owner)]:
            assert read(document, world).status_code == 404
            assert not any("from content.work_revision" in q or "from content.working_copy" in q
                           for _, q in queries)
        response = read(ident, owner)
        assert response.status_code == 200, response.text
        assert response.json()["markdown"] == (pin or latest).markdown
        assert response.json()["has_divergent_working_copy"] is True
        assert len({conn for conn, _ in queries}) == 1
        assert sum("from content.work_revision" in q for _, q in queries) == (2 if pin is first else 1)

    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("UPDATE content.working_copy SET markdown = 'corrupt' WHERE work_object_id = %s",
                     (book.work_object_id,))
    result = read(ident, owner)
    assert result.status_code == 500
    assert "working copy content SHA" in result.text


def test_world_runbook_v2_crud_tiptap_and_exact_revision(
    application_state_dsn: str,
    world_client: TestClient,
    tmp_path: Path,
) -> None:
    world_a = create_world_container(name="Runbook Owner A")
    world_b = create_world_container(name="Runbook Owner B")

    created_response = world_client.post(
        "/api/live/workspace-documents/world-runbooks",
        json={
            "schema_version": "dmb_workspace_document_create_v2",
            "scope_mode": "world",
            "world_id": world_a.world_id,
            "title": "A world-scoped Runbook",
        },
    )
    assert created_response.status_code == 200, created_response.text
    created = created_response.json()
    assert created["schema_version"] == "dmb_world_owned_runbook_record_v2"
    assert created["world_id"] == world_a.world_id
    assert created["campaign_id"] is None
    assert created["target_session"] is None
    document_id = created["document_id"]

    listed_a = world_client.get(
        "/api/live/workspace-documents/world-runbooks",
        params={"world_id": world_a.world_id},
    )
    assert listed_a.status_code == 200, listed_a.text
    assert [record["document_id"] for record in listed_a.json()["records"]] == [
        document_id
    ]
    listed_b = world_client.get(
        "/api/live/workspace-documents/world-runbooks",
        params={"world_id": world_b.world_id},
    )
    assert listed_b.status_code == 200, listed_b.text
    assert listed_b.json()["records"] == []

    path = f"/api/live/workspace-documents/world-runbooks/{document_id}"
    assert world_client.get(path, params={"world_id": world_b.world_id}).status_code == 404
    read_a = world_client.get(path, params={"world_id": world_a.world_id})
    assert read_a.status_code == 200, read_a.text
    assert read_a.json() == created
    assert world_client.get(f"/api/live/workspace-documents/{document_id}").status_code == 404
    assert world_client.get(f"/api/live/workspace-documents/{document_id}/snapshot").status_code == 404

    # A campaign Runbook whose campaign string equals World A remains outside
    # World A's typed inventory.
    campaign_runbook = world_client.post(
        "/api/live/workspace-documents",
        json={
            "title": "Same-string Campaign Runbook",
            "campaign_id": world_a.world_id,
            "kind": "runbook",
        },
    )
    assert campaign_runbook.status_code == 200, campaign_runbook.text
    again_a = world_client.get(
        "/api/live/workspace-documents/world-runbooks",
        params={"world_id": world_a.world_id},
    )
    assert [record["document_id"] for record in again_a.json()["records"]] == [
        document_id
    ]
    legacy_list = world_client.get(
        "/api/live/workspace-documents",
        params={"campaign_id": world_a.world_id, "kind": "runbook"},
    )
    assert legacy_list.status_code == 200, legacy_list.text
    assert [record["document_id"] for record in legacy_list.json()["records"]] == [
        campaign_runbook.json()["document_id"]
    ]

    markdown = SOURCE_MARKDOWN
    prepare = world_client.post(
        f"{path}/tiptap/prepare",
        params={"world_id": world_a.world_id},
        json={
            "schema_version": "dmb_tiptap_markdown_write_prepare_v2",
            "scope_mode": "world",
            "world_id": world_a.world_id,
            "document_id": document_id,
            "markdown": markdown,
            "expected_revision": created["revision"],
        },
    )
    assert prepare.status_code == 200, prepare.text
    prepare_payload = prepare.json()
    assert prepare_payload["world_id"] == world_a.world_id
    assert prepare_payload["schema_version"] == "dmb_tiptap_markdown_write_prepare_v2"
    assert prepare_payload["writer_confirm_token"]

    commit = world_client.post(
        f"{path}/tiptap/commit",
        params={"world_id": world_a.world_id},
        json={
            "schema_version": "dmb_tiptap_markdown_write_commit_v2",
            "scope_mode": "world",
            "world_id": world_a.world_id,
            "document_id": document_id,
            "markdown": markdown,
            "expected_revision": prepare_payload["registry_revision"],
            "writer_confirm_token": prepare_payload["writer_confirm_token"],
        },
    )
    assert commit.status_code == 200, commit.text
    commit_payload = commit.json()
    assert commit_payload["world_id"] == world_a.world_id
    assert commit_payload["committed_record"]["world_id"] == world_a.world_id

    snapshot = world_client.get(
        f"{path}/snapshot", params={"world_id": world_a.world_id}
    )
    assert snapshot.status_code == 200, snapshot.text
    assert snapshot.json()["schema_version"] == "dmb_workspace_runbook_snapshot_v2"
    assert snapshot.json()["markdown"] == markdown.rstrip("\n") + "\n"
    assert snapshot.json()["content_sha256"] == commit_payload["normalized_content_sha256"]

    committed = world_client.get(
        f"{path}/committed-revision", params={"world_id": world_a.world_id}
    )
    assert committed.status_code == 200, committed.text
    committed_payload = committed.json()
    assert committed_payload["schema_version"] == "dmb_workspace_committed_revision_v2"
    assert committed_payload["world_id"] == world_a.world_id
    assert committed_payload["kind"] == "runbook"
    assert committed_payload["content_sha256"] == snapshot.json()["content_sha256"]
    exact = world_client.get(
        f"{path}/committed-revision/{committed_payload['revision_n']}",
        params={
            "world_id": world_a.world_id,
            "expected_sha256": committed_payload["content_sha256"],
        },
    )
    assert exact.status_code == 200, exact.text
    assert exact.json() == committed_payload
    wrong_exact_sha = world_client.get(
        f"{path}/committed-revision/{committed_payload['revision_n']}",
        params={"world_id": world_a.world_id, "expected_sha256": "0" * 64},
    )
    assert wrong_exact_sha.status_code == 409, wrong_exact_sha.text
    missing_exact_sha = world_client.get(
        f"{path}/committed-revision/{committed_payload['revision_n']}",
        params={"world_id": world_a.world_id},
    )
    assert missing_exact_sha.status_code == 422

    # Generic V1 writes and revision reads cannot omit the World owner proof.
    assert world_client.get(
        f"/api/live/workspace-documents/{document_id}/committed-revision"
    ).status_code == 404
    missing_scope = world_client.post(
        f"{path}/tiptap/prepare",
        params={"world_id": world_a.world_id},
        json={
            "document_id": document_id,
            "markdown": markdown,
        },
    )
    assert missing_scope.status_code == 422

    foreign_prepare = world_client.post(
        f"{path}/tiptap/prepare",
        params={"world_id": world_b.world_id},
        json={
            "schema_version": "dmb_tiptap_markdown_write_prepare_v2",
            "scope_mode": "world",
            "world_id": world_b.world_id,
            "document_id": document_id,
            "markdown": markdown,
            "expected_revision": created["revision"],
        },
    )
    assert foreign_prepare.status_code == 404, foreign_prepare.text
    foreign_commit = world_client.post(
        f"{path}/tiptap/commit",
        params={"world_id": world_b.world_id},
        json={
            "schema_version": "dmb_tiptap_markdown_write_commit_v2",
            "scope_mode": "world",
            "world_id": world_b.world_id,
            "document_id": document_id,
            "markdown": markdown,
            "expected_revision": prepare_payload["registry_revision"],
            "writer_confirm_token": prepare_payload["writer_confirm_token"],
        },
    )
    assert foreign_commit.status_code == 404, foreign_commit.text
    unchanged = world_client.get(
        f"{path}/snapshot", params={"world_id": world_a.world_id}
    )
    assert unchanged.status_code == 200, unchanged.text
    assert unchanged.json()["content_sha256"] == snapshot.json()["content_sha256"]


def test_world_runbook_routes_use_managed_root_with_separate_code_root(
    application_state_dsn: str,
    split_root_world_client: tuple[TestClient, Path, Path],
) -> None:
    client, code_root, managed_root = split_root_world_client
    world = create_world_container(name="Split Root Runbook World")
    other_world = create_world_container(name="Other Split Root World")
    registry_bytes_before = world_snapshot()
    code_resource = code_root / "out/config/keep.txt"
    code_resource.parent.mkdir(parents=True)
    code_resource.write_text("code-root resource\n", encoding="utf-8")

    created = client.post(
        "/api/live/workspace-documents/world-runbooks",
        json={
            "schema_version": "dmb_workspace_document_create_v2",
            "scope_mode": "world",
            "world_id": world.world_id,
            "title": "Managed-root Runbook",
        },
    )
    assert created.status_code == 200, created.text
    document_id = created.json()["document_id"]

    listed = client.get(
        "/api/live/workspace-documents/world-runbooks",
        params={"world_id": world.world_id},
    )
    assert listed.status_code == 200, listed.text
    assert [row["document_id"] for row in listed.json()["records"]] == [document_id]
    assert client.get(
        f"/api/live/workspace-documents/world-runbooks/{document_id}",
        params={"world_id": other_world.world_id},
    ).status_code == 404

    path = f"/api/live/workspace-documents/world-runbooks/{document_id}"
    prepare = client.post(
        f"{path}/tiptap/prepare",
        params={"world_id": world.world_id},
        json={
            "schema_version": "dmb_tiptap_markdown_write_prepare_v2",
            "scope_mode": "world",
            "world_id": world.world_id,
            "document_id": document_id,
            "markdown": SOURCE_MARKDOWN,
            "expected_revision": created.json()["revision"],
        },
    )
    assert prepare.status_code == 200, prepare.text
    commit = client.post(
        f"{path}/tiptap/commit",
        params={"world_id": world.world_id},
        json={
            "schema_version": "dmb_tiptap_markdown_write_commit_v2",
            "scope_mode": "world",
            "world_id": world.world_id,
            "document_id": document_id,
            "markdown": SOURCE_MARKDOWN,
            "expected_revision": prepare.json()["registry_revision"],
            "writer_confirm_token": prepare.json()["writer_confirm_token"],
        },
    )
    assert commit.status_code == 200, commit.text

    snapshot = client.get(
        f"{path}/snapshot", params={"world_id": world.world_id}
    )
    assert snapshot.status_code == 200, snapshot.text
    assert snapshot.json()["markdown"] == SOURCE_MARKDOWN.rstrip("\n") + "\n"
    current = client.get(
        f"{path}/committed-revision", params={"world_id": world.world_id}
    )
    assert current.status_code == 200, current.text
    exact = client.get(
        f"{path}/committed-revision/{current.json()['revision_n']}",
        params={
            "world_id": world.world_id,
            "expected_sha256": current.json()["content_sha256"],
        },
    )
    assert exact.status_code == 200, exact.text
    assert exact.json() == current.json()

    assert world_snapshot() == registry_bytes_before
    assert not (code_root / "out/registries/world_containers.json").exists()
    assert code_resource.read_text(encoding="utf-8") == "code-root resource\n"


def test_live_query_world_play_context_v2_is_world_run_and_pin_bound(
    application_state_dsn: str,
    world_client: TestClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from application_state.content.service import commit_runbook, create_runbook
    from apps.live_control_server.services.agent_play_surface_context import (
        AgentWorldPlaySurfaceContextRequestV2,
        WorldPlaySurfaceContextError,
        validate_agent_play_world_surface_context_v2,
    )
    from tests.test_play_run_reference_manifest import C2S27_SHAPED_V2_MARKDOWN
    from apps.live_control_server.services.play_run_edition_structure import structure_signature

    world_a = create_world_container(name="Play Context Owner A")
    world_b = create_world_container(name="Play Context Owner B")
    created = world_client.post(
        "/api/live/workspace-documents/world-runbooks",
        json={
            "schema_version": "dmb_workspace_document_create_v2",
            "scope_mode": "world",
            "world_id": world_a.world_id,
            "title": "Pinned Runbook",
        },
    )
    assert created.status_code == 200, created.text
    document_id = created.json()["document_id"]
    prepared = world_client.post(
        f"/api/live/workspace-documents/world-runbooks/{document_id}/tiptap/prepare",
        params={"world_id": world_a.world_id},
        json={
            "schema_version": "dmb_tiptap_markdown_write_prepare_v2",
            "scope_mode": "world",
            "world_id": world_a.world_id,
            "document_id": document_id,
            "markdown": C2S27_SHAPED_V2_MARKDOWN,
            "expected_revision": created.json()["revision"],
        },
    )
    assert prepared.status_code == 200, prepared.text
    committed_write = world_client.post(
        f"/api/live/workspace-documents/world-runbooks/{document_id}/tiptap/commit",
        params={"world_id": world_a.world_id},
        json={
            "schema_version": "dmb_tiptap_markdown_write_commit_v2",
            "scope_mode": "world",
            "world_id": world_a.world_id,
            "document_id": document_id,
            "markdown": C2S27_SHAPED_V2_MARKDOWN,
            "expected_revision": prepared.json()["registry_revision"],
            "writer_confirm_token": prepared.json()["writer_confirm_token"],
        },
    )
    assert committed_write.status_code == 200, committed_write.text
    revision = world_client.get(
        f"/api/live/workspace-documents/world-runbooks/{document_id}/committed-revision",
        params={"world_id": world_a.world_id},
    )
    assert revision.status_code == 200, revision.text
    pinned = revision.json()

    world_run_id = "12121212-1212-4212-8212-121212121212"
    world_run = world_client.put(
        f"/api/live/world-play-runs/v2/{world_run_id}",
        params={"world_id": world_a.world_id},
        json={
            "schema_version": "dmb_world_session_create_v1",
            "playable_artifact_id": document_id,
            "expected_playable_revision": pinned["revision_n"],
            "expected_playable_work_revision_id": pinned["work_revision_id"],
            "expected_playable_content_sha256": pinned["content_sha256"],
            "entry_scene_id": "scene:gate-line",
            "encounters": [{"scene_id": item["scene_id"], "template": None} for item in
                structure_signature(C2S27_SHAPED_V2_MARKDOWN)['membership']['scenes']],
        },
    )
    assert world_run.status_code == 200, world_run.text
    manifest_path = f"/api/live/world-play-runs/v2/{world_run_id}/opening"
    seal = world_client.get(manifest_path, params={"world_id": world_a.world_id})
    assert seal.status_code == 200, seal.text
    progress = world_client.put(
        f"/api/live/world-play-runs/v2/{world_run_id}/progress",
        params={"world_id": world_a.world_id},
        json={
            "expected_run_revision": 1,
            "progress": {
                "current_scene_id": "scene:gate-line",
                "current_beat_id": "beat:hold-the-gate",
                "resolved_beat_ids": [],
                "selections": {},
                "notes_by_element_id": {},
            },
        },
    )
    assert progress.status_code == 200, progress.text
    current_run_revision = progress.json()["run_revision"]

    def process_stub(*_args: object, **_kwargs: object) -> None:
        pytest.fail("Retired World Play query reached the runtime")

    monkeypatch.setattr(
        "apps.live_control_server.routes.live.process_live_query", process_stub
    )

    def query(*, outer_world_id: str, context: dict[str, object]):
        return world_client.post(
            "/api/live/query",
            json={
                "campaign_id": outer_world_id,
                "session": 1,
                "query_backend": "hermes",
                "text": "Describe the current moment.",
                "world_graph_context": {
                    "schema": "dmb_agent_world_graph_query_context_request_v1",
                    "world_id": outer_world_id,
                    "campaign_id": "",
                    "scope_mode": "world",
                    "admissibility": "gm",
                    "focus": {"kind": "none"},
                },
                "surface_context": context,
            },
        )

    valid_context = {
        "schema": "dmb_agent_world_play_surface_context_request_v2",
        "surface_id": "play",
        "world_id": world_a.world_id,
        "run_id": world_run_id,
        "run_revision": current_run_revision,
    }
    retired = query(outer_world_id=world_a.world_id, context=valid_context)
    assert retired.status_code == 410, retired.text
    assert retired.json()["code"] == "legacy_live_graph_query_retired"

    def validate(context: dict[str, object], outer_world_id: str) -> None:
        validate_agent_play_world_surface_context_v2(
            AgentWorldPlaySurfaceContextRequestV2.model_validate(context),
            root=tmp_path,
            outer_world_id=outer_world_id,
        )

    validate(valid_context, world_a.world_id)
    with pytest.raises(WorldPlaySurfaceContextError) as stale:
        validate({**valid_context, "run_revision": current_run_revision + 1}, world_a.world_id)
    assert stale.value.status_code == 409
    with pytest.raises(WorldPlaySurfaceContextError) as foreign:
        validate(valid_context, world_b.world_id)
    assert foreign.value.status_code == 409

    unscoped = world_client.post(
        "/api/live/query",
        json={
            "campaign_id": "longmont-c2",
            "session": 1,
            "query_backend": "hermes",
            "text": "Do not use a World Run here.",
            "surface_context": valid_context,
        },
    )
    assert unscoped.status_code == 422, unscoped.text

    # A campaign-owned Runbook and Run using the same string as World A cannot
    # satisfy the explicit World V2 owner lookup.
    campaign_runbook = create_runbook(
        title="Campaign string equals World string", campaign_id=world_a.world_id
    )
    campaign_runbook, campaign_revision = commit_runbook(
        str(campaign_runbook.work_object_id),
        SOURCE_MARKDOWN,
        expected_revision=campaign_runbook.object_revision,
    )
    campaign_run_id = "34343434-3434-4434-8434-343434343434"
    campaign_run = world_client.put(
        f"/api/live/play-runs/{campaign_run_id}",
        json={
            "playable_artifact_id": str(campaign_runbook.work_object_id),
            "expected_playable_revision": campaign_revision.revision_n,
            "expected_playable_content_sha256": campaign_revision.content_sha256,
        },
    )
    assert campaign_run.status_code == 200, campaign_run.text
    with pytest.raises(WorldPlaySurfaceContextError) as matched_string:
        validate({**valid_context, "run_id": campaign_run_id, "run_revision": 1}, world_a.world_id)
    assert matched_string.value.status_code == 409

    # Stored corruption blocks World reads and Play context before inference.
    corrupt_manifest = seal.json()["manifest"]
    corrupt_manifest["edges"].append(dict(corrupt_manifest["edges"][0]))
    corrupt_play_run_manifest_document(
        application_state_dsn, world_run_id, corrupt_manifest
    )
    corrupted_state = fetch_play_runtime_state(application_state_dsn, world_run_id)
    assert world_client.get(
        f"/api/live/world-play-runs/v2/{world_run_id}",
        params={"world_id": world_a.world_id},
    ).status_code == 500
    assert world_client.get(
        manifest_path, params={"world_id": world_a.world_id}
    ).status_code == 500
    with pytest.raises(WorldPlaySurfaceContextError) as rejected:
        validate(valid_context, world_a.world_id)
    assert rejected.value.status_code == 409
    assert (
        fetch_play_runtime_state(application_state_dsn, world_run_id)
        == corrupted_state
    )


def test_world_v2_create_replay_progress_manifest_and_campaign_v1_fence(
    application_state_dsn: str, client: TestClient
) -> None:
    _work_object, _revision = _create_world_runbook("demo-world-a")
    body = _create_body(_work_object, _revision)
    path = f"/api/live/world-play-runs/v2/{WORLD_RUN_ID}"

    created_response = client.put(path, params={"world_id": "demo-world-a"}, json=body)
    assert created_response.status_code == 200, created_response.text
    created = created_response.json()["run"]
    assert created["schema_version"] == "dmb_world_play_run_record_v2"
    assert created["run_id"] == WORLD_RUN_ID
    assert created["world_id"] == "demo-world-a"
    assert "campaign_id" not in created
    assert created["playable_artifact_id"] == str(_work_object.work_object_id)
    assert created["playable_revision"] == _revision.revision_n
    assert created["playable_content_sha256"] == _revision.content_sha256
    assert created["run_revision"] == 1

    replayed = client.put(path, params={"world_id": "demo-world-a"}, json=body)
    assert replayed.status_code == 200, replayed.text
    assert replayed.json()["run"] == created
    loaded = client.get(path, params={"world_id": "demo-world-a"})
    assert loaded.status_code == 200
    assert loaded.json() == created
    listed = client.get(
        "/api/live/world-play-runs/v2", params={"world_id": "demo-world-a"}
    )
    assert listed.status_code == 200
    assert listed.json() == {
        "schema_version": "dmb_world_play_runs_list_v2",
        "records": [created],
        "ended_run_ids": [],
        "source_titles": {created["playable_artifact_id"]: "Runbook demo-world-a"},
    }
    assert client.get(
        "/api/live/world-play-runs/v2", params={"world_id": "demo-world-b"}
    ).json()["records"] == []
    assert client.get(path, params={"world_id": "demo-world-b"}).status_code == 404

    manifest_url = f"{path}/opening"
    from unittest.mock import patch
    from application_state.play import service

    from apps.live_control_server.services import play_run_reference_manifest as manifests
    from apps.live_control_server.services.play_run_registry import PlayRunProgress

    with (
        patch.object(service.repo, "get_run", wraps=service.repo.get_run) as read,
        patch.object(manifests, "parse_manifest_payload", wraps=manifests.parse_manifest_payload) as parse,
        patch.object(PlayRunProgress, "model_validate", wraps=PlayRunProgress.model_validate) as progress,
    ):
        manifest = client.get(manifest_url, params={"world_id": "demo-world-a"})
        assert (read.call_count, parse.call_count, progress.call_count) == (1, 1, 1)
    assert manifest.status_code == 200, manifest.text
    assert manifest.json()["manifest"]["run_id"] == WORLD_RUN_ID
    assert manifest.json()["run"] == created
    assert manifest.json()["source_kind"] == "runbook"
    assert manifest.json()["manifest"]["playable_revision"] == _revision.revision_n
    assert client.get(manifest_url, params={"world_id": "demo-world-b"}).status_code == 404
    sealed = client.put(manifest_url, params={"world_id": "demo-world-a"})
    assert sealed.status_code == 405

    with patch.object(manifests, "parse_manifest_payload", wraps=manifests.parse_manifest_payload) as parse:
        progressed = client.put(
            f"{path}/progress",
            params={"world_id": "demo-world-a"},
            json={"expected_run_revision": 1, "progress": gate_progress().model_dump(mode="json")},
        )
    assert progressed.status_code == 200, progressed.text
    assert parse.call_count == 1
    assert progressed.json()["run_revision"] == 2

    # Campaign V1 keeps its shape and cannot expose or mutate this World Run.
    v1_list = client.get("/api/live/play-runs")
    assert v1_list.status_code == 200
    assert v1_list.json() == {
        "schema_version": "dmb_play_runs_list_v1",
        "records": [],
    }
    assert client.get(f"/api/live/play-runs/{WORLD_RUN_ID}").status_code == 404
    v1_progress = client.put(
        f"/api/live/play-runs/{WORLD_RUN_ID}/progress",
        json={"expected_run_revision": 2, "progress": gate_progress().model_dump(mode="json")},
    )
    assert v1_progress.status_code == 404
    assert client.get(
        f"/api/live/play-runs/{WORLD_RUN_ID}/reference-manifest"
    ).status_code == 404
    assert client.put(
        f"/api/live/play-runs/{WORLD_RUN_ID}/reference-manifest"
    ).status_code == 404
    assert client.put("/api/live/play-active-run", json={"run_id": WORLD_RUN_ID}).status_code == 404

    # A World-owned Runbook cannot enter through campaign V1 create/replay.
    v1_create = client.put(
        f"/api/live/play-runs/{WORLD_RUN_ID_2}", json=body
    )
    assert v1_create.status_code == 422
    assert client.get("/api/live/play-runs").json()["records"] == []


def test_world_opening_rechecks_saved_progress_and_manifest(application_state_dsn, client):
    from tests.application_state.play_runtime_helpers import (
        corrupt_play_run_manifest_document, corrupt_play_run_progress,
    )

    world = {"world_id": "demo-world-a"}
    path = f"/api/live/world-play-runs/v2/{WORLD_RUN_ID}"
    source, revision = _create_world_runbook(world["world_id"])
    created = client.put(path, params=world, json=_create_body(source, revision))
    assert created.status_code == 200, created.text
    opening = f"{path}/opening"
    initial = client.get(opening, params=world)
    assert initial.status_code == 200
    progress = initial.json()["run"]["progress"]
    corrupt_play_run_progress(application_state_dsn, WORLD_RUN_ID, {**progress, "current_scene_id": "scene:ghost"})
    assert client.get(opening, params=world).status_code == 500
    assert client.get("/api/live/world-play-runs/v2", params={**world, "view": "library"}).status_code == 500
    corrupt_play_run_progress(application_state_dsn, WORLD_RUN_ID, progress)
    assert client.get(opening, params=world).json() == initial.json()
    corrupt_play_run_manifest_document(application_state_dsn, WORLD_RUN_ID, {"schema_version": "unknown"})
    assert client.get(opening, params=world).status_code == 500


def test_world_v2_active_run_routes_are_world_scoped_and_static(
    application_state_dsn: str, client: TestClient
) -> None:
    world_id = f"active-world-{uuid4()}"
    other_world_id = f"other-world-{uuid4()}"
    run_id = str(uuid4())
    work_object, revision = _create_world_runbook(world_id)
    created = client.put(
        f"/api/live/world-play-runs/v2/{run_id}",
        params={"world_id": world_id},
        json=_create_body(work_object, revision),
    )
    assert created.status_code == 200, created.text

    active_path = "/api/live/world-play-runs/v2/active"
    empty = client.get(active_path, params={"world_id": world_id})
    assert empty.status_code == 200, empty.text
    assert empty.json() == {
        "schema_version": "dmb_world_play_active_run_v2",
        "world_id": world_id,
        "run_id": None,
        "selected_at": None,
    }

    selected = client.put(
        active_path,
        params={"world_id": world_id},
        json={"run_id": run_id},
    )
    assert selected.status_code == 200, selected.text
    selection = selected.json()
    assert selection["schema_version"] == "dmb_world_play_active_run_v2"
    assert selection["world_id"] == world_id
    assert selection["run_id"] == run_id
    assert selection["selected_at"].endswith("Z")
    assert client.get(active_path, params={"world_id": world_id}).json() == selection

    other_world = client.get(active_path, params={"world_id": other_world_id})
    assert other_world.status_code == 200
    assert other_world.json() == {
        "schema_version": "dmb_world_play_active_run_v2",
        "world_id": other_world_id,
        "run_id": None,
        "selected_at": None,
    }
    rejected = client.put(
        active_path,
        params={"world_id": other_world_id},
        json={"run_id": run_id},
    )
    assert rejected.status_code == 404
    assert client.get(active_path, params={"world_id": world_id}).json() == selection

    # The legacy singleton adapter only exposes campaign selections.
    assert client.get("/api/live/play-active-run").json() == {
        "schema_version": "dmb_play_active_run_v1",
        "run_id": None,
        "selected_at": None,
    }
    assert (
        client.put(
            "/api/live/play-active-run", json={"run_id": run_id}
        ).status_code
        == 404
    )
    assert (
        client.put(
            active_path,
            params={"world_id": world_id},
            json={"run_id": run_id, "extra": "forbidden"},
        ).status_code
        == 422
    )


def test_world_active_run_response_requires_null_pair_and_strict_fields() -> None:
    from pydantic import ValidationError

    from apps.live_control_server.services.play_active_run import (
        WorldPlayActiveRunState,
    )

    with pytest.raises(ValidationError):
        WorldPlayActiveRunState(
            world_id="world-a",
            run_id=None,
            selected_at="2026-10-06T00:00:00Z",
        )
    with pytest.raises(ValidationError):
        WorldPlayActiveRunState(
            world_id="world-a",
            run_id=None,
            selected_at=None,
            campaign_id="campaign",
        )


def test_create_rejects_wrong_world_and_bad_sha_without_persisting(
    application_state_dsn: str, client: TestClient
) -> None:
    work_object, revision = _create_world_runbook("demo-world-a")
    body = _create_body(work_object, revision)
    path = f"/api/live/world-play-runs/v2/{WORLD_RUN_ID_2}"

    wrong_world = client.put(path, params={"world_id": "demo-world-b"}, json=body)
    assert wrong_world.status_code == 409
    wrong_sha_body = {**body, "expected_playable_content_sha256": "0" * 64}
    wrong_sha = client.put(
        path, params={"world_id": "demo-world-a"}, json=wrong_sha_body
    )
    assert wrong_sha.status_code == 409
    assert client.get(
        "/api/live/world-play-runs/v2", params={"world_id": "demo-world-a"}
    ).json()["records"] == []


def test_world_run_keeps_its_exact_pin_after_source_runbook_is_discarded(
    application_state_dsn: str,
    client: TestClient,
) -> None:
    world_id = "discarded-runbook-world"
    work_object, pinned_revision = _create_world_runbook(world_id)
    path = f"/api/live/world-play-runs/v2/{WORLD_RUN_ID}"
    created = client.put(
        path,
        params={"world_id": world_id},
        json=_create_body(work_object, pinned_revision),
    )
    assert created.status_code == 200, created.text
    created_record = created.json()["run"]
    assert created_record["playable_revision"] == pinned_revision.revision_n
    assert created_record["playable_work_revision_id"] == str(
        pinned_revision.work_revision_id
    )
    assert created_record["playable_content_sha256"] == pinned_revision.content_sha256

    target_work_object, newer_revision = commit_runbook(
        str(work_object.work_object_id),
        SURVIVING_TARGET_MARKDOWN,
        expected_revision=work_object.object_revision,
    )
    discarded = update_runbook_metadata(
        str(work_object.work_object_id),
        status="discarded",
        expected_revision=target_work_object.object_revision,
    )
    assert discarded.status == "discarded"

    listed = client.get(
        "/api/live/world-play-runs/v2", params={"world_id": world_id}
    )
    assert listed.status_code == 200, listed.text
    assert listed.json()["records"] == [created_record]
    detail = client.get(path, params={"world_id": world_id})
    assert detail.status_code == 200, detail.text
    assert detail.json() == created_record
    assert client.get(path, params={"world_id": "another-world"}).status_code == 404

    replay = client.put(
        path,
        params={"world_id": world_id},
        json=_create_body(work_object, pinned_revision),
    )
    assert replay.status_code == 200, replay.text
    assert replay.json()["run"] == created_record

    progressed = client.put(
        f"{path}/progress",
        params={"world_id": world_id},
        json={
            "expected_run_revision": 1,
            "progress": gate_progress().model_dump(mode="json"),
        },
    )
    assert progressed.status_code == 200, progressed.text
    progressed_record = progressed.json()
    assert progressed_record["world_id"] == world_id
    assert progressed_record["run_revision"] == 2
    assert progressed_record["playable_revision"] == pinned_revision.revision_n
    assert progressed_record["playable_work_revision_id"] == str(
        pinned_revision.work_revision_id
    )
    assert progressed_record["playable_content_sha256"] == pinned_revision.content_sha256

    manifest_path = f"{path}/opening"
    fetched_manifest = client.get(manifest_path, params={"world_id": world_id})
    assert fetched_manifest.status_code == 200, fetched_manifest.text
    manifest = fetched_manifest.json()["manifest"]
    assert manifest["run_id"] == WORLD_RUN_ID
    assert manifest["playable_revision"] == pinned_revision.revision_n
    assert manifest["playable_content_sha256"] == pinned_revision.content_sha256
    sealed_manifest = client.put(manifest_path, params={"world_id": world_id})
    assert sealed_manifest.status_code == 405, sealed_manifest.text

    rebase_after_discard = client.put(
        f"{path}/rebase",
        params={"world_id": world_id},
        json={
            "expected_run_revision": 2,
            "target_playable_revision": newer_revision.revision_n,
            "target_playable_content_sha256": newer_revision.content_sha256,
        },
    )
    assert rebase_after_discard.status_code == 409
    assert client.get(path, params={"world_id": world_id}).json() == progressed_record

    new_run_after_discard = client.put(
        f"/api/live/world-play-runs/v2/{WORLD_RUN_ID_2}",
        params={"world_id": world_id},
        json=_create_body(target_work_object, newer_revision),
    )
    assert new_run_after_discard.status_code == 409
    assert client.get(
        "/api/live/world-play-runs/v2", params={"world_id": world_id}
    ).json()["records"] == [progressed_record]


def test_world_rebase_is_same_owner_newer_only_and_uses_run_revision_cas(
    application_state_dsn: str, client: TestClient
) -> None:
    work_object, first_revision = _create_world_runbook("demo-world-a")
    path = f"/api/live/world-play-runs/v2/{WORLD_RUN_ID}"
    from tests.application_state.session_encounter_helpers import historical_world_run
    historical_world_run(world_id='demo-world-a', run_id=WORLD_RUN_ID,
        playable_artifact_id=work_object.work_object_id, expected_playable_revision=first_revision.revision_n,
        expected_playable_content_sha256=first_revision.content_sha256)
    created = client.get(path, params={"world_id": "demo-world-a"}).json()
    target_work_object, second_revision = commit_runbook(
        str(work_object.work_object_id),
        SURVIVING_TARGET_MARKDOWN,
        expected_revision=work_object.object_revision,
    )
    assert target_work_object.world_id == "demo-world-a"

    from unittest.mock import patch
    from apps.live_control_server.services import play_run_reference_manifest as manifests

    with patch.object(manifests, "parse_manifest_payload", wraps=manifests.parse_manifest_payload) as parse:
        rebased = client.put(
            f"{path}/rebase",
            params={"world_id": "demo-world-a"},
            json={
                "expected_run_revision": created["run_revision"],
                "target_playable_revision": second_revision.revision_n,
                "target_playable_content_sha256": second_revision.content_sha256,
            },
        )
    assert rebased.status_code == 200, rebased.text
    assert parse.call_count == 2
    rebased_record = rebased.json()
    assert rebased_record["world_id"] == "demo-world-a"
    assert rebased_record["run_revision"] == 2
    assert rebased_record["rebased_from_run_revision"] == 1
    assert rebased_record["playable_revision"] == second_revision.revision_n
    assert rebased_record["playable_work_revision_id"] == str(
        second_revision.work_revision_id
    )
    sealed = client.get(
        f"{path}/opening", params={"world_id": "demo-world-a"}
    ).json()["manifest"]
    assert sealed["playable_revision"] == second_revision.revision_n

    progressed = client.put(
        f"{path}/progress",
        params={"world_id": "demo-world-a"},
        json={"expected_run_revision": 2, "progress": gate_progress().model_dump(mode="json")},
    )
    assert progressed.status_code == 200
    before = client.get(path, params={"world_id": "demo-world-a"}).json()

    wrong_world_rebase = client.put(
        f"{path}/rebase",
        params={"world_id": "demo-world-b"},
        json={
            "expected_run_revision": 3,
            "target_playable_revision": second_revision.revision_n,
            "target_playable_content_sha256": second_revision.content_sha256,
        },
    )
    assert wrong_world_rebase.status_code == 404

    target_work_object, third_revision = commit_runbook(
        str(work_object.work_object_id),
        SURVIVING_TARGET_MARKDOWN + "\nA newer exact revision.\n",
        expected_revision=target_work_object.object_revision,
    )
    assert third_revision.revision_n > second_revision.revision_n
    stale = client.put(
        f"{path}/rebase",
        params={"world_id": "demo-world-a"},
        json={
            "expected_run_revision": 1,
            "target_playable_revision": third_revision.revision_n,
            "target_playable_content_sha256": third_revision.content_sha256,
        },
    )
    assert stale.status_code == 409
    after = client.get(path, params={"world_id": "demo-world-a"}).json()
    assert after == before
    assert client.get(
        f"{path}/opening", params={"world_id": "demo-world-a"}
    ).json()["manifest"] == sealed

pytestmark = pytest.mark.usefixtures("application_state_dsn")


def test_latest_adventure_session_is_active_scoped_and_deterministic(
    application_state_dsn: str, client: TestClient
) -> None:
    from unittest.mock import patch
    from apps.live_control_server.services import play_run_registry as registry
    import psycopg

    world = "demo-world-a"
    plan = create_world_plan(title="Adventure", world_id=world)
    plan, revision = commit_plan(
        str(plan.work_object_id), SOURCE_MARKDOWN, expected_world_id=world,
        expected_revision=plan.object_revision,
    )
    path = "/api/live/world-play-runs/v2"
    for run_id in (WORLD_RUN_ID, WORLD_RUN_ID_2):
        created = client.put(f"{path}/{run_id}", params={"world_id": world}, json=_create_body(plan, revision))
        assert created.status_code == 200, created.text

    def runs(**changes):
        params = dict(world_id=world, playable_artifact_id=str(plan.work_object_id), latest_only=True)
        response = client.get(path, params=params | changes)
        assert response.status_code == 200, response.text
        return [item["run_id"] for item in response.json()["records"]]

    from application_state.play.session_review import ReviewCommand, commit_review
    from uuid import uuid4

    def review(action, version):
        commit_review(
            world_id=world, run_id=WORLD_RUN_ID, command_id=str(uuid4()),
            request=ReviewCommand(
                action=action, expected_revision=version, expected_run_revision=1,
                expected_content_sha256=revision.content_sha256, final_thoughts="Private closing text",
            ),
        )

    plan_filter = {"world_id": world, "playable_artifact_id": str(plan.work_object_id)}
    review("end", 0)
    from application_state.play import repository

    with patch.object(repository, "ended_run_ids", side_effect=AssertionError("unexpected review lookup")):
        assert client.get(path, params={**plan_filter, "latest_only": True}).status_code == 200
    resume = {**plan_filter, "view": "resume"}
    assert client.get(path, params={"world_id": world, "view": "resume"}).status_code == 422
    assert client.get(path, params={**resume, "latest_only": False}).status_code == 422
    assert client.get(path, params={**resume, "world_id": "demo-world-b"}).json()["run_id"] is None
    with patch.object(registry, "_world_record", side_effect=AssertionError("unexpected full record")):
        assert client.get(path, params=resume).json() == {**plan_filter, "run_id": WORLD_RUN_ID_2}
    plan_filter["view"] = "chooser"
    assert client.get(path, params={"world_id": world, "view": "chooser"}).status_code == 422
    ended = client.get(path, params=plan_filter)
    assert ended.json()["ended_run_ids"] == [WORLD_RUN_ID]
    assert "Private closing text" not in ended.text
    assert client.get(path, params={**plan_filter, "world_id": "demo-world-b"}).json()["ended_run_ids"] == []
    assert client.get(path, params={**plan_filter, "latest_only": True}).json()["ended_run_ids"] == []
    review("reopen", 1)
    assert client.get(path, params=plan_filter).json()["ended_run_ids"] == []

    library = {"world_id": world, "view": "library"}
    with patch.object(registry, "_world_record", wraps=registry._world_record) as full_record:
        page = client.get(path, params=library).json()
        assert page["has_more"] is False
        rows = page["items"]
        assert [row["run_id"] for row in rows] == [WORLD_RUN_ID_2, WORLD_RUN_ID]
        assert full_record.call_count == 0
        assert runs() == [WORLD_RUN_ID_2]
        assert full_record.call_count == 1
    assert client.get(path, params={**library, "latest_only": False}).status_code == 422
    assert runs(world_id="demo-world-b") == []
    assert runs(playable_artifact_id=str(uuid4())) == []
    assert client.get(path, params={"world_id": world, "latest_only": True}).status_code == 422
    with psycopg.connect(application_state_dsn, autocommit=True) as conn:
        conn.execute("UPDATE play.run SET updated_at=now() WHERE world_id=%s", (world,))
        assert runs() == [WORLD_RUN_ID]
        assert client.get(path, params=resume).json()["run_id"] == WORLD_RUN_ID
        assert runs(latest_only=False) == [WORLD_RUN_ID_2, WORLD_RUN_ID]
        conn.execute("UPDATE play.run SET lifecycle_status='trashed' WHERE run_id=%s", (WORLD_RUN_ID,))
        assert runs() == [WORLD_RUN_ID_2]
        assert client.get(path, params=resume).json()["run_id"] == WORLD_RUN_ID_2
        assert [row["run_id"] for row in client.get(path, params=library).json()["items"]] == [WORLD_RUN_ID_2]
        conn.execute("UPDATE play.run SET rebased_from_run_revision=0 WHERE run_id=%s", (WORLD_RUN_ID_2,))
        assert client.get(path, params=library).status_code == 500
        assert client.get(path, params=resume).status_code == 500
        conn.execute("UPDATE play.run SET rebased_from_run_revision=NULL, run_revision=0 WHERE run_id=%s", (WORLD_RUN_ID_2,))
        assert client.get(path, params=library).status_code == 500
        assert client.get(path, params=resume).status_code == 500
        conn.execute("UPDATE play.run SET run_revision=1 WHERE run_id=%s", (WORLD_RUN_ID_2,))
        conn.execute("DELETE FROM play.run_manifest WHERE run_id=%s", (WORLD_RUN_ID_2,))
        assert client.get(path, params=library).status_code == 500
        assert client.get(path, params=resume).status_code == 500
        assert client.get(path, params={
            "world_id": world, "playable_artifact_id": str(plan.work_object_id), "latest_only": True,
        }).status_code == 500

def test_session_library_pages_survive_ties_and_removed_boundary(application_state_dsn, client, monkeypatch):
    import psycopg
    from apps.live_control_server.services import play_run_registry as registry
    from application_state.play import repository

    world = "demo-world-a"
    path = "/api/live/world-play-runs/v2"
    library = {"world_id": world, "view": "library"}
    plan = create_world_plan(title="Sizzek's Apprentice", world_id=world)
    plan, revision = commit_plan(
        str(plan.work_object_id), SOURCE_MARKDOWN, expected_world_id=world, expected_revision=plan.object_revision,
    )
    ids = sorted(str(uuid4()) for _ in range(3))
    for run_id in ids:
        result = client.put(f"{path}/{run_id}", params={"world_id": world}, json=_create_body(plan, revision))
        assert result.status_code == 200, result.text
    with psycopg.connect(application_state_dsn, autocommit=True) as conn:
        conn.execute("UPDATE play.run SET created_at='2025-01-01 00:00:00.123456+00' WHERE world_id=%s", (world,))
        conn.execute("UPDATE play.run SET created_at=created_at-interval '1 second' WHERE run_id=%s", (ids[0],))
        monkeypatch.setattr(registry, "SESSION_PAGE_SIZE", 1)
        manifests = repository.list_manifests
        batches = []

        def observe(connection, run_ids):
            batches.append([str(key) for key in run_ids])
            return manifests(connection, run_ids)

        monkeypatch.setattr(repository, "list_manifests", observe)
        params = library
        for index, expected in enumerate([ids[1], ids[2], ids[0]]):
            response = client.get(path, params=params)
            assert response.status_code == 200, response.text
            page = response.json()
            assert page["has_more"] is (index < 2)
            row, = page["items"]
            assert row["run_id"] == expected
            params = dict(library, before_created_at=row["created_at"], before_run_id=expected)
            if index == 0:
                conn.execute("UPDATE play.run SET lifecycle_status='trashed' WHERE run_id=%s", (expected,))
        assert batches == [ids[1:], [ids[2], ids[0]], [ids[0]]]
        assert client.get(path, params=params).json() == {"items": [], "has_more": False}
        for key in ("before_created_at", "before_run_id", "view"):
            assert client.get(path, params={k:v for k,v in params.items() if k != key}).status_code == 422
        assert client.get(path, params=dict(params, before_created_at="2025-01-01T00:00:00")).status_code == 422

        from application_state.play.service import guest_example

        batches.clear()
        assert guest_example(world) is None
        conn.execute("UPDATE play.run SET lifecycle_status='trashed' WHERE world_id=%s", (world,))
        assert guest_example(world) == (plan.work_object_id, plan.object_revision)
        assert batches == []
