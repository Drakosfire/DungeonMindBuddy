"""PostgreSQL guest retention boundaries, on the owned App fixture only."""
from datetime import UTC, datetime
from uuid import UUID, uuid4

import psycopg
import pytest

from scripts import cleanup_expired_guest_graphs as cleanup
from tests import test_guest_build_access
from tests.test_native_recap_source_admission import record_core_dsn as record_core_dsn

guests = test_guest_build_access.guests


def guest_ids(guests):
    first, second = guests[0]
    return UUID(first[2][6:]), first[2], second[2]


def expire(conn, sid, hours=169):
    conn.execute("""UPDATE application_state.index_graph_sessions
        SET expires_at=statement_timestamp() - %s * interval '1 hour' WHERE session_id=%s""", (hours, sid))


def test_seven_days_and_padded_alias(guests, application_state_dsn):
    sid, world, other = guest_ids(guests)
    with psycopg.connect(application_state_dsn) as conn:
        expire(conn, sid, 167)
        assert (sid,) not in cleanup.candidates(conn)
        expire(conn, sid, 168)
        assert cleanup.candidates(conn) == [(sid,)]
        space = conn.execute("SELECT native_world_id FROM workspace.world_native_binding WHERE world_id=%s",
                             (world,)).fetchone()[0]
        conn.execute("UPDATE workspace.world_native_binding SET native_world_id=%s WHERE world_id=%s",
                     (space + "\x1c", other))
        with pytest.raises(cleanup.Refused, match="ownership"):
            cleanup.locked_guest(conn, sid)


def test_guest_retirement_preserves_foreign_ingest(guests, application_state_dsn):
    from tests.application_state.test_play_runtime_world_runs_postgres import _create_world_runbook

    sid, world, other = guest_ids(guests)
    _create_world_runbook(world)
    with psycopg.connect(application_state_dsn) as conn:
        expire(conn, sid)
        guest, _ = cleanup.locked_guest(conn, sid)
        assert conn.execute("""INSERT INTO ingest.document_revision_work
            (world_id,source_id,revision_id,content_sha256,context_sha256,reader_version)
            SELECT %s,work_object_id,work_revision_id,content_sha256,repeat('a',64),'test'
            FROM content.work_revision WHERE world_id=%s LIMIT 1""", (other, world)).rowcount == 1
        with pytest.raises(cleanup.Refused, match="ingest"), conn.transaction():
            cleanup.retire_app(conn, guest)
        assert conn.execute("SELECT 1 FROM ingest.document_revision_work WHERE world_id=%s", (other,)).fetchone()


def test_retire_guest_with_unswept_turn(guests, monkeypatch, application_state_dsn):
    from application_state.agent_conversation import AgentConversationService
    from application_state.agent_conversation.types import TurnSubmission
    from tests.application_state.test_agent_conversation_service import _provenance, _ref, _submitted_intent

    sid, world, other = guest_ids(guests)
    client, csrf, _ = guests[0][0]
    monkeypatch.setenv("DMB_HOSTED_GUEST_CONVERSATION_ENABLED", "1")
    response = client.post(f"/api/live/agent/worlds/{world}/conversation/new",
        headers={"X-DMB-Index-Graph-CSRF": csrf}, json={"command_id": str(uuid4()),
        "expected_pointer_revision": 0, "expected_active_conversation_id": None})
    assert response.status_code == 200
    provenance = _provenance(world).model_copy(update={"surface_id": "build", "primary_work": _ref("build","page","v1")})
    turn = AgentConversationService().accept_turn(TurnSubmission(world_id=world,
        conversation_id=UUID(response.json()["conversation_id"]), idempotency_key=uuid4(),
        expected_conversation_revision=1, user_text="Write this", provenance=provenance,
        submitted_intent_v1=_submitted_intent(world, "Write this", surface_id="build")))
    with psycopg.connect(application_state_dsn) as conn:
        expire(conn, sid)
        guest, _ = cleanup.locked_guest(conn, sid)
        cleanup.retire_app(conn, guest)
        assert not conn.execute("SELECT 1 FROM agent.turn WHERE turn_id=%s", (turn.turn_id,)).fetchone()
        assert not conn.execute("SELECT 1 FROM workspace.managed_world WHERE world_id=%s", (world,)).fetchone()
        assert conn.execute("SELECT 1 FROM workspace.managed_world WHERE world_id=%s", (other,)).fetchone()


def test_expired_record_guest_retires_its_session_and_preserves_template(
    application_state_dsn, record_core_dsn, tmp_path,
):
    from application_state.index_graph.sessions import create_session
    from application_state.index_graph.store import IndexGraphStore
    from apps.live_control_server.native_graph_demo import NativeGraphDemoService
    from dungeonmind.infrastructure.postgres import PostgresDatabase, PostgresNativeSourceEvidenceRepository

    db = PostgresDatabase(record_core_dsn)
    repo = PostgresNativeSourceEvidenceRepository(db)
    template = NativeGraphDemoService(repo, tmp_path / "template")
    try:
        source = template.graph()
    finally:
        template.close()
    _, session = create_session()
    store = IndexGraphStore(session.session_id, session.allocation_id)
    guest = NativeGraphDemoService(
        repo, store=store, allocation_id=session.allocation_id,
        source_snapshot=(source["world_id"], source["revision_id"], datetime.now(UTC)),
    )
    try:
        graph = guest.graph()
        operation = str(uuid4())
        assert guest.prepare({
            "operation_id": operation, "expected_revision_id": graph["revision_id"],
            "kind": "create_object", "object_kind": "person", "name": "Guest for expiry",
        })["status"] == "prepared"
        assert guest.confirm(operation)["status"] == "committed"
    finally:
        guest.close()

    sid = UUID(session.session_id)
    with psycopg.connect(application_state_dsn, autocommit=True) as conn:
        expire(conn, sid, 167)
        assert (sid,) not in cleanup.candidates(conn)
        expire(conn, sid)
        assert (sid,) in cleanup.candidates(conn)
        cleanup.clean_one(conn, db, sid, apply=False)
        assert (sid,) in cleanup.candidates(conn)
        assert repo.get_head(graph["world_id"]) is not None
        cleanup.clean_one(conn, db, sid, apply=True)
        assert (sid,) not in cleanup.candidates(conn)
        assert not conn.execute(
            "SELECT 1 FROM application_state.index_graph_sessions WHERE session_id=%s", (sid,),
        ).fetchone()
    assert repo.get_head(graph["world_id"]) is None
    assert repo.get_head(source["world_id"]).head_revision_id == source["revision_id"]
