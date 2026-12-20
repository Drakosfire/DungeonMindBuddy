"""Storage tests. The trusted host independently verifies the native proof."""

from uuid import uuid4

import psycopg
from psycopg.types.json import Jsonb
import pytest

from application_state.mechanics_revisions.purge import PurgeTarget
from application_state.world_catalog.purge import lock_world_publication
from tests.application_state.test_world_mechanics_associations_postgres import _managed_world
from tests.application_state.test_world_statblock_erasure import _reserve


@pytest.fixture(autouse=True)
def restore_permissions(application_state_dsn):
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("REVOKE EXECUTE ON FUNCTION workspace.release_world_claim FROM PUBLIC")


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


@pytest.mark.parametrize("reuse", ["operation", "purge"])
def test_waiting_insert_cannot_reuse_cancelled_key(application_state_dsn, reuse):
    from concurrent.futures import ThreadPoolExecutor
    from time import monotonic, sleep

    _managed_world()
    with (ThreadPoolExecutor(max_workers=1) as pool,
          psycopg.connect(application_state_dsn, autocommit=True) as conn,
          psycopg.connect(application_state_dsn, autocommit=True) as other):
        operation = _reserve(conn, [])
        proof = _proof(conn, operation)
        op = operation if reuse == "operation" else uuid4()
        purge = proof["purge_id"] if reuse == "purge" else "purge:" + "d"*64
        request = dict(operation_id=str(op), owner_subject="owner", managed_world_id="other",
                       space_id="native:other", target_kind="pdf_revision")
        with conn.transaction():
            _release(conn, operation, proof)
            attempt = pool.submit(other.execute, """
                INSERT INTO workspace.purge_operation
                    (operation_id,owner_subject,world_id,space_id,request,native_preview,
                     owner_preview,confirmation,request_sha256,preview_sha256,purge_id)
                VALUES (%s,'owner','other','native:other',%s,'{"v":1}','{"v":1}',
                        '{"ok":true}',repeat('a',64),repeat('b',64),%s)
                ON CONFLICT DO NOTHING
            """, (op, Jsonb(request), purge))
            deadline = monotonic() + 5
            while not conn.execute("SELECT pg_backend_pid() = ANY(pg_blocking_pids(%s))",
                                   (other.info.backend_pid,)).fetchone()[0]:
                assert not attempt.done() and monotonic() < deadline
                sleep(0.01)
        with pytest.raises(psycopg.errors.CheckViolation, match="fresh purge"):
            attempt.result(timeout=5)
        assert not conn.execute("SELECT FROM workspace.purge_operation").fetchall()


@pytest.mark.parametrize("reference", ["image", "conversation"])
def test_cleanup_reference_preserves_claim_and_statblocks(application_state_dsn, reference):
    from application_state import media
    from tests.integration.test_media_catalog_postgres import png

    _managed_world()
    image = media.stage_image(png(), "fixture", {})
    target = PurgeTarget("sb_one", "elderwyld", uuid4(), 2, "rev_exact")
    with psycopg.connect(application_state_dsn, autocommit=True) as conn:
        operation = _reserve(conn, [target])
        if reference == "image":
            conn.execute("INSERT INTO workspace.image_erasure_ack VALUES (%s,%s,%s)",
                         (operation, image["asset_id"], b"proof"))
        else:
            conn.execute("""INSERT INTO agent.conversation_erasure_file
                (conversation_id,evidence_id,kind,world_operation_id)
                VALUES (gen_random_uuid(),gen_random_uuid(),'prompt',%s)""", (operation,))
        with pytest.raises(psycopg.errors.ForeignKeyViolation):
            _release(conn, operation, _proof(conn, operation))
        assert not conn.execute("SELECT FROM workspace.world_cancellation").fetchall()
        assert conn.execute("SELECT operation_id FROM workspace.purge_operation").fetchone() == (operation,)
        assert conn.execute("SELECT world_operation_id FROM mechanics_revision.purge").fetchone() == (operation,)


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
            conn.execute("GRANT EXECUTE ON FUNCTION workspace.release_world_claim TO PUBLIC")
            with pytest.raises(psycopg.errors.InsufficientPrivilege, match="restoration"), conn.transaction():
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
