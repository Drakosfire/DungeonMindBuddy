"""World Trash boundaries against Content and Play storage."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from apps.live_control_server.routes import workspace_lifecycle as routes
from apps.live_control_server.services.world_container_registry import (
    create_world_container,
)
from apps.live_control_server.services.workspace_document_registry import (
    create_workspace_document,
    get_workspace_document,
    list_workspace_documents,
)
from tests.application_state.test_play_run_editions_postgres import (
    WORLD,
    create_source_run,
    read,
)

TOKEN = "synthetic-trash-test-operator-00000000"
HEADERS = {"Authorization": f"Bearer {TOKEN}"}
BASE = "/api/live/world-workspace"


@pytest.fixture
def api(tmp_path, monkeypatch, application_state_dsn):
    monkeypatch.setenv("DMB_AGENT_GRAPH_AUTH_MODE", "local_operator")
    monkeypatch.setenv("DMB_AGENT_GRAPH_AUTH_ENVIRONMENT", "local")
    monkeypatch.setenv("DMB_AGENT_GRAPH_LOCAL_OPERATOR_TOKEN", TOKEN)
    world = create_world_container(name="Edition Test World")
    assert world.world_id == WORLD
    create_world_container(name="Other World")
    monkeypatch.setattr(routes, "_root", lambda: tmp_path)
    app = FastAPI()
    app.include_router(routes.router)
    return TestClient(app, client=("127.0.0.1", 45000))


def source(root: Path, *, world=WORLD):
    return create_workspace_document(
        root,
        title="Media acceptance",
        campaign_id=world,
        world_id=world,
        kind="worldbuilding_source",
        source_domain="worldbuilding",
        document_class="location",
        authority_state="draft",
        visibility_state="internal",
    )


def test_auth_owner_and_revision_reject_before_document_effects(api, tmp_path):
    doc = source(tmp_path)
    path = f"{BASE}/documents/{doc.document_id}/trash"
    body = {"expected_revision": doc.revision}
    assert api.get(BASE + "/trash", params={"world_id": WORLD}).status_code == 401
    assert api.post(path, params={"world_id": WORLD}, json=body).status_code == 401
    assert (
        api.post(
            path, params={"world_id": "other-world"}, json=body, headers=HEADERS
        ).status_code
        == 404
    )
    assert (
        api.post(
            path,
            params={"world_id": WORLD},
            json={"expected_revision": 99},
            headers=HEADERS,
        ).status_code
        == 409
    )
    assert (
        api.post(
            path,
            params={"world_id": WORLD},
            json={"expected_revision": True},
            headers=HEADERS,
        ).status_code
        == 422
    )
    assert get_workspace_document(tmp_path, doc.document_id) == doc


def test_build_trash_restore_keeps_source_bytes_and_separately_owned_media(
    api, tmp_path
):
    doc = source(tmp_path)
    foreign = source(tmp_path, world="other-world")
    from application_state.content import pages

    _, saved = pages.commit_page(
        doc.document_id, "# Media acceptance\r\n\r\n![Map](dmb-media:73b40978-e638-4ab3-992d-5dc493e8d229)\r\n",
        world_id=WORLD, expected_revision=doc.revision, expected_working_copy_revision=None,
    )
    doc = get_workspace_document(tmp_path, doc.document_id)

    def saved_revision():
        return pages.read_revision(
            doc.document_id, world_id=WORLD, revision_n=saved.revision_n, expected_sha256=saved.content_sha256,
        )

    asset = tmp_path / "out" / "media" / "shared-sentinel.png"
    asset.parent.mkdir(parents=True, exist_ok=True)
    asset.write_bytes(b"owned independently")
    path = f"{BASE}/documents/{doc.document_id}"
    moved = api.post(
        path + "/trash",
        params={"world_id": WORLD},
        json={"expected_revision": doc.revision},
        headers=HEADERS,
    )
    assert moved.status_code == 200, moved.text
    moved = moved.json()
    assert moved["status"] == "trashed"
    assert moved["revision"] == doc.revision + 1
    inventory = api.get(BASE + "/trash", params={"world_id": WORLD}, headers=HEADERS)
    assert inventory.status_code == 200, inventory.text
    assert [item["id"] for item in inventory.json()["items"]] == [doc.document_id]
    assert inventory.json()["items"][0]["status"] == "trashed"
    assert doc.document_id not in [
        item.document_id for item in list_workspace_documents(tmp_path)
    ]
    assert get_workspace_document(tmp_path, foreign.document_id) == foreign
    assert saved_revision() == saved
    assert asset.read_bytes() == b"owned independently"
    restored = api.post(
        path + "/restore",
        params={"world_id": WORLD},
        json={"expected_revision": moved["revision"]},
        headers=HEADERS,
    )
    assert restored.status_code == 200, restored.text
    assert get_workspace_document(tmp_path, doc.document_id).status == "active"
    assert saved_revision() == saved
    assert asset.read_bytes() == b"owned independently"
    assert (
        api.get(BASE + "/trash", params={"world_id": WORLD}, headers=HEADERS).json()[
            "items"
        ]
        == []
    )


def test_plan_trash_preserves_existing_pinned_session_and_history(api, tmp_path):
    obj, pin, aggregate = create_source_run()
    run = aggregate.run
    path = f"{BASE}/documents/{obj.work_object_id}"
    moved = api.post(
        path + "/trash",
        params={"world_id": WORLD},
        json={"expected_revision": obj.object_revision},
        headers=HEADERS,
    )
    assert moved.status_code == 200, moved.text
    assert read(run.run_id).markdown == pin.markdown
    trash = api.get(
        BASE + "/trash", params={"world_id": WORLD}, headers=HEADERS
    ).json()["items"]
    assert len(trash) == 1 and trash[0]["surface"] == "plan"
    assert (
        api.post(
            path + "/restore",
            params={"world_id": WORLD},
            json={"expected_revision": moved.json()["revision"]},
            headers=HEADERS,
        ).status_code
        == 200
    )
    assert read(run.run_id).markdown == pin.markdown


def test_session_route_requires_both_revisions_and_preserves_history(api):
    _, pin, aggregate = create_source_run()
    run = aggregate.run
    path = f"{BASE}/sessions/{run.run_id}"
    body = {"expected_revision": run.run_revision, "expected_content_revision": 0}
    assert (
        api.post(path + "/trash", params={"world_id": WORLD}, json=body).status_code
        == 401
    )
    assert (
        api.post(
            path + "/trash",
            params={"world_id": "other-world"},
            json=body,
            headers=HEADERS,
        ).status_code
        == 404
    )
    assert (
        api.post(
            path + "/trash",
            params={"world_id": WORLD},
            json={"expected_revision": run.run_revision},
            headers=HEADERS,
        ).status_code
        == 422
    )
    moved = api.post(
        path + "/trash", params={"world_id": WORLD}, json=body, headers=HEADERS
    )
    assert moved.status_code == 200, moved.text
    assert read(run.run_id).markdown == pin.markdown
    inventory = api.get(
        BASE + "/trash", params={"world_id": WORLD}, headers=HEADERS
    ).json()["items"]
    assert (
        len(inventory) == 1
        and inventory[0]["surface"] == "play"
        and inventory[0]["content_revision"] == 0
    )
    assert (
        api.post(
            path + "/restore",
            params={"world_id": WORLD},
            json={**body, "expected_revision": moved.json()["revision"]},
            headers=HEADERS,
        ).status_code
        == 200
    )
    assert read(run.run_id).markdown == pin.markdown

pytestmark = pytest.mark.usefixtures("application_state_dsn")


def test_session_delete_verifies_scope_revision_and_keeps_source(api):
    from tests.application_state.test_play_run_editions_postgres import save, request_for
    from application_state.unit_of_work import checked_unit_of_work
    obj, pin, aggregate = create_source_run()
    run_id = aggregate.run.run_id
    path = f"{BASE}/sessions/{run_id}"
    args = {"params": {"world_id": WORLD}, "headers": HEADERS}
    assert api.get(path + "/deletion", params=args["params"]).status_code == 401
    assert api.get(path + "/deletion", params={"world_id": "other-world"}, headers=HEADERS).status_code == 404
    preview = api.get(path + "/deletion", **args)
    assert preview.status_code == 200, preview.text
    token = preview.json()["confirmation"]
    assert api.post(path + "/delete", json={}, **args).status_code == 422
    save(run_id, request_for(read(run_id)))
    assert api.post(path + "/delete", json={"confirmation": token}, **args).status_code == 409
    assert "Live detail" in read(run_id).markdown
    token = api.get(path + "/deletion", **args).json()["confirmation"]
    deleted = api.post(path + "/delete", json={"confirmation": token}, **args)
    assert deleted.status_code == 200, deleted.text
    assert deleted.json()["deleted"] is True
    assert api.get(path + "/deletion", **args).status_code == 404
    with checked_unit_of_work() as conn:
        for table in ("run", "run_manifest", "run_edition", "run_edition_revision"):
            assert not conn.execute(f"SELECT 1 FROM play.{table} WHERE run_id=%s", (run_id,)).fetchone()
        assert conn.execute("SELECT markdown FROM content.work_revision WHERE work_revision_id=%s",
                            (pin.work_revision_id,)).fetchone() == (pin.markdown,)


def test_permanent_adventure_deletion(api):
    from application_state.content.service import create_world_plan, commit_plan
    from application_state.unit_of_work import checked_unit_of_work
    from tests.application_state.test_play_run_editions_postgres import V2_SOURCE_MARKDOWN

    plan = create_world_plan(title="Disposable", world_id=WORLD)
    path = f"{BASE}/adventures/{plan.work_object_id}"
    params = {"world_id": WORLD}
    preview = path + "/deletion"
    assert api.get(preview, params=params).status_code == 401
    assert api.get(preview, params={"world_id": "other-world"}, headers=HEADERS).status_code == 404
    old = api.get(preview, params=params, headers=HEADERS).json()["confirmation"]
    commit_plan(str(plan.work_object_id), V2_SOURCE_MARKDOWN, expected_revision=plan.object_revision)
    def remove(token):
        return api.post(path + "/delete", params=params, headers=HEADERS, json={"confirmation": token})
    assert remove(old).status_code == 409
    current = api.get(preview, params=params, headers=HEADERS).json()["confirmation"]
    assert remove(current).json()["deleted"] is True
    assert remove(current).status_code == 404
    with checked_unit_of_work() as conn:
        for table in ("work_object", "work_revision", "working_copy"):
            assert not conn.execute(f"SELECT 1 FROM content.{table} WHERE work_object_id=%s", (plan.work_object_id,)).fetchone()
    linked, _, run = create_source_run()
    assert api.get(f"{BASE}/adventures/{linked.work_object_id}/deletion", params=params, headers=HEADERS).status_code == 409
    assert read(run.run.run_id)


def test_adventure_deletion_late_denial_rolls_back(api):
    from application_state.content.deletion import document_deletion
    from application_state.content.service import create_world_plan, commit_plan
    from tests.application_state.test_play_run_editions_postgres import V2_SOURCE_MARKDOWN

    plan = create_world_plan(title="Keep this", world_id=WORLD)
    commit_plan(str(plan.work_object_id), V2_SOURCE_MARKDOWN, expected_revision=plan.object_revision)
    keys = dict(world_id=WORLD, document_id=plan.work_object_id)
    preview = document_deletion(page=False, **keys, authorize=lambda: None)
    checks = iter([True, False])

    def authorize():
        if not next(checks):
            raise PermissionError()

    with pytest.raises(PermissionError):
        document_deletion(page=False, **keys, authorize=authorize, confirmation=preview["confirmation"])
    assert document_deletion(page=False, **keys, authorize=lambda: None) == preview


def test_page_delete_queues_support_withdrawal(api, tmp_path):
    from application_state.content import pages
    from application_state.unit_of_work import checked_unit_of_work

    page = source(tmp_path)
    ident = page.document_id
    params = {"world_id": WORLD}
    path = f"{BASE}/pages/{ident}"
    assert api.get(f"{BASE}/adventures/{ident}/deletion", headers=HEADERS, params=params).status_code == 404
    pages.commit_page(ident, "# Location", world_id=WORLD, expected_revision=page.revision,
                      expected_working_copy_revision=None)
    def preview():
        response = api.get(path + "/deletion", headers=HEADERS, params=params)
        assert response.status_code == 200, response.text
        return response.json()

    def remove(review):
        return api.post(path + "/delete", headers=HEADERS, params=params,
                        json={"confirmation": review["confirmation"]})

    old = preview()
    pages.save_draft(ident, "# Location changed", world_id=WORLD, expected_revision=old["revision"],
                     expected_working_copy_revision=pages.snapshot_page(ident, world_id=WORLD).working_copy_revision)
    assert remove(old).status_code == 409
    result = remove(preview())
    assert result.status_code == 200, result.text
    with checked_unit_of_work() as conn:
        assert conn.execute(
            "SELECT status, revision_id FROM ingest.document_support_work WHERE world_id=%s AND source_id=%s",
            (WORLD, ident),
        ).fetchone() == ("deleted", None)
        for table in ("work_object", "work_revision", "working_copy", "page_metadata"):
            assert not conn.execute(f"SELECT 1 FROM content.{table} WHERE work_object_id=%s", (ident,)).fetchone()


def test_trash_reads_discarded_pages_only_from_selected_world(api, tmp_path, monkeypatch):
    from application_state.content import pages

    docs = [source(tmp_path, world=world) for world in (WORLD, "other-world")]
    for doc in docs:
        moved = api.post(
            f"{BASE}/documents/{doc.document_id}/trash",
            params={"world_id": doc.world_id},
            json={"expected_revision": doc.revision},
            headers=HEADERS,
        )
        assert moved.status_code == 200, moved.text

    read = pages.page_inventory
    loaded = []

    def inventory(**filters):
        rows = read(**filters)
        loaded.extend(row.page.world_id for row in rows)
        return rows

    monkeypatch.setattr(pages, "page_inventory", inventory)
    for doc in docs:
        loaded.clear()
        response = api.get(BASE + "/trash", params={"world_id": doc.world_id}, headers=HEADERS)
        assert response.status_code == 200, response.text
        assert [item["id"] for item in response.json()["items"]] == [doc.document_id]
        assert loaded == [doc.world_id]
