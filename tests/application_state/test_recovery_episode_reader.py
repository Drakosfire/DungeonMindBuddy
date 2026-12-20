"""Recovery accounting is observational and bound to the existing turn owner."""
from concurrent.futures import ThreadPoolExecutor
from importlib import import_module
from uuid import uuid4

import psycopg
import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine

from application_state.agent_conversation import AgentConversationService
from application_state.agent_conversation.recovery_episode import read_build_episode
from application_state.agent_conversation.types import TurnSubmission
from application_state.errors import ApplicationStateIntegrityError, ApplicationStateNotFoundError
from tests.application_state.test_agent_conversation_service import _new, _provenance, _ref, _submitted_intent
from tests.application_state.test_turn_retry import automatic_chain
from tests.test_guest_build_access import guests


@pytest.fixture
def root(application_state_dsn):
    world = "recovery-reader-world"
    service = AgentConversationService()
    conversation = _new(service, world, expected_revision=0)
    provenance = _provenance(world).model_copy(update={"surface_id": "build", "primary_work": _ref("build", "page", "v1")})
    turn = service.accept_turn(TurnSubmission(world_id=world, conversation_id=conversation.conversation_id,
        idempotency_key=uuid4(), expected_conversation_revision=1, user_text="Write this",
        provenance=provenance, submitted_intent_v1=_submitted_intent(world, "Write this", surface_id="build")))
    return world, conversation.conversation_id, turn.turn_id


def insert_episode(dsn, root, *, version=1, fingerprint=None):
    world, conversation, turn = root
    episode = uuid4()
    with psycopg.connect(dsn) as conn:
        actual = conn.execute("SELECT request_fingerprint FROM agent.turn WHERE turn_id=%s", (turn,)).fetchone()[0]
        conn.execute("""INSERT INTO agent.recovery_episode
            (episode_id,world_id,conversation_id,root_turn_id,format_version,original_fingerprint,attempt_limit,created_at,deadline)
            VALUES (%s,%s,%s,%s,%s,%s,2,now(),now()+interval '1 hour')""",
            (episode, world, conversation, turn, version, fingerprint or actual))
    return episode


def test_missing_is_legacy_and_foreign_scope_cannot_observe(root):
    world, conversation, turn = root
    assert read_build_episode(world, conversation, turn) is None
    with pytest.raises(ApplicationStateNotFoundError):
        read_build_episode("other-world", conversation, turn)
    with pytest.raises(ApplicationStateNotFoundError):
        read_build_episode(world, uuid4(), turn)


def test_scoped_snapshot_and_concurrent_reads(root, application_state_dsn):
    episode = insert_episode(application_state_dsn, root)
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("INSERT INTO agent.recovery_attempt VALUES (%s,%s,1,now())", (uuid4(), episode))
    with ThreadPoolExecutor(max_workers=2) as workers:
        values = list(workers.map(lambda _: read_build_episode(*root), range(2)))
    assert values[0] == values[1]
    assert values[0].episode_id == episode and values[0].root_turn_id == root[2]
    assert values[0].attempt_limit == 2 and values[0].attempts == 1


@pytest.mark.parametrize("problem", ["version", "fingerprint", "gap", "overflow", "early"])
def test_inconsistent_records_fail_closed(root, application_state_dsn, problem):
    episode = insert_episode(application_state_dsn, root, version=2 if problem == "version" else 1,
                             fingerprint="0" * 64 if problem == "fingerprint" else None)
    with psycopg.connect(application_state_dsn) as conn:
        if problem == "gap":
            conn.execute("INSERT INTO agent.recovery_attempt VALUES (%s,%s,2,now())", (uuid4(), episode))
        if problem == "overflow":
            for ordinal in (1, 2, 3):
                conn.execute("INSERT INTO agent.recovery_attempt VALUES (%s,%s,%s,now())", (uuid4(), episode, ordinal))
        if problem == "early":
            conn.execute("INSERT INTO agent.recovery_attempt VALUES (%s,%s,1,now()-interval '1 day')", (uuid4(), episode))
    with pytest.raises(ApplicationStateIntegrityError):
        read_build_episode(*root)


def test_downgrade_refuses_retained_accounting(root, application_state_dsn, monkeypatch):
    insert_episode(application_state_dsn, root)
    migration = import_module("application_state.migrations.versions.20261202_0225_recovery_episode_reader")
    engine = create_engine(application_state_dsn.replace("postgresql://", "postgresql+psycopg://", 1))
    try:
        with engine.begin() as connection:
            monkeypatch.setattr(migration, "op", Operations(MigrationContext.configure(connection)))
            with pytest.raises(RuntimeError, match="compatible forward reader"):
                migration.downgrade()
    finally:
        engine.dispose()


def test_accounting_is_immutable_while_lineage_exists(root, application_state_dsn):
    episode = insert_episode(application_state_dsn, root)
    attempt = uuid4()
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("INSERT INTO agent.recovery_attempt VALUES (%s,%s,1,now())", (attempt, episode))
    for statement, identity in [
        ("UPDATE agent.recovery_episode SET attempt_limit=10 WHERE episode_id=%s", episode),
        ("UPDATE agent.recovery_episode SET deadline=deadline+interval '1 day' WHERE episode_id=%s", episode),
        ("DELETE FROM agent.recovery_episode WHERE episode_id=%s", episode),
        ("UPDATE agent.recovery_attempt SET ordinal=2 WHERE attempt_id=%s", attempt),
        ("DELETE FROM agent.recovery_attempt WHERE attempt_id=%s", attempt),
    ]:
        with psycopg.connect(application_state_dsn) as conn:
            with pytest.raises(psycopg.errors.RaiseException, match="immutable"):
                conn.execute(statement, (identity,))
    assert read_build_episode(*root).attempts == 1


def test_trashed_conversation_erases_episode_and_attempts(root, application_state_dsn):
    from application_state.agent_conversation.types import ConversationDeleteCommand, TurnFailure
    from tests.application_state.test_conversation_trash import command

    world, conversation, turn = root
    episode = insert_episode(application_state_dsn, root)
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("INSERT INTO agent.recovery_attempt VALUES (%s,%s,1,now())", (uuid4(), episode))
    service = AgentConversationService()
    running = service.begin_turn(world, conversation, turn, expected_revision=1)
    service.fail_turn(TurnFailure(world_id=world, conversation_id=conversation, turn_id=turn,
        expected_revision=running.revision, failure_code="synthetic_before_dispatch"), interrupted=True)
    service.set_conversation_trash(command(service, conversation, world), restore=False)
    service.delete_conversation(ConversationDeleteCommand(**command(service, conversation, world).model_dump()))
    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute("SELECT count(*) FROM agent.recovery_episode WHERE episode_id=%s", (episode,)).fetchone()[0] == 0
        assert conn.execute("SELECT count(*) FROM agent.recovery_attempt WHERE episode_id=%s", (episode,)).fetchone()[0] == 0


def test_legacy_automatic_and_manual_descendants_share_accounting(automatic_chain, application_state_dsn):
    service, conversation, accept, interrupt, edge = automatic_chain
    parent = interrupt(accept())
    manual = accept()
    edge(parent, manual, parent, 1)
    manual = interrupt(manual)
    automatic = accept()
    edge(manual, automatic, parent, 2, "automatic_v1")
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("""INSERT INTO agent.automatic_retry_grant
            (predecessor_id,world_id,conversation_id,predecessor_revision,client_turn_id,idempotency_key,expires_at)
            VALUES (%s,'world-one',%s,%s,%s,%s,now()-interval '1 day')""",
            (parent.turn_id, conversation, parent.revision, uuid4(), uuid4()))
    for turn in (parent, manual, automatic):
        assert read_build_episode("world-one", conversation, turn.turn_id) is None
    episode = insert_episode(application_state_dsn, ("world-one", conversation, parent.turn_id))
    for turn in (parent, manual, automatic):
        snapshot = read_build_episode("world-one", conversation, turn.turn_id)
        assert snapshot.episode_id == episode and snapshot.root_turn_id == parent.turn_id


def test_previous_head_fences_even_empty_new_tables(application_state_dsn, monkeypatch):
    from application_state import cli
    from application_state.errors import ApplicationStateMigrationError

    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute("SELECT count(*) FROM agent.recovery_episode").fetchone()[0] == 0
        monkeypatch.setattr(cli, "_alembic_head", lambda: "20261201_0224")
        with pytest.raises(ApplicationStateMigrationError):
            cli.assert_connection_at_head(conn)


def test_empty_reader_migration_can_downgrade(application_state_dsn, monkeypatch):
    migration = import_module("application_state.migrations.versions.20261202_0225_recovery_episode_reader")
    engine = create_engine(application_state_dsn.replace("postgresql://", "postgresql+psycopg://", 1))
    class RollBackTest(Exception):
        pass
    try:
        with pytest.raises(RollBackTest):
            with engine.begin() as connection:
                monkeypatch.setattr(migration, "op", Operations(MigrationContext.configure(connection)))
                migration.downgrade()
                raise RollBackTest()
    finally:
        engine.dispose()


@pytest.mark.parametrize("table", ["recovery_episode", "recovery_attempt"])
def test_truncate_cannot_reset_accounting(root, application_state_dsn, table):
    episode = insert_episode(application_state_dsn, root)
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("INSERT INTO agent.recovery_attempt VALUES (%s,%s,1,now())", (uuid4(), episode))
    with psycopg.connect(application_state_dsn) as conn:
        with pytest.raises(psycopg.errors.RaiseException, match="immutable"):
            conn.execute(f"TRUNCATE agent.{table} CASCADE")
    assert read_build_episode(*root).attempts == 1


def test_expired_guest_cleanup_erases_accounting(guests, monkeypatch, application_state_dsn):
    from uuid import UUID
    from application_state.index_graph.guest_conversation_cleanup import cleanup_expired_guest_conversation

    (client, csrf, world), _ = guests[0]
    monkeypatch.setenv("DMB_HOSTED_GUEST_CONVERSATION_ENABLED", "1")
    response = client.post(f"/api/live/agent/worlds/{world}/conversation/new",
        headers={"X-DMB-Index-Graph-CSRF": csrf}, json={"command_id": str(uuid4()),
        "expected_pointer_revision": 0, "expected_active_conversation_id": None})
    assert response.status_code == 200, response.text
    conversation = UUID(response.json()["conversation_id"])
    provenance = _provenance(world).model_copy(update={"surface_id": "build", "primary_work": _ref("build", "page", "v1")})
    turn = AgentConversationService().accept_turn(TurnSubmission(world_id=world, conversation_id=conversation,
        idempotency_key=uuid4(), expected_conversation_revision=1, user_text="Write this", provenance=provenance,
        submitted_intent_v1=_submitted_intent(world, "Write this", surface_id="build")))
    episode = insert_episode(application_state_dsn, (world, conversation, turn.turn_id))
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("INSERT INTO agent.recovery_attempt VALUES (%s,%s,1,now())", (uuid4(), episode))
    with psycopg.connect(application_state_dsn) as conn:
        with pytest.raises(psycopg.errors.RaiseException, match="immutable"):
            conn.execute("DELETE FROM agent.turn WHERE turn_id=%s", (turn.turn_id,))
    monkeypatch.setenv("DMB_HOSTED_GUEST_CONVERSATION_ENABLED", "0")
    assert client.post("/api/live/index-graph/reset", headers={"X-DMB-Index-Graph-CSRF": csrf}).status_code == 200
    cleanup_expired_guest_conversation(str(UUID(world.removeprefix("guest-"))))
    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute("SELECT count(*) FROM agent.recovery_episode WHERE episode_id=%s", (episode,)).fetchone()[0] == 0
        assert conn.execute("SELECT count(*) FROM agent.recovery_attempt WHERE episode_id=%s", (episode,)).fetchone()[0] == 0


def test_backup_restore_verifies_recovery_accounting(root, application_state_dsn,
                                                      application_state_database, tmp_path, monkeypatch):
    from dataclasses import replace
    from application_state.authority import backup_authority, compare_fingerprints, compute_fingerprint, restore_authority
    from tests.application_state.conftest import empty_app_state

    before = compute_fingerprint(application_state_dsn)
    episode = insert_episode(application_state_dsn, root)
    with_episode = compute_fingerprint(application_state_dsn)
    assert any("agent.recovery_episode" in item for item in compare_fingerprints(before, with_episode))
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("INSERT INTO agent.recovery_attempt VALUES (%s,%s,1,now())", (uuid4(), episode))
    expected = compute_fingerprint(application_state_dsn)
    assert any("agent.recovery_attempt" in item for item in compare_fingerprints(with_episode, expected))
    domains = {item.name: item for item in expected.domains}
    assert domains["agent.recovery_episode"].row_count == 1
    assert domains["agent.recovery_attempt"].row_count == 1
    old = replace(expected, domains=tuple(item for item in expected.domains
        if item.name not in {"agent.recovery_episode", "agent.recovery_attempt"}))
    missing = compare_fingerprints(old, expected)
    assert len(missing) == 2
    assert any("agent.recovery_episode" in item for item in missing)
    assert any("agent.recovery_attempt" in item for item in missing)
    backup = tmp_path / "recovery-accounting.dump"
    saved = backup_authority(source_dsn=application_state_dsn, out_path=backup)
    assert saved.fingerprint == expected
    with empty_app_state(application_state_database) as target:
        old_report = restore_authority(source_dsn=None, target_dsn=target, backup_path=backup,
                                       expect_fingerprint=old)
        assert not old_report.ready
        assert any("agent.recovery_episode" in item for item in old_report.mismatches)
        assert any("agent.recovery_attempt" in item for item in old_report.mismatches)
    with empty_app_state(application_state_database) as target:
        report = restore_authority(source_dsn=None, target_dsn=target, backup_path=backup)
        assert report.ready and not report.mismatches
        assert compare_fingerprints(expected, compute_fingerprint(target)) == []
        with monkeypatch.context() as patch:
            patch.setenv("DUNGEONBUDDY_APPLICATION_STATE_DATABASE_URL", target)
            snapshot = read_build_episode(*root)
            assert snapshot.episode_id == episode and snapshot.attempts == 1


def _fence_snapshot():
    import ast
    from pathlib import Path
    source = ast.parse(Path("deploy/production/app-fence-program/operator.py").read_text())
    node = next(n for n in source.body if isinstance(n, ast.Assign)
                and any(isinstance(t, ast.Name) and t.id == "SNAP" for t in n.targets))
    namespace = {}
    exec(compile(ast.literal_eval(node.value), "<app-fence-snapshot>", "exec"), namespace)
    return namespace


def test_fence_snapshot_tracks_recovery_records(root, application_state_dsn):
    snapshot = _fence_snapshot()["snapshot"]
    before = snapshot()
    episode = insert_episode(application_state_dsn, root)
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("INSERT INTO agent.recovery_attempt VALUES (%s,%s,1,now())", (uuid4(), episode))
    after = snapshot()
    assert len(before) == len(after) == 14
    for name in ("agent.recovery_episode", "agent.recovery_attempt"):
        previous = next(x for x in before if x["name"] == name)
        current = next(x for x in after if x["name"] == name)
        assert previous["row_count"] == 0 and current["row_count"] == 1
        assert previous["digest"] != current["digest"]


def test_fence_snapshot_preserves_empty_pre_reader_schema(application_state_dsn, application_state_database):
    from alembic import command
    from application_state import cli

    snapshot = _fence_snapshot()["snapshot"]
    after = snapshot()
    from tests.application_state.conftest import empty_app_state

    with empty_app_state(application_state_database):
        command.upgrade(cli.alembic_config(), "20261201_0224")
        before = snapshot()
        assert before == after
        cli.upgrade_to_head()
        assert snapshot() == before


def test_fence_snapshot_rejects_missing_current_tables(application_state_dsn):
    snapshot = _fence_snapshot()["snapshot"]
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("DROP TABLE agent.recovery_attempt")
    with pytest.raises(RuntimeError, match="Incomplete recovery accounting schema"):
        snapshot()
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("DROP TABLE agent.recovery_episode")
    with pytest.raises(RuntimeError, match="Recovery accounting schema is missing"):
        snapshot()


def test_fence_snapshot_rejects_unknown_schema():
    from alembic.util import CommandError
    required = _fence_snapshot()["recovery_schema_required"]
    assert required("20261130_0221") is False
    assert required("20261201_0224") is False
    assert required("20261202_0225") is True
    with pytest.raises(RuntimeError, match="Missing App schema"):
        required(None)
    with pytest.raises(CommandError):
        required("not-a-known-revision")


def test_fence_migrate_output_satisfies_rehearsal_contract(application_state_dsn, application_state_database, capsys):
    import ast
    import json
    from pathlib import Path
    from alembic import command
    from application_state import cli

    source = ast.parse(Path("deploy/production/app-fence-program/operator.py").read_text())
    assignments = {target.id: node.value for node in source.body if isinstance(node, ast.Assign)
                   for target in node.targets if isinstance(target, ast.Name)}
    source_revision, target_revision = "20261201_0224", cli._alembic_head()
    namespace = {"SOURCE_SCHEMA": source_revision, "TARGET_SCHEMA": target_revision}
    namespace["SNAP"] = ast.literal_eval(assignments["SNAP"])
    migrate = eval(compile(ast.Expression(assignments["MIGRATE"]), "<migrate-proof>", "eval"), namespace)
    from tests.application_state.conftest import empty_app_state

    with empty_app_state(application_state_database):
        command.upgrade(cli.alembic_config(), source_revision)
        exec(compile(migrate, "<migrate-proof>", "exec"), {})
    output = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    function = next(n for n in source.body if isinstance(n, ast.FunctionDef) and n.name == "final_rehearsal")
    assertion = next(n for n in ast.walk(function) if isinstance(n, ast.Assert)
                     and isinstance(n.test, ast.Compare) and isinstance(n.test.left, ast.Name)
                     and n.test.left.id == "migration")
    expected = eval(compile(ast.Expression(assertion.test.comparators[0]), "<rehearsal-contract>", "eval"), namespace)
    assert output == expected == {"head": target_revision, "domains": 14, "targeted_rows_unchanged": True}


def test_fence_snapshot_rejects_unversioned_database_with_tables(application_state_dsn):
    snapshot = _fence_snapshot()["snapshot"]
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("DELETE FROM application_state.schema_migrations")
    with pytest.raises(RuntimeError, match="Missing App schema"):
        snapshot()
