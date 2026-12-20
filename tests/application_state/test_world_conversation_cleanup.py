"""World claims and the existing conversation lifecycle must serialize."""

from uuid import uuid4

import psycopg
import pytest

from application_state.agent_conversation import AgentConversationService
from apps.live_control_server.services.conversation_erasure import register_private_evidence
from tests.application_state.test_conversation_library import archive, new
from tests.application_state.test_purge_journal import _insert


def _finish(service, world, cid, running):
    from application_state.agent_conversation.types import TurnFailure

    service.fail_turn(TurnFailure(
        world_id=world, conversation_id=cid, turn_id=running.turn_id,
        expected_revision=running.revision, failure_code="synthetic_before_dispatch",
    ), interrupted=True)


def test_world_claim_blocks_conversation_and_late_evidence(application_state_dsn):
    service = AgentConversationService()
    cid = new(service)
    with psycopg.connect(application_state_dsn, autocommit=True) as conn:
        _insert(conn, "world-one", target_kind="world")
        with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
            conn.execute("UPDATE agent.conversation SET updated_at=now() WHERE conversation_id=%s", (cid,))
        with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
            with register_private_evidence(("world-one", cid), kind="prompt", evidence_id=uuid4()):
                pytest.fail("late file creation")
        assert conn.execute("SELECT FROM agent.conversation_evidence_file").fetchone() is None
    assert new(service, "other")


def test_file_creation_excludes_world_claim(application_state_dsn):
    cid = new(AgentConversationService())
    with psycopg.connect(application_state_dsn, autocommit=True) as peer:
        peer.execute("SET lock_timeout='1s'")
        with register_private_evidence(("world-one", cid), kind="prompt", evidence_id=uuid4()):
            with pytest.raises(psycopg.errors.LockNotAvailable, match="concurrent writer"):
                _insert(peer, "world-one", target_kind="world")
        _insert(peer, "world-one", target_kind="world")


def test_private_recovery_attempt_respects_world_claim(application_state_dsn):
    from tests.application_state.test_recovery_episode_reader import insert_episode

    service = AgentConversationService()
    cid = archive(service, count=1, keep_active=True)
    turn, = service.list_turns("world-one", cid)
    _finish(service, "world-one", cid, service.begin_turn("world-one", cid, turn.turn_id, expected_revision=turn.revision))
    episode = insert_episode(application_state_dsn, ("world-one", cid, turn.turn_id))
    with psycopg.connect(application_state_dsn, autocommit=True) as conn:
        _insert(conn, "world-one", target_kind="world")
        with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
            conn.execute("INSERT INTO agent.recovery_attempt VALUES (%s,%s,1,now())", (uuid4(), episode))


@pytest.mark.parametrize("edge", ["claim", "transition"])
def test_foreign_turn_cannot_attach_to_claimed_world(application_state_dsn, edge):
    from tests.application_state.test_agent_conversation_postgres import _accepted_execution_turn

    for world in ("parent", "child"):
        service = AgentConversationService()
        conversation, _, _, running = _accepted_execution_turn(service, world)
        _finish(service, world, conversation.conversation_id, running)
    with psycopg.connect(application_state_dsn, autocommit=True) as conn:
        conn.execute("""INSERT INTO agent.objective_transition
            (turn_id, actor_key, outcome, capability, previous_question)
            SELECT turn_id,'test','cancelled','test',NULL FROM agent.turn WHERE world_id='parent'""")
        _insert(conn, "parent", target_kind="world")
        with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
            if edge == "claim":
                conn.execute("""INSERT INTO agent.capability_claim
                    (turn_id, capability, origin_turn, grant_basis, opening)
                    SELECT c.turn_id, 'test', p.turn_id, 'historical', '{"attempt":1,"receipt":{},"execution":{}}'
                    FROM agent.turn c CROSS JOIN agent.turn p
                    WHERE c.world_id='child' AND p.world_id='parent'""")
            else:
                conn.execute("""INSERT INTO agent.objective_transition
                    (turn_id, actor_key, outcome, capability, previous_question)
                    SELECT c.turn_id,'test','cancelled','test',p.turn_id FROM agent.turn c CROSS JOIN agent.turn p
                    WHERE c.world_id='child' AND p.world_id='parent'""")


def test_claim_between_registration_and_file_write(application_state_dsn, monkeypatch):
    from contextlib import contextmanager
    from types import SimpleNamespace
    from apps.live_control_server.services import conversation_erasure

    cid = new(AgentConversationService())
    evidence = uuid4()
    with psycopg.connect(application_state_dsn) as writer, psycopg.connect(application_state_dsn, autocommit=True) as peer:
        @contextmanager
        def transaction():
            with writer.transaction():
                yield
            _insert(peer, "world-one", target_kind="world")

        @contextmanager
        def connection():
            yield SimpleNamespace(transaction=transaction, execute=writer.execute)

        monkeypatch.setattr(conversation_erasure, "evidence_connection", connection)
        with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
            with register_private_evidence(("world-one", cid), kind="prompt", evidence_id=evidence):
                pytest.fail("file created after claim")
        assert peer.execute("SELECT evidence_id FROM agent.conversation_evidence_file").fetchall() == [(evidence,)]


def test_busy_world_can_finish_reply_before_retrying_claim(application_state_dsn):
    service = AgentConversationService()
    cid = archive(service, count=1, keep_active=True)
    turn, = service.list_turns("world-one", cid)
    with psycopg.connect(application_state_dsn, autocommit=True) as conn:
        _insert(conn, "other", "other-space", target_kind="world")
        with pytest.raises(psycopg.errors.CheckViolation, match="reply or save"):
            _insert(conn, "world-one", target_kind="world")
        running = service.claim_turn("world-one", cid, turn.turn_id, expected_revision=turn.revision).turn
        with pytest.raises(psycopg.errors.CheckViolation, match="reply or save"):
            _insert(conn, "world-one", target_kind="world")
        assert conn.execute("SELECT FROM workspace.purge_operation WHERE world_id='world-one'").fetchone() is None
        _finish(service, "world-one", cid, running)
        _insert(conn, "world-one", target_kind="world")


def test_standalone_plan_lease_blocks_claim_until_expiry(application_state_dsn):
    from tests.application_state.test_plan_action_dialogue_postgres import PlanActionDialogueService, _reservation

    request = _reservation()
    action, _ = PlanActionDialogueService().reserve(request)
    with psycopg.connect(application_state_dsn, autocommit=True) as conn:
        assert conn.execute("SELECT FROM agent.conversation").fetchone() is None
        with pytest.raises(psycopg.errors.CheckViolation, match="reply or save"):
            _insert(conn, request.basis.world_id, target_kind="world")
        assert conn.execute("SELECT FROM workspace.purge_operation").fetchone() is None
        conn.execute("""UPDATE plan_action.action SET lease_expires_at=clock_timestamp()-interval '1 second'
                        WHERE action_id=%s""", (action.action_id,))
        _insert(conn, request.basis.world_id, target_kind="world")


def _world_claim(dsn):
    from application_state.world_catalog import service
    from tests.application_state.test_world_catalog_postgres import _catalog, _world

    world = _world("world-one", binding=_catalog().records[0].native_graph_binding, owner="owner")
    service.save_world(world.model_copy(update={"access_grants": []}), expected_revision=0)
    with psycopg.connect(dsn, autocommit=True) as conn:
        _insert(conn, "world-one", world.native_graph_binding.native_world_id, target_kind="world")
        conn.execute("UPDATE workspace.purge_operation SET acknowledgement_sha256=repeat('a',64)")
        return conn.execute("""UPDATE workspace.purge_operation SET receipt=jsonb_build_object(
            'request_sha256',request_sha256,'preview_sha256',preview_sha256,'purge_id',purge_id)
            RETURNING operation_id""").fetchone()[0]


def _remove(conn, binding, operation):
    from application_state.world_catalog.purge_saved_work import remove_saved_work

    conn.execute("UPDATE workspace.purge_operation SET cleaned_at=now() WHERE operation_id=%s", (operation,))
    remove_saved_work(conn, binding, operation)


def test_terminal_cleanup_transfers_pending_files_and_preserves_other_chats(application_state_dsn):
    from application_state.agent_conversation.types import ConversationCommand, ConversationDeleteCommand
    from application_state.world_catalog.purge import locked_purge_binding
    from tests.application_state.test_agent_conversation_postgres import _resolution_request
    from tests.application_state.test_conversation_trash import command
    from tests.application_state.test_recovery_episode_reader import insert_episode

    service = AgentConversationService()
    first = ConversationCommand(world_id="world-one", command_id=uuid4(), expected_pointer_revision=0,
                                expected_active_conversation_id=None)
    deleted = service.new_conversation(first).conversation_id
    service.resolve_new_conversation(_resolution_request(first), actor="test-gm")
    evidence = {deleted: uuid4()}
    with register_private_evidence(("world-one", deleted), kind="prompt", evidence_id=evidence[deleted]):
        pass
    service.delete_conversation(ConversationDeleteCommand(**command(service, deleted).model_dump()))
    archived = archive(service, count=1, keep_active=True)
    turn, = service.list_turns("world-one", archived)
    _finish(service, "world-one", archived,
            service.begin_turn("world-one", archived, turn.turn_id, expected_revision=turn.revision))
    episode = insert_episode(application_state_dsn, ("world-one", archived, turn.turn_id))
    active = new(service)
    other = new(service, "other")
    for cid in (archived, active):
        evidence[cid] = uuid4()
        with register_private_evidence(("world-one", cid), kind="prompt", evidence_id=evidence[cid]):
            pass
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("INSERT INTO agent.recovery_attempt VALUES (%s,%s,1,now())", (uuid4(), episode))
    operation = _world_claim(application_state_dsn)
    files = "SELECT conversation_id,evidence_id FROM agent.conversation_erasure_file WHERE world_operation_id=%s"
    with locked_purge_binding(actor_subject="owner", world_id="world-one") as (conn, binding):
        with conn.transaction(force_rollback=True):
            _remove(conn, binding, operation)
            conn.execute("SET CONSTRAINTS ALL IMMEDIATE")
            assert dict(conn.execute(files, (operation,)).fetchall()) == evidence
        assert not conn.execute(files, (operation,)).fetchone()
        assert conn.execute("SELECT episode_id FROM agent.recovery_attempt").fetchone() == (episode,)
        _remove(conn, binding, operation)
    with psycopg.connect(application_state_dsn) as conn:
        assert dict(conn.execute(files, (operation,)).fetchall()) == evidence
        for table in ("conversation", "conversation_identity", "command_receipt", "command_resolution",
                      "world_state", "turn", "recovery_episode", "conversation_evidence_file"):
            assert conn.execute(f"SELECT FROM agent.{table} WHERE world_id='world-one'").fetchone() is None
        assert conn.execute("SELECT FROM agent.recovery_attempt").fetchone() is None
    assert service.get_conversation("other", other).status == "active"


def test_conversation_alone_blocks_premature_completion(application_state_dsn):
    service = AgentConversationService()
    cid = new(service)
    _world_claim(application_state_dsn)
    with pytest.raises(psycopg.errors.CheckViolation, match="World conversations remain"):
        with psycopg.connect(application_state_dsn) as conn:
            conn.execute("UPDATE workspace.purge_operation SET cleaned_at=now()")
    assert service.get_conversation("world-one", cid).status == "active"


@pytest.mark.parametrize("question", ["world-one", "other"])
def test_foreign_answer_blocks_preview_and_final_cleanup(application_state_dsn, question):
    from application_state.errors import ApplicationStateConflictError
    from application_state.world_catalog.purge import locked_purge_binding
    from application_state.world_catalog.purge_content import world_content_stamp
    from tests.application_state.test_agent_conversation_postgres import _accepted_execution_turn

    service = AgentConversationService()
    for world in ("world-one", "other"):
        conversation, _, _, running = _accepted_execution_turn(service, world)
        _finish(service, world, conversation.conversation_id, running)
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("REVOKE EXECUTE ON FUNCTION workspace.private_conversation_stamp(text,text,text) FROM PUBLIC")
        conn.execute("REVOKE EXECUTE ON FUNCTION workspace.guest_graph_blocked(text,text,text) FROM PUBLIC")
        conn.execute("""INSERT INTO agent.objective_transition
            (turn_id,actor_key,outcome,capability,previous_question)
            SELECT turn_id,'test','cancelled','test',NULL FROM agent.turn WHERE world_id=%s""", (question,))
        conn.execute("""INSERT INTO agent.capability_claim
            (turn_id,capability,origin_turn,answer_to,grant_basis,opening)
            SELECT a.turn_id,'test',a.turn_id,q.turn_id,'historical','{"attempt":1,"receipt":{},"execution":{}}'
            FROM agent.turn a CROSS JOIN agent.turn q
            WHERE a.world_id<>q.world_id AND q.world_id=%s""", (question,))
    operation = _world_claim(application_state_dsn)
    with locked_purge_binding(actor_subject="owner", world_id="world-one") as (conn, binding):
        with pytest.raises(ApplicationStateConflictError, match="crosses World"):
            world_content_stamp(conn, binding)
        with pytest.raises(ApplicationStateConflictError, match="crosses World"), conn.transaction():
            _remove(conn, binding, operation)


def _pending_files(dsn, root, monkeypatch, count):
    from application_state.world_catalog.purge import locked_purge_binding
    from apps.live_control_server.services import conversation_erasure as erasure

    monkeypatch.setattr(erasure, "artifact_data_root", lambda: root)
    directory = root / "out" / "agent_request_evidence"
    directory.mkdir(mode=0o700, parents=True)
    cid = new(AgentConversationService())
    ids = sorted(uuid4() for _ in range(count))
    with psycopg.connect(dsn) as conn, conn.cursor() as cursor:
        cursor.executemany("""INSERT INTO agent.conversation_evidence_file
            (world_id,conversation_id,evidence_id,kind) VALUES ('world-one',%s,%s,'prompt')""",
            [(cid, key) for key in ids])
    files = [directory / f"{key}.json" for key in ids]
    for path in files:
        path.write_text("{}")
    operation = _world_claim(dsn)
    args = dict(actor_subject="owner", world_id="world-one", operation_id=operation)
    with locked_purge_binding(actor_subject="owner", world_id="world-one") as (conn, binding):
        _remove(conn, binding, operation)
    return erasure, args, files


def test_world_files_retry_only_unresolved_across_batches(application_state_dsn, tmp_path, monkeypatch):
    from application_state.errors import ApplicationStateUnavailableError

    erasure, args, files = _pending_files(application_state_dsn, tmp_path, monkeypatch, 65)
    for changed in (dict(actor_subject="other"), dict(world_id="other"), dict(operation_id=uuid4())):
        with pytest.raises(ApplicationStateUnavailableError):
            erasure.finish_world_conversation_erasure(**(args | changed))
    assert all(path.exists() for path in files)
    foreign = files[0].with_name(f"{uuid4()}.json")
    foreign.write_text("{}")
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("""INSERT INTO agent.conversation_erasure_file(conversation_id,evidence_id,kind)
                        VALUES (gen_random_uuid(),%s,'prompt')""", (foreign.stem,))
    calls = []
    erase = erasure._erase_file

    def fail_first(kind, key):
        calls.append(str(key))
        if len(calls) == 1:
            raise PermissionError
        erase(kind, key)

    monkeypatch.setattr(erasure, "_erase_file", fail_first)
    assert not erasure.finish_world_conversation_erasure(**args)
    assert [path for path in files if path.exists()] == files[:1]
    assert erasure.finish_world_conversation_erasure(**args)
    assert erasure.finish_world_conversation_erasure(**args)
    assert calls == [path.stem for path in files] + [files[0].stem]
    assert foreign.exists() and not files[0].exists()


def test_world_file_recovery_after_unlink_and_while_locked(application_state_dsn, tmp_path, monkeypatch):
    erasure, args, files = _pending_files(application_state_dsn, tmp_path, monkeypatch, 1)
    with psycopg.connect(application_state_dsn) as worker:
        worker.execute("SELECT FROM agent.conversation_erasure_file FOR UPDATE")
        assert not erasure.finish_world_conversation_erasure(**args)
        assert files[0].exists()
    erase = erasure._erase_file

    def interrupt(kind, key):
        erase(kind, key)
        raise RuntimeError("lost acknowledgement")

    with monkeypatch.context() as patch:
        patch.setattr(erasure, "_erase_file", interrupt)
        with pytest.raises(RuntimeError, match="lost acknowledgement"):
            erasure.finish_world_conversation_erasure(**args)
    assert not files[0].exists()
    assert erasure.finish_world_conversation_erasure(**args)
