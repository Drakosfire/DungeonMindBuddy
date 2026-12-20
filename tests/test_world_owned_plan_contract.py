from __future__ import annotations

from tests.application_state.world_catalog_fixtures import world_snapshot

from pathlib import Path

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from pydantic import ValidationError

from application_state.content.service import create_world_plan
from apps.live_control_server.config import MANAGED_WORLD_DATA_ROOT_ENV
from apps.live_control_server.routes import live
from apps.live_control_server.routes import workspace_documents
from apps.live_control_server.services.workspace_document_registry import (
    CreateWorldOwnedPlanRequestV2,
)
from apps.live_control_server.services.world_container_registry import create_world_container


def test_managed_world_plan_context_v2_is_exact_and_non_authoritative(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    world = create_world_container(name="Plan Contract World")
    monkeypatch.setattr(live, "repo_root", lambda: tmp_path)

    response = live.get_live_plan_view(world_id=world.world_id, scope_mode="world")

    assert response["schema_version"] == "dmb_managed_world_plan_context_v2"
    assert response["scope_mode"] == "world"
    assert response["world_id"] == world.world_id
    assert response["campaign_id"] is None
    assert response["session"] is None
    assert response["authoritative"] is False
    assert response["derived_from"] == ["managed_world_container"]
    assert response["timeline"] == []


def test_legacy_managed_plan_context_remains_v1_compatibility_shape(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    world = create_world_container(name="Plan Contract World")
    monkeypatch.setattr(live, "repo_root", lambda: tmp_path)

    response = live.get_live_plan_view(world_id=world.world_id)

    assert response["schema_version"] == "dmb_managed_world_plan_context_v1"
    assert response["campaign_id"] == world.world_id
    assert response["session"] == 0


def test_world_context_requires_exact_world_id() -> None:
    with pytest.raises(HTTPException) as error:
        live.get_live_plan_view(world_id=None, scope_mode="world")
    assert error.value.status_code == 422


def _client(monkeypatch: pytest.MonkeyPatch, root: Path) -> TestClient:
    monkeypatch.setattr(workspace_documents, "repo_root", lambda: root)
    app = FastAPI()
    app.include_router(workspace_documents.router)
    app.include_router(live.router)
    return TestClient(app)


def test_world_plan_create_rejects_mixed_scope_fields_before_effects(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    called = False

    def unexpected_create(*args, **kwargs):
        nonlocal called
        called = True
        raise AssertionError("invalid mixed-scope body reached create")

    monkeypatch.setattr(workspace_documents, "repo_root", lambda: tmp_path)
    monkeypatch.setattr(workspace_documents, "create_world_owned_plan_v2", unexpected_create)
    client = _client(monkeypatch, tmp_path)
    response = client.post(
        "/api/live/workspace-documents/world-plans",
        json={
            "schema_version": "dmb_workspace_document_create_v2",
            "scope_mode": "world",
            "world_id": "world-a",
            "title": "Plan",
            "campaign_id": "campaign-b",
            "kind": "runbook",
            "target_session": 7,
        },
    )

    assert response.status_code == 422
    assert called is False


def test_world_plan_inventory_rejects_campaign_selector(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = _client(monkeypatch, tmp_path)
    response = client.get(
        "/api/live/workspace-documents/world-plans",
        params={"world_id": "world-a", "campaign_id": "campaign-b"},
    )

    assert response.status_code == 422


def test_world_plan_inventory_and_create_use_managed_root_with_app_state_identity(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    application_state_dsn: str,
) -> None:
    code_root = tmp_path / "code"
    managed_root = tmp_path / "operator-data"
    code_root.mkdir()
    managed_root.mkdir()
    monkeypatch.setenv(MANAGED_WORLD_DATA_ROOT_ENV, str(managed_root))

    world = create_world_container(name="Split Root Plan World")
    registry_bytes_before = world_snapshot()
    existing = create_world_plan(title="Existing saved Plan", world_id=world.world_id)
    client = _client(monkeypatch, code_root)

    listed = client.get(
        "/api/live/workspace-documents/world-plans",
        params={"world_id": world.world_id},
    )
    assert listed.status_code == 200, listed.text
    assert [row["document_id"] for row in listed.json()["records"]] == [
        str(existing.work_object_id)
    ]

    created = client.post(
        "/api/live/workspace-documents/world-plans",
        json={
            "schema_version": "dmb_workspace_document_create_v2",
            "scope_mode": "world",
            "world_id": world.world_id,
            "title": "Created from split-root checkout",
        },
    )
    assert created.status_code == 200, created.text
    assert created.json()["world_id"] == world.world_id

    listed_after_create = client.get(
        "/api/live/workspace-documents/world-plans",
        params={"world_id": world.world_id},
    )
    assert listed_after_create.status_code == 200, listed_after_create.text
    assert {row["document_id"] for row in listed_after_create.json()["records"]} == {
        str(existing.work_object_id),
        created.json()["document_id"],
    }
    assert world_snapshot() == registry_bytes_before
    assert not (code_root / "out/registries/world_containers.json").exists()

    unknown = client.get(
        "/api/live/workspace-documents/world-plans",
        params={"world_id": "missing-world"},
    )
    assert unknown.status_code == 404


def test_world_plan_inventory_rejects_unavailable_managed_root(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    code_root = tmp_path / "code"
    code_root.mkdir()
    monkeypatch.setenv(
        MANAGED_WORLD_DATA_ROOT_ENV, str(tmp_path / "missing-operator-data")
    )
    client = _client(monkeypatch, code_root)

    response = client.get(
        "/api/live/workspace-documents/world-plans",
        params={"world_id": "known-world"},
    )

    assert response.status_code == 503


def test_world_plan_inventory_defaults_to_code_root_when_managed_root_is_unset(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    application_state_dsn: str,
) -> None:
    monkeypatch.delenv(MANAGED_WORLD_DATA_ROOT_ENV, raising=False)
    world = create_world_container(name="Default Root Plan World")
    plan = create_world_plan(title="Default-root Plan", world_id=world.world_id)
    client = _client(monkeypatch, tmp_path)

    response = client.get(
        "/api/live/workspace-documents/world-plans",
        params={"world_id": world.world_id},
    )

    assert response.status_code == 200, response.text
    assert [row["document_id"] for row in response.json()["records"]] == [
        str(plan.work_object_id)
    ]


def test_create_world_owned_plan_request_forbids_ignored_fields() -> None:
    with pytest.raises(ValidationError):
        CreateWorldOwnedPlanRequestV2.model_validate(
            {
                "world_id": "world-a",
                "title": "Plan",
                "campaign_id": "campaign-b",
            }
        )


def test_world_plan_revision_and_mutation_routes_emit_v2_and_reject_session(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    application_state_dsn: str,
) -> None:
    world = create_world_container(name="Revision route world")
    client = _client(monkeypatch, tmp_path)
    created = client.post(
        "/api/live/workspace-documents/world-plans",
        json={
            "schema_version": "dmb_workspace_document_create_v2",
            "scope_mode": "world",
            "world_id": world.world_id,
            "title": "Plan",
        },
    )
    assert created.status_code == 200
    record = created.json()
    document_id = record["document_id"]

    prepared = client.post(
        "/api/live/tiptap/markdown-write/prepare",
        json={
            "schema_version": "dmb_tiptap_markdown_write_prepare_v2",
            "scope_mode": "world",
            "world_id": world.world_id,
            "document_id": document_id,
            "markdown": "# Saved Plan\n",
            "expected_revision": record["revision"],
        },
    )
    assert prepared.status_code == 200
    body = prepared.json()
    committed = client.post(
        "/api/live/tiptap/markdown-write/commit",
        json={
            "schema_version": "dmb_tiptap_markdown_write_commit_v2",
            "scope_mode": "world",
            "world_id": world.world_id,
            "document_id": document_id,
            "markdown": "# Saved Plan\n",
            "expected_revision": body["registry_revision"],
            "writer_confirm_token": body["writer_confirm_token"],
        },
    )
    assert committed.status_code == 200

    for path in (
        f"/api/live/workspace-documents/{document_id}/committed-revision",
        f"/api/live/workspace-documents/{document_id}/committed-revision/1",
    ):
        revision_response = client.get(path)
        assert revision_response.status_code == 200
        revision = revision_response.json()
        assert revision["schema_version"] == "dmb_workspace_committed_revision_v2"
        assert revision["world_id"] == world.world_id
        assert revision["campaign_id"] is None
        assert committed.json()["work_revision_id"] == revision["work_revision_id"]
        assert committed.json()["revision_n"] == revision["revision_n"]
        assert committed.json()["normalized_content_sha256"] == revision["content_sha256"]

    current = client.get(f"/api/live/workspace-documents/{document_id}").json()
    patched = client.patch(
        f"/api/live/workspace-documents/{document_id}",
        json={"title": "Renamed Plan", "expected_revision": current["revision"]},
    )
    assert patched.status_code == 200
    assert patched.json()["schema_version"] == "dmb_world_owned_plan_record_v2"

    current = patched.json()
    wrong_session = client.patch(
        f"/api/live/workspace-documents/{document_id}",
        json={"target_session": 7, "expected_revision": current["revision"]},
    )
    assert wrong_session.status_code == 422
    after_rejection = client.get(
        f"/api/live/workspace-documents/{document_id}/snapshot"
    ).json()
    assert after_rejection["record"]["target_session"] is None
    assert after_rejection["record"]["revision"] == current["revision"]

    discarded = client.post(
        f"/api/live/workspace-documents/{document_id}/discard",
        json={"expected_revision": current["revision"]},
    )
    assert discarded.status_code == 200
    assert discarded.json()["schema_version"] == "dmb_world_owned_plan_record_v2"
    restored = client.post(
        f"/api/live/workspace-documents/{document_id}/restore",
        json={"expected_revision": discarded.json()["revision"]},
    )
    assert restored.status_code == 200
    assert restored.json()["schema_version"] == "dmb_world_owned_plan_record_v2"
    assert restored.json()["world_id"] == world.world_id



pytestmark = pytest.mark.usefixtures("application_state_dsn")


def test_plan_options_match_active_world_inventory_with_tied_drafts(
    tmp_path: Path, application_state_dsn: str,
) -> None:
    from application_state.content.service import checked_unit_of_work, create_world_runbook
    from apps.live_control_server.services.workspace_document_registry import (
        get_world_plan_options, list_world_owned_plans_v2,
    )

    world = create_world_container(name="Picker").world_id
    other = create_world_container(name="Other").world_id
    create_world_plan(title="Other", world_id=other)
    create_world_runbook(title="Runbook", world_id=world)
    discarded = create_world_plan(title="Discarded", world_id=world)
    drafts = [create_world_plan(title="Same title", world_id=world) for _ in range(2)]
    with checked_unit_of_work() as conn:
        conn.execute(
            "UPDATE content.work_object SET status = 'discarded' WHERE work_object_id = %s",
            (discarded.work_object_id,),
        )
        conn.execute(
            "UPDATE content.work_object SET updated_at = now(), object_revision = 7 WHERE world_id = %s",
            (world,),
        )

    options = get_world_plan_options(world).records
    full = list_world_owned_plans_v2(tmp_path, world_id=world).records
    assert [r.document_id for r in options] == sorted(
        (str(d.work_object_id) for d in drafts), reverse=True,
    )
    assert [r.model_dump() for r in options] == [
        r.model_dump(include={"document_id", "title", "revision"}) for r in full
    ]


@pytest.mark.parametrize("view", ["inventory", "options", "search"])
def test_plan_listing_checks_existing_world_on_the_content_connection(view, tmp_path):
    from application_state.storage_observation import observe_storage
    from apps.live_control_server.services.workspace_document_registry import (
        WorkspaceDocumentRegistryError, get_world_plan_options, list_world_owned_plans_v2,
    )

    def read(world_id):
        if view == "options":
            return get_world_plan_options(world_id)
        query = "Missing" if view == "search" else None
        return list_world_owned_plans_v2(tmp_path, world_id=world_id, title_query=query)

    world = create_world_container(name="Empty").world_id
    with observe_storage() as counters:
        assert read(world).records == []
    assert counters["connection"].count == 1
    assert counters["sql_select"].count == 3
    for invalid, status in [("unknown-world", 404), ("../invalid", 422)]:
        with pytest.raises(WorkspaceDocumentRegistryError) as error:
            read(invalid)
        assert error.value.status_code == status
