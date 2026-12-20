"""Storage invariants only. Native proof verification belongs to the coordinator."""

from uuid import uuid4

import psycopg
from psycopg.types.json import Jsonb
import pytest

from application_state.authority import compute_fingerprint


def _insert(conn, world="w", space="s", **override):
    operation = str(uuid4())
    request = dict(operation_id=operation, owner_subject="owner", managed_world_id=world, space_id=space)
    request.update(override)
    conn.execute("""
        INSERT INTO workspace.purge_operation
        (operation_id, owner_subject, world_id, space_id, request, native_preview, owner_preview,
         confirmation, request_sha256, preview_sha256, purge_id)
        VALUES (%s,'owner',%s,%s,%s,'{"version":1}','{"version":2}','{"confirmed":true}',%s,%s,%s)
    """, (operation, world, space, Jsonb(request), "a"*64, "b"*64, "purge:"+uuid4().hex*2))


def test_pending_survives_disconnect_and_excludes_other_confirmations(application_state_dsn):
    before = compute_fingerprint().digest
    with psycopg.connect(application_state_dsn) as conn:
        _insert(conn)
    assert before != compute_fingerprint().digest
    with psycopg.connect(application_state_dsn, autocommit=True) as conn:
        for world, space in (("w","other"), ("other","s")):
            with pytest.raises(psycopg.errors.UniqueViolation):
                _insert(conn, world, space)
        _insert(conn, "other", "other")
        assert conn.execute("SELECT count(*) FROM workspace.purge_operation").fetchone() == (2,)


def test_recovery_requires_matching_immutable_receipt_before_cleanup(application_state_dsn):
    with psycopg.connect(application_state_dsn, autocommit=True) as conn:
        with pytest.raises(psycopg.errors.CheckViolation):
            _insert(conn, owner_subject="stranger")
        _insert(conn)
        update = "UPDATE workspace.purge_operation SET "
        receipt = """receipt=jsonb_build_object('request_sha256',request_sha256,
            'preview_sha256',preview_sha256,'purge_id',purge_id)"""
        with pytest.raises(psycopg.errors.RaiseException):
            conn.execute(update + receipt)
        conn.execute(update + "acknowledgement_sha256=repeat('a',64)")
        with pytest.raises(psycopg.errors.CheckViolation):
            conn.execute(update + "receipt='{}'")
        for change in ("owner_subject='other'", "cleaned_at=now()", receipt+", cleaned_at=now()"):
            with pytest.raises(psycopg.errors.RaiseException):
                conn.execute(update + change)
        with conn.transaction():
            conn.execute(update + receipt)
            with pytest.raises(psycopg.errors.RaiseException), conn.transaction():
                conn.execute(update + "cleaned_at=now()")
    with psycopg.connect(application_state_dsn, autocommit=True) as conn:
        with pytest.raises(psycopg.errors.RaiseException):
            conn.execute(update + "receipt=NULL")
        with pytest.raises(psycopg.errors.UniqueViolation):
            _insert(conn)
        conn.execute(update + "cleaned_at=now()")
        with pytest.raises(psycopg.errors.RaiseException):
            conn.execute(update + "cleaned_at=NULL")
        _insert(conn)


def test_acknowledgement_survives_conflicting_readback(application_state_dsn):
    from concurrent.futures import ThreadPoolExecutor
    from functools import partial
    from threading import Barrier

    from application_state.errors import ApplicationStateNotFoundError
    from application_state.world_catalog.purge_journal import pin_receipt_sha256

    with psycopg.connect(application_state_dsn) as conn:
        _insert(conn)
        operation, purge = conn.execute(
            "SELECT operation_id, purge_id FROM workspace.purge_operation"
        ).fetchone()
    pin = partial(pin_receipt_sha256, actor_subject="owner", operation_id=operation)
    for overrides in (dict(actor_subject="other"), dict(operation_id=uuid4())):
        with pytest.raises(ApplicationStateNotFoundError):
            pin(purge, "a"*64, **overrides)
    with pytest.raises(ApplicationStateNotFoundError):
        pin("purge:"+"0"*64, "a"*64)

    barrier = Barrier(2)

    def race(digest):
        barrier.wait(timeout=5)
        return pin(purge, digest)

    candidates = ["b"*64, "c"*64]
    with ThreadPoolExecutor(2) as pool:
        first, second = pool.map(race, candidates)
    assert first == second and first in candidates
    assert pin(purge, "d"*64) == first
    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute(
            "SELECT acknowledgement_sha256, receipt, cleaned_at FROM workspace.purge_operation"
        ).fetchone() == (first, None, None)
        with pytest.raises(psycopg.errors.RaiseException):
            conn.execute("UPDATE workspace.purge_operation SET acknowledgement_sha256=NULL")


def test_world_purge_statuses_reconcile_mixed_batch(application_state_dsn, tmp_path, monkeypatch):
    from dungeonmind.domain.canonical import canonical_sha256
    from application_state.agent_conversation import AgentConversationService
    from application_state.storage_observation import observe_storage
    from application_state.world_catalog import service
    from application_state.world_catalog.purge import locked_purge_binding
    from application_state.world_catalog.purge_saved_work import finish_active_world_cleanup
    from apps.live_control_server.services import conversation_erasure
    from apps.live_control_server.services.world_purge_status import WorldPurgeStatus as Status, world_purge_statuses
    from tests.application_state.test_conversation_library import new
    from tests.application_state.test_world_catalog_postgres import _catalog, _world

    monkeypatch.setattr(conversation_erasure, "artifact_data_root", lambda: tmp_path)
    operations = {"absent": uuid4()}
    file = tmp_path / "out" / "agent_request_evidence" / f"{uuid4()}.json"
    file.parent.mkdir(mode=0o700, parents=True)
    file.write_text("{}")
    with psycopg.connect(application_state_dsn, autocommit=True) as conn:
        for key in ("pending", "pinned", "local", "broken", "files", "done", "pdf", "missing", "retained"):
            space = "native:" + key
            binding = _catalog().records[0].native_graph_binding.model_copy(update={"native_world_id": space})
            world = _world(key, binding=binding, owner="owner")
            if key != "missing":
                service.save_world(world.model_copy(update={"access_grants": []}), expected_revision=0)
            if key == "files":
                cid = new(AgentConversationService(), world=key)
                conn.execute("""INSERT INTO agent.conversation_evidence_file
                    (world_id,conversation_id,evidence_id,kind) VALUES ('files',%s,%s,'prompt')""", (cid, file.stem))
            _insert(conn, key, space, target_kind="pdf_revision" if key == "pdf" else "world")
            operation, purge_id = conn.execute(
                "SELECT operation_id,purge_id FROM workspace.purge_operation WHERE world_id=%s", (key,),
            ).fetchone()
            operations[key] = operation
            if key in ("pending", "pdf", "missing"):
                continue
            receipt = dict(request_sha256="a"*64, preview_sha256="b"*64, purge_id=purge_id)
            digest = "f"*64 if key == "broken" else canonical_sha256(receipt)
            conn.execute("UPDATE workspace.purge_operation SET acknowledgement_sha256=%s WHERE operation_id=%s",
                         (digest, operation))
            if key == "pinned":
                continue
            conn.execute("UPDATE workspace.purge_operation SET receipt=%s WHERE operation_id=%s",
                         (Jsonb(receipt), operation))
            if key == "retained":
                conn.execute("UPDATE workspace.purge_operation SET cleaned_at=now() WHERE operation_id=%s", (operation,))
            if key in ("files", "done"):
                with locked_purge_binding(actor_subject="owner", world_id=key) as (_, active):
                    pass
                finish_active_world_cleanup(active, operation, receipt)

    from apps.live_control_server.services.world_purge_status import pending_world_deletions

    def pair(key):
        return dict(world_id=key, operation_id=str(operations[key]))

    with observe_storage() as counters:
        assert pending_world_deletions("owner", frozenset(operations)) == [
            pair(key) for key in ("broken", "files", "local", "pending", "pinned")]
        assert counters["connection"].count == 1
    assert pending_world_deletions("other", frozenset(operations)) == []
    assert pending_world_deletions("owner", frozenset()) == [pair("files")]
    assert file.exists()
    with observe_storage() as counters:
        result = world_purge_statuses(actor_subject="owner", operations=operations)
        assert counters["connection"].count == 1
    assert list(result) == list(operations)
    assert result == dict(absent=Status.UNAVAILABLE, pending=Status.RECOVER_NATIVE, pinned=Status.RECOVER_NATIVE,
                          local=Status.FINISH_LOCAL, broken=Status.UNAVAILABLE, files=Status.FINISH_FILES,
                          done=Status.COMPLETE, pdf=Status.UNAVAILABLE, missing=Status.UNAVAILABLE,
                          retained=Status.UNAVAILABLE)
    assert set(world_purge_statuses(actor_subject="other", operations=operations).values()) == {Status.UNAVAILABLE}
    swapped = {"pending": operations["done"], "done": operations["pending"]}
    assert set(world_purge_statuses(actor_subject="owner", operations=swapped).values()) == {Status.UNAVAILABLE}
    import asyncio
    from apps.live_control_server.services import world_batch_recovery as recovery

    def unexpected(**kwargs):
        pytest.fail("file-only recovery must skip native readback and catalog cleanup")

    monkeypatch.setattr(recovery, "finish_local_world", unexpected)
    remaining = {key: operations[key] for key in ("files", "done", "pending", "local")}
    assert asyncio.run(recovery.recover_world_batch(
        actor_subject="owner", operations=remaining, readback=unexpected, allowed=frozenset(),
    )) == dict(files=Status.COMPLETE, done=Status.COMPLETE, pending=Status.UNAVAILABLE, local=Status.UNAVAILABLE)
    assert not file.exists()
    assert pending_world_deletions("owner", frozenset()) == []
    assert world_purge_statuses(actor_subject="owner", operations=operations)["files"] == Status.COMPLETE


def test_world_purge_statuses_validate_before_query():
    from application_state.errors import ApplicationStateValidationError
    from apps.live_control_server.services.world_purge_status import world_purge_statuses

    assert world_purge_statuses(actor_subject="owner", operations={}) == {}
    op = uuid4()
    for batch in ({"one": op, "two": op}, {"": op}, {"one": str(op)}):
        with pytest.raises(ApplicationStateValidationError):
            world_purge_statuses(actor_subject="owner", operations=batch)


def test_recover_world_batch_lost_response_and_partial_retry(application_state_dsn, tmp_path, monkeypatch):
    import asyncio
    from dungeonmind.domain.canonical import canonical_sha256
    from application_state.world_catalog import service
    from application_state.world_catalog.purge import locked_purge_binding
    from apps.live_control_server.services import world_batch_recovery as recovery
    from apps.live_control_server.services.world_statblock_erasure import statblock_manifest
    from apps.live_control_server.services.world_statblock_inventory import review_world_statblocks
    from tests.application_state.test_world_catalog_postgres import _catalog, _world

    monkeypatch.setenv("DMB_ARTIFACT_DATA_ROOT", str(tmp_path))
    operations = {"absent": uuid4()}
    for key in ("offline", "interrupted", "lost"):
        space = "native:" + key
        native = _catalog().records[0].native_graph_binding.model_copy(update={"native_world_id": space})
        world = _world(key, binding=native, owner="owner")
        service.save_world(world.model_copy(update={"access_grants": []}), expected_revision=0)
        review = review_world_statblocks(tmp_path, {key})[key]
        operation = operations[key] = uuid4()
        request = dict(operation_id=str(operation), owner_subject="owner", managed_world_id=key,
                       space_id=space, target_kind="world")
        with locked_purge_binding(actor_subject="owner", world_id=key) as (conn, binding):
            manifest = statblock_manifest(binding, review)
            conn.execute("""INSERT INTO workspace.purge_operation
                (operation_id, owner_subject, world_id, space_id, request, native_preview, owner_preview,
                 confirmation, request_sha256, preview_sha256, purge_id)
                VALUES (%s,'owner',%s,%s,%s,'{"version":1}',%s,'{"confirmed":true}',%s,%s,%s)""",
                (operation, key, space, Jsonb(request), Jsonb(dict(statblock_files=manifest)),
                 "a"*64, "b"*64, "purge:"+uuid4().hex*2))

    reads, cleanups = [], []
    original = recovery.finish_local_world

    def readback(*, actor_subject, operation_id):
        assert actor_subject == "owner"
        reads.append(operation_id)
        if operation_id == operations["offline"] and reads.count(operation_id) == 1:
            raise TimeoutError
        with psycopg.connect(application_state_dsn, autocommit=True) as conn:
            purge_id, = conn.execute("SELECT purge_id FROM workspace.purge_operation WHERE operation_id=%s",
                                     (operation_id,)).fetchone()
            receipt = dict(request_sha256="a"*64, preview_sha256="b"*64, purge_id=purge_id)
            conn.execute("UPDATE workspace.purge_operation SET acknowledgement_sha256=%s WHERE operation_id=%s",
                         (canonical_sha256(receipt), operation_id))
            conn.execute("UPDATE workspace.purge_operation SET receipt=%s WHERE operation_id=%s",
                         (Jsonb(receipt), operation_id))
        if operation_id == operations["lost"]:
            raise TimeoutError

    async def finish(**kwargs):
        key = kwargs["world_id"]
        cleanups.append(key)
        if key == "interrupted" and cleanups.count(key) == 1:
            raise OSError
        return await original(**kwargs)

    monkeypatch.setattr(recovery, "finish_local_world", finish)

    def resume(owner="owner"):
        return asyncio.run(recovery.recover_world_batch(actor_subject=owner, operations=operations, readback=readback))

    assert set(resume("other").values()) == {"unavailable"}
    assert not reads and not cleanups
    assert resume() == dict(absent="unavailable", offline="recover_native", interrupted="finish_local", lost="complete")
    assert cleanups == ["interrupted", "lost"]
    assert resume() == resume() == dict(absent="unavailable", offline="complete", interrupted="complete", lost="complete")
    assert len(reads) == 4 and reads.count(operations["offline"]) == 2
    assert cleanups == ["interrupted", "lost", "offline", "interrupted"]


def test_world_batch_reuses_bounded_workers_after_failure(monkeypatch):
    import asyncio
    from threading import Barrier, Lock
    from apps.live_control_server.services import world_batch_recovery as recovery

    operations = {str(i): uuid4() for i in range(8)}
    states = dict.fromkeys(operations, recovery.Status.RECOVER_NATIVE)
    monkeypatch.setattr(recovery, "_snapshot", lambda actor, batch: (states.copy(), {}))
    started = Barrier(3, timeout=5)
    lock = Lock()
    calls = []
    active = peak = 0

    def readback(*, actor_subject, operation_id):
        nonlocal active, peak
        with lock:
            calls.append(operation_id)
            position = len(calls)
            active += 1
            peak = max(peak, active)
        try:
            if position <= 3:
                started.wait()
                raise TimeoutError
        finally:
            with lock:
                active -= 1

    assert asyncio.run(recovery.recover_world_batch(
        actor_subject="owner", operations=operations, readback=readback,
    )) == states
    assert not started.broken and peak == 3
    assert sorted(calls) == sorted(operations.values())


def test_verified_receipt_storage_requires_exact_owner_operation_and_pin(application_state_dsn):
    from dungeonmind.domain.canonical import canonical_sha256
    from application_state.errors import ApplicationStateIntegrityError
    from application_state.world_catalog.purge_journal import pin_receipt_sha256, store_verified_receipt

    with psycopg.connect(application_state_dsn) as conn:
        _insert(conn)
        operation, purge = conn.execute("SELECT operation_id,purge_id FROM workspace.purge_operation").fetchone()
    receipt = dict(request_sha256="a"*64, preview_sha256="b"*64, purge_id=purge)
    args = dict(actor_subject="owner", operation_id=operation, purge_id=purge, receipt=receipt)
    with pytest.raises(ApplicationStateIntegrityError):
        store_verified_receipt(**args)
    pin_receipt_sha256(purge, canonical_sha256(receipt), actor_subject="owner", operation_id=operation)
    for wrong in (dict(actor_subject="foreign"), dict(operation_id=uuid4()), dict(purge_id="purge:"+"c"*64),
                  dict(receipt=None), dict(receipt=dict(receipt, changed=True))):
        with pytest.raises(ApplicationStateIntegrityError):
            store_verified_receipt(**(args | wrong))
    store_verified_receipt(**args)
    store_verified_receipt(**args)
    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute("SELECT receipt, cleaned_at FROM workspace.purge_operation").fetchone() == (receipt,None)


def test_publication_refuses_a_snapshot_that_can_hide_a_committed_claim(application_state_dsn):
    from application_state.world_catalog.purge import WorldRemovalPending, lock_world_publication

    with psycopg.connect(application_state_dsn) as writer:
        writer.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        check = "SELECT FROM workspace.purge_operation WHERE world_id='stale'"
        assert writer.execute(check).fetchone() is None
        with psycopg.connect(application_state_dsn) as claimant:
            _insert(claimant, "stale", "native:stale", target_kind="world")
        assert writer.execute(check).fetchone() is None
        with pytest.raises(WorldRemovalPending):
            lock_world_publication(writer, "stale", "native:stale")


def test_reservation_claim_and_terminal_cleanup_require_exact_catalog_identity(application_state_dsn):
    from application_state.world_catalog.service import save_world
    from tests.application_state.test_world_catalog_postgres import _catalog

    record = _catalog().records[3].model_copy(update={"owner_subject": "owner", "access_grants": []})
    save_world(record, expected_revision=0)
    active = _catalog().records[0].model_copy(update={"owner_subject": "owner", "access_grants": []})
    save_world(active, expected_revision=0)
    world = record.world_id
    binding = record.native_graph_binding
    space = binding.native_world_id
    exact = dict(target_kind="world", target_id=space, catalog_revision=1,
                 binding_version=binding.binding_version, absent_provisioning_id=binding.provisioning_id)
    with psycopg.connect(application_state_dsn, autocommit=True) as conn:
        for invalid in (
            dict(target_kind="world"), dict(exact, absent_provisioning_id=None),
            dict(exact, absent_provisioning_id="provision:" + "e"*32),
            dict(exact, binding_version=binding.binding_version+1), dict(exact, catalog_revision=2),
            dict(exact, expected_revision_id="revision"), dict(exact, target_id="other"),
            dict(exact, target_kind="entity"),
        ):
            with pytest.raises(psycopg.errors.CheckViolation, match="reservation"):
                _insert(conn, world, space, **invalid)
        for wrong_world in (active.world_id, "missing"):
            with pytest.raises(psycopg.errors.CheckViolation, match="reservation"):
                _insert(conn, wrong_world, space, target_kind="world")
        other = active.native_graph_binding.native_world_id
        with pytest.raises(psycopg.errors.CheckViolation, match="reservation"):
            _insert(conn, active.world_id, other, **dict(exact, target_id=other))

        with pytest.raises(psycopg.errors.CheckViolation, match="reservation"):
            _insert(conn, world, other, **dict(exact, target_id=other))
        conn.execute("UPDATE workspace.managed_world SET owner_subject='neighbor' WHERE world_id=%s", (world,))
        with pytest.raises(psycopg.errors.CheckViolation, match="reservation"):
            _insert(conn, world, space, **exact)
        conn.execute("UPDATE workspace.managed_world SET owner_subject='owner' WHERE world_id=%s", (world,))

        _insert(conn, world, space, **exact)
        _assert_downgrade_refused(application_state_dsn)
        conn.execute("UPDATE workspace.purge_operation SET acknowledgement_sha256=repeat('a',64)")
        operation, = conn.execute("""UPDATE workspace.purge_operation SET receipt=jsonb_build_object(
            'request_sha256',request_sha256,'preview_sha256',preview_sha256,'purge_id',purge_id)
            RETURNING operation_id""").fetchone()
        remove = "SELECT workspace.remove_world_catalog(%s,'owner',%s,%s,1,%s)"
        args = (operation, world, space, binding.binding_version)
        with pytest.raises(psycopg.errors.CheckViolation):
            conn.execute(remove, args)
        for rollback in (True, False):
            with conn.transaction(force_rollback=rollback):
                conn.execute("UPDATE workspace.purge_operation SET cleaned_at=now()")
                conn.execute("SELECT workspace.remove_world_images(%s,'owner',%s)", (operation, world))
                conn.execute(remove, args)
                assert conn.execute("SELECT world_id FROM workspace.managed_world").fetchall() == [(active.world_id,)]
            remaining = conn.execute("SELECT 1 FROM workspace.managed_world WHERE world_id=%s", (world,))
            assert (remaining.fetchone() is not None) == rollback
            assert conn.execute("SELECT cleaned_at IS NULL FROM workspace.purge_operation").fetchone() == (rollback,)


def _assert_downgrade_refused(dsn):
    from importlib import import_module

    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    from sqlalchemy import create_engine
    from sqlalchemy.exc import DBAPIError

    migration = import_module("application_state.migrations.versions.20261219_0288_world_reservation_cleanup")
    engine = create_engine("postgresql+psycopg://", creator=lambda: psycopg.connect(dsn))
    try:
        with engine.connect() as db, Operations.context(MigrationContext.configure(db)):
            with pytest.raises(DBAPIError, match="Cannot reinterpret a journaled World reservation"):
                migration.downgrade()
            db.rollback()
            assert db.exec_driver_sql("""SELECT count(*) FROM pg_trigger
                WHERE tgrelid='workspace.purge_operation'::regclass
                  AND tgname='check_world_reservation' AND tgenabled='O'""").scalar_one() == 1
            assert db.exec_driver_sql("SELECT count(*) FROM workspace.purge_operation").scalar_one() == 1
    finally:
        engine.dispose()


def test_reservation_migration_preserves_existing_function_privileges(application_state_dsn):
    from importlib import import_module

    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    from sqlalchemy import create_engine

    migration = import_module("application_state.migrations.versions.20261219_0288_world_reservation_cleanup")
    engine = create_engine("postgresql+psycopg://", creator=lambda: psycopg.connect(application_state_dsn))
    try:
        with engine.connect() as db, Operations.context(MigrationContext.configure(db)):
            migration.downgrade()
            db.exec_driver_sql("REVOKE EXECUTE ON FUNCTION workspace.remove_world_images FROM PUBLIC")

            def functions():
                return db.exec_driver_sql("""
                    SELECT oid, proowner, proacl, prosecdef, proconfig, prosrc FROM pg_proc
                    WHERE pronamespace='workspace'::regnamespace AND prosrc LIKE '%%b.status=''active''%%'
                    ORDER BY oid
                """).all()

            before = functions()
            migration.upgrade()
            after = functions()
            assert [row[:-1] for row in before] == [row[:-1] for row in after]
            assert sum(a != b for a, b in zip(before, after, strict=True)) == 10
            assert not db.exec_driver_sql("""SELECT has_function_privilege('public',
                'workspace.check_world_reservation()', 'EXECUTE')""").scalar_one()
            migration.downgrade()
            assert functions() == before
            db.rollback()
    finally:
        engine.dispose()
