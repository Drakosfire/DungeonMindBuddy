"""Real APP World metadata storage and explicit adoption; native authority untouched."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from threading import Barrier, Event
from time import monotonic

import psycopg
import pytest

from application_state.errors import (
    ApplicationStateConflictError, ApplicationStateIntegrityError, ApplicationStateMigrationError, ApplicationStateNotFoundError,
    ApplicationStateValidationError,
)
from application_state.storage_observation import observe_storage
from application_state.world_catalog import service
from application_state.world_catalog.types import (
    NativeGraphBindingRecord, NativeGraphProvisioningRecord, WorldAccessGrant,
    WorldContainerRecord, WorldContainerRegistryDocument,
)
from scripts.adopt_world_catalog import adopt_file


pytestmark = pytest.mark.usefixtures('application_state_dsn')


def _world(world_id='elderwyld', *, binding=None, owner='subject:owner'):
    return WorldContainerRecord(world_id=world_id, name='Elderwyld',
        source_root_relpath='corpus/' + world_id + '-markdown',
        created_at='2026-10-20T01:02:03.123456Z', owner_subject=owner,
        native_graph_binding=binding, access_grants=([
            WorldAccessGrant(subject='subject:writer', permissions=('write',), granted_by_subject=owner),
            WorldAccessGrant(subject='subject:reader', permissions=('read',), granted_by_subject=owner),
        ] if owner else []))


def _catalog():
    binding = NativeGraphBindingRecord(native_world_id='native:eldyrwild', status='active',
        binding_version=7, validated_at='2026-10-20T04:05:06Z', validated_head_revision_id=' rev:exact ')
    return WorldContainerRegistryDocument(records=[
        _world(binding=binding),
        _world('unowned', owner=None),
        _world('inactive', binding=binding.model_copy(update={'status': 'inactive', 'binding_version': 8})),
        _world('provisioning', binding=NativeGraphProvisioningRecord(
            native_world_id='world:' + 'a' * 32, provisioning_id='provision:' + 'b' * 32)),
        _world('reviewed', binding=binding.model_copy(update={'native_world_id': 'native:reviewed',
            'provisioning_id': 'provision:' + 'c' * 32, 'initialization_revision_id': 'rev:genesis'})),
    ])


def test_dry_run_adoption_and_exact_replay_preserve_all_metadata_without_files(monkeypatch):
    document = _catalog()
    monkeypatch.setattr(Path, 'open', lambda *_a, **_k: pytest.fail('World store opened a file'))
    report = service.adopt_world_catalog(document)
    assert report.status == 'would_adopt' and report.world_count == 5
    assert service.list_worlds() == []
    assert service.adopt_world_catalog(document, dry_run=False).status == 'adopted'
    expected = sorted(document.records, key=lambda record: record.world_id)
    assert [row.record for row in service.list_worlds()] == expected
    assert {row.revision for row in service.list_worlds()} == {1}
    assert service.adopt_world_catalog(document, dry_run=False).status == 'already_present'
    assert service.get_world('absent') is None


def test_owned_catalog_snapshot_preserves_scope_and_grant_order():
    document = _catalog()
    service.adopt_world_catalog(document, dry_run=False)
    foreign = service.save_world(_world('foreign', owner='subject:other'), expected_revision=0)
    active, unowned, _, provisioning, _ = document.records
    allowed = [provisioning.world_id, foreign.record.world_id, unowned.world_id, active.world_id, 'missing']

    with observe_storage() as counters:
        rows = service.list_owned_worlds('subject:owner', allowed)
    assert [row.record for row in rows] == [active, provisioning]
    assert [row.revision for row in rows] == [1, 1]
    # One schema check and one metadata statement, regardless of World count.
    assert counters['sql_select'].count == 2
    assert service.list_owned_worlds('subject:owner', []) == []


def test_catalog_connection_reuse_keeps_fresh_snapshots_and_closes_on_error(monkeypatch):
    first = service.save_world(_catalog().records[0], expected_revision=0)
    connections = []
    connect = service.connect_with_observation

    def track_connection(dsn, **options):
        conn = connect(dsn, **options)
        connections.append(conn)
        return conn

    monkeypatch.setattr(service, 'connect_with_observation', track_connection)
    with pytest.raises(RuntimeError, match='stop capture'):
        with service.reuse_world_read_connection():
            assert service.get_world('elderwyld') == first
            inactive = first.record.native_graph_binding.model_copy(
                update={'status': 'inactive', 'binding_version': 8},
            )
            changed = service.save_world(
                first.record.model_copy(update={'native_graph_binding': inactive}),
                expected_revision=first.revision,
            )
            assert service.get_world('elderwyld') == changed
            assert service.get_world_owner('elderwyld') == changed.record.owner_subject
            assert service.get_world('absent') is None
            assert len(connections) == 1 and not connections[0].closed
            assert connections[0].autocommit
            assert connections[0].info.transaction_status is psycopg.pq.TransactionStatus.IDLE
            raise RuntimeError('stop capture')
    assert connections[0].closed
    assert service.get_world('elderwyld') == changed
    assert len(connections) == 2 and connections[1].closed


def test_world_container_checks_live_schema_in_one_statement(application_state_dsn):
    document = _catalog()
    service.adopt_world_catalog(document, dry_run=False)
    for record in document.records:
        with observe_storage() as observed:
            stored = service.get_world(record.world_id)
        assert stored == service.StoredWorld(record, revision=1)
        assert observed["sql_select"].count == 1
        assert observed["connection"].count == 1
        assert "commit" not in observed

    with observe_storage() as missing:
        assert service.get_world("absent") is None
    assert missing["sql_select"].count == 1
    with psycopg.connect(application_state_dsn, autocommit=True) as conn:
        conn.execute(
            "INSERT INTO application_state.schema_migrations(version_num) VALUES ('wrong_head')",
        )
        try:
            for world in (document.records[0].world_id, "absent"):
                with pytest.raises(ApplicationStateMigrationError, match="multiple revisions"):
                    service.get_world(world)
        finally:
            conn.execute(
                "DELETE FROM application_state.schema_migrations WHERE version_num='wrong_head'",
            )


def test_world_owner_projection_uses_one_fresh_statement(application_state_dsn):
    original = service.save_world(_world(), expected_revision=0)
    service.save_world(_world('unowned', owner=None), expected_revision=0)
    assert service.get_world_owner('absent') is None
    assert service.get_world_owner('unowned') is None
    with observe_storage() as counters:
        assert service.get_world_owner('elderwyld') == original.record.owner_subject
    assert counters['connection'].count == 1
    assert counters['sql_select'].count == 1
    assert 'commit' not in counters

    with psycopg.connect(application_state_dsn, autocommit=True) as conn:
        conn.execute("UPDATE workspace.managed_world SET owner_subject = %s WHERE world_id = %s",
                     ('subject:subsequent-owner', 'elderwyld'))
        assert service.get_world_owner('elderwyld') == 'subject:subsequent-owner'

        conn.execute("INSERT INTO application_state.schema_migrations(version_num) VALUES (%s)", ('wrong_head',))
        try:
            with pytest.raises(ApplicationStateMigrationError, match='multiple revisions'):
                service.get_world_owner('elderwyld')
        finally:
            conn.execute("DELETE FROM application_state.schema_migrations WHERE version_num = %s", ('wrong_head',))


@pytest.mark.parametrize("hosted", [False, True])
def test_world_binding_projection_preserves_current_descriptor_in_one_statement(application_state_dsn, hosted):
    from application_state.agent_conversation.service import IdleTurnConnection, reuse_turn_connection
    document = _catalog()
    service.adopt_world_catalog(document, dry_run=False)
    assert service.get_world_binding('absent') is None
    for expected in document.records:
        with observe_storage() as counters:
            actual = service.get_world_binding(expected.world_id)
        assert actual == service.StoredWorldBinding(
            expected.world_id, expected.source_root_relpath, expected.native_graph_binding,
        )
        assert counters['connection'].count == counters['sql_select'].count == 1
        assert 'commit' not in counters

    original = document.records[0]
    inactive = original.native_graph_binding.model_copy(update={'status': 'inactive', 'binding_version': 8})
    idle = IdleTurnConnection()
    try:
        scope = reuse_turn_connection(idle=idle) if hosted else service.reuse_world_read_connection()
        with scope:
            assert service.get_world_binding(original.world_id).native_graph_binding == original.native_graph_binding
            service.save_world(original.model_copy(update={'native_graph_binding': inactive}), expected_revision=1)
            with observe_storage() as reads:
                assert service.get_world_binding(original.world_id).native_graph_binding == inactive
            assert "connection" not in reads
    finally:
        idle.close()

    with psycopg.connect(application_state_dsn, autocommit=True) as conn:
        conn.execute("UPDATE workspace.world_native_binding SET native_world_id=%s WHERE world_id=%s",
                     ('native:invalid\nidentity', original.world_id))
        with pytest.raises(ApplicationStateIntegrityError, match='stored World binding is invalid'):
            service.get_world_binding(original.world_id)
        conn.execute("INSERT INTO application_state.schema_migrations(version_num) VALUES (%s)", ('wrong_head',))
        try:
            with pytest.raises(ApplicationStateMigrationError, match='multiple revisions'):
                service.get_world_binding('absent')
        finally:
            conn.execute("DELETE FROM application_state.schema_migrations WHERE version_num = %s", ('wrong_head',))

def test_metadata_cas_preserves_identity_and_rejects_stale_writer():
    first = service.save_world(_world(), expected_revision=0)
    changed = first.record.model_copy(update={'name': 'Renamed without identity change'})
    second = service.save_world(changed, expected_revision=first.revision)
    assert second.revision == 2 and second.record.world_id == first.record.world_id
    for expected in (0, 1):
        with pytest.raises(ApplicationStateConflictError):
            service.save_world(first.record, expected_revision=expected)
    assert service.get_world(first.record.world_id) == second


def test_concurrent_first_writers_cannot_overwrite_each_other(monkeypatch):
    barrier = Barrier(2)
    write = service._write
    def simultaneous(*args, **kwargs):
        barrier.wait(timeout=10)
        return write(*args, **kwargs)
    monkeypatch.setattr(service, '_write', simultaneous)
    def attempt(name):
        try:
            return service.save_world(_world().model_copy(update={'name': name}), expected_revision=0)
        except ApplicationStateConflictError:
            return None
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(attempt, ['first', 'second']))
    winners = [row for row in results if row is not None]
    assert len(winners) == 1
    assert service.get_world('elderwyld') == winners[0]


def test_native_claim_conflict_rolls_back_metadata_and_grants():
    document = _catalog()
    original = document.records[0]
    service.save_world(original, expected_revision=0)
    other = service.save_world(_world('other'), expected_revision=0)
    conflicting = other.record.model_copy(update={'name': 'must roll back',
        'native_graph_binding': original.native_graph_binding, 'access_grants': []})
    with pytest.raises(ApplicationStateConflictError):
        service.save_world(conflicting, expected_revision=other.revision)
    assert service.get_world('other') == other
    assert service.get_world('elderwyld').record == original


def test_populated_catalog_is_never_merged_or_repaired_by_adoption():
    before = service.save_world(_world(), expected_revision=0)
    with pytest.raises(ApplicationStateConflictError):
        service.adopt_world_catalog(_catalog(), dry_run=False)
    assert service.list_worlds() == [before]


def test_failed_adoption_rolls_back_every_world(monkeypatch):
    write = service._write
    count = 0
    def failing(*args, **kwargs):
        nonlocal count
        count += 1
        if count == 2:
            raise ApplicationStateConflictError('injected interruption')
        return write(*args, **kwargs)
    monkeypatch.setattr(service, '_write', failing)
    with pytest.raises(ApplicationStateConflictError, match='interruption'):
        service.adopt_world_catalog(_catalog(), dry_run=False)
    assert service.list_worlds() == []


@pytest.mark.parametrize('violation', ['duplicate-world', 'legacy', 'invalid-owner'])
def test_invalid_catalog_cannot_create_authority(violation):
    world = _world()
    document = WorldContainerRegistryDocument(records=[world])
    if violation == 'duplicate-world':
        document = document.model_copy(update={'records': [world, world]})
    elif violation == 'legacy':
        document = document.model_copy(update={'schema_version': 'dmb_world_container_registry_v2'})
    else:
        document = document.model_copy(update={'records': [world.model_copy(update={'owner_subject': None})]})
    with pytest.raises(ApplicationStateValidationError):
        service.adopt_world_catalog(document, dry_run=False)
    assert service.list_worlds() == []


def test_corrupt_stored_access_metadata_is_reported_not_recovered(application_state_dsn):
    saved = service.save_world(_world(), expected_revision=0)
    with observe_storage() as owner_read:
        assert service.get_world('elderwyld', required_owner_subject=saved.record.owner_subject) == saved
    assert owner_read['sql_select'].count == 1
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute('UPDATE workspace.managed_world SET owner_subject=NULL')
    with pytest.raises(ApplicationStateIntegrityError):
        service.list_worlds()
    with pytest.raises(ApplicationStateIntegrityError):
        service.get_world("elderwyld")
    with observe_storage() as foreign_read:
        assert service.get_world('elderwyld', required_owner_subject=saved.record.owner_subject) is None
    assert foreign_read['sql_select'].count == 1


def test_offline_file_input_requires_exact_reviewed_hash_and_defaults_to_dry_run(tmp_path):
    path = tmp_path / 'explicit-input.json'
    raw = _catalog().model_dump_json().encode()
    path.write_bytes(raw)
    assert adopt_file(path, expected_sha256=sha256(raw).hexdigest()).status == 'would_adopt'
    assert service.list_worlds() == []
    path.write_bytes(raw + b'\n')
    with pytest.raises(ApplicationStateValidationError, match='reviewed SHA-256'):
        adopt_file(path, expected_sha256=sha256(raw).hexdigest(), apply=True)
    assert service.list_worlds() == []
    assert adopt_file(path, expected_sha256=sha256(path.read_bytes()).hexdigest(), apply=True).status == 'adopted'


@pytest.mark.parametrize('expected', [True, -1, '0'])
def test_cas_requires_an_exact_revision(expected):
    with pytest.raises(ApplicationStateValidationError):
        service.save_world(_world(), expected_revision=expected)
    assert service.list_worlds() == []


def test_provisioning_operation_cannot_be_claimed_by_another_world():
    reviewed = _catalog().records[-1]
    service.save_world(reviewed, expected_revision=0)
    other_binding = reviewed.native_graph_binding.model_copy(update={'native_world_id': 'native:distinct'})
    with pytest.raises(ApplicationStateConflictError):
        service.save_world(_world('another', binding=other_binding), expected_revision=0)
    assert service.get_world('another') is None
    assert service.get_world(reviewed.world_id).record == reviewed


def test_create_world_is_file_free_and_reuses_exact_null_owner_reservation(monkeypatch):
    monkeypatch.setattr(Path, 'open', lambda *_a, **_k: pytest.fail('World creation opened a file'))
    first = service.create_world(name='  Glass   Orchard  ', owner_subject=None)
    second = service.create_world(name='GLASS ORCHARD', owner_subject=None)
    assert first == second
    assert first.record.name == 'Glass Orchard'
    assert first.record.world_id == 'glass-orchard'
    assert first.record.owner_subject is None
    assert first.revision == 1
    assert isinstance(first.record.native_graph_binding, NativeGraphProvisioningRecord)
    assert service.list_worlds() == [first]


def test_concurrent_create_uses_normalized_name_not_only_derived_id():
    barrier = Barrier(4)
    def attempt(name):
        barrier.wait(timeout=10)
        return service.create_world(name=name, owner_subject='subject:owner')
    # casefold names match even though ASCII-derived slugs differ.
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(attempt, ['Straße', 'STRASSE', '  Straße ', 'strasse']))
    assert all(row == rows[0] for row in rows)
    assert rows[0].revision == 1
    assert service.list_worlds() == [rows[0]]


def test_create_equal_names_keep_owners_distinct_and_idempotent():
    local = service.create_world(name='Test Realm', owner_subject=None)
    barrier = Barrier(2)
    def attempt(owner):
        barrier.wait(timeout=10)
        return service.create_world(name='TEST REALM', owner_subject=owner)
    with ThreadPoolExecutor(max_workers=2) as pool:
        owned = list(pool.map(attempt, ['subject:one', 'subject:two']))
    rows = [local, *owned]
    assert len({row.record.world_id for row in rows}) == 3
    assert len({row.record.native_graph_binding.native_world_id for row in rows}) == 3
    assert len({row.record.native_graph_binding.provisioning_id for row in rows}) == 3
    for row in rows:
        assert service.create_world(name=' test   realm ', owner_subject=row.record.owner_subject) == row
    assert len(service.list_worlds()) == 3


def test_create_loads_only_an_exact_replay_and_rejects_foreign_id_collision(monkeypatch):
    from uuid import UUID

    reads = []
    original = service._records

    def track(conn, **scope):
        reads.append(scope)
        return original(conn, **scope)

    monkeypatch.setattr(service, '_records', track)
    first = service.create_world(name='Grove')
    monkeypatch.setattr(service, 'uuid4', lambda: UUID(int=1))
    second = service.create_world(name='Grove', owner_subject='subject:two')
    with pytest.raises(ApplicationStateConflictError):
        service.create_world(name='Grove', owner_subject='subject:three')
    assert reads == []
    assert service.create_world(name='GROVE', owner_subject='subject:two') == second
    assert reads == [{'world_id': second.record.world_id}]
    assert service.list_worlds() == [first, second]


def test_create_different_names_with_same_slug_conflict_without_new_rows():
    first = service.create_world(name='Glass Orchard')
    with pytest.raises(ApplicationStateConflictError):
        service.create_world(name='Glass-Orchard')
    assert service.list_worlds() == [first]


def test_create_null_owner_cannot_adopt_an_owned_name():
    first = service.create_world(name='Owned World', owner_subject='subject:one')
    with pytest.raises(ApplicationStateConflictError):
        service.create_world(name='Owned World')
    assert service.list_worlds() == [first]


def test_create_ambiguous_retained_names_never_selects_or_merges_them():
    first = service.save_world(_world(), expected_revision=0)
    second = service.save_world(_world('another-id'), expected_revision=0)
    before = service.list_worlds()
    with pytest.raises(ApplicationStateConflictError, match='ambiguous'):
        service.create_world(name=' ELDERWYLD ', owner_subject='subject:owner')
    assert service.list_worlds() == before
    assert set(row.record.world_id for row in before) == {first.record.world_id, second.record.world_id}


def test_create_reuses_retained_unbound_record_and_all_grants_without_rewriting():
    first = service.save_world(_world(), expected_revision=0)
    assert first.record.native_graph_binding is None
    assert service.create_world(name='elderwyld', owner_subject='subject:owner') == first
    assert service.get_world(first.record.world_id) == first


def test_create_partial_write_failure_rolls_back_world_and_reservation(monkeypatch):
    write = service._write
    def interrupted(*args, **kwargs):
        write(*args, **kwargs)
        raise ApplicationStateConflictError('injected create interruption')
    monkeypatch.setattr(service, '_write', interrupted)
    with pytest.raises(ApplicationStateConflictError, match='interruption'):
        service.create_world(name='Interrupted World', owner_subject='subject:owner')
    assert service.list_worlds() == []


@pytest.mark.parametrize('name,owner', [('', None), ('  ', None), ('World', ' bad-owner')])
def test_create_invalid_input_cannot_allocate_metadata(name, owner):
    with pytest.raises(ApplicationStateValidationError):
        service.create_world(name=name, owner_subject=owner)
    assert service.list_worlds() == []


def test_create_native_reservation_conflict_rolls_back_the_new_metadata(monkeypatch):
    from types import SimpleNamespace
    monkeypatch.setattr(service, 'uuid4', lambda: SimpleNamespace(hex='a' * 32))
    first = service.create_world(name='First World')
    with pytest.raises(ApplicationStateConflictError, match='reservation'):
        service.create_world(name='Second World')
    assert service.list_worlds() == [first]
    assert service.get_world('second-world') is None


@pytest.mark.parametrize('writer', ['save', 'adoption'])
def test_create_serializes_with_other_metadata_writers_without_lock_upgrade(writer, monkeypatch, application_state_dsn):
    base = _world()
    if writer == 'save':
        service.save_world(base, expected_revision=0)
    entered = Event()
    release = Event()
    write = service._write
    writer_pid = []

    def paused(conn, record, **kwargs):
        if record.world_id == base.world_id:
            writer_pid.append(conn.info.backend_pid)
            entered.set()
            if not release.wait(timeout=10):
                raise RuntimeError('test did not release metadata writer')
        return write(conn, record, **kwargs)

    monkeypatch.setattr(service, '_write', paused)
    def ordinary_writer():
        if writer == 'save':
            return service.save_world(base, expected_revision=1)
        return service.adopt_world_catalog(WorldContainerRegistryDocument(records=[base]), dry_run=False)

    with ThreadPoolExecutor(max_workers=2) as pool:
        saving = pool.submit(ordinary_writer)
        creating = None
        try:
            assert entered.wait(timeout=10)
            creating = pool.submit(service.create_world, name='Concurrent Create')
            # Observe the actual conflicting table-lock request, not elapsed time
            # or thread scheduling. The bounded deadline is test supervision only.
            with psycopg.connect(application_state_dsn, autocommit=True) as observer:
                deadline = monotonic() + 10
                while True:
                    waiting = observer.execute("""SELECT count(*) FROM pg_locks
                        WHERE relation='workspace.managed_world'::regclass
                        AND mode='ExclusiveLock' AND NOT granted""").fetchone()[0]
                    if waiting:
                        break
                    assert monotonic() < deadline, 'create never reached its table lock'
                    Event().wait(0.01)
                locks = {row[0] for row in observer.execute("""SELECT mode FROM pg_locks
                    WHERE relation='workspace.managed_world'::regclass
                    AND pid=%s AND granted""", (writer_pid[0],))}
            expected = 'RowExclusiveLock' if writer == 'save' else 'ExclusiveLock'
            assert expected in locks, 'writer would upgrade its table lock behind waiting create'
        finally:
            release.set()
        assert saving.result(timeout=10) is not None
        assert creating is not None
        created = creating.result(timeout=10)
    assert created.record.world_id == 'concurrent-create'
    assert {row.record.world_id for row in service.list_worlds()} == {'elderwyld', 'concurrent-create'}


def test_grant_transform_cannot_change_identity_or_binding_and_noop_keeps_revision():
    initial = service.save_world(_world(), expected_revision=0)
    def mutate_copy(record):
        record.name = "Must not persist"
        record.owner_subject = "subject:other"
        record.native_graph_binding = None
        return record.access_grants
    assert service.update_world_grants(initial.record.world_id, mutate_copy) == initial
    assert service.get_world(initial.record.world_id) == initial


def test_invalid_grant_transform_rolls_back_and_missing_world_fails_closed():
    from application_state.errors import ApplicationStateNotFoundError
    initial = service.save_world(_world(), expected_revision=0)
    with pytest.raises(ApplicationStateValidationError):
        service.update_world_grants(initial.record.world_id, lambda _: [{"subject": "bad"}])
    assert service.get_world(initial.record.world_id) == initial
    with pytest.raises(ApplicationStateNotFoundError):
        service.update_world_grants("absent", lambda _: [])


def test_grant_transforms_read_latest_serialized_state(monkeypatch):
    initial = service.save_world(_world(), expected_revision=0)
    first_inside, release_first, second_started = Event(), Event(), Event()
    seen = []
    def first(record):
        first_inside.set()
        assert release_first.wait(timeout=10)
        return record.access_grants + [WorldAccessGrant(subject="subject:first", permissions=("read",), granted_by_subject=record.owner_subject)]
    def second(record):
        seen.extend(grant.subject for grant in record.access_grants)
        return record.access_grants + [WorldAccessGrant(subject="subject:second", permissions=("read",), granted_by_subject=record.owner_subject)]
    def second_call():
        second_started.set()
        return service.update_world_grants(initial.record.world_id, second)
    with ThreadPoolExecutor(max_workers=2) as pool:
        a = pool.submit(service.update_world_grants, initial.record.world_id, first)
        assert first_inside.wait(timeout=10)
        b = pool.submit(second_call)
        assert second_started.wait(timeout=10)
        release_first.set()
        assert a.result(timeout=10).revision == initial.revision + 1
        assert b.result(timeout=10).revision == initial.revision + 2
    assert "subject:first" in seen
    assert {g.subject for g in service.get_world(initial.record.world_id).record.access_grants} == {"subject:writer", "subject:reader", "subject:first", "subject:second"}


def test_purge_binding_requires_current_exclusive_owner(application_state_dsn):
    from application_state.errors import ApplicationStateNotFoundError
    from application_state.world_catalog.purge import locked_purge_binding

    service.adopt_world_catalog(_catalog(), dry_run=False)
    for actor, world in [('subject:writer', 'reviewed'), ('subject:reader', 'reviewed'),
                         ('subject:owner', 'unowned'), ('subject:owner', 'missing')]:
        with pytest.raises(ApplicationStateNotFoundError), locked_purge_binding(actor_subject=actor, world_id=world):
            pytest.fail("non-owner admitted")
    for world in ('provisioning', 'inactive', 'reviewed'):
        with pytest.raises(ApplicationStateConflictError), locked_purge_binding(actor_subject='subject:owner', world_id=world):
            pytest.fail("unavailable or shared World admitted")
    service.update_world_grants('elderwyld', lambda _: [])
    with pytest.raises(ApplicationStateConflictError), locked_purge_binding(actor_subject='subject:owner', world_id='elderwyld'):
        pytest.fail("inactive alias was ignored")
    service.update_world_grants('reviewed', lambda _: [])
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("""INSERT INTO workspace.hosted_world_admission(world_id,creator_subject,revoked_at)
                        VALUES ('reviewed','subject:owner',now())""")
    with pytest.raises(ApplicationStateNotFoundError), locked_purge_binding(actor_subject='subject:owner', world_id='reviewed'):
        pytest.fail("revoked World admitted")


def test_purge_binding_excludes_concurrent_changes_and_guest_pins(application_state_dsn):
    from application_state.world_catalog.purge import PurgeBinding, locked_purge_binding

    record = _catalog().records[-1].model_copy(update={'access_grants': []})
    service.save_world(record, expected_revision=0)
    keys = dict(actor_subject='subject:owner', world_id='reviewed')
    with psycopg.connect(application_state_dsn, autocommit=True) as other:
        with locked_purge_binding(**keys) as (_, binding):
            assert binding == PurgeBinding('subject:owner', 'reviewed', 'native:reviewed', 1, 7)
            other.execute("SET lock_timeout='200ms'")
            with pytest.raises(psycopg.errors.LockNotAvailable):
                other.execute("UPDATE workspace.managed_world SET revision=2 WHERE world_id='reviewed'")
            with pytest.raises(psycopg.errors.LockNotAvailable):
                other.execute(
                    "UPDATE workspace.world_native_binding SET status='inactive' WHERE world_id='reviewed'")
        other.execute("UPDATE workspace.managed_world SET revision=2 WHERE world_id='reviewed'")
        with locked_purge_binding(**keys) as (_, updated):
            assert updated.catalog_revision == 2
        other.execute("""INSERT INTO workspace.guest_release
          (release_id,world_id,owner_subject,owner_generation,native_world_id,native_binding_version,
           graph_revision,manifest_sha256,manifest)
          VALUES (gen_random_uuid(),'reviewed','subject:owner',1,'native:reviewed',7,'rev:one',repeat('a',64),'{}')""")
    with pytest.raises(ApplicationStateConflictError), locked_purge_binding(**keys):
        pytest.fail("guest publication ignored")


def test_purge_binding_checks_dynamic_admission_and_busy_world(application_state_dsn):
    from application_state.errors import ApplicationStateNotFoundError
    from application_state.world_catalog.purge import locked_purge_binding

    service.save_world(_catalog().records[-1].model_copy(update={'access_grants': []}), expected_revision=0)
    keys = dict(actor_subject='subject:owner', world_id='reviewed')
    with psycopg.connect(application_state_dsn, autocommit=True) as writer:
        writer.execute("""INSERT INTO workspace.hosted_world_admission(world_id,creator_subject)
                          VALUES ('reviewed','subject:owner')""")
        with pytest.raises(ApplicationStateNotFoundError), locked_purge_binding(**keys):
            pytest.fail("disabled admission accepted")
        writer.execute("""UPDATE workspace.hosted_world_creation_policy SET enabled=true,
                        owner_world_limit=1, global_world_limit=2, owner_rate_limit=1,
                        global_rate_limit=2, rate_window_seconds=60""")
        with locked_purge_binding(**keys) as (_, binding):
            assert binding.space_id == 'native:reviewed'
        with writer.transaction():
            writer.execute("SELECT 1 FROM workspace.managed_world WHERE world_id='reviewed' FOR UPDATE")
            with pytest.raises(ApplicationStateConflictError, match="catalog is changing"), locked_purge_binding(**keys):
                pytest.fail("catalog update was not excluded")


def test_purge_binding_rejects_inactive_alias_with_python_whitespace(application_state_dsn):
    from application_state.world_catalog.purge import locked_purge_binding

    service.adopt_world_catalog(_catalog(), dry_run=False)
    service.update_world_grants('reviewed', lambda _: [])
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("UPDATE workspace.world_native_binding SET native_world_id=%s WHERE world_id='inactive'",
                     ('native:reviewed\x1c',))
    assert service.get_world('inactive').record.native_graph_binding.native_world_id == 'native:reviewed'
    with pytest.raises(ApplicationStateConflictError), locked_purge_binding(actor_subject='subject:owner', world_id='reviewed'):
        pytest.fail("stored alias normalized by catalog was ignored")


def test_pdf_references_require_owner_storage_and_exact_revision(tmp_path, monkeypatch):
    from uuid import uuid4
    from application_state.errors import ApplicationStateNotFoundError, ApplicationStateUnavailableError
    from application_state.mechanics_revisions.service import claim
    from application_state.pdf_statblock_review import save_review
    from apps.live_control_server.config import ARTIFACT_DATA_ROOT_ENV, ArtifactDataRootError
    from apps.live_control_server.services.pdf_purge_inventory import PdfReferences, locked_pdf_references
    from tests.application_state.test_mechanics_revisions_postgres import pdf_intent

    record = _catalog().records[0].model_copy(update={"access_grants": []})
    service.save_world(record, expected_revision=0)
    keys = dict(actor_subject="subject:owner", world_id=record.world_id, source_revision_id="one")
    monkeypatch.delenv(ARTIFACT_DATA_ROOT_ENV, raising=False)
    with pytest.raises(ApplicationStateNotFoundError), locked_pdf_references(
        **(keys | {"actor_subject": "subject:writer"})
    ):
        pytest.fail("non-owner inspected storage")
    with pytest.raises(ApplicationStateValidationError), locked_pdf_references(
        **(keys | {"source_revision_id": None})
    ):
        pytest.fail("missing revision became a World scan")
    with pytest.raises(ApplicationStateUnavailableError), locked_pdf_references(**keys):
        pytest.fail("used code checkout")
    monkeypatch.setenv(ARTIFACT_DATA_ROOT_ENV, str(tmp_path / "missing"))
    with pytest.raises(ArtifactDataRootError), locked_pdf_references(**keys):
        pytest.fail("missing root counted as empty")
    monkeypatch.setenv(ARTIFACT_DATA_ROOT_ENV, str(tmp_path))
    (tmp_path / "out").symlink_to(tmp_path / "missing")
    with pytest.raises(ApplicationStateUnavailableError), locked_pdf_references(**keys):
        pytest.fail("followed broken storage link")
    (tmp_path / "out").unlink()

    def save():
        save_review(world_id=record.world_id, review_id=uuid4(), expected_revision=0, definition={},
                    regions=[dict(source_revision_id="one", page=i) for i in (1, 2)])

    save()
    claim(pdf_intent())
    from unittest.mock import patch
    from application_state import pdf_statblock_review

    with patch.object(pdf_statblock_review, "_lock_reviews", wraps=pdf_statblock_review._lock_reviews) as locks, \
            locked_pdf_references(**keys) as (conn, binding, counts):
        assert binding.managed_world_id == record.world_id
        assert counts == PdfReferences("one", 1, 0, 1, 0)
        locks.assert_called_once_with(conn, record.world_id, writing=False)
        assert not conn.closed
        with pytest.raises(ApplicationStateConflictError, match="busy"):
            save()
    save()
    with locked_pdf_references(**keys) as (_, _, counts):
        assert counts == PdfReferences("one", 2, 0, 1, 0)
    with locked_pdf_references(**(keys | {"source_revision_id": "two"})) as (_, _, counts):
        assert counts == PdfReferences("two", 0, 0, 0, 0)


def test_pending_purge_preserves_owner_binding_and_grants(application_state_dsn):
    from application_state.world_catalog.purge import locked_purge_binding
    from tests.application_state.test_purge_journal import _insert

    record = _catalog().records[-1].model_copy(update={"owner_subject": "owner", "access_grants": []})
    original = service.save_world(record, expected_revision=0)
    keys = dict(actor_subject="owner", world_id=record.world_id)
    with locked_purge_binding(**keys) as (conn, binding):
        _insert(conn, record.world_id, binding.space_id, target_kind="pdf_revision")
    for change in ({"owner_subject": "other"}, {"native_graph_binding": None},
                   {"access_grants": _world().access_grants}):
        with pytest.raises(ApplicationStateConflictError, match="deletion"):
            service.save_world(record.model_copy(update=change), expected_revision=1)
    with pytest.raises(ApplicationStateConflictError, match="deletion"):
        service.update_world_grants(record.world_id, lambda _: _world().access_grants)
    assert service.get_world(record.world_id) == original
    with locked_purge_binding(**keys) as (_, current):
        assert current == binding
    other = service.save_world(_catalog().records[0], expected_revision=0)
    with psycopg.connect(application_state_dsn) as conn:
        # Grant changes in another World need no write lock on native bindings.
        conn.execute("LOCK TABLE workspace.world_native_binding IN SHARE MODE")
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(service.update_world_grants, other.record.world_id, lambda _: [])
            try:
                assert future.result(timeout=5).revision == 2
            finally:
                conn.rollback()


def test_pending_purge_allows_revocation_but_not_new_authority(application_state_dsn):
    from tests.application_state.test_purge_journal import _insert

    record = _world(owner="owner")
    service.save_world(record, expected_revision=0)
    with psycopg.connect(application_state_dsn) as conn:
        _insert(conn, record.world_id)
    writer = record.access_grants[0]
    for change in ({"permissions": ("write", "share")}, {"granted_by_subject": "other"}):
        with pytest.raises(ApplicationStateConflictError, match="deletion"):
            service.update_world_grants(record.world_id, lambda _: [writer.model_copy(update=change)])
    assert service.update_world_grants(record.world_id, lambda _: [writer]).revision == 2
    assert service.update_world_grants(record.world_id, lambda _: []).revision == 3


def test_alias_waiting_on_purge_lock_observes_committed_claim(application_state_dsn):
    from application_state.world_catalog.purge import locked_purge_binding
    from tests.application_state.test_purge_journal import _insert

    record = _catalog().records[-1].model_copy(update={"owner_subject": "owner", "access_grants": []})
    service.save_world(record, expected_revision=0)
    inactive = _catalog().records[2].native_graph_binding
    alias = _world("alias", binding=inactive.model_copy(update={"native_world_id": "native:reviewed\x1c"}))
    with ThreadPoolExecutor(max_workers=1) as pool:
        with locked_purge_binding(actor_subject="owner", world_id=record.world_id) as (conn, binding):
            _insert(conn, record.world_id, binding.space_id, target_kind="pdf_revision")
            waiting = pool.submit(service.save_world, alias, expected_revision=0)
            deadline = monotonic() + 5
            while not conn.execute("""SELECT 1 FROM pg_locks
                WHERE relation='workspace.world_native_binding'::regclass
                  AND mode='RowExclusiveLock' AND NOT granted""").fetchone():
                assert monotonic() < deadline, "alias writer never reached the binding lock"
                Event().wait(0.01)
        with pytest.raises(ApplicationStateConflictError, match="deletion"):
            waiting.result(timeout=5)
    assert service.get_world("alias") is None


@pytest.mark.parametrize("target", ["world", "pdf_revision"])
def test_catalog_identity_after_purge_cleanup(application_state_dsn, target):
    from tests.application_state.test_purge_journal import _insert

    record = _world("removed", owner="owner")
    with psycopg.connect(application_state_dsn, autocommit=True) as conn:
        _insert(conn, record.world_id, "native:reviewed", target_kind=target)
        conn.execute("UPDATE workspace.purge_operation SET acknowledgement_sha256=repeat('a',64)")
        conn.execute("""UPDATE workspace.purge_operation SET receipt=jsonb_build_object(
            'request_sha256',request_sha256,'preview_sha256',preview_sha256,'purge_id',purge_id)""")
        with pytest.raises(ApplicationStateConflictError, match="deletion"):
            service.save_world(record, expected_revision=0)
        conn.execute("UPDATE workspace.purge_operation SET cleaned_at=now()")
    for candidate in (record, _catalog().records[-1]):
        if target == "world":
            with pytest.raises(ApplicationStateConflictError, match="deletion"):
                service.save_world(candidate, expected_revision=0)
        else:
            assert service.save_world(candidate, expected_revision=0).revision == 1


def test_world_library_impact_scopes_retained_content(application_state_dsn):
    from application_state.world_catalog.purge import WorldLibraryImpact, world_library_impacts

    world = _catalog().records[-1].model_copy(update={"access_grants": []})
    service.save_world(world, expected_revision=0)
    keys = dict(actor_subject="subject:owner", world_ids=["reviewed"])
    assert world_library_impacts(actor_subject="subject:other", world_ids=["reviewed"]) == {}
    assert world_library_impacts(**keys) == {"reviewed": WorldLibraryImpact(0, 0, 0, 0, 0, 0, 0, 0)}
    from uuid import uuid4
    from application_state.agent_conversation import AgentConversationService
    from application_state.combat_encounters.service import create_encounter
    from application_state.combat_encounters.types import CreateCombatEncounterRequest
    from tests.application_state.test_agent_conversation_postgres import _accepted_execution_turn
    from tests.application_state.test_play_runtime_world_runs_postgres import _create_world_run, _create_world_runbook

    # Distinct counts detect transposed fields. Mirror every category in a second World.
    for scope in ("reviewed", "other"):
        _accepted_execution_turn(AgentConversationService(), scope)
        for _ in range(3):
            _create_world_run(world_id=scope, run_id=str(uuid4()))
        _create_world_runbook(scope)
        for index in range(7):
            create_encounter(world_id=scope, request=CreateCombatEncounterRequest(
                title=f"Encounter {index}", campaign_id=scope, session=index + 1,
            ))
        with psycopg.connect(application_state_dsn) as conn:
            conn.execute("""
                INSERT INTO agent.conversation
                  (conversation_id, world_id, status, revision, next_turn_sequence, created_at, updated_at, archived_at)
                VALUES (gen_random_uuid(), %s, 'archived', 1, 1, now(), now(), now())
            """, (scope,))
            conn.execute("""
                INSERT INTO content.work_object
                  (work_object_id, kind, world_id, title, status, object_revision, created_at, updated_at)
                SELECT gen_random_uuid(), kind, %s, kind || n, 'active', 1, now(), now()
                FROM (VALUES ('plan',6), ('worldbuilding_source',5)) AS items(kind,total)
                CROSS JOIN LATERAL generate_series(1,total) n
            """, (scope,))
            conn.execute("""
                INSERT INTO content.work_revision
                  (work_revision_id, work_object_id, world_id, revision_n, markdown, content_sha256, created_at)
                SELECT gen_random_uuid(), work_object_id, world_id, n, 'body', repeat('a',64), now()
                FROM content.work_object CROSS JOIN generate_series(1,2) n
                WHERE world_id=%s AND kind='plan'
            """, (scope,))
    assert world_library_impacts(**keys) == {"reviewed": WorldLibraryImpact(5, 6, 4, 16, 3, 7, 2, 1)}


def test_world_library_impact_batch_excludes_unavailable_targets(application_state_dsn):
    from application_state.world_catalog.purge import WorldLibraryImpact, world_library_impacts

    def read(ids):
        return world_library_impacts(actor_subject="subject:owner", world_ids=ids)

    assert read([]) == {}
    for invalid in (["a", "a"], [""], [" a"], [None], "world"):
        with pytest.raises(ApplicationStateValidationError):
            read(invalid)

    template = _catalog().records[0].native_graph_binding
    ids = [f"world-{i}" for i in range(20)]
    for key in [*ids, "shared", "foreign", "dynamic", "alias"]:
        row = _world(key, owner="subject:other" if key == "foreign" else "subject:owner",
                     binding=template.model_copy(update={"native_world_id": f"native:{key}"}))
        service.save_world(row if key == "shared" else row.model_copy(update={"access_grants": []}), expected_revision=0)
    service.save_world(_world("inactive", binding=template.model_copy(update={
        "status": "inactive", "native_world_id": "native:alias",
    })), expected_revision=0)
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("""INSERT INTO workspace.hosted_world_admission(world_id,creator_subject)
                        VALUES ('dynamic','subject:owner')""")
        conn.execute("""INSERT INTO content.work_object
                        (work_object_id, kind, world_id, title, status, object_revision, created_at, updated_at)
                        VALUES (gen_random_uuid(),'plan','world-5','Test','active',1,now(),now())""")
    with observe_storage() as counts:
        result = read([*ids, "shared", "foreign", "dynamic", "alias", "missing"])
    assert set(result) == set(ids)
    assert result.pop("world-5") == WorldLibraryImpact(0, 1, 0, 0, 0, 0, 0, 0)
    assert set(result.values()) == {WorldLibraryImpact(0, 0, 0, 0, 0, 0, 0, 0)}
    assert counts["sql_select"].count == 2  # Schema and inventory, independent of batch size.

    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("""UPDATE workspace.hosted_world_creation_policy SET enabled=true,
                        owner_world_limit=5, global_world_limit=10, owner_rate_limit=1,
                        global_rate_limit=2, rate_window_seconds=60""")
        conn.execute("""INSERT INTO workspace.hosted_world_admission(world_id,creator_subject,revoked_at)
                        VALUES ('world-0','subject:owner',now()), ('world-1','subject:other',NULL)""")
    assert set(read(["dynamic", "world-0", "world-1"])) == {"dynamic"}


def test_world_library_impact_during_provisioning_never_authorizes_purge(application_state_dsn):
    from application_state.world_catalog.purge import WorldLibraryImpact, locked_purge_binding, world_library_impacts

    from application_state.world_catalog.purge import ProvisioningReservation, locked_world_review

    service.adopt_world_catalog(_catalog(), dry_run=False)
    keys = dict(actor_subject="subject:owner", world_ids=["provisioning", "inactive"])
    assert world_library_impacts(**keys) == {}  # Shared Worlds remain unavailable.
    def review(actor="subject:owner", world="provisioning"):
        with locked_world_review(actor_subject=actor, world_id=world) as (_, reservation):
            return reservation

    with pytest.raises(ApplicationStateConflictError, match="shared"):
        review()
    service.update_world_grants("provisioning", lambda _: [])
    service.update_world_grants("inactive", lambda _: [])
    with pytest.raises(ApplicationStateNotFoundError):
        review(actor="subject:other")
    with pytest.raises(ApplicationStateConflictError):
        review(world="inactive")
    reservation = review()
    assert isinstance(reservation, ProvisioningReservation)
    assert reservation.space_id == "world:" + "a" * 32
    assert reservation.provisioning_id == "provision:" + "b" * 32
    assert reservation.binding_version == 1
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("""INSERT INTO content.work_object
                        (work_object_id, kind, world_id, title, status, object_revision, created_at, updated_at)
                        VALUES (gen_random_uuid(),'plan','provisioning','Test','active',1,now(),now())""")
    assert world_library_impacts(**keys) == {"provisioning": WorldLibraryImpact(0, 1, 0, 0, 0, 0, 0, 0)}
    with pytest.raises(ApplicationStateConflictError, match="active native World binding"):
        with locked_purge_binding(actor_subject="subject:owner", world_id="provisioning"):
            pytest.fail("Provisioning was mistaken for an active binding")


@pytest.fixture
def stamp_dsn(application_state_dsn):
    # Fixture snapshots omit ACLs, as does APP disaster recovery. Re-establish
    # only the production privilege required for ordinary content reads.
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("REVOKE EXECUTE ON FUNCTION workspace.private_conversation_stamp(text,text,text) FROM PUBLIC")
        conn.execute("REVOKE EXECUTE ON FUNCTION workspace.guest_graph_blocked(text,text,text) FROM PUBLIC")
    return application_state_dsn


def test_world_content_stamp_changes_without_count_changes(stamp_dsn):
    application_state_dsn = stamp_dsn
    from application_state.world_catalog.purge import locked_purge_binding
    from application_state.world_catalog.purge_content import world_content_stamp

    service.save_world(_catalog().records[-1].model_copy(update={"access_grants": []}), expected_revision=0)

    def stamp():
        with locked_purge_binding(actor_subject="subject:owner", world_id="reviewed") as (conn, binding):
            return world_content_stamp(conn, binding)

    empty = stamp()
    with psycopg.connect(application_state_dsn) as conn:
        for key in ("other", "reviewed"):
            doc = conn.execute("""
                INSERT INTO content.work_object
                    (work_object_id, kind, world_id, title, status, object_revision, created_at, updated_at)
                VALUES (gen_random_uuid(),'plan',%s,'Test','active',1,now(),now()) RETURNING work_object_id
            """, (key,)).fetchone()[0]
            conn.execute("""INSERT INTO content.working_copy
                (work_object_id, markdown, content_sha256, working_copy_revision, updated_at)
                VALUES (%s,'draft',repeat('a',64),1,now())""", (doc,))
    before = stamp()
    assert before != empty
    assert before == stamp()
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("UPDATE content.working_copy SET markdown='foreign' WHERE work_object_id<>%s", (doc,))
    assert before == stamp()
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("UPDATE content.working_copy SET markdown='changed' WHERE work_object_id=%s", (doc,))
    changed = stamp()
    assert changed != before
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("UPDATE content.work_object SET title='new title' WHERE work_object_id=%s", (doc,))
    assert stamp() != changed


def test_world_content_stamp_classifies_app_tables(application_state_dsn):
    from application_state.world_catalog.purge_content import _paths

    separate = {
        # Opaque graph cache generations hold no authored content. Local
        # entries cascade with the World. The shared token has no World ID.
        "workspace.graph_support_generation",
        # APP 0261 returns one private digest without exposing these records.
        "agent.conversation_identity", "agent.conversation_evidence_file", "agent.build_graph_reference_review",
        "agent.recovery_episode", "agent.recovery_attempt", "agent.conversation_erasure_file",
        # Review expiry and cancellation are private deletion protocol state.
        "workspace.expired_world_review", "workspace.world_cancellation",
        # Journal, idempotency and account policy survive the World.
        "workspace.retired_source",
        "workspace.image_erasure_ack",
        "workspace.purge_operation", "content.first_save_allocation", "application_state.schema_migrations",
        "workspace.hosted_world_creation_attempt", "workspace.hosted_world_creation_policy",
        # Guarded guest copies and grants.
        "workspace.guest_release", "workspace.guest_release_asset", "workspace.guest_release_pointer",
        "workspace.guest_release_publication_receipt", "workspace.guest_release_source_binding",
        "workspace.guest_release_evidence_binding", "workspace.guest_release_node_binding",
        "workspace.world_access_grant",
        # Require separate ownership / sharing checks before confirmation.
        "application_state.index_graph_sessions", "application_state.index_graph_bindings",
        "application_state.index_graph_operations", "application_state.index_graph_reservations",
    }
    with psycopg.connect(application_state_dsn) as conn:
        tables = {row[0] for row in conn.execute("""
            SELECT table_schema || '.' || table_name FROM information_schema.tables
            WHERE table_type='BASE TABLE' AND table_schema NOT IN ('pg_catalog','information_schema')
        """)}
    assert set(_paths()).isdisjoint(separate)
    assert set(_paths()) | separate == tables


def test_world_content_stamp_private_scope_and_permissions(application_state_dsn):
    from uuid import uuid4
    from psycopg import sql

    service.save_world(_catalog().records[-1].model_copy(update={"access_grants": []}), expected_revision=0)
    # Exercise migration ACLs directly, independently of the fixture restore.
    from importlib import import_module
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    from sqlalchemy import create_engine

    migration = import_module("application_state.migrations.versions.20261219_0261_private_conversation_stamp")
    engine = create_engine("postgresql+psycopg://", creator=lambda: psycopg.connect(application_state_dsn))
    try:
        with engine.begin() as db, Operations.context(MigrationContext.configure(db)):
            migration.downgrade()
            migration.upgrade()
    finally:
        engine.dispose()
    role = sql.Identifier(f"stamp_test_{uuid4().hex}")
    function = "workspace.private_conversation_stamp(text,text,text)"
    query = "SELECT workspace.private_conversation_stamp(%s,'reviewed',%s)"
    scope = ("subject:owner", "native:reviewed")
    with psycopg.connect(application_state_dsn) as conn:
        before = conn.execute(query, scope).fetchone()[0]
        conn.execute("INSERT INTO agent.conversation_identity VALUES (gen_random_uuid(), 'reviewed')")
        conn.execute(sql.SQL("CREATE ROLE {} NOLOGIN").format(role))
        conn.execute(sql.SQL("GRANT USAGE ON SCHEMA workspace, agent TO {}").format(role))
        conn.execute(sql.SQL("SET LOCAL ROLE {}").format(role))
        assert not conn.execute("SELECT has_function_privilege(%s,'EXECUTE')", (function,)).fetchone()[0]
        conn.execute("RESET ROLE")
        conn.execute(sql.SQL("GRANT EXECUTE ON FUNCTION workspace.private_conversation_stamp(text,text,text) TO {}").format(role))
        conn.execute(sql.SQL("GRANT EXECUTE ON FUNCTION workspace.guest_graph_blocked(text,text,text) TO {}").format(role))
        conn.execute(sql.SQL("SET LOCAL ROLE {}").format(role))
        assert not conn.execute("SELECT has_table_privilege('agent.conversation_identity','SELECT')").fetchone()[0]
        after = conn.execute(query, scope).fetchone()[0]
        assert len(after) == 32 and after != before
        assert conn.execute(query, ("subject:other", scope[1])).fetchone() == (None,)
        assert conn.execute(query, (scope[0], "native:other")).fetchone() == (None,)
        conn.execute("RESET ROLE")
        conn.execute("GRANT EXECUTE ON FUNCTION workspace.private_conversation_stamp(text,text,text) TO PUBLIC")
        conn.execute(sql.SQL("SET LOCAL ROLE {}").format(role))
        with pytest.raises(psycopg.errors.InsufficientPrivilege, match="permissions require restoration"):
            conn.execute(query, scope)
        conn.rollback()


def test_world_content_stamp_reservation(stamp_dsn):
    from uuid import uuid4
    from application_state.mechanics_revisions.purge import PurgeTarget
    from dataclasses import replace
    from application_state.world_catalog.purge import PurgeBinding, locked_world_review
    from application_state.world_catalog.purge_content import lock_world_confirmation, world_content_stamp

    service.save_world(_catalog().records[-2].model_copy(update={"access_grants": []}), expected_revision=0)

    def review():
        return locked_world_review(actor_subject="subject:owner", world_id="provisioning")

    with review() as (conn, reservation):
        empty = world_content_stamp(conn, reservation)
        target = PurgeTarget("sb_one", "different", uuid4(), 1, "rev_one")
        with pytest.raises(ApplicationStateConflictError, match="reviewed World"):
            world_content_stamp(conn, reservation, reviewed_statblocks=(target,))
        lock_world_confirmation(conn, reservation)
        forged = PurgeBinding(reservation.owner_subject, reservation.managed_world_id,
                              reservation.space_id, reservation.catalog_revision, reservation.binding_version)
        for stale in (forged, replace(reservation, provisioning_id="provision:" + "f" * 32),
                      replace(reservation, catalog_revision=99), replace(reservation, binding_version=99)):
            with pytest.raises(ApplicationStateConflictError, match="unavailable"):
                world_content_stamp(conn, stale)
    with psycopg.connect(stamp_dsn) as conn:
        conn.execute("""INSERT INTO content.work_object
                        (work_object_id, kind, world_id, title, status, object_revision, created_at, updated_at)
                        VALUES (gen_random_uuid(),'plan','provisioning','Test','active',1,now(),now())""")
    with review() as (conn, current):
        populated = world_content_stamp(conn, current)
        assert populated != empty
    with psycopg.connect(stamp_dsn) as conn:
        conn.execute("UPDATE content.work_object SET title='Edit' WHERE world_id='provisioning'")
    with review() as (conn, current):
        assert world_content_stamp(conn, current) != populated
    with psycopg.connect(stamp_dsn) as conn:
        conn.execute("""UPDATE workspace.world_native_binding SET status='active',
                        validated_at='2026-12-19', validated_head_revision_id='rev:first',
                        initialization_revision_id='rev:first' WHERE world_id='provisioning'""")
    with review() as (conn, active):
        assert isinstance(active, PurgeBinding)
        assert world_content_stamp(conn, active)
        with pytest.raises(ApplicationStateConflictError, match="unavailable"):
            world_content_stamp(conn, reservation)


@pytest.mark.parametrize("index", [-1, -2])
def test_world_content_stamp_as_runtime_without_private_table_access(stamp_dsn, index):
    from uuid import uuid4
    from psycopg import sql
    from application_state.world_catalog.purge import locked_world_review
    from application_state.world_catalog.purge_content import _paths, world_content_stamp

    record = _catalog().records[index]
    service.save_world(record.model_copy(update={"access_grants": []}), expected_revision=0)
    with locked_world_review(actor_subject="subject:owner", world_id=record.world_id) as (conn, binding):
        expected = world_content_stamp(conn, binding)
        role = sql.Identifier(f"stamp_reader_{uuid4().hex}")
        tables = _paths()
        schemas = {table.split(".")[0] for table in tables}
        conn.execute(sql.SQL("CREATE ROLE {} NOLOGIN").format(role))
        conn.execute(sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(
            sql.SQL(",").join(map(sql.Identifier, schemas)), role))
        conn.execute(sql.SQL("GRANT SELECT ON {} TO {}").format(
            sql.SQL(",").join(sql.Identifier(*table.split(".")) for table in tables), role))
        conn.execute(sql.SQL("GRANT EXECUTE ON FUNCTION workspace.private_conversation_stamp(text,text,text) TO {}").format(role))
        conn.execute(sql.SQL("GRANT EXECUTE ON FUNCTION workspace.guest_graph_blocked(text,text,text) TO {}").format(role))
        conn.execute(sql.SQL("SET LOCAL ROLE {}").format(role))
        assert world_content_stamp(conn, binding) == expected
        assert not conn.execute("SELECT has_table_privilege('application_state.index_graph_bindings','SELECT')").fetchone()[0]
        for actor, native in (("wrong", record.native_graph_binding.native_world_id), ("subject:owner", "wrong")):
            identity = (actor, record.world_id, native)
            assert conn.execute("SELECT workspace.guest_graph_blocked(%s,%s,%s)", identity).fetchone() == (True,)
            assert conn.execute("SELECT workspace.private_conversation_stamp(%s,%s,%s)", identity).fetchone() == (None,)
        conn.execute("RESET ROLE")
        conn.execute(sql.SQL("DROP OWNED BY {}").format(role))
        conn.execute(sql.SQL("DROP ROLE {}").format(role))


def test_world_content_stamp_includes_historical_explorer_binding(stamp_dsn):
    from application_state.world_catalog.purge import locked_purge_binding
    from application_state.world_catalog.purge_content import world_content_stamp

    service.save_world(_catalog().records[-1].model_copy(update={"access_grants": []}), expected_revision=0)

    def stamp():
        with locked_purge_binding(actor_subject="subject:owner", world_id="reviewed") as (conn, binding):
            assert binding.space_id == "native:reviewed"
            return world_content_stamp(conn, binding)

    with psycopg.connect(stamp_dsn) as conn:
        conn.execute("""INSERT INTO application_state.native_graph_explorer_operations
            (principal_subject, managed_world_id, operation_id, native_world_id, binding_version,
             expected_revision_id, request_json, request_sha256, status, created_at, updated_at)
            VALUES ('subject:owner', 'reviewed', 'example', 'native:previous', 1,
                    'rev:previous', '{}', %s, 'reserved', '2026-12-01', '2026-12-01')""",
                     (sha256(b"{}").hexdigest(),))
    before = stamp()
    with psycopg.connect(stamp_dsn) as conn:
        conn.execute("""UPDATE application_state.native_graph_explorer_operations
                        SET updated_at='2026-12-02' WHERE managed_world_id='reviewed'""")
    assert stamp() != before


@pytest.mark.parametrize("edge", ["source", "revision", "origin", "previous"])
def test_world_content_stamp_blocks_cross_world_cascades(stamp_dsn, edge):
    from application_state.world_catalog.purge import locked_purge_binding
    from application_state.world_catalog.purge_content import world_content_stamp

    template = _catalog().records[0].native_graph_binding
    for world in ("parent", "child", "separate"):
        row = _world(world, binding=template.model_copy(update={"native_world_id": f"native:{world}"}))
        service.save_world(row.model_copy(update={"access_grants": []}), expected_revision=0)

    def stamp(world):
        with locked_purge_binding(actor_subject="subject:owner", world_id=world) as (conn, binding):
            return world_content_stamp(conn, binding)

    separate = stamp("separate")
    if edge in ("source", "revision"):
        from tests.application_state.test_play_runtime_world_runs_postgres import _create_world_runbook

        for world in ("parent", "child"):
            _create_world_runbook(world)
        with psycopg.connect(stamp_dsn) as conn:
            conn.execute("""INSERT INTO ingest.document_revision_work
                (world_id, source_id, revision_id, content_sha256, context_sha256, reader_version)
                SELECT 'child', w.work_object_id, r.work_revision_id, r.content_sha256, repeat('a',64), 'test'
                FROM content.work_object w CROSS JOIN content.work_revision r
                WHERE w.world_id=%s AND r.world_id=%s""",
                         ("parent", "child") if edge == "source" else ("child", "parent"))
    else:
        from application_state.agent_conversation import AgentConversationService
        from tests.application_state.test_agent_conversation_postgres import _accepted_execution_turn

        for world in ("parent", "child"):
            _accepted_execution_turn(AgentConversationService(), world)
        with psycopg.connect(stamp_dsn) as conn:
            if edge == "origin":
                conn.execute("""INSERT INTO agent.capability_claim
                    (turn_id, capability, origin_turn, grant_basis, opening)
                    SELECT c.turn_id, 'test', p.turn_id, 'historical', '{"attempt":1,"receipt":{},"execution":{}}'
                    FROM agent.turn c CROSS JOIN agent.turn p
                    WHERE c.world_id='child' AND p.world_id='parent' """)
            else:
                conn.execute("""INSERT INTO agent.objective_transition
                    (turn_id, actor_key, outcome, capability, previous_question)
                    SELECT turn_id,'test','cancelled','test',NULL FROM agent.turn WHERE world_id='parent'""")
                conn.execute("""INSERT INTO agent.objective_transition
                    (turn_id, actor_key, outcome, capability, previous_question)
                    SELECT c.turn_id,'test','cancelled','test',p.turn_id FROM agent.turn c CROSS JOIN agent.turn p
                    WHERE c.world_id='child' AND p.world_id='parent'""")

    for world in ("parent", "child"):
        with pytest.raises(ApplicationStateConflictError, match="crosses World boundaries"):
            stamp(world)
    assert stamp("separate") == separate


def test_world_content_stamp_blocks_cascade_to_campaign_only_parent(stamp_dsn):
    from application_state.world_catalog.purge import locked_purge_binding
    from application_state.world_catalog.purge_content import world_content_stamp

    service.save_world(_catalog().records[-1].model_copy(update={"access_grants": []}), expected_revision=0)
    with psycopg.connect(stamp_dsn) as conn:
        conn.execute("""
            WITH doc AS (
                INSERT INTO content.work_object
                    (work_object_id, kind, campaign_id, title, status, object_revision, created_at, updated_at)
                VALUES (gen_random_uuid(),'plan','campaign','Test','active',1,now(),now()) RETURNING work_object_id
            ), rev AS (
                INSERT INTO content.work_revision
                    (work_revision_id, work_object_id, revision_n, markdown, content_sha256, created_at)
                SELECT gen_random_uuid(), work_object_id, 1, 'body', repeat('a',64), now() FROM doc
                RETURNING work_object_id, work_revision_id
            )
            INSERT INTO ingest.document_revision_work
                (world_id, source_id, revision_id, content_sha256, context_sha256, reader_version)
            SELECT 'reviewed',work_object_id,work_revision_id,repeat('a',64),repeat('b',64),'test' FROM rev
        """)
    with locked_purge_binding(actor_subject="subject:owner", world_id="reviewed") as (conn, binding):
        with pytest.raises(ApplicationStateConflictError, match="crosses World boundaries"):
            world_content_stamp(conn, binding)


@pytest.fixture
def saved_work(application_state_dsn):
    from application_state.world_catalog.purge import PurgeBinding

    with psycopg.connect(application_state_dsn) as conn:
        for world in ("w", "other", None):
            conn.execute("""
                WITH doc AS (
                    INSERT INTO content.work_object
                        (work_object_id, kind, campaign_id, world_id, title, status, object_revision, created_at, updated_at)
                    VALUES (gen_random_uuid(),'plan',%s,%s,'Test','active',1,now(),now()) RETURNING work_object_id
                )
                INSERT INTO content.working_copy
                    (work_object_id, markdown, content_sha256, working_copy_revision, updated_at)
                SELECT work_object_id,'draft',repeat('a',64),1,now() FROM doc""", (None if world else 'campaign', world))
    return application_state_dsn, PurgeBinding("owner", "w", "s", 1, 1)


def test_saved_work_fence_writer_first(saved_work):
    from application_state.world_catalog.purge_content import lock_world_confirmation
    from tests.application_state.test_purge_journal import _insert

    dsn, binding = saved_work
    with psycopg.connect(dsn) as writer, psycopg.connect(dsn) as claim:
        writer.execute("UPDATE content.work_object SET title='changed' WHERE world_id='w'")
        with pytest.raises(ApplicationStateConflictError, match="concurrent writer"):
            lock_world_confirmation(claim, binding)
        with pytest.raises(psycopg.errors.LockNotAvailable), claim.transaction():
            _insert(claim, target_kind="world")
        writer.commit()
        lock_world_confirmation(claim, binding)
        _insert(claim, target_kind="world")


def test_saved_work_fence_claim_first_and_after_disconnect(saved_work):
    from application_state.world_catalog.purge_content import lock_world_confirmation
    from tests.application_state.test_purge_journal import _insert

    dsn, binding = saved_work
    change = """UPDATE content.working_copy SET markdown='edited'
                FROM content.work_object w WHERE w.work_object_id=working_copy.work_object_id
                AND w.world_id IS NOT DISTINCT FROM %s"""
    with psycopg.connect(dsn) as claim, psycopg.connect(dsn, autocommit=True) as writer:
        lock_world_confirmation(claim, binding)
        with pytest.raises(psycopg.errors.LockNotAvailable):
            writer.execute(change, ("w",))
        assert writer.execute(change, ("other",)).rowcount == 1
        assert writer.execute(change, (None,)).rowcount == 1
        _insert(claim, target_kind="world")
    with psycopg.connect(dsn, autocommit=True) as writer:
        with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
            writer.execute(change, ("w",))
        with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
            writer.execute("UPDATE content.work_object SET title='late' WHERE world_id='w'")
        with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
            writer.execute("""DELETE FROM content.working_copy WHERE work_object_id IN
                              (SELECT work_object_id FROM content.work_object WHERE world_id='w')""")
        assert writer.execute(change, ("other",)).rowcount == 1


def test_saved_work_fence_cleanup_is_transaction_bound(saved_work):
    from tests.application_state.test_purge_journal import _insert

    dsn, _ = saved_work
    remove = """DELETE FROM content.working_copy WHERE work_object_id IN
                (SELECT work_object_id FROM content.work_object WHERE world_id='w')"""
    with psycopg.connect(dsn, autocommit=True) as conn:
        _insert(conn, target_kind="world")
        conn.execute("UPDATE workspace.purge_operation SET acknowledgement_sha256=repeat('a',64)")
        conn.execute("""UPDATE workspace.purge_operation SET receipt=jsonb_build_object(
            'request_sha256',request_sha256,'preview_sha256',preview_sha256,'purge_id',purge_id)""")
        with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
            conn.execute(remove)
        with conn.transaction(force_rollback=True):
            conn.execute("UPDATE workspace.purge_operation SET cleaned_at=now()")
            assert conn.execute(remove).rowcount == 1
        with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
            conn.execute(remove)
        with conn.transaction():
            conn.execute("UPDATE workspace.purge_operation SET cleaned_at=now()")
            assert conn.execute(remove).rowcount == 1
            assert conn.execute("DELETE FROM content.work_object WHERE world_id='w'").rowcount == 1
        with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
            conn.execute("""INSERT INTO content.work_object
                (work_object_id, kind, world_id, title, status, object_revision, created_at, updated_at)
                VALUES (gen_random_uuid(),'plan','w','late','active',1,now(),now())""")
        assert conn.execute("SELECT count(*) FROM content.work_object").fetchone() == (2,)


def test_saved_work_fence_does_not_freeze_world_for_pdf_claim(saved_work):
    from tests.application_state.test_purge_journal import _insert

    dsn, _ = saved_work
    with psycopg.connect(dsn, autocommit=True) as conn:
        _insert(conn, target_kind="pdf_revision")
        assert conn.execute("UPDATE content.work_object SET title='ok' WHERE world_id='w'").rowcount == 1


def test_saved_work_fence_rejects_stale_snapshot(saved_work):
    from application_state.world_catalog.purge_content import lock_world_confirmation

    dsn, binding = saved_work
    with psycopg.connect(dsn) as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        with pytest.raises(ApplicationStateConflictError):
            lock_world_confirmation(conn, binding)
        with pytest.raises(psycopg.errors.LockNotAvailable), conn.transaction():
            conn.execute("UPDATE content.work_object SET title='late' WHERE world_id='w'")


def test_saved_work_fence_runtime_save_with_restricted_defaults(saved_work):
    from importlib import import_module
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    from sqlalchemy import create_engine

    dsn, _ = saved_work
    migration = import_module("application_state.migrations.versions.20261219_0262_world_saved_work_fence")
    ingest = import_module("application_state.migrations.versions.20261219_0265_world_ingest")
    statements = import_module("application_state.migrations.versions.20261219_0267_world_statements")
    sessions = import_module("application_state.migrations.versions.20261219_0268_world_sessions")
    conversations = import_module("application_state.migrations.versions.20261219_0270_world_conversations")
    players = import_module("application_state.migrations.versions.20261219_0274_world_players")
    mechanics = import_module("application_state.migrations.versions.20261219_0275_world_mechanics")
    reservations = import_module("application_state.migrations.versions.20261219_0284_world_statblock_claim")
    acknowledgements = import_module("application_state.migrations.versions.20261219_0285_world_statblock_ack")
    retirement = import_module("application_state.migrations.versions.20261219_0286_world_statblock_retirement")
    engine = create_engine("postgresql+psycopg://", creator=lambda: psycopg.connect(dsn))
    try:
        with engine.connect() as db, Operations.context(MigrationContext.configure(db)):
            retirement.downgrade()
            acknowledgements.downgrade()
            reservations.downgrade()
            mechanics.downgrade()
            players.downgrade()
            conversations.downgrade()
            sessions.downgrade()
            statements.downgrade()
            ingest.downgrade()
            migration.downgrade()
            if not db.exec_driver_sql("SELECT 1 FROM pg_roles WHERE rolname='dmb_app_runtime'").first():
                db.exec_driver_sql("CREATE ROLE dmb_app_runtime NOLOGIN")
            db.exec_driver_sql("ALTER DEFAULT PRIVILEGES REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC")
            db.exec_driver_sql("GRANT USAGE ON SCHEMA workspace, content TO dmb_app_runtime")
            db.exec_driver_sql("GRANT SELECT ON workspace.purge_operation, content.work_object TO dmb_app_runtime")
            db.exec_driver_sql("GRANT UPDATE (title) ON content.work_object TO dmb_app_runtime")
            migration.upgrade()
            ingest.upgrade()
            statements.upgrade()
            sessions.upgrade()
            conversations.upgrade()
            players.upgrade()
            mechanics.upgrade()
            db.exec_driver_sql("GRANT USAGE ON SCHEMA mechanics_revision TO dmb_app_runtime")
            db.exec_driver_sql("GRANT INSERT ON mechanics_revision.purge TO dmb_app_runtime")
            reservations.upgrade()
            acknowledgements.upgrade()
            retirement.upgrade()
            db.exec_driver_sql("SET LOCAL ROLE dmb_app_runtime")
            assert db.exec_driver_sql("""SELECT NOT has_column_privilege(
                current_user, 'mechanics_revision.purge', 'world_operation_id', 'INSERT')""").scalar_one()
            db.exec_driver_sql("""INSERT INTO mechanics_revision.purge
                (statblock_id,world_id,draft_id,draft_version,expected_revision_id)
                VALUES ('sb_one','elderwyld',gen_random_uuid(),1,'rev_one')""")
            assert db.exec_driver_sql("UPDATE content.work_object SET title='saved' WHERE world_id='w'").rowcount == 1
            db.rollback()
    finally:
        engine.dispose()


def test_world_content_stamp_extraction_ownership(stamp_dsn):
    from application_state.world_catalog.purge import locked_purge_binding
    from application_state.world_catalog.purge_content import world_content_stamp

    service.save_world(_catalog().records[-1].model_copy(update={"access_grants": []}), expected_revision=0)

    def stamp():
        with locked_purge_binding(actor_subject="subject:owner", world_id="reviewed") as (conn, binding):
            return world_content_stamp(conn, binding)

    with psycopg.connect(stamp_dsn) as conn:
        conn.execute("""
            INSERT INTO source.artifact (source_artifact_id, source_domain, campaign_id,
                world_id, input_descriptor, created_at, updated_at)
            VALUES ('a','worldbuilding','campaign','reviewed','{}',now(),now()),
                   ('b','worldbuilding','campaign','other','{}',now(),now());
            INSERT INTO ingest.run (run_id, schema_version, record_version, source_artifact_id,
                source_domain, status, revision, campaign_id, components, diagnostics, lineage)
            SELECT id,'1','1',id,'worldbuilding','draft',1,'campaign','{}','[]','{}'
            FROM unnest(ARRAY['a','b','standalone']) id;
            INSERT INTO ingest.component_payload (run_id, kind, content_sha256, payload)
            SELECT run_id,'candidate_graph',repeat('a',64),'x' FROM ingest.run
        """)
    before = stamp()
    with psycopg.connect(stamp_dsn) as conn:
        conn.execute("UPDATE ingest.component_payload SET payload='y' WHERE run_id <> 'a'")
        conn.commit()
        assert stamp() == before
        conn.execute("UPDATE ingest.component_payload SET payload='y' WHERE run_id='a'")
        conn.commit()
        assert stamp() != before
        for change, undo in [
            ("session_id='foreign'", "session_id=NULL"),
            ("campaign_id=NULL", "campaign_id='campaign'"),
            ("source_domain='other'", "source_domain='worldbuilding'"),
            ("supersedes_run_id='b'", "supersedes_run_id=NULL"),
        ]:
            conn.execute(f"UPDATE ingest.run SET {change} WHERE run_id='a'")
            conn.commit()
            with pytest.raises(ApplicationStateConflictError, match="Extraction history"):
                stamp()
            conn.execute(f"UPDATE ingest.run SET {undo} WHERE run_id='a'")
        conn.execute("UPDATE ingest.run SET superseded_by_run_id='a' WHERE run_id='standalone'")
        conn.commit()
        with pytest.raises(ApplicationStateConflictError, match="Extraction history"):
            stamp()


def test_world_content_stamp_media_ownership(stamp_dsn):
    from application_state import media
    from application_state.world_catalog.purge import locked_purge_binding
    from application_state.world_catalog.purge_content import world_content_stamp
    from tests.integration.test_media_catalog_postgres import png

    for record in (_catalog().records[-1], _catalog().records[0]):
        service.save_world(record.model_copy(update={"access_grants": []}), expected_revision=0)

    def stamp():
        with locked_purge_binding(actor_subject="subject:owner", world_id="reviewed") as (conn, binding):
            return world_content_stamp(conn, binding)

    before = stamp()
    for owner in ("hosted_world:reviewed-copy", "subject:owner"):
        media.stage_image(png(), owner, {}, dsn=stamp_dsn, map_original=True)
    assert stamp() == before
    asset = media.stage_image(png(), "hosted_world:reviewed", {}, dsn=stamp_dsn,
                              map_original=True, read_visual_evidence=True)["asset_id"]
    current = stamp()
    assert current != before
    with psycopg.connect(stamp_dsn, autocommit=True) as conn:
        for change in (
            "DELETE FROM media.map_original WHERE asset_id=%s",
            "DELETE FROM media.visual_reading WHERE asset_id=%s",
            "UPDATE media.storage SET staged_bytes=set_byte(staged_bytes,0,0) WHERE asset_id=%s",
        ):
            conn.execute(change, (asset,))
            previous, current = current, stamp()
            assert current != previous
        conn.execute("""INSERT INTO media.graph_depiction
            (world_id,native_world_id,binding_version,entity_id,asset_id)
            VALUES ('elderwyld','native:eldyrwild',7,'tower',%s)""", (asset,))
        with pytest.raises(ApplicationStateConflictError, match="World image"):
            stamp()
        conn.execute("DELETE FROM media.graph_depiction WHERE asset_id=%s", (asset,))
        assert stamp() == current
        conn.execute("UPDATE media.storage SET state='unknown', fence=gen_random_uuid() WHERE asset_id=%s", (asset,))
        with pytest.raises(ApplicationStateConflictError, match="World image"):
            stamp()
        conn.execute("""UPDATE media.storage SET state='ready', receipt='{"account_id":"first"}'
                        WHERE asset_id=%s""", (asset,))
        ready = stamp()
        conn.execute("""UPDATE media.storage SET receipt='{"account_id":"other"}'
                        WHERE asset_id=%s""", (asset,))
        assert stamp() != ready
        conn.execute("""INSERT INTO media.map_publication
            (world_id,native_world_id,binding_version,entity_id,asset_id,origin_id,
             content_sha256,region_id,state,parent_revision_id)
            VALUES ('elderwyld','native:eldyrwild',7,'tower',%s,'origin',
                    repeat('a',64),repeat('b',64),'held','parent')""", (asset,))
        with pytest.raises(ApplicationStateConflictError, match="World image"):
            stamp()
        conn.execute("DELETE FROM media.map_publication WHERE asset_id=%s", (asset,))
        conn.execute("DELETE FROM media.storage WHERE asset_id=%s", (asset,))
        with pytest.raises(ApplicationStateConflictError, match="World image"):
            stamp()


def test_world_content_stamp_protects_replayable_image_links(stamp_dsn, monkeypatch):
    from uuid import uuid4
    from application_state import media
    from application_state.world_catalog.purge import locked_purge_binding
    from application_state.world_catalog.purge_content import world_content_stamp
    from tests.integration.test_media_catalog_postgres import png

    for record in (_catalog().records[-1], _catalog().records[0]):
        service.save_world(record.model_copy(update={"access_grants": []}), expected_revision=0)

    def stamp():
        with locked_purge_binding(actor_subject="subject:owner", world_id="reviewed") as (conn, binding):
            return world_content_stamp(conn, binding)

    image = media.stage_image(png(), "hosted_world:reviewed", {})["asset_id"]
    account = media.stage_image(png(), "subject:owner", {})["asset_id"]
    markup = f"![Tower][map]\n\n[map]: dmb-media:{str(image).replace('-', '&#45;')}"
    with psycopg.connect(stamp_dsn, autocommit=True) as conn:
        for world in ("reviewed", "elderwyld"):
            doc = uuid4()
            conn.execute("""INSERT INTO content.work_object
                (work_object_id,kind,world_id,title,status,object_revision,created_at,updated_at)
                VALUES (%s,'plan',%s,'private','active',1,now(),now())""", (doc, world))
            conn.execute("""INSERT INTO content.working_copy
                (work_object_id,markdown,content_sha256,working_copy_revision,updated_at)
                VALUES (%s,%s,%s,1,now())""", (doc, markup, "a"*64))
            if world == "reviewed":
                stamp()
        with pytest.raises(ApplicationStateConflictError, match="referenced outside"):
            stamp()
        escaped = str(image).replace("-", r"\-")
        conn.execute("UPDATE content.working_copy SET markdown=%s WHERE work_object_id=%s",
                     (f"![Tower](dmb-media:{escaped})", doc))
        with pytest.raises(ApplicationStateConflictError, match="referenced outside"):
            stamp()
        conn.execute("UPDATE content.working_copy SET markdown=%s WHERE work_object_id=%s",
                     (f"Roads & rivers ![Account](dmb-media:{account})", doc))
        with monkeypatch.context() as patch:
            patch.setattr("application_state.media_deletion._references",
                          lambda _: pytest.fail("parsed unrelated document"))
            stamp()
        conn.execute("UPDATE content.working_copy SET markdown=%s WHERE work_object_id=%s",
                     (f"![Account](dmb-media:{account}) and `![Example](dmb-media:{image})`", doc))
        stamp()
        # Above the per-ID filter limit, check both scheme and entity paths.
        for _ in range(32):
            media.stage_image(png(), "hosted_world:reviewed", {})
        for scheme in ("dmb-media:", "&#100;mb-media:"):
            conn.execute("UPDATE content.working_copy SET markdown=%s WHERE work_object_id=%s",
                         (f"![Tower]({scheme}{image})", doc))
            with pytest.raises(ApplicationStateConflictError, match="referenced outside"):
                stamp()
        conn.execute("UPDATE content.working_copy SET markdown='Clear' WHERE work_object_id=%s", (doc,))
        conn.execute("""INSERT INTO content.work_revision
            (work_revision_id,work_object_id,world_id,revision_n,markdown,content_sha256,created_at)
            VALUES (%s,%s,'elderwyld',1,%s,%s,now())""", (uuid4(), doc, markup, "a"*64))
        with pytest.raises(ApplicationStateConflictError, match="referenced outside"):
            stamp()


def test_world_content_stamp_checks_run_edition_images(stamp_dsn):
    from application_state import media
    from application_state.world_catalog.purge import locked_purge_binding
    from application_state.world_catalog.purge_content import world_content_stamp
    from tests.application_state.test_play_scene_edit_proposals import _insert_run, RUN_ID
    from tests.integration.test_media_catalog_postgres import png

    service.save_world(_catalog().records[-1].model_copy(update={"access_grants": []}), expected_revision=0)
    image = media.stage_image(png(), "hosted_world:reviewed", {})["asset_id"]
    _insert_run(stamp_dsn)
    with psycopg.connect(stamp_dsn) as conn:
        conn.execute("UPDATE play.run_edition_revision SET markdown=%s WHERE run_id=%s",
                     (rf"![Map](dmb\-media:{image})", RUN_ID))
    with locked_purge_binding(actor_subject="subject:owner", world_id="reviewed") as (conn, binding):
        with pytest.raises(ApplicationStateConflictError, match="referenced outside"):
            world_content_stamp(conn, binding)


def test_world_image_structured_references(application_state_dsn):
    from uuid import uuid4
    from psycopg.types.json import Jsonb
    from application_state import media
    from application_state.agent_conversation import AgentConversationService, conversation_drafts
    from application_state.agent_conversation.types import TurnResult, TurnSubmission
    from application_state.media_deletion import check_foreign_image_links
    from tests.application_state.test_agent_conversation_service import _new, _provenance, _submitted_intent
    from tests.application_state.test_mechanics_revisions_postgres import intent
    from tests.integration.test_media_catalog_postgres import png

    image = str(media.stage_image(png(), "hosted_world:reviewed", {})["asset_id"])
    account = str(media.stage_image(png(), "subject:owner", {})["asset_id"])
    chat = AgentConversationService()
    world = "turn-world"
    cid = _new(chat, world, expected_revision=0).conversation_id
    accepted = chat.accept_turn(TurnSubmission(
        world_id=world, conversation_id=cid, idempotency_key=uuid4(), expected_conversation_revision=1,
        user_text="Draft", provenance=_provenance(world), submitted_intent_v1=_submitted_intent(world, "Draft"),
    ))
    turn = chat.begin_turn(world, cid, accepted.turn_id, expected_revision=1)
    chat.complete_turn(TurnResult(world_id=world, conversation_id=cid, turn_id=turn.turn_id,
                                  expected_revision=turn.revision, assistant_text="Draft"))
    with psycopg.connect(application_state_dsn) as conn:
        def blocked():
            with pytest.raises(ApplicationStateConflictError, match="referenced outside"):
                check_foreign_image_links(conn, "reviewed")

        action = uuid4()
        payload = dict(action_id=str(action), reservation={}, revision=1, state="ready",
                       request_fingerprint="a"*64, schema_version="dmb_build_image_preparation_v2", asset_id=image)
        conn.execute("""INSERT INTO agent.build_proposal
            (action_id,world_id,conversation_id,idempotency_key,revision,payload)
            VALUES (%s,%s,%s,%s,1,%s)""", (action, world, cid, action, Jsonb(payload)))
        blocked()
        conn.execute("UPDATE agent.build_proposal SET payload=%s WHERE action_id=%s",
                     (Jsonb(dict(payload, asset_id=account)), action))
        check_foreign_image_links(conn, "reviewed")

        conversation_drafts.create_draft(conn, world_id=world, conversation_id=cid, turn_id=turn.turn_id,
                                         markdown="Draft")
        review = uuid4()
        conn.execute("""INSERT INTO agent.conversation_variant_review
            (review_id,turn_id,revision,definition,base_locator) VALUES (%s,%s,1,'{}','{}')""", (review, turn.turn_id))
        conn.execute("""INSERT INTO agent.conversation_variant_portrait
            (operation_id,review_id,intent,append_request) VALUES (%s,%s,%s,'{}')""",
                     (uuid4(), review, Jsonb({"portrait_asset_id": image})))
        blocked()
        conn.execute("UPDATE agent.conversation_variant_portrait SET refusal='declined' WHERE review_id=%s", (review,))
        check_foreign_image_links(conn, "reviewed")

        record = intent()
        body = record.model_dump(mode="json", by_alias=True)
        body["request_body"]["accepted_through"]["buddy_portrait_asset_id"] = image
        conn.execute("""INSERT INTO mechanics_revision.operation
            (operation_id,world_id,draft_id,statblock_id,state,created_at,payload)
            VALUES (%s,%s,%s,%s,%s,now(),%s)""", (record.operation_id, record.world_id,
            record.draft_id, record.base.statblock_id, body["state"], Jsonb(body)))
        blocked()
        body["state"] = "refused"
        conn.execute("UPDATE mechanics_revision.operation SET state='refused',payload=%s WHERE operation_id=%s",
                     (Jsonb(body), record.operation_id))
        check_foreign_image_links(conn, "reviewed")


@pytest.mark.parametrize("key", ["space_id", "source_snapshot"])
def test_world_content_stamp_protects_guest_graph_and_source(stamp_dsn, key):
    import json
    from uuid import uuid4
    from application_state.world_catalog.purge import locked_purge_binding
    from application_state.world_catalog.purge_content import world_content_stamp
    from tests.application_state.test_purge_journal import _insert

    service.save_world(_catalog().records[-1].model_copy(update={"access_grants": []}), expected_revision=0)
    session = uuid4()
    value = "native:reviewed" if key == "space_id" else json.dumps(
        {"space_id": "native:reviewed", "revision_id": "old", "created_at": "2025-01-01T00:00:00Z"})
    insert = "INSERT INTO application_state.index_graph_bindings VALUES (%s,%s,%s)"
    with psycopg.connect(stamp_dsn, autocommit=True) as conn, psycopg.connect(stamp_dsn, autocommit=True) as writer:
        writer.execute("""INSERT INTO application_state.index_graph_sessions
            (session_id,credential_hash,allocation_id,created_at,last_seen_at,expires_at)
            VALUES (%s,%s,'allocation',now(),now(),now()-interval '1 day')""", (session, b"a"*32))
        assert writer.execute("SELECT application_state.guest_graph_id('source_snapshot','broken')").fetchone() == (None,)
        with pytest.raises(psycopg.errors.CheckViolation, match="Missing guest graph"):
            writer.execute(insert, (session, "source_snapshot", "broken"))
        with pytest.raises(psycopg.errors.CheckViolation, match="Guest graph"):
            _insert(conn, "guest-" + session.hex, "other", target_kind="world")
        with writer.transaction():
            writer.execute(insert, (session, key, value))
            with pytest.raises(psycopg.errors.LockNotAvailable):
                _insert(conn, "reviewed", "native:reviewed", target_kind="world")
        with pytest.raises(ApplicationStateConflictError, match="guest graph"):
            with locked_purge_binding(actor_subject="subject:owner", world_id="reviewed") as (tx, binding):
                world_content_stamp(tx, binding)
        with pytest.raises(psycopg.errors.CheckViolation, match="Guest graph"):
            _insert(conn, "reviewed", "native:reviewed", target_kind="world")
        writer.execute("DELETE FROM application_state.index_graph_bindings WHERE session_id=%s", (session,))
        writer.execute(insert, (session, "space_id", "native:reviewed-copy"))
        _insert(conn, "reviewed", "native:reviewed", target_kind="world")
        with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
            writer.execute("UPDATE application_state.index_graph_bindings SET key=%s,value=%s WHERE session_id=%s",
                           (key, value, session))
        assert writer.execute("SELECT value FROM application_state.index_graph_bindings WHERE session_id=%s",
                              (session,)).fetchone() == ("native:reviewed-copy",)


def test_world_guest_graph_rejects_lost_restore_acl(stamp_dsn):
    service.save_world(_catalog().records[-1].model_copy(update={"access_grants": []}), expected_revision=0)
    query = "SELECT workspace.guest_graph_blocked('subject:owner','reviewed','native:reviewed')"
    with psycopg.connect(stamp_dsn) as conn:
        assert conn.execute(query).fetchone() == (False,)
        with pytest.raises(psycopg.errors.InsufficientPrivilege, match="permissions require restoration"):
            with conn.transaction(force_rollback=True):
                conn.execute("GRANT EXECUTE ON FUNCTION workspace.guest_graph_blocked(text,text,text) TO PUBLIC")
                conn.execute(query)
        assert conn.execute(query).fetchone() == (False,)


def test_world_content_stamp_requires_exact_reviewed_mechanics(stamp_dsn):
    from dataclasses import replace
    from uuid import uuid4
    from application_state.mechanics_revisions.purge import PurgeTarget
    from application_state.world_catalog.purge import locked_purge_binding
    from application_state.world_catalog.purge_content import world_content_stamp
    from tests.application_state.test_world_mechanics_associations_postgres import _managed_world

    _managed_world()
    target = PurgeTarget("sb_one", "elderwyld", uuid4(), 1, "rev_one")
    with psycopg.connect(stamp_dsn) as conn:
        conn.execute("""INSERT INTO mechanics_revision.pdf_portrait
            (statblock_id,world_id,draft_id,review_id,jpeg)
            VALUES ('sb_one','elderwyld',%s,gen_random_uuid(),%s)""", (target.draft_id, b'jpeg'))
    with locked_purge_binding(actor_subject="owner", world_id="elderwyld") as (conn, binding):
        with pytest.raises(ApplicationStateConflictError, match="reviewed World"):
            world_content_stamp(conn, binding, reviewed_statblocks=(replace(target, world_id="other"),))
        crossed = (replace(target, draft_id=uuid4()), replace(target, statblock_id="sb_other"))
        with pytest.raises(ApplicationStateConflictError, match="Review saved statblocks"):
            world_content_stamp(conn, binding, reviewed_statblocks=crossed)
        assert world_content_stamp(conn, binding, reviewed_statblocks=(target,))
