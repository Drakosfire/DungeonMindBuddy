"""Storage tests. The trusted host independently verifies the native proof."""

from uuid import uuid4

import psycopg
from psycopg.types.json import Jsonb
import pytest

from application_state.mechanics_revisions.purge import PurgeTarget
from application_state.world_catalog.purge import lock_world_publication
from tests.application_state.test_world_mechanics_associations_postgres import _managed_world
from tests.application_state.test_world_statblock_erasure import _reserve


def _proof(conn, operation):
    purge, request, preview = conn.execute("""
        SELECT purge_id,request_sha256,preview_sha256 FROM workspace.purge_operation
        WHERE operation_id=%s
    """, (operation,)).fetchone()
    return dict(schema_version="dm_deletion_cancellation_v1", operation_id=str(operation),
                purge_id=purge, request_sha256=request, preview_sha256=preview)


def _release(conn, operation, proof, actor="owner", world="elderwyld"):
    conn.execute("SELECT workspace.release_world_claim(%s,%s,%s,%s)",
                 (operation, actor, world, Jsonb(proof)))


def test_exact_cancellation_releases_only_unstarted_reservations(application_state_dsn):
    _managed_world()
    target = PurgeTarget("sb_one", "elderwyld", uuid4(), 2, "rev_exact")
    with psycopg.connect(application_state_dsn, autocommit=True) as conn:
        operation = _reserve(conn, [target])
        proof = _proof(conn, operation)
        for field in (*proof, "extra"):
            with pytest.raises(psycopg.errors.CheckViolation):
                _release(conn, operation, proof | {field: "changed"})
        for scope in (dict(actor="other"), dict(world="other")):
            with pytest.raises(psycopg.errors.CheckViolation):
                _release(conn, operation, proof, **scope)
        with conn.transaction(force_rollback=True):
            _release(conn, operation, proof)
            assert not conn.execute("SELECT FROM mechanics_revision.purge").fetchall()
        assert conn.execute("SELECT statblock_id FROM mechanics_revision.purge").fetchall() == [("sb_one",)]
        assert not conn.execute("SELECT FROM workspace.world_cancellation").fetchall()
        _release(conn, operation, proof)
        assert not conn.execute("SELECT FROM mechanics_revision.purge").fetchall()
        assert not conn.execute("SELECT FROM workspace.purge_operation").fetchall()
        assert conn.execute("SELECT proof FROM workspace.world_cancellation").fetchone() == (proof,)
        with conn.transaction():
            lock_world_publication(conn, "elderwyld", "native:eldyrwild")
        assert _reserve(conn, [target]) != operation


def test_started_or_acknowledged_operation_cannot_be_released(application_state_dsn):
    _managed_world()
    target = PurgeTarget("sb_one", "elderwyld", uuid4(), 2, "rev_exact")
    with psycopg.connect(application_state_dsn, autocommit=True) as conn:
        operation = _reserve(conn, [target])
        proof = _proof(conn, operation)
        with conn.transaction(force_rollback=True):
            conn.execute("UPDATE mechanics_revision.purge SET provider_confirmed=true")
            with pytest.raises(psycopg.errors.ForeignKeyViolation), conn.transaction():
                _release(conn, operation, proof)
        conn.execute("UPDATE workspace.purge_operation SET acknowledgement_sha256=repeat('c',64)")
        with pytest.raises(psycopg.errors.CheckViolation):
            _release(conn, operation, proof)
        assert not conn.execute("SELECT FROM workspace.world_cancellation").fetchall()
        assert conn.execute("SELECT operation_id FROM workspace.purge_operation").fetchone() == (operation,)


def test_cancellation_retires_both_ids_across_targets(application_state_dsn):
    _managed_world()
    with psycopg.connect(application_state_dsn, autocommit=True) as conn:
        operation = _reserve(conn, [])
        proof = _proof(conn, operation)
        _release(conn, operation, proof)
        for op, purge in ((operation, "purge:" + "d"*64), (uuid4(), proof["purge_id"])):
            request = dict(operation_id=str(op), owner_subject="owner", managed_world_id="other",
                           space_id="native:other", target_kind="pdf_revision")
            with pytest.raises(psycopg.errors.CheckViolation, match="fresh purge"):
                conn.execute("""
                    INSERT INTO workspace.purge_operation
                        (operation_id,owner_subject,world_id,space_id,request,native_preview,
                         owner_preview,confirmation,request_sha256,preview_sha256,purge_id)
                    VALUES (%s,'owner','other','native:other',%s,'{"v":1}','{"v":1}',
                            '{"ok":true}',repeat('a',64),repeat('b',64),%s)
                    ON CONFLICT DO NOTHING
                """, (op, Jsonb(request), purge))
        assert not conn.execute("SELECT FROM workspace.purge_operation").fetchall()


def test_reserved_world_cancellation_keeps_provisioning_binding(application_state_dsn):
    from application_state.world_catalog.service import save_world
    from tests.application_state.test_purge_journal import _insert
    from tests.application_state.test_world_catalog_postgres import _catalog

    world = _catalog().records[3].model_copy(update={"owner_subject": "owner", "access_grants": []})
    save_world(world, expected_revision=0)
    binding = world.native_graph_binding
    with psycopg.connect(application_state_dsn, autocommit=True) as conn:
        _insert(conn, world.world_id, binding.native_world_id, target_kind="world",
                target_id=binding.native_world_id, catalog_revision=1, binding_version=binding.binding_version,
                absent_provisioning_id=binding.provisioning_id)
        operation, = conn.execute("SELECT operation_id FROM workspace.purge_operation").fetchone()
        _release(conn, operation, _proof(conn, operation), world=world.world_id)
        assert conn.execute("SELECT provisioning_id,status FROM workspace.world_native_binding").fetchall() == [
            (binding.provisioning_id, "provisioning")]


def test_cancellation_requires_separate_authority_and_committed_claim(application_state_dsn):
    from importlib import import_module

    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    from sqlalchemy import create_engine

    # The test snapshot is restored with --no-privileges. Exercise actual
    # migration grants before testing an unprivileged caller.
    migration = import_module("application_state.migrations.versions.20261219_0289_world_cancellation")
    engine = create_engine("postgresql+psycopg://", creator=lambda: psycopg.connect(application_state_dsn))
    try:
        with engine.begin() as db, Operations.context(MigrationContext.configure(db)):
            migration.downgrade()
            migration.upgrade()
    finally:
        engine.dispose()
    _managed_world()
    with psycopg.connect(application_state_dsn, autocommit=True) as conn:
        with conn.transaction():
            operation = _reserve(conn, [])
            proof = _proof(conn, operation)
            with pytest.raises(psycopg.errors.CheckViolation), conn.transaction():
                _release(conn, operation, proof)
        with conn.transaction(force_rollback=True):
            conn.execute("CREATE ROLE test_cancel_claim NOLOGIN")
            conn.execute("GRANT USAGE ON SCHEMA workspace TO test_cancel_claim")
            conn.execute("SET LOCAL ROLE test_cancel_claim")
            with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
                _release(conn, operation, proof)
            conn.execute("RESET ROLE")
            conn.execute("GRANT EXECUTE ON FUNCTION workspace.release_world_claim TO test_cancel_claim")
            conn.execute("SET LOCAL ROLE test_cancel_claim")
            _release(conn, operation, proof)
            with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
                conn.execute("DELETE FROM workspace.world_cancellation")
