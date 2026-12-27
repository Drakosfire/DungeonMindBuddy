"""The private Adventure ledger through its mounted HTTP and PostgreSQL boundaries."""

from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient

from apps.live_control_server.main import create_app
from apps.live_control_server.services.dms_principal import DmsPrincipal
from tests.application_state.test_world_catalog_postgres import _catalog, stamp_dsn

ORIGIN = "https://buddy.dungeonmind.net"
OWNER = {"Origin": ORIGIN, "X-Test-Subject": "gm"}
WORLD = "/api/live/worlds/lantern-reach/loose-ends"
OTHER_WORLD = "/api/live/worlds/river-reach/loose-ends"


def _client(monkeypatch):
    monkeypatch.setenv("DMB_DEPLOYMENT_ENVIRONMENT", "production")
    monkeypatch.setenv("DMB_AUTH_MODE", "hosted_dms")
    monkeypatch.setenv("DMB_HOSTED_WORLD_ACCESS_JSON", '{"lantern-reach":["gm","player"],"river-reach":["gm"]}')
    monkeypatch.setenv("AUTH_TRUSTED_FRONTEND_ORIGINS", ORIGIN)
    app = create_app()

    async def principal(request):
        subject = request.headers.get("x-test-subject")
        return DmsPrincipal(subject=subject) if subject else None

    app.state.dms_principal_resolver = principal
    return TestClient(app, base_url=ORIGIN)


def _seed(dsn):
    with psycopg.connect(dsn) as conn:
        for world in ("lantern-reach", "river-reach"):
            conn.execute("""
                INSERT INTO workspace.managed_world (world_id, name, source_root_relpath, created_at, owner_subject, revision)
                VALUES (%s, %s, %s, '2026-01-01', 'gm', 1)
                """, (world, world, f"corpus/{world}-markdown"))


def _change(client, body):
    response = client.post(WORLD, headers=OWNER, json=body)
    assert response.status_code == 200, response.text
    return response.json()


def test_private_ledger_decisions_survive_reload_and_player_and_world_boundaries(application_state_dsn, monkeypatch):
    _seed(application_state_dsn)
    client = _client(monkeypatch)
    thread_id = str(uuid4())
    create = {"action": "create", "thread_id": thread_id, "title": "Return the lantern", "actors": "Harbor keeper"}
    assert client.get(WORLD).status_code == 401
    player = {"Origin": ORIGIN, "X-Test-Subject": "player"}
    assert client.get(WORLD, headers=player).status_code == 403
    assert client.post(WORLD, headers=player, json=create).status_code == 403
    assert client.post(WORLD, headers={"Origin": "https://elsewhere.example", "X-Test-Subject": "gm"},
                       json=create).status_code == 403

    created = _change(client, create)
    assert created["thread"]["status"] == "open"
    command = {"action": "close", "thread_id": thread_id, "version": 1}
    assert client.post(WORLD, headers=OWNER, json=command).status_code == 422
    closed = _change(client, {**command, "reason": "Returned at the quay"})
    assert closed["thread"]["status"] == "closed"
    replay = client.post(WORLD, headers=OWNER, json={**command, "reason": "Stale report"})
    assert replay.status_code == 409

    reopened = _change(client, {"action": "reopen", "thread_id": thread_id, "version": 2, "reason": "It was a spare"})
    client.close()
    client = _client(monkeypatch)
    detail_path = f"{WORLD}/{thread_id}"
    response = client.get(detail_path, headers=OWNER)
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == reopened
    assert [item["action"] for item in reopened["history"]] == ["create", "close", "reopen"]
    assert [item["reason"] for item in reopened["history"]] == ["", "Returned at the quay", "It was a spare"]
    assert reopened["thread"]["status"] == "open"
    assert client.get(detail_path, headers=player).status_code == 403
    assert client.get(OTHER_WORLD, headers=OWNER).json() == []
    assert client.get(f"{OTHER_WORLD}/{thread_id}", headers=OWNER).status_code == 404
    assert client.post(OTHER_WORLD, headers=OWNER, json={**command, "version": 3, "reason": "Wrong World"}).status_code == 404

    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute("SELECT count(*) FROM content.work_object").fetchone()[0] == 0

        conn.execute("SELECT pg_advisory_xact_lock(hashtextextended('buddy-world:lantern-reach', 0))")
        assert client.post(WORLD, headers=OWNER, json={**command, "version": 3, "reason": "World claim"}).status_code == 409
    assert client.get(detail_path, headers=OWNER).json() == reopened


def test_evidence_split_and_merge_keep_provenance_and_roll_back_on_conflict(application_state_dsn, monkeypatch):
    _seed(application_state_dsn)
    client = _client(monkeypatch)
    original, separated = str(uuid4()), str(uuid4())
    _change(client, {"action": "create", "thread_id": original, "title": "Lantern and oil"})
    detail = _change(client, {"action": "attach_evidence", "thread_id": original, "version": 1,
                              "source_label": "Quay log", "excerpt": " Bring a lantern.\nThere is oil at the north gate. "})
    evidence = detail["manual_evidence"]
    assert evidence[0]["excerpt"] == " Bring a lantern.\nThere is oil at the north gate. "
    split = {"action": "split", "thread_id": original, "version": 2, "remaining": {"title": "Return the lantern"},
             "separated": {"title": "Fetch oil"}, "new_thread_id": separated, "reason": "Separate errands"}
    detail = _change(client, split)
    assert detail["thread"]["title"] == "Return the lantern"
    assert detail["manual_evidence"] == evidence
    assert detail["history"][-1]["related_thread_id"] == separated
    child = client.get(f"{WORLD}/{separated}", headers=OWNER).json()
    assert child["manual_evidence"] == []
    assert child["history"][0]["related_thread_id"] == original

    merge = {"action": "merge", "thread_id": separated, "version": 1,
             "source_id": original, "source_version": 2, "reason": "Same delivery"}
    assert client.post(WORLD, headers=OWNER, json=merge).status_code == 409
    assert client.get(f"{WORLD}/{separated}", headers=OWNER).json() == child
    merged = _change(client, {**merge, "source_version": 3})
    assert merged["manual_evidence"] == evidence
    assert merged["history"][-1]["related_thread_id"] == original
    archived = client.get(f"{WORLD}/{original}", headers=OWNER).json()
    assert archived["thread"]["status"] == "merged"
    assert archived["history"][-1]["related_thread_id"] == separated
    assert archived["manual_evidence"] == evidence

    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("DELETE FROM workspace.managed_world WHERE world_id = 'lantern-reach'")
        assert conn.execute("SELECT count(*) FROM loose_ends.decision").fetchone()[0] == 0


def test_ledger_change_requires_new_world_deletion_review(stamp_dsn, tmp_path, monkeypatch):
    from application_state.errors import ApplicationStateConflictError
    from application_state.loose_ends.service import apply_command, list_threads
    from application_state.loose_ends.types import Create, Edit
    from application_state.world_catalog.purge_saved_work import finish_world_cleanup
    from application_state.world_catalog.service import save_world
    from apps.live_control_server.services.world_local_review import confirm_local_world, review_local_world
    from tests.application_state.test_world_session_cleanup import _claim

    monkeypatch.setenv("DMB_ARTIFACT_DATA_ROOT", str(tmp_path))
    _seed(stamp_dsn)
    world = _catalog().records[0].model_copy(update={"owner_subject": "owner", "access_grants": []})
    save_world(world, expected_revision=0)
    actor = "owner"
    world_id = world.world_id
    thread_id = uuid4()
    apply_command(world_id, Create(action="create", thread_id=thread_id, title="Ledger entry"),
                  actor=actor, owner_subject=actor)
    apply_command("river-reach", Create(action="create", thread_id=thread_id, title="Unrelated ledger entry"),
                  actor="gm", owner_subject="gm")
    reviewed = review_local_world(actor_subject=actor, world_id=world_id)
    assert reviewed.counts["loose_ends"] == 1

    apply_command(world_id, Edit(action="edit", thread_id=thread_id, version=1, title="Updated entry"),
                  actor=actor, owner_subject=actor)
    current = review_local_world(actor_subject=actor, world_id=world_id)
    assert current.counts == reviewed.counts
    with pytest.raises(ApplicationStateConflictError, match="contents changed"):
        with confirm_local_world(actor_subject=actor, world_id=world_id, expected=reviewed):
            pytest.fail("A stale preview authorized deletion")
    with confirm_local_world(actor_subject=actor, world_id=world_id, expected=current):
        pass

    operation_id = _claim(stamp_dsn)
    with psycopg.connect(stamp_dsn) as conn:
        receipt = conn.execute("SELECT receipt FROM workspace.purge_operation WHERE operation_id = %s",
                               (operation_id,)).fetchone()[0]
    finish_world_cleanup(current.binding, operation_id, receipt)
    with psycopg.connect(stamp_dsn) as conn:
        assert conn.execute("SELECT world_id FROM loose_ends.decision").fetchall() == [("river-reach",)]
    assert [item.title for item in list_threads("river-reach", owner_subject="gm")] == ["Unrelated ledger entry"]
