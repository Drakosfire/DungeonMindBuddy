"""Authenticated empty World opening, interrupted binding and first real record edit."""

import pytest
from dungeonmind.infrastructure.postgres import vnext_knowledge
from dungeonmind.infrastructure.postgres.record_head import read_record_head_if_active
from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.live_control_server import config
from apps.live_control_server.routes import world_containers
from apps.live_control_server.services import world_graph_binding
from apps.live_control_server.services.world_container_registry import (
    create_world_container, get_world_container,
)
from tests.test_demo_j1_native_world_source_admission import _admit, _committed_source, native
from tests.test_native_recap_source_admission import native_core_dsn as native_core_dsn
from tests.test_world_graph_binding import LOCAL_TOKEN, _enable_local_auth


@pytest.mark.parametrize("selection", ["records", "snapshots"])
def test_open_reserved_world_and_save_first_page(
    application_state_dsn, native_core_dsn, tmp_path, monkeypatch, selection,
):
    _enable_local_auth(monkeypatch)
    monkeypatch.setenv(config.WORLD_GRAPH_AUTHORITY_DATABASE_URL_ENV, native_core_dsn)
    monkeypatch.setenv(config.MANAGED_WORLD_DATA_ROOT_ENV, str(tmp_path))
    monkeypatch.setenv("DMB_DEPLOYMENT_ENVIRONMENT", "local")
    monkeypatch.setenv("DMB_AUTH_MODE", "local_operator")
    world = create_world_container(name="Opening test")
    space = world.native_graph_binding.native_world_id
    repo = native._repository()
    path = "/api/live/world-containers/initialize-graph?managed_world_id=" + world.world_id
    auth = {"Authorization": f"Bearer {LOCAL_TOKEN}"}
    app = FastAPI()
    app.include_router(world_containers.router)

    def forbidden(*args, **kwargs):
        pytest.fail("snapshot publication or whole graph read")

    def lost(*args, **kwargs):
        raise world_graph_binding.WorldGraphBindingError("interrupted", status_code=503)

    if selection == "records":
        monkeypatch.setattr(vnext_knowledge, "_insert_revision", forbidden)
        monkeypatch.setattr(vnext_knowledge, "_insert_artifact", forbidden)

    with TestClient(app, client=("127.0.0.1", 50000)) as client:
        assert client.post(path).status_code == 401
        monkeypatch.setenv(config.NEW_WORLD_GRAPH_STORAGE_ENV, "unknown")
        assert client.post(path, headers=auth).status_code == 503
        assert repo.get_head(space) is None
        monkeypatch.setenv(config.NEW_WORLD_GRAPH_STORAGE_ENV, selection)
        with monkeypatch.context() as failure:
            failure.setattr(world_graph_binding, "_save_binding_record", lost)
            assert client.post(path, headers=auth).status_code == 503
        initial = repo.get_head(space)
        assert initial is not None
        assert get_world_container(world.world_id).native_graph_binding.status == "provisioning"
        opposite = "snapshots" if selection == "records" else "records"
        monkeypatch.setenv(config.NEW_WORLD_GRAPH_STORAGE_ENV, opposite)
        opened = client.post(path, headers=auth)
        assert opened.status_code == 200, opened.text
        assert client.post(path, headers=auth).status_code == 200
        assert repo.get_head(space) == initial
        assert len(repo.head_events(space)) == 1
    active = get_world_container(world.world_id)
    assert active.native_graph_binding.initialization_revision_id == initial.head_revision_id
    assert active.native_graph_binding.status == "active"
    head = read_record_head_if_active(
        repo._database, space_id=space, expected_revision_id=initial.head_revision_id,
        authorize=lambda _, target, pin: (target, pin) == (space, initial.head_revision_id),
    )
    assert (head is not None) == (selection == "records")
    if head is not None:
        monkeypatch.setattr(type(repo), "get_revision", forbidden)
    _, page = _committed_source(tmp_path, world=active, provisioned=True, markdown="One town.\n")
    saved = _admit(tmp_path, page.document_id)
    assert saved.state == "admitted"
    assert _admit(tmp_path, page.document_id) == saved
    assert repo.get_head(space).head_revision_id == saved.published_revision_id
    assert len(repo.head_events(space)) == 2


@pytest.mark.parametrize("choice", [None, "records"])
def test_deployment_passes_storage_choice_and_defaults_to_snapshots(monkeypatch, tmp_path, choice):
    import json
    import os
    from pathlib import Path
    import re
    import shutil
    import subprocess

    if not shutil.which("docker") or subprocess.run(
        ["docker", "compose", "version"], capture_output=True,
    ).returncode:
        pytest.skip("requires Docker Compose for offline configuration rendering")
    compose = Path(__file__).resolve().parents[1] / "deploy/production/compose.production.yaml"
    key = config.NEW_WORLD_GRAPH_STORAGE_ENV
    env = {name: "fixture" for name in re.findall(r"\$\{([A-Z0-9_]+):\?", compose.read_text())}
    env.update(PATH=os.environ["PATH"], BUDDY_PERSISTENT_ROOT=str(tmp_path))
    if choice:
        env[key] = choice
    rendered = subprocess.check_output(
        ["docker", "compose", "--env-file", os.devnull, "-f", str(compose), "config", "--format", "json"],
        cwd=tmp_path, env=env,
    )
    actual = json.loads(rendered)["services"]["buddy"]["environment"][key]
    assert actual == (choice or "snapshots")
    monkeypatch.setenv(key, actual)
    assert config.new_world_record_storage() == (choice == "records")
