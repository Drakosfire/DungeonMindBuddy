"""One owner action across real local claims with synthetic native receipts."""

import asyncio
from dataclasses import asdict, replace
from uuid import uuid4

import psycopg
from psycopg.types.json import Jsonb
import pytest
from dungeonmind.domain.canonical import canonical_sha256

from application_state.errors import ApplicationStateConflictError
from application_state.world_catalog import service
from apps.live_control_server.services.world_batch_confirmation import (
    ReviewedWorld, batch_confirmation, confirm_world_batch,
)
from apps.live_control_server.services.world_local_review import local_inventory, review_local_world
from tests.application_state.test_world_catalog_postgres import _catalog, _world, stamp_dsn


def _preview(key, *, seed=None):
    space = "native:" + key
    binding = _catalog().records[0].native_graph_binding.model_copy(update={"native_world_id": space})
    world = _world(key, binding=binding, owner="owner")
    service.save_world(world.model_copy(update={"access_grants": []}), expected_revision=0)
    if seed:
        seed(key)
    local = review_local_world(actor_subject="owner", world_id=key)
    operation = uuid4()
    request = dict(asdict(local.binding), operation_id=str(operation), expected_revision_id="head",
                   target_kind="world", target_id=space, inventory_sha256=canonical_sha256(local_inventory(local)))
    native = dict(schema_version="dm_deletion_preview_v1", request=request, counts={}, protected_shared={},
                  state_sha256="a"*64)
    native["preview_sha256"] = canonical_sha256(native)
    provider = dict(owner_id="owner", target=dict(space_id=space), blockers=[],
                    authority_version=native["preview_sha256"], affected={}, protected_shared={},
                    confirmation="confirm-"+key, purge_id="purge:"+uuid4().hex*2)
    return ReviewedWorld(operation, local, native, provider)


def test_batch_consent_rejects_substitutions_before_any_claim(stamp_dsn, tmp_path, monkeypatch):
    monkeypatch.setenv("DMB_ARTIFACT_DATA_ROOT", str(tmp_path))
    one, two = _preview("one"), _preview("two")
    confirmation = batch_confirmation("owner", (one, two))

    def unexpected(**kwargs):
        pytest.fail("unexpected authority call")

    for selection in ((), (one,), (two, one), (one, one), (one, replace(two, operation_id=one.operation_id)),
                      (one, replace(two, provider=dict(two.provider, blockers=["busy"]))),
                      (one, replace(two, provider=dict(two.provider, affected={"files": 9})))):
        with pytest.raises(ApplicationStateConflictError):
            asyncio.run(confirm_world_batch(actor_subject="owner", selection=selection,
                        confirmation=confirmation, dispatch=unexpected, readback=unexpected))
    with pytest.raises(ApplicationStateConflictError):
        batch_confirmation("other", (one, two))
    with psycopg.connect(stamp_dsn) as conn:
        assert conn.execute("SELECT count(*) FROM workspace.purge_operation").fetchone() == (0,)


def test_batch_dispatch_stale_lost_response_and_replay(stamp_dsn, tmp_path, monkeypatch):
    from apps.live_control_server.services.threat_draft_store import create_threat_draft
    from tests.test_threat_draft_store import _world_create_request

    monkeypatch.setenv("DMB_ARTIFACT_DATA_ROOT", str(tmp_path))
    selection = tuple(map(_preview, ("stale", "lost", "done")))
    _preview("unrelated")
    confirmation = batch_confirmation("owner", selection)
    create_threat_draft(tmp_path, _world_create_request(world_id="stale"))
    calls, reads = [], []

    def journal(operation_id):
        with psycopg.connect(stamp_dsn, autocommit=True) as conn:
            purge_id, request, version = conn.execute("""SELECT purge_id,request_sha256,preview_sha256
                FROM workspace.purge_operation WHERE operation_id=%s""", (operation_id,)).fetchone()
            receipt = dict(request_sha256=request, preview_sha256=version, purge_id=purge_id)
            conn.execute("UPDATE workspace.purge_operation SET acknowledgement_sha256=%s WHERE operation_id=%s",
                         (canonical_sha256(receipt), operation_id))
            conn.execute("UPDATE workspace.purge_operation SET receipt=%s WHERE operation_id=%s",
                         (Jsonb(receipt), operation_id))

    def dispatch(*, actor_subject, operation_id):
        calls.append((actor_subject, operation_id))
        if operation_id == selection[1].operation_id:
            raise TimeoutError
        journal(operation_id)

    def readback(*, actor_subject, operation_id):
        reads.append((actor_subject, operation_id))
        journal(operation_id)

    def submit():
        return asyncio.run(confirm_world_batch(actor_subject="owner", selection=selection,
                           confirmation=confirmation, dispatch=dispatch, readback=readback))

    assert submit() == submit() == dict(stale="unavailable", lost="complete", done="complete")
    assert calls == [("owner", item.operation_id) for item in selection[1:]]
    assert reads == calls[:1]
    with psycopg.connect(stamp_dsn) as conn:
        assert conn.execute("SELECT world_id FROM workspace.managed_world ORDER BY world_id").fetchall() == [
            ("stale",), ("unrelated",)]


def test_ambiguous_claim_commit_only_allows_readback(stamp_dsn, tmp_path, monkeypatch):
    from apps.live_control_server.services import world_batch_confirmation as batch

    monkeypatch.setenv("DMB_ARTIFACT_DATA_ROOT", str(tmp_path))
    item = _preview("interrupted")
    original = batch.claim_world_purge
    calls = []

    def disconnect(**kwargs):
        original(**kwargs)
        raise ConnectionError("commit reply lost")

    def unexpected(**kwargs):
        pytest.fail("ambiguous claim must not be dispatched")

    def readback(*, actor_subject, operation_id):
        calls.append((actor_subject, operation_id))
        raise TimeoutError("no native receipt")

    args = dict(actor_subject="owner", selection=(item,), confirmation=batch_confirmation("owner", (item,)),
                dispatch=unexpected, readback=readback)
    with monkeypatch.context() as patch:
        patch.setattr(batch, "claim_world_purge", disconnect)
        assert asyncio.run(confirm_world_batch(**args)) == {"interrupted": "recover_native"}
    assert asyncio.run(confirm_world_batch(**args)) == {"interrupted": "recover_native"}
    assert calls == [("owner", item.operation_id)] * 2
    with psycopg.connect(stamp_dsn) as conn:
        assert conn.execute("SELECT operation_id,receipt FROM workspace.purge_operation").fetchall() == [
            (item.operation_id, None)]


def test_concurrent_confirmation_only_dispatches_once(stamp_dsn, tmp_path, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    monkeypatch.setenv("DMB_ARTIFACT_DATA_ROOT", str(tmp_path))
    item = _preview("concurrent")
    entered, release = Event(), Event()
    dispatches, reads = [], []

    def dispatch(*, actor_subject, operation_id):
        dispatches.append(operation_id)
        entered.set()
        if len(dispatches) == 1 and not release.wait(15):
            pytest.fail("concurrent submission stalled")

    def readback(*, actor_subject, operation_id):
        reads.append(operation_id)

    def submit():
        return asyncio.run(confirm_world_batch(
            actor_subject="owner", selection=(item,), confirmation=batch_confirmation("owner", (item,)),
            dispatch=dispatch, readback=readback,
        ))

    with ThreadPoolExecutor(max_workers=1) as pool:
        first = pool.submit(submit)
        try:
            assert entered.wait(10)
            assert submit() == {"concurrent": "recover_native"}
            assert dispatches == reads == [item.operation_id]
            with psycopg.connect(stamp_dsn) as conn:
                assert conn.execute("SELECT operation_id FROM workspace.purge_operation").fetchall() == [
                    (item.operation_id,)]
        finally:
            release.set()
        assert first.result(timeout=10) == {"concurrent": "recover_native"}
    assert dispatches == [item.operation_id]
    assert reads == [item.operation_id] * 2


def test_batch_summary_only_exposes_reviewed_counts(stamp_dsn, tmp_path, monkeypatch):
    from apps.live_control_server.services.world_batch_confirmation import batch_summary
    from tests.test_threat_draft_store import _world_create_request
    from apps.live_control_server.services.threat_draft_store import create_threat_draft

    monkeypatch.setenv("DMB_ARTIFACT_DATA_ROOT", str(tmp_path))
    empty = dict(objects=0, assertions=0, evidence_refs=0, source_records=0, source_bytes=0,
                 citations=0, publications=0, revisions=0, receipts=0)

    def seed(key):
        create_threat_draft(tmp_path, _world_create_request(world_id=key))
        with psycopg.connect(stamp_dsn) as conn:
            conn.execute("""INSERT INTO content.work_object
                (work_object_id, kind, world_id, title, status, object_revision, created_at, updated_at)
                VALUES (gen_random_uuid(),'plan',%s,'Private','active',1,now(),now())""", (key,))

    selection = []
    for number, key in enumerate(("one", "two"), 1):
        item = _preview(key, seed=seed)
        selection.append(replace(item, provider=dict(
            item.provider, affected=dict(empty, objects=number), protected_shared=dict(empty, citations=1))))
    items = tuple(selection)
    result = batch_summary("owner", items)
    assert result["confirmation"] == batch_confirmation("owner", items)
    changed = replace(items[0].local, name="Changed")
    assert batch_confirmation("owner", (replace(items[0], local=changed), items[1])) != result["confirmation"]
    assert result["totals"]["objects"] == 3
    assert result["totals"]["adventures"] == result["totals"]["statblock_files"] == 2
    assert result["totals"]["citations"] == 0
    assert [row["world_id"] for row in result["worlds"]] == ["one", "two"]
    for row, item in zip(result["worlds"], items):
        assert row.keys() == {"world_id", "name", "operation_id", "affected", "protected"}
        assert row["name"] == "Elderwyld" and row["operation_id"] == str(item.operation_id)
        assert row["protected"]["citations"] == row["affected"]["adventures"] == 1
        assert item.provider["confirmation"] not in str(result)
    assert "Private" not in str(result) and "store_id" not in str(result)
    for invalid in ({}, dict(empty, objects=True), dict(empty, objects=-1), dict(empty, extra=0)):
        with pytest.raises(ApplicationStateConflictError, match="counts"):
            batch_summary("owner", (replace(items[0], provider=dict(items[0].provider, affected=invalid)),))
    with pytest.raises(ApplicationStateConflictError, match="totals"):
        large = replace(items[0], provider=dict(items[0].provider, affected=dict(empty, objects=2**53-1)))
        batch_summary("owner", (large, items[1]))


def test_batch_preview_scans_once_and_isolates_blocked_worlds(stamp_dsn, tmp_path, monkeypatch):
    from apps.live_control_server.services import world_draft_inventory as drafts
    from apps.live_control_server.services.world_batch_preview import preview_world_batch

    monkeypatch.setenv("DMB_ARTIFACT_DATA_ROOT", str(tmp_path))
    keys = ["one", "denied", "blocked", "offline", "mismatch", "badcounts", "two"]
    for key in keys:
        _preview(key)
    from threading import Event
    second_read = Event()
    calls, scans = [], []
    original = drafts._scan

    def scan(root, directory, world_ids, removed_index):
        scans.append(world_ids)
        return original(root, directory, world_ids, removed_index)

    monkeypatch.setattr(drafts, "_scan", scan)
    counts = dict(objects=0, assertions=0, evidence_refs=0, source_records=0, source_bytes=0,
                  citations=0, publications=0, revisions=0, receipts=0)

    def preview(*, actor_subject, operation_id, local):
        key = local.binding.managed_world_id
        calls.append(key)
        if key == "one":
            assert second_read.wait(timeout=5)
        elif key == "two":
            second_read.set()
        with psycopg.connect(stamp_dsn) as conn:
            conn.execute("LOCK TABLE workspace.world_native_binding IN ROW EXCLUSIVE MODE NOWAIT")
        if key == "blocked":
            return None
        if key == "offline":
            raise TimeoutError
        request = dict(asdict(local.binding), operation_id=str(uuid4() if key == "mismatch" else operation_id),
                       target_kind="world", target_id=local.binding.space_id, expected_revision_id="head",
                       inventory_sha256=canonical_sha256(local_inventory(local)))
        native = dict(schema_version="dm_deletion_preview_v1", request=request)
        native["preview_sha256"] = canonical_sha256(native)
        provider = dict(owner_id=actor_subject, target=dict(space_id=local.binding.space_id), blockers=[],
                        authority_version=native["preview_sha256"], affected=dict(counts, objects=1),
                        protected_shared=counts, confirmation="confirm-"+key, purge_id="purge:"+uuid4().hex*2)
        if key == "badcounts":
            provider["affected"] = {}
        return native, provider

    allowed = frozenset(keys) - {"denied"}
    result = preview_world_batch(actor_subject="owner", world_ids=keys, allowed=allowed, preview=preview)
    assert scans == [allowed]
    assert sorted(calls) == sorted(allowed)
    summary = result.display("owner")
    assert summary["unavailable"] == ["denied", "blocked", "offline", "mismatch", "badcounts"]
    assert [row["world_id"] for row in summary["eligible"]["worlds"]] == ["one", "two"]
    assert summary["eligible"]["totals"]["objects"] == 2
    with pytest.raises(ApplicationStateConflictError):
        result.display("stranger")
    calls.clear()
    denied = preview_world_batch(actor_subject="stranger", world_ids=keys, allowed=allowed, preview=preview)
    assert denied.display("stranger") == {"eligible": None, "unavailable": keys}
    assert not calls
    with psycopg.connect(stamp_dsn) as conn:
        assert conn.execute("SELECT count(*) FROM workspace.purge_operation").fetchone() == (0,)


@pytest.mark.parametrize("invalid", ["ab", {"a": 1}, [], ["a", "a"], ["a", " b"], ["a", None]])
def test_batch_preview_rejects_malformed_selection_before_scan(monkeypatch, invalid):
    from application_state.errors import ApplicationStateValidationError
    from apps.live_control_server.services import world_batch_preview as batch

    def unexpected(**kwargs):
        pytest.fail("invalid selection reached storage or native preview")

    monkeypatch.setattr(batch, "review_local_selection", unexpected)
    with pytest.raises(ApplicationStateValidationError):
        batch.preview_world_batch(actor_subject="owner", world_ids=invalid,
                                  allowed=frozenset({"a", "b"}), preview=unexpected)


def test_unclaimed_recovery_serializes_with_first_claim(stamp_dsn, tmp_path, monkeypatch):
    from apps.live_control_server.services.world_batch_recovery import recover_world_batch
    from apps.live_control_server.services.world_purge_consent import claim_world_purge

    monkeypatch.setenv("DMB_ARTIFACT_DATA_ROOT", str(tmp_path))
    late, claimed = _preview("late"), _preview("claimed")

    def claim(item):
        claim_world_purge(actor_subject="owner", world_id=item.local.binding.managed_world_id,
                          operation_id=item.operation_id, expected=item.local, native_preview=item.native,
                          provider_preview=item.provider, confirmation=item.provider["confirmation"])

    def recover(item, allowed, actor="owner"):
        key = item.local.binding.managed_world_id
        return asyncio.run(recover_world_batch(actor_subject=actor, operations={key:item.operation_id},
                           allowed=frozenset(allowed), readback=lambda **kwargs: None))[key]

    assert recover(late, []) == "unavailable"
    assert recover(late, ["late"], "foreign") == "unavailable"
    with psycopg.connect(stamp_dsn) as conn:
        conn.execute("SELECT FROM workspace.managed_world WHERE world_id='late' FOR UPDATE")
        assert recover(late, ["late"]) == "unavailable"
    assert review_local_world(actor_subject="owner", world_id="late") == late.local
    assert recover(late, ["late"]) == recover(late, ["late"]) == "not_started"
    assert review_local_world(actor_subject="owner", world_id="late") == late.local
    with psycopg.connect(stamp_dsn) as conn:
        assert conn.execute("SELECT world_id, operation_id FROM workspace.expired_world_review").fetchall() == [
            ("late", late.operation_id)]
    with pytest.raises(ApplicationStateConflictError):
        claim(late)
    claim(claimed)
    assert recover(claimed, ["claimed"]) == "recover_native"
    assert recover(replace(claimed, operation_id=uuid4()), ["claimed"]) == "unavailable"


@pytest.mark.parametrize("broad_defaults", [False, True])
def test_expiry_runtime_privileges(stamp_dsn, tmp_path, monkeypatch, broad_defaults):
    from importlib import import_module
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    from sqlalchemy import create_engine

    monkeypatch.setenv("DMB_ARTIFACT_DATA_ROOT", str(tmp_path))
    _preview("expiry")
    migration = import_module("application_state.migrations.versions.20261219_0287_expired_world_review")
    engine = create_engine("postgresql+psycopg://", creator=lambda: psycopg.connect(stamp_dsn))
    try:
        with engine.connect() as db, Operations.context(MigrationContext.configure(db)):
            migration.downgrade()
            if not db.exec_driver_sql("SELECT 1 FROM pg_roles WHERE rolname='dmb_app_runtime'").first():
                db.exec_driver_sql("CREATE ROLE dmb_app_runtime NOLOGIN")
            db.exec_driver_sql("GRANT USAGE ON SCHEMA workspace TO dmb_app_runtime")
            db.exec_driver_sql("ALTER DEFAULT PRIVILEGES REVOKE ALL ON TABLES FROM dmb_app_runtime, PUBLIC")
            if broad_defaults:
                db.exec_driver_sql("ALTER DEFAULT PRIVILEGES GRANT ALL ON TABLES TO dmb_app_runtime, PUBLIC")
            migration.upgrade()
            db.exec_driver_sql("SET LOCAL ROLE dmb_app_runtime")
            db.exec_driver_sql("""INSERT INTO workspace.expired_world_review
                VALUES ('expiry',gen_random_uuid()) ON CONFLICT DO NOTHING""")
            assert db.exec_driver_sql("SELECT count(*) FROM workspace.expired_world_review").scalar_one() == 1
            assert not db.exec_driver_sql("""SELECT has_table_privilege(current_user,
                'workspace.expired_world_review', 'UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER')""").scalar_one()
            db.rollback()
    finally:
        engine.dispose()


def test_world_reads_limit_workers_and_propagate_request_context():
    from contextvars import ContextVar
    from threading import Barrier, get_ident

    from apps.live_control_server.services.world_local_review import ordered_world_reads

    request = ContextVar("request")
    request.set("owner")
    ready = Barrier(3, timeout=5)

    def read(world):
        assert request.get() == "owner"
        request.set(world)
        if world in ("0", "1", "2"):
            ready.wait()
        return world, get_ident()

    keys = [str(i) for i in range(12)]
    results = ordered_world_reads(read, keys)
    assert [key for key, _ in results] == keys
    assert len({thread for _, thread in results}) == 3
    assert request.get() == "owner"
    assert ordered_world_reads(lambda key: get_ident(), ["single"]) == [get_ident()]


def test_world_read_failure_drains_running_workers_and_preserves_error(monkeypatch):
    from threading import Event

    from apps.live_control_server.services import world_local_review as review

    acquired, release, released = Event(), Event(), Event()
    failure = RuntimeError("inventory failed")
    wait = review.wait

    def read(key):
        if key == "broken":
            assert acquired.wait(timeout=5)
            raise failure
        acquired.set()
        try:
            assert release.wait(timeout=5)
        finally:
            released.set()

    def drain(pending):
        assert acquired.is_set() and not released.is_set()
        release.set()
        return wait(pending)

    monkeypatch.setattr(review, "wait", drain)
    try:
        with pytest.raises(RuntimeError) as caught:
            review.ordered_world_reads(read, ["broken", "locked"])
        assert caught.value is failure
        assert released.is_set()
    finally:
        release.set()
    assert review.ordered_world_reads(str.upper, ["a", "b"]) == ["A", "B"]


def test_deletion_connections_separate_transactions_credentials_and_failures(stamp_dsn):
    from application_state.world_catalog.purge_transactions import deletion_connections, purge_transaction

    with deletion_connections():
        with purge_transaction() as first:
            xid = first.execute("SELECT pg_current_xact_id()").fetchone()
            with purge_transaction() as nested:
                assert first is not nested
        with purge_transaction(stamp_dsn) as explicit:
            assert explicit not in (first, nested)
        assert explicit.closed
        with pytest.raises(RuntimeError, match="abort"), purge_transaction() as reused:
            assert reused is first
            assert reused.execute("SELECT pg_current_xact_id()").fetchone() != xid
            raise RuntimeError("abort")
        assert reused.closed
        with purge_transaction() as remaining:
            assert remaining is nested
    assert remaining.closed


def test_deletion_connection_returned_after_request_exit_is_closed(stamp_dsn):
    from contextvars import copy_context
    from threading import Event, Thread
    from application_state.world_catalog.purge_transactions import deletion_connections, purge_transaction

    ready, finish = Event(), Event()
    connections = []

    def worker():
        with purge_transaction() as conn:
            connections.append(conn)
            ready.set()
            finish.wait(10)

    with deletion_connections():
        thread = Thread(target=copy_context().run, args=(worker,))
        thread.start()
        assert ready.wait(10)
    assert not connections[0].closed
    finish.set()
    thread.join(10)
    assert connections[0].closed


def test_next_claim_overlaps_dispatch_but_native_calls_stay_ordered(stamp_dsn, tmp_path, monkeypatch):
    from threading import Event
    from apps.live_control_server.services import world_batch_confirmation as batch

    monkeypatch.setenv("DMB_ARTIFACT_DATA_ROOT", str(tmp_path))
    selection = tuple(map(_preview, ("one", "two", "three")))
    operations = [item.operation_id for item in selection]
    claimed_second, release_first = Event(), Event()
    calls = []
    original = batch.claim_world_purge

    def claim(**kwargs):
        original(**kwargs)
        if kwargs["operation_id"] == operations[1]:
            claimed_second.set()

    def dispatch(*, actor_subject, operation_id):
        calls.append(operation_id)
        if operation_id == operations[0] and claimed_second.wait(5):
            release_first.set()
        raise TimeoutError

    monkeypatch.setattr(batch, "claim_world_purge", claim)
    result = asyncio.run(confirm_world_batch(
        actor_subject="owner", selection=selection, confirmation=batch_confirmation("owner", selection),
        dispatch=dispatch, readback=lambda **kwargs: None,
    ))
    assert release_first.is_set()
    assert calls == operations
    assert result == dict.fromkeys(("one", "two", "three"), "recover_native")


def test_cancel_during_dispatch_leaves_next_claim_for_readback(stamp_dsn, tmp_path, monkeypatch):
    from threading import Event
    from apps.live_control_server.services import world_batch_confirmation as batch
    from apps.live_control_server.services.world_batch_recovery import recover_world_batch

    monkeypatch.setenv("DMB_ARTIFACT_DATA_ROOT", str(tmp_path))
    selection = tuple(map(_preview, ("one", "two", "three")))
    operations = [item.operation_id for item in selection]
    started, second, finish = Event(), Event(), Event()
    claims, calls, reads = [], [], []
    original = batch.claim_world_purge

    def claim(**kwargs):
        original(**kwargs)
        claims.append(kwargs["operation_id"])
        if len(claims) == 2:
            second.set()

    def dispatch(*, actor_subject, operation_id):
        calls.append(operation_id)
        started.set()
        finish.wait(10)

    async def interrupt():
        task = asyncio.create_task(confirm_world_batch(
            actor_subject="owner", selection=selection, confirmation=batch_confirmation("owner", selection),
            dispatch=dispatch, readback=lambda **kwargs: pytest.fail("unexpected readback"),
        ))
        try:
            assert await asyncio.to_thread(started.wait, 5)
            assert await asyncio.to_thread(second.wait, 5)
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
        finally:
            finish.set()

    monkeypatch.setattr(batch, "claim_world_purge", claim)
    asyncio.run(interrupt())
    assert claims == operations[:2]
    assert calls == operations[:1]
    result = asyncio.run(recover_world_batch(
        actor_subject="owner", operations={"two": operations[1]},
        readback=lambda **kwargs: reads.append(kwargs["operation_id"]),
    ))
    assert result == {"two": "recover_native"}
    assert reads == [operations[1]]
