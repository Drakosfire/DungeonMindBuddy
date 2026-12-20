"""Historical World Plan actions remain readable after retiring the standalone writer."""
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID
from hashlib import sha256

import psycopg
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.live_control_server.config import MANAGED_WORLD_DATA_ROOT_ENV
from apps.live_control_server.routes import live, workspace_documents
from apps.live_control_server.services import plan_document_edit_proposal as service
from apps.live_control_server.services.workspace_document_registry import WorldOwnedCommittedRevisionV2


def _authority(
    monkeypatch: pytest.MonkeyPatch,
    *,
    world_id: str = "world-1",
    document_world_id: str = "world-1",
    kind: str = "plan",
    status: str = "active",
    revision: int = 2,
    saved_markdown: str = "SAVED SERVER PROSE",
):
    world = SimpleNamespace(world_id=world_id)
    snapshot = WorldOwnedCommittedRevisionV2(
        world_id=document_world_id,
        document_id="plan-1",
        kind=kind,
        status=status,
        object_revision=revision,
        work_revision_id=str(UUID("00000000-0000-4000-8000-000000000001")),
        revision_n=3,
        markdown=saved_markdown,
        content_sha256=sha256(saved_markdown.encode()).hexdigest(),
        title="Plan",
    )
    monkeypatch.setattr(service, "get_world_container", lambda *_: world)
    monkeypatch.setattr(service, "get_committed_playable_revision", lambda *_args, **_kwargs: snapshot)


def test_raw_action_status_database_error_returns_stable_503(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _authority(monkeypatch)

    class _BrokenStore:
        def list_status(self, _basis):
            raise psycopg.OperationalError("test connection failure")

    monkeypatch.setattr(service, "PlanActionDialogueService", _BrokenStore)
    with pytest.raises(service.PlanDocumentEditProposalError) as caught:
        service.get_world_plan_action_projection(
            root=tmp_path,
            world_id="world-1",
            document_id="plan-1",
        )

    assert caught.value.status_code == 503
    assert caught.value.code == "action_store_unavailable"


def _client(monkeypatch: pytest.MonkeyPatch, root: Path) -> TestClient:
    monkeypatch.setattr(workspace_documents, "repo_root", lambda: root)
    monkeypatch.setattr(live, "repo_root", lambda: root)
    app = FastAPI()
    app.include_router(workspace_documents.router)
    app.include_router(live.router)
    return TestClient(app)


def test_world_plan_edit_routes_reject_invalid_explicit_world_root(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = _client(monkeypatch, tmp_path)
    monkeypatch.setenv(MANAGED_WORLD_DATA_ROOT_ENV, str(tmp_path / "missing"))

    assert client.post("/api/live/world-plan-edit/propose", json={}).status_code == 404
    actions = client.get(
        "/api/live/world-plan-edit/actions",
        params={"world_id": "world-1", "document_id": "plan-1"},
    )

    assert actions.status_code == 503
    assert actions.json()["detail"] == "Managed World storage is unavailable."


@pytest.mark.parametrize("proposal", [True, False])
def test_read_prior_consultation_targets_without_dispatch(application_state_dsn, proposal):
    from tests.application_state.test_plan_action_consultation import (
        _new_world_conversation, complete_action, reservation,
    )
    from apps.live_control_server.services.plan_action_consultation import project_plan_action_source_targets

    store = service.PlanActionDialogueService()
    request = reservation()
    pointer = _new_world_conversation(request.basis.world_id)
    action, _ = store.reserve(request.model_copy(update={"expected_world_pointer": pointer}))
    complete_action(store, action, proposal=proposal,
        origin_conversation_id=pointer.active_conversation_id, origin_pointer_revision=pointer.revision)
    page = store.list_conversation_status(request.basis.world_id, pointer.active_conversation_id)
    saved, = page.actions
    assert saved.action_id == action.action_id
    targets = project_plan_action_source_targets(saved)
    assert any(row["source_read_id"] == "source-read:authored" for row in targets)
    assert all("source_uri" not in row and "text" not in row for row in targets)
