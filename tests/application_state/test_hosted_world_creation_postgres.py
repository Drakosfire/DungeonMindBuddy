"""PostgreSQL ownership boundary for hosted World creation."""

import psycopg
import pytest
import re
from concurrent.futures import ThreadPoolExecutor

from application_state.errors import ApplicationStateConflictError, ApplicationStateError, ApplicationStateUnavailableError
from application_state.world_catalog.hosted_creation import owner_admission, create_owned_world
from apps.live_control_server.services.hosted_auth import authorize_world_access
from fastapi import HTTPException
from alembic import command
from sqlalchemy.exc import DBAPIError
from application_state import cli
from tests.application_state.conftest import empty_app_state
from application_state.world_catalog import service as catalog
from application_state.world_catalog.service import create_world


def _enable(dsn, *, owner_world_limit=3, global_world_limit=12, owner_rate_limit=20, global_rate_limit=40):
    with psycopg.connect(dsn) as conn:
        conn.execute("""
            UPDATE workspace.hosted_world_creation_policy
            SET enabled=true, owner_world_limit=%s, global_world_limit=%s,
                owner_rate_limit=%s, global_rate_limit=%s, rate_window_seconds=60
        """, (owner_world_limit, global_world_limit, owner_rate_limit, global_rate_limit))


def test_creation_policy_starts_disabled_and_requires_complete_positive_limits(application_state_dsn):
    with psycopg.connect(application_state_dsn) as conn:
        row = conn.execute(
            "SELECT enabled, owner_world_limit, global_world_limit FROM workspace.hosted_world_creation_policy"
        ).fetchone()
        assert row == (False, None, None)
        with pytest.raises(psycopg.errors.CheckViolation):
            with conn.transaction():
                conn.execute("UPDATE workspace.hosted_world_creation_policy SET enabled = true")
        conn.execute("""
            UPDATE workspace.hosted_world_creation_policy
            SET enabled=true, owner_world_limit=3, global_world_limit=12,
                owner_rate_limit=4, global_rate_limit=20, rate_window_seconds=60
        """)
        assert conn.execute("SELECT enabled FROM workspace.hosted_world_creation_policy").fetchone() == (True,)


@pytest.fixture
def admission_dsn(application_state_dsn, application_state_database):
    # Later forward-only migrations must never be downgraded for this check.
    with empty_app_state(application_state_database) as dsn:
        command.upgrade(cli.alembic_config(), "20261120_0170")
        yield dsn


def test_empty_admission_migration_can_downgrade_and_upgrade(admission_dsn):
    command.downgrade(cli.alembic_config(), "20261119_0169")
    with psycopg.connect(admission_dsn) as conn:
        assert conn.execute("SELECT to_regclass('workspace.hosted_world_admission')").fetchone() == (None,)
    command.upgrade(cli.alembic_config(), "20261120_0170")
    with psycopg.connect(admission_dsn) as conn:
        assert conn.execute("SELECT enabled FROM workspace.hosted_world_creation_policy").fetchone() == (False,)


def test_downgrade_refuses_to_discard_disabled_but_configured_policy(admission_dsn):
    with psycopg.connect(admission_dsn) as conn:
        conn.execute("UPDATE workspace.hosted_world_creation_policy SET owner_world_limit=3")
    with pytest.raises(DBAPIError, match="Cannot discard hosted World admission or creation history"):
        command.downgrade(cli.alembic_config(), "20261119_0169")
    with psycopg.connect(admission_dsn) as conn:
        assert conn.execute("SELECT enabled, owner_world_limit FROM workspace.hosted_world_creation_policy").fetchone() == (False, 3)


def test_admission_cannot_reference_an_unregistered_world(application_state_dsn):
    with psycopg.connect(application_state_dsn) as conn:
        with pytest.raises(psycopg.errors.ForeignKeyViolation):
            with conn.transaction():
                conn.execute(
                    "INSERT INTO workspace.hosted_world_admission (world_id, creator_subject) VALUES (%s, %s)",
                    ("missing-world", "owner"),
                )


def test_creation_is_atomic_idempotent_and_conflicts_are_charged(application_state_dsn):
    _enable(application_state_dsn)
    args = dict(subject="alice", name="Carnival", request_key="request_key_0001")
    created = create_owned_world(**args)
    assert created.record.owner_subject == "alice"
    assert create_owned_world(**args) == created
    with pytest.raises(ApplicationStateConflictError):
        create_owned_world(**{**args, "name": "Another name"})
    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute("SELECT count(*) FROM workspace.hosted_world_creation_attempt").fetchone()[0] == 3
        assert conn.execute("SELECT count(*) FROM workspace.hosted_world_admission").fetchone()[0] == 1
        assert conn.execute("SELECT count(*) FROM workspace.hosted_world_creation_receipt").fetchone()[0] == 1


def test_revoked_receipt_cannot_be_reactivated_and_still_counts_against_quota(application_state_dsn):
    _enable(application_state_dsn, owner_world_limit=1)
    args = dict(subject="alice", name="Carnival", request_key="request_key_0001")
    created = create_owned_world(**args)
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("UPDATE workspace.hosted_world_admission SET revoked_at=now() WHERE world_id=%s", (created.record.world_id,))
    with pytest.raises(ApplicationStateConflictError):
        create_owned_world(**args)
    with pytest.raises(ApplicationStateError) as error:
        create_owned_world(subject="alice", name="Another", request_key="request_key_0002")
    assert error.value.status_code == 429


def test_concurrent_same_key_converges_and_charges_both_attempts(application_state_dsn):
    _enable(application_state_dsn)
    args = dict(subject="alice", name="Carnival", request_key="request_key_0001")
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: create_owned_world(**args), range(2)))
    assert results[0] == results[1]
    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute("SELECT count(*) FROM workspace.hosted_world_creation_attempt").fetchone()[0] == 2
        assert conn.execute("SELECT count(*) FROM workspace.hosted_world_admission").fetchone()[0] == 1


def test_historical_same_name_is_not_adopted(application_state_dsn):
    _enable(application_state_dsn)
    create_world(name="Carnival", owner_subject="alice")
    with pytest.raises(ApplicationStateConflictError):
        create_owned_world(subject="alice", name="Carnival", request_key="request_key_0001")
    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute("SELECT count(*) FROM workspace.hosted_world_admission").fetchone()[0] == 0
        assert conn.execute("SELECT count(*) FROM workspace.hosted_world_creation_attempt").fetchone()[0] == 1


def test_creation_skips_catalog_hydration_and_replay_reads_only_owned_result(application_state_dsn, monkeypatch):
    _enable(application_state_dsn)
    create_world(name="Straße  Gate", owner_subject="alice")
    create_world(name="Garden", owner_subject="bob")
    reads = []
    original = catalog._records

    def track(conn, **scope):
        reads.append(scope)
        return original(conn, **scope)

    monkeypatch.setattr(catalog, "_records", track)
    args = dict(subject="alice", name="Garden", request_key="request_key_0001")
    with pytest.raises(ApplicationStateConflictError, match="name already exists"):
        create_owned_world(**{**args, "name": "STRASSE Gate"})
    created = create_owned_world(**args)
    assert reads == []
    assert create_owned_world(**args) == created
    assert reads == [dict(owner_scope=("alice", [created.record.world_id]))]


def test_foreign_names_and_slug_collisions_do_not_affect_hosted_ids(application_state_dsn):
    _enable(application_state_dsn)
    create_world(name="Secret Carnival", owner_subject="bob")
    same_name = create_owned_world(subject="alice", name="Secret Carnival", request_key="request_key_0001")
    same_slug = create_owned_world(subject="alice", name="Secret-Carnival", request_key="request_key_0002")
    for created in (same_name, same_slug):
        assert re.fullmatch(r"world-[0-9a-f]{32}", created.record.world_id)
        assert created.record.owner_subject == "alice"
    assert same_name.record.world_id != same_slug.record.world_id


def test_retry_denied_after_ownership_change(application_state_dsn):
    _enable(application_state_dsn)
    args = dict(subject="alice", name="Carnival", request_key="request_key_0001")
    created = create_owned_world(**args)
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("UPDATE workspace.managed_world SET owner_subject='bob' WHERE world_id=%s", (created.record.world_id,))
    with pytest.raises(ApplicationStateConflictError):
        create_owned_world(**args)


def test_global_allocation_limit_is_atomic_for_distinct_users(application_state_dsn):
    _enable(application_state_dsn, global_world_limit=1)
    def attempt(subject):
        try:
            return create_owned_world(subject=subject, name="Carnival", request_key="request_key_0001")
        except ApplicationStateError as exc:
            return exc
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(attempt, ["alice", "bob"]))
    assert sum(isinstance(result, ApplicationStateError) and result.status_code == 429 for result in results) == 1
    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute("SELECT count(*) FROM workspace.hosted_world_admission").fetchone()[0] == 1


def test_failure_after_world_insert_rolls_back_world_but_retains_rate_charge(application_state_dsn, monkeypatch):
    _enable(application_state_dsn)
    original = catalog._write
    def fail_after_write(*args, **kwargs):
        original(*args, **kwargs)
        raise RuntimeError("synthetic interrupted creation")
    monkeypatch.setattr(catalog, "_write", fail_after_write)
    with pytest.raises(RuntimeError, match="synthetic interrupted"):
        create_owned_world(subject="alice", name="Carnival", request_key="request_key_0001")
    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute("SELECT count(*) FROM workspace.managed_world").fetchone()[0] == 0
        assert conn.execute("SELECT count(*) FROM workspace.hosted_world_admission").fetchone()[0] == 0
        assert conn.execute("SELECT count(*) FROM workspace.hosted_world_creation_receipt").fetchone()[0] == 0
        assert conn.execute("SELECT count(*) FROM workspace.hosted_world_creation_attempt").fetchone()[0] == 1


def test_global_rate_limit_applies_across_subjects(application_state_dsn):
    _enable(application_state_dsn, global_rate_limit=1)
    create_owned_world(subject="alice", name="Carnival", request_key="request_key_0001")
    with pytest.raises(ApplicationStateError) as error:
        create_owned_world(subject="bob", name="Another", request_key="request_key_0001")
    assert error.value.status_code == 429
    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute("SELECT count(*) FROM workspace.hosted_world_admission").fetchone()[0] == 1


def test_dynamic_access_rechecks_owner_revocation_and_policy(application_state_dsn, monkeypatch):
    _enable(application_state_dsn)
    monkeypatch.setenv("DMB_HOSTED_OWNER_CREATION_CAPABILITY", "1")
    created = create_owned_world(subject="alice", name="Carnival", request_key="request_key_0001")
    world_id = created.record.world_id
    assert owner_admission("alice") == (frozenset({world_id}), True)
    authorize_world_access("alice", frozenset({world_id}), access={})
    with pytest.raises(HTTPException) as foreign:
        authorize_world_access("bob", frozenset({world_id}), access={})
    assert foreign.value.status_code == 403
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("UPDATE workspace.hosted_world_admission SET revoked_at=now() WHERE world_id=%s", (world_id,))
    with pytest.raises(HTTPException) as revoked:
        authorize_world_access("alice", frozenset({world_id}), access={})
    assert revoked.value.status_code == 403
    # An independent static grant remains valid when dynamic admission is revoked.
    authorize_world_access("alice", frozenset({world_id}), access={world_id: frozenset({"alice"})})


def test_owned_world_checks_live_owner_on_the_grant_connection(application_state_dsn, monkeypatch):
    from application_state.storage_observation import observe_storage
    from apps.live_control_server.services import hosted_native_graph_access as access

    _enable(application_state_dsn)
    monkeypatch.setenv("DMB_HOSTED_OWNER_CREATION_CAPABILITY", "1")
    monkeypatch.setenv("DMB_HOSTED_WORLD_ACCESS_JSON", "{}")
    created = create_owned_world(subject="alice", name="Carnival", request_key="request_key_0001")
    world_id = created.record.world_id

    with observe_storage() as admitted:
        assert access._owned_world("alice", world_id) == created.record
    assert admitted["connection"].count == 1
    assert admitted["sql_select"].count == 2

    def transfer_after_grant(*args, **kwargs):
        owned = authorize_world_access(*args, **kwargs)
        with psycopg.connect(application_state_dsn) as writer:
            writer.execute(
                "UPDATE workspace.managed_world SET owner_subject='bob' WHERE world_id=%s",
                (world_id,),
            )
        return owned

    monkeypatch.setattr(access.hosted_auth, "authorize_world_access", transfer_after_grant)
    with observe_storage() as transferred, catalog.reuse_world_read_connection():
        assert catalog.get_world_owner(world_id) == "alice"
        with pytest.raises(HTTPException) as denied:
            access._owned_world("alice", world_id)
        assert denied.value.status_code == 403
        assert catalog.get_world_owner(world_id) == "bob"
    assert transferred["connection"].count == 1
    assert transferred["sql_select"].count == 4


def test_dynamic_authorization_reads_only_requested_nonstatic_worlds(application_state_dsn, monkeypatch):
    from application_state.world_catalog import hosted_creation

    _enable(application_state_dsn)
    monkeypatch.setenv("DMB_HOSTED_OWNER_CREATION_CAPABILITY", "1")
    first, second, third = [
        create_owned_world(subject="alice", name=name, request_key=f"request_key_000{i}").record.world_id
        for i, name in enumerate(("Garden", "Mill", "River"))
    ]
    assert owner_admission("alice") == (frozenset({first, second, third}), True)
    assert owner_admission("alice", requested_ids=set()) == (frozenset(), True)
    reads = []

    def track(subject, *, requested_ids):
        admitted, enabled = owner_admission(subject, requested_ids=requested_ids)
        reads.append((requested_ids, admitted))
        return admitted, enabled

    monkeypatch.setattr(hosted_creation, "owner_admission", track)
    access = {third: frozenset({"alice"})}
    owned = authorize_world_access("alice", frozenset({first, second, third}), access=access)
    assert owned == frozenset({first, second})
    assert reads == [({first, second}, {first, second})]
    with pytest.raises(HTTPException) as denied:
        authorize_world_access("alice", frozenset({first, "unknown", third}), access=access)
    assert denied.value.status_code == 403
    assert reads[-1] == ({first, "unknown"}, {first})


def test_static_access_never_reads_dynamic_policy(application_state_dsn, monkeypatch):
    from application_state.world_catalog import hosted_creation
    monkeypatch.setenv("DMB_HOSTED_OWNER_CREATION_CAPABILITY", "1")
    def forbidden(_subject):
        pytest.fail("static authorization must not read dynamic policy")
    monkeypatch.setattr(hosted_creation, "owner_admission", forbidden)
    authorize_world_access("alice", frozenset({"existing"}), access={"existing": frozenset({"alice"})})


def test_dynamic_policy_failure_denies_dynamic_but_preserves_static(application_state_dsn, monkeypatch):
    from application_state.world_catalog import hosted_creation
    from apps.live_control_server.services.hosted_native_graph_access import _owner_world_candidates
    monkeypatch.setenv("DMB_HOSTED_OWNER_CREATION_CAPABILITY", "1")
    monkeypatch.setenv("DMB_HOSTED_WORLD_ACCESS_JSON", '{"existing":["alice"]}')
    def unavailable(_subject, *, requested_ids=None):
        raise ApplicationStateUnavailableError("synthetic outage")
    monkeypatch.setattr(hosted_creation, "owner_admission", unavailable)
    assert _owner_world_candidates("alice") == frozenset({"existing"})
    authorize_world_access("alice", frozenset({"existing"}), access={"existing": frozenset({"alice"})})
    with pytest.raises(HTTPException) as error:
        authorize_world_access("alice", frozenset({"dynamic"}), access={})
    assert error.value.status_code == 503


def test_owner_candidates_include_only_current_dynamic_owner_and_static_grants(application_state_dsn, monkeypatch):
    from apps.live_control_server.services.hosted_native_graph_access import _owner_world_candidates
    _enable(application_state_dsn)
    monkeypatch.setenv("DMB_HOSTED_OWNER_CREATION_CAPABILITY", "1")
    monkeypatch.setenv("DMB_HOSTED_WORLD_ACCESS_JSON", '{"existing":["alice"]}')
    created = create_owned_world(subject="alice", name="Carnival", request_key="request_key_0001")
    world_id = created.record.world_id
    assert _owner_world_candidates("alice") == frozenset({"existing", world_id})
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("UPDATE workspace.managed_world SET owner_subject='bob' WHERE world_id=%s", (world_id,))
    assert _owner_world_candidates("alice") == frozenset({"existing"})
    assert _owner_world_candidates("bob") == frozenset()


def test_dynamic_owner_check_uses_one_fresh_statement(application_state_dsn, monkeypatch):
    from application_state.storage_observation import observe_storage
    from apps.live_control_server.services.hosted_native_graph_access import _require_world_owner

    _enable(application_state_dsn)
    monkeypatch.setenv("DMB_HOSTED_OWNER_CREATION_CAPABILITY", "1")
    monkeypatch.setenv("DMB_HOSTED_WORLD_ACCESS_JSON", "{}")
    world = create_owned_world(subject="alice", name="Lantern", request_key="request_key_0001").record.world_id
    with observe_storage() as counters:
        _require_world_owner("alice", world)
    assert counters["connection"].count == counters["sql_select"].count == 1
    assert "commit" not in counters

    with psycopg.connect(application_state_dsn, autocommit=True) as conn:
        conn.execute("INSERT INTO application_state.schema_migrations(version_num) VALUES ('wrong_head')")
        try:
            with pytest.raises(HTTPException) as mismatch:
                _require_world_owner("alice", world)
            assert mismatch.value.status_code == 503
        finally:
            conn.execute("DELETE FROM application_state.schema_migrations WHERE version_num='wrong_head'")
        conn.execute("UPDATE workspace.hosted_world_admission SET revoked_at=now() WHERE world_id=%s", (world,))
        with pytest.raises(HTTPException) as revoked:
            _require_world_owner("alice", world)
        assert revoked.value.status_code == 403

        # Static access still requires a fresh owner lookup, even for a former creator.
        monkeypatch.setenv("DMB_HOSTED_WORLD_ACCESS_JSON", '{"' + world + '":["alice"]}')
        _require_world_owner("alice", world)
        conn.execute("UPDATE workspace.managed_world SET owner_subject='bob' WHERE world_id=%s", (world,))
        with pytest.raises(HTTPException) as transferred:
            _require_world_owner("alice", world)
        assert transferred.value.status_code == 403


def test_turn_catalog_reads_reuse_connection_but_recheck_grants_and_schema(application_state_dsn):
    from application_state.agent_conversation.service import IdleTurnConnection, reuse_turn_connection, _turn_write
    from application_state.errors import ApplicationStateMigrationError
    from application_state.storage_observation import observe_storage

    _enable(application_state_dsn)
    world = create_owned_world(subject="alice", name="Mill", request_key="request_key_0001").record.world_id
    idle = IdleTurnConnection()
    try:
        with psycopg.connect(application_state_dsn, autocommit=True) as peer, reuse_turn_connection(idle=idle):
            with observe_storage() as reads:
                assert owner_admission("alice", requested_ids={world}) == (frozenset({world}), True)
                assert catalog.get_world_owner(world) == "alice"
                assert catalog.get_world(world).record.world_id == world
                with _turn_write() as conn:
                    assert conn.execute("SHOW transaction_read_only").fetchone()[0] == "off"
            assert reads["connection"].count == 1
            assert reads["commit"].count == 4
            with _turn_write() as conn, observe_storage() as nested:
                conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
                conn.execute("SELECT 1")
                assert owner_admission("alice", requested_ids={world}) == (frozenset({world}), True)
                peer.execute("UPDATE workspace.hosted_world_admission SET revoked_at=now() WHERE world_id=%s", (world,))
                assert owner_admission("alice", requested_ids={world}) == (frozenset(), True)
                assert catalog.get_world_owner(world) == "alice"
                peer.execute("UPDATE workspace.managed_world SET owner_subject='bob' WHERE world_id=%s", (world,))
                assert catalog.get_world_owner(world) == "bob"
            assert nested["connection"].count == 1
            assert nested["commit"].count == 4
            assert catalog.get_world(world).record.owner_subject == "bob"
            peer.execute("INSERT INTO application_state.schema_migrations(version_num) VALUES ('wrong_head')")
            try:
                with pytest.raises(ApplicationStateMigrationError):
                    catalog.get_world_owner(world)
            finally:
                peer.execute("DELETE FROM application_state.schema_migrations WHERE version_num='wrong_head'")
    finally:
        idle.close()


def test_nested_catalog_session_closes_on_turn_failure(application_state_dsn):
    from application_state.agent_conversation.service import IdleTurnConnection, reuse_turn_connection, _turn_write

    idle = IdleTurnConnection(retain_catalog=True)
    try:
        with pytest.raises(RuntimeError, match="end turn"), reuse_turn_connection(idle=idle):
            with _turn_write() as writer:
                with pytest.raises(ValueError, match="abort read"), catalog.world_read_statement() as first:
                    assert first is not writer
                    raise ValueError("abort read")
                with catalog.world_read_statement() as second:
                    assert second is first
                    with catalog.world_read_statement() as deeper:
                        assert deeper is not second and deeper is not writer
                    assert deeper.closed
            raise RuntimeError("end turn")
        assert first.closed and writer.closed
    finally:
        idle.close()


def test_nested_catalog_does_not_follow_a_replaced_writer_to_another_target(application_state_dsn, monkeypatch):
    from psycopg.conninfo import make_conninfo
    from application_state.agent_conversation import service

    idle = service.IdleTurnConnection(retain_catalog=True)
    target = make_conninfo(application_state_dsn, application_name="replacement")
    try:
        with service.reuse_turn_connection(idle=idle):
            with service._turn_write() as writer, catalog.world_read_statement() as original:
                assert writer is not original
            writer.close()
            monkeypatch.setattr(service, "load_runtime_dsn", lambda: target)
            with service._turn_write(), catalog.world_read_statement() as changed:
                assert changed is not original
                assert changed.execute("SHOW application_name").fetchone() == ("replacement",)
        assert original.closed and changed.closed
    finally:
        idle.close()


def test_nested_catalog_reuses_only_reset_session_across_turns(application_state_dsn):
    from application_state.agent_conversation.service import IdleTurnConnection, reuse_turn_connection, _turn_write
    from application_state.storage_observation import observe_storage

    _enable(application_state_dsn)
    world = create_owned_world(subject="alice", name="Mill", request_key="request_key_0001").record.world_id
    idle = IdleTurnConnection(retain_catalog=True)
    try:
        with reuse_turn_connection(idle=idle), _turn_write() as writer:
            with catalog.world_read_statement() as first:
                assert first is not writer
                first.execute("SET application_name = 'previous-grant'")
            assert owner_admission("alice", requested_ids={world}) == (frozenset({world}), True)
        with psycopg.connect(application_state_dsn, autocommit=True) as peer:
            peer.execute("UPDATE workspace.hosted_world_admission SET revoked_at=now() WHERE world_id=%s", (world,))
        with observe_storage() as metrics, reuse_turn_connection(idle=idle), _turn_write() as second:
            assert second is writer
            with catalog.world_read_statement() as reused:
                assert reused is first
                assert reused.execute("SHOW application_name").fetchone() != ("previous-grant",)
            assert owner_admission("alice", requested_ids={world}) == (frozenset(), True)
        assert "connection" not in metrics
        assert not first.closed
    finally:
        idle.close()
    assert first.closed and writer.closed


def test_removed_world_rejects_delayed_creation_but_releases_name_and_quota(application_state_dsn, monkeypatch):
    from application_state.world_catalog.purge import locked_purge_binding
    from application_state.world_catalog.purge_saved_work import finish_world_cleanup
    from application_state.world_catalog.types import NativeGraphBindingRecord
    from tests.application_state.test_purge_journal import _insert

    _enable(application_state_dsn, owner_world_limit=1)
    args = dict(subject="owner", name="Carnival", request_key="request_key_0001")
    created = create_owned_world(**args)
    original = created.record.world_id
    reserved = created.record.native_graph_binding
    active = NativeGraphBindingRecord(
        native_world_id=reserved.native_world_id, status="active", binding_version=2,
        validated_at=created.record.created_at, validated_head_revision_id="rev:genesis",
        provisioning_id=reserved.provisioning_id, initialization_revision_id="rev:genesis",
    )
    catalog.save_world(created.record.model_copy(update={"native_graph_binding": active}),
                       expected_revision=created.revision)
    with psycopg.connect(application_state_dsn) as conn:
        with pytest.raises(psycopg.errors.ForeignKeyViolation), conn.transaction():
            conn.execute("DELETE FROM workspace.hosted_world_admission WHERE world_id=%s", (original,))
    with locked_purge_binding(actor_subject="owner", world_id=original) as (conn, binding):
        _insert(conn, original, binding.space_id, target_kind="world")
    with psycopg.connect(application_state_dsn, autocommit=True) as conn:
        conn.execute("UPDATE workspace.purge_operation SET acknowledgement_sha256=repeat('a',64)")
        operation, receipt = conn.execute("""UPDATE workspace.purge_operation SET receipt=jsonb_build_object(
            'request_sha256',request_sha256,'preview_sha256',preview_sha256,'purge_id',purge_id)
            RETURNING operation_id,receipt""").fetchone()
        with pytest.raises(psycopg.errors.CheckViolation, match="terminal World binding"):
            conn.execute("SELECT workspace.remove_world_catalog(%s,%s,%s,%s,%s,%s)",
                         (operation, "owner", original, binding.space_id, binding.catalog_revision, 2))
        with conn.transaction():
            conn.execute("LOCK TABLE workspace.managed_world IN EXCLUSIVE MODE")
            with monkeypatch.context() as patch:
                patch.setenv("PGOPTIONS", "-c statement_timeout=3000")
                with pytest.raises(ApplicationStateConflictError, match="busy"):
                    finish_world_cleanup(binding, operation, receipt)
    assert catalog.get_world(original) is not None
    finish_world_cleanup(binding, operation, receipt)
    finish_world_cleanup(binding, operation, receipt)
    assert catalog.get_world(original) is None
    assert original not in owner_admission("owner")[0]

    with pytest.raises(ApplicationStateConflictError, match="creation receipt is unavailable"):
        create_owned_world(**args)
    replacement = create_owned_world(**{**args, "request_key": "request_key_0002"})
    assert replacement.record.world_id != original
    with pytest.raises(ApplicationStateConflictError, match="creation receipt is unavailable"):
        create_owned_world(**args)
    assert create_owned_world(**{**args, "subject": "bob"}).record.owner_subject == "bob"


def test_finish_active_world_as_restricted_runtime(application_state_dsn, monkeypatch):
    from contextlib import contextmanager
    from psycopg import sql
    from uuid import uuid4
    from application_state.unit_of_work import checked_unit_of_work
    from application_state.world_catalog import purge_saved_work
    from application_state.world_catalog.purge import locked_purge_binding
    from tests.application_state.test_world_saved_work_cleanup import _receipt
    from tests.application_state.test_world_catalog_postgres import _catalog

    _enable(application_state_dsn)
    record = _catalog().records[-1].model_copy(update={"access_grants": [], "owner_subject": "owner"})
    catalog.save_world(record, expected_revision=0)
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("INSERT INTO workspace.hosted_world_admission(world_id,creator_subject) VALUES ('reviewed','owner')")
        conn.execute("""INSERT INTO workspace.hosted_world_creation_receipt
            (world_id,creator_subject,request_key,request_sha256)
            VALUES ('reviewed','owner','request_key_0001',repeat('a',64))""")
    with locked_purge_binding(actor_subject="owner", world_id="reviewed") as (_, binding):
        pass
    operation = _receipt(application_state_dsn)
    with psycopg.connect(application_state_dsn) as conn:
        receipt, = conn.execute("SELECT receipt FROM workspace.purge_operation").fetchone()

    @contextmanager
    def restricted():
        role = sql.Identifier("cleanup_" + uuid4().hex)
        with checked_unit_of_work() as conn:
            for statement in (
                "CREATE ROLE {} NOLOGIN",
                "REVOKE EXECUTE ON FUNCTION workspace.lock_world_admission(text,text), workspace.remove_world_catalog(uuid,text,text,text,bigint,bigint), workspace.remove_world_images(uuid,text,text) FROM PUBLIC",
                "GRANT USAGE ON SCHEMA workspace,content,agent,play,combat,plan_action,ingest,media,mechanics_revision TO {}",
                "GRANT SELECT ON ALL TABLES IN SCHEMA workspace,content,agent,play,combat,plan_action,ingest,media,mechanics_revision TO {}",
                "GRANT DELETE,UPDATE ON ALL TABLES IN SCHEMA content,play,combat,plan_action TO {}",
                "GRANT DELETE ON agent.conversation,agent.command_resolution,agent.command_receipt,agent.import_receipt,agent.world_state,ingest.statement_proposal_operation TO {}",
                "GRANT UPDATE ON agent.conversation TO {}",
                "GRANT UPDATE(authored_markdown) ON ingest.document_revision_work TO {}",
                "GRANT UPDATE(cleaned_at) ON workspace.purge_operation TO {}",
                "GRANT UPDATE ON workspace.managed_world,workspace.world_native_binding,workspace.guest_release,workspace.guest_release_publication_receipt TO {}",
                "GRANT EXECUTE ON FUNCTION workspace.lock_world_admission(text,text), workspace.remove_world_catalog(uuid,text,text,text,bigint,bigint), workspace.remove_world_images(uuid,text,text) TO {}",
                "SET LOCAL ROLE {}",
            ):
                conn.execute(sql.SQL(statement).format(role))
            for table in ("managed_world", "hosted_world_admission", "hosted_world_creation_receipt"):
                with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
                    conn.execute(f"DELETE FROM workspace.{table} WHERE false")
            with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
                conn.execute("SELECT FROM workspace.hosted_world_admission FOR SHARE")
            yield conn
            conn.execute("SET CONSTRAINTS ALL IMMEDIATE")
            conn.execute("RESET ROLE")
            conn.execute(sql.SQL("DROP OWNED BY {}").format(role))
            conn.execute(sql.SQL("DROP ROLE {}").format(role))

    monkeypatch.setattr(purge_saved_work, "checked_unit_of_work", restricted)
    purge_saved_work.finish_world_cleanup(binding, operation, receipt)
    assert catalog.get_world("reviewed") is None
    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute("SELECT world_id,request_key FROM workspace.hosted_world_creation_receipt").fetchall() == [
            (None, "request_key_0001")]
