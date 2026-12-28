"""Buddy World metadata persistence. This never admits sources or publishes facts."""
from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, ExitStack, contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import cache
from itertools import chain, groupby
from operator import itemgetter
import re
import unicodedata
from uuid import UUID, uuid4

import psycopg
from psycopg.rows import dict_row
from pydantic import ValidationError

from application_state.cli import assert_at_head, assert_connection_at_head, assert_observed_schema_at_head
from application_state.config import load_runtime_dsn
from application_state.engine import connect
from application_state.errors import (
    ApplicationStateConflictError, ApplicationStateError, ApplicationStateIntegrityError,
    ApplicationStateValidationError, ApplicationStateNotFoundError, ApplicationStateUnavailableError,
)
from application_state.graph_support import GraphSupportGeneration
from application_state.storage_observation import connect_with_observation
from application_state.unit_of_work import checked_unit_of_work, unit_of_work
from application_state.world_catalog.types import (
    REGISTRY_SCHEMA, RECORD_SCHEMA, NativeGraphBindingRecord, NativeGraphProvisioningRecord,
    WorldAccessGrant, WorldContainerRecord, WorldContainerRegistryDocument, _validate_subject,
)

_PERMISSIONS = ('read', 'write', 'manage', 'share')


@dataclass(frozen=True)
class StoredWorld:
    record: WorldContainerRecord
    revision: int


@dataclass(frozen=True)
class StoredWorldBinding:
    """Current World and native identity fields used by the binding resolvers."""

    world_id: str
    source_root_relpath: str
    native_graph_binding: NativeGraphBindingRecord | NativeGraphProvisioningRecord | None
    graph_support: GraphSupportGeneration | None = None


@dataclass(frozen=True)
class WorldCatalogAdoption:
    status: str
    world_count: int
    access_grant_count: int
    native_binding_count: int


def normalize_world_name_for_compare(name: str) -> str:
    """Trim, collapse whitespace and casefold for creator/name comparison."""
    return " ".join(name.strip().split()).casefold()


def display_world_name(name: str) -> str:
    if not isinstance(name, str) or not name.strip():
        raise ApplicationStateValidationError("That world name is required.")
    return " ".join(name.strip().split())


def derive_world_id_from_name(name: str) -> str:
    """World metadata owns safe identifiers, independently of storage paths."""
    display = display_world_name(name)
    folded = unicodedata.normalize("NFKD", display).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", folded.casefold()).strip("-")
    if not slug or not slug[0].isalpha():
        slug = f"world-{slug}".strip("-") if slug else "world"
    return slug[:63].strip("-")


def world_source_root_relpath(world_id: str) -> str:
    """Retained metadata hint; creation never reads or creates this directory."""
    return f"corpus/{world_id}-markdown"


def _new_world_record(world_id: str, *, name: str, owner_subject: str | None) -> WorldContainerRecord:
    return WorldContainerRecord(
        world_id=world_id, name=name, owner_subject=owner_subject,
        source_root_relpath=world_source_root_relpath(world_id),
        created_at=datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        native_graph_binding=NativeGraphProvisioningRecord(
            native_world_id=f"world:{uuid4().hex}", provisioning_id=f"provision:{uuid4().hex}",
        ),
    )


def _validated_record(record: WorldContainerRecord) -> WorldContainerRecord:
    try:
        record = WorldContainerRecord.model_validate(record.model_dump(mode='json'))
    except (ValidationError, AttributeError) as exc:
        raise ApplicationStateValidationError('invalid World metadata') from exc
    return _require_storage_metadata(record)


def _require_storage_metadata(record: WorldContainerRecord) -> WorldContainerRecord:
    if record.schema_version != RECORD_SCHEMA or not re.fullmatch(r'[a-z][a-z0-9_-]{0,62}', record.world_id):
        raise ApplicationStateValidationError('World storage requires an exact current World identity')
    if not record.name.strip() or not record.source_root_relpath or not record.created_at:
        raise ApplicationStateValidationError('World storage requires complete metadata')
    return record


def _binding_payload(row):
    binding = dict(row)
    binding.pop('world_id')
    if binding['status'] == 'provisioning':
        for key in ('validated_at', 'validated_head_revision_id', 'initialization_revision_id'):
            if binding.pop(key) is not None:
                raise ValueError('provisioning descriptor has published metadata')
        binding['schema_version'] = 'dmb_managed_world_native_graph_provisioning_v1'
    return binding


_WORLD_RECORD_FIELDS = """w.*, b.native_world_id, b.status, b.binding_version, b.validated_at,
    b.validated_head_revision_id, b.provisioning_id, b.initialization_revision_id,
    g.subject, g.granted_by_subject, g.can_read, g.can_write, g.can_manage, g.can_share"""
_WORLD_RECORD_JOINS = """LEFT JOIN workspace.world_native_binding b USING (world_id)
    LEFT JOIN workspace.world_access_grant g USING (world_id)"""


def _records(conn, *, world_id: str | None = None, owner_scope: tuple[str, list[str]] | None = None) -> list[StoredWorld]:
    where = '' if world_id is None else ' WHERE w.world_id = %s'
    params = () if world_id is None else (world_id,)
    if owner_scope is not None:
        where = ' WHERE w.owner_subject = %s AND w.world_id = ANY(%s)'
        params = owner_scope
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"""SELECT {_WORLD_RECORD_FIELDS}
                FROM workspace.managed_world w
                {_WORLD_RECORD_JOINS}{where}
                ORDER BY w.world_id, g.ordinal""",
            params,
        )
        rows = cur.fetchall()
    return _decode_world_records(rows)


def _decode_world_records(rows) -> list[StoredWorld]:
    result = []
    try:
        for _, group in groupby(rows, itemgetter('world_id')):
            # Only grants vary within a World. The left join keeps unshared Worlds.
            row = next(group)
            grants = [{
                'subject': grant['subject'], 'granted_by_subject': grant['granted_by_subject'],
                'permissions': [p for p in _PERMISSIONS if grant['can_' + p]],
            } for grant in chain((row,), group) if grant['subject'] is not None]
            data = {key: row[key] for key in ('world_id', 'name', 'source_root_relpath', 'created_at', 'owner_subject')}
            if row['native_world_id'] is not None:
                data['native_graph_binding'] = _binding_payload({key: row[key] for key in (
                    'world_id', 'native_world_id', 'status', 'binding_version', 'validated_at',
                    'validated_head_revision_id', 'provisioning_id', 'initialization_revision_id',
                )})
            data['access_grants'] = grants
            result.append(StoredWorld(_require_storage_metadata(WorldContainerRecord.model_validate(data)), row['revision']))
    except (ValueError, ApplicationStateValidationError) as exc:
        raise ApplicationStateIntegrityError('stored World metadata is invalid') from exc
    return result


def list_worlds() -> list[StoredWorld]:
    dsn = load_runtime_dsn()
    with unit_of_work(dsn) as conn:
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
        assert_connection_at_head(conn)
        return _records(conn)


def list_owned_worlds(subject: str, allowed_ids: list[str]) -> list[StoredWorld]:
    dsn = load_runtime_dsn()
    with unit_of_work(dsn) as conn:
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
        assert_connection_at_head(conn)
        return _records(conn, owner_scope=(subject, allowed_ids))


_ReadTransaction = Callable[[], AbstractContextManager[psycopg.Connection]]
_world_read_transaction: ContextVar[_ReadTransaction | None] = ContextVar(
    "world_read_transaction", default=None,
)


@contextmanager
def use_world_read_transaction(factory: _ReadTransaction) -> Iterator[None]:
    """Borrow a transaction factory, never a prior authorization or snapshot."""
    token = _world_read_transaction.set(factory)
    try:
        yield
    finally:
        _world_read_transaction.reset(token)


_world_read_connection: ContextVar[Callable[[], psycopg.Connection] | None] = ContextVar(
    'world_read_connection', default=None,
)


@contextmanager
def reuse_world_read_connection() -> Iterator[None]:
    """Lease a connection for synchronous catalog reads with independent snapshots."""
    with ExitStack() as scope:
        @cache
        def open_connection() -> psycopg.Connection:
            return scope.enter_context(connect(load_runtime_dsn()))

        token = _world_read_connection.set(open_connection)
        try:
            yield
        finally:
            _world_read_connection.reset(token)


def world_read_transaction() -> AbstractContextManager[psycopg.Connection]:
    """Start a fresh transaction for a multi-statement World or Page snapshot."""
    factory = _world_read_transaction.get()
    return factory() if factory is not None else unit_of_work(load_runtime_dsn())


def world_read_statement():
    factory = _world_read_transaction.get()
    if factory is not None:
        return factory()
    return connect_with_observation(load_runtime_dsn(), autocommit=True)


def get_world(world_id: str, *, required_owner_subject: str | None = None) -> StoredWorld | None:
    """Read the complete World, optional owner, and live schema stamp in one snapshot."""
    open_connection = _world_read_connection.get()
    try:
        if open_connection is None:
            with world_read_statement() as conn:
                return _read_world(conn, world_id, required_owner_subject)
        conn = open_connection()
        with conn.transaction():
            return _read_world(conn, world_id, required_owner_subject)
    except psycopg.Error as exc:
        if isinstance(exc, (psycopg.errors.UndefinedTable, psycopg.errors.UndefinedColumn)):
            assert_observed_schema_at_head([])
        raise ApplicationStateUnavailableError("World storage is unavailable.") from exc


def _read_world(
    conn: psycopg.Connection, world_id: str, required_owner_subject: str | None,
) -> StoredWorld | None:
    owner_filter = "" if required_owner_subject is None else "AND w.owner_subject = %s"
    params = (world_id,) if required_owner_subject is None else (world_id, required_owner_subject)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"""SELECT ARRAY(SELECT version_num FROM application_state.schema_migrations LIMIT 2) AS schema_revisions,
                       {_WORLD_RECORD_FIELDS}
                FROM (VALUES (%s::text)) AS requested(id)
                LEFT JOIN workspace.managed_world w ON w.world_id = requested.id {owner_filter}
                {_WORLD_RECORD_JOINS}
                ORDER BY g.ordinal""",
            params,
        )
        rows = cur.fetchall()
    assert_observed_schema_at_head(rows[0]["schema_revisions"])
    if rows[0]["world_id"] is None:
        return None
    world, = _decode_world_records(rows)
    return world


def _read_world_binding(
    conn, world_id: str, *, include_graph_support: bool, required_owner_subject: str | None = None,
):
    owner_filter = "" if required_owner_subject is None else "AND world.owner_subject = %s"
    params = (world_id,) if required_owner_subject is None else (world_id, required_owner_subject)
    selects = ""
    joins = ""
    if include_graph_support:
        selects = ", support_local.generation, support_shared.generation"
        joins = """
           LEFT JOIN workspace.graph_support_generation AS support_local
                ON support_local.world_id = world.world_id
           LEFT JOIN workspace.graph_support_generation AS support_shared
                ON support_shared.world_id IS NULL"""
    return conn.execute(
        f"""SELECT ARRAY(SELECT version_num FROM application_state.schema_migrations LIMIT 2),
                  world.world_id, world.source_root_relpath, to_jsonb(binding){selects}
           FROM (VALUES (%s::text)) AS requested(world_id)
           LEFT JOIN workspace.managed_world AS world ON world.world_id = requested.world_id {owner_filter}
           LEFT JOIN workspace.world_native_binding AS binding ON binding.world_id = world.world_id{joins}""",
        params,
    ).fetchone()


def get_world_binding(
    world_id: str, *, include_graph_support: bool = False, required_owner_subject: str | None = None,
) -> StoredWorldBinding | None:
    """Read the binding, required ownership and optional support in one statement snapshot."""
    options = {"include_graph_support": include_graph_support}
    if required_owner_subject is not None:
        options["required_owner_subject"] = required_owner_subject
    try:
        open_connection = _world_read_connection.get()
        if open_connection is None:
            with world_read_statement() as conn:
                row = _read_world_binding(conn, world_id, **options)
        else:
            conn = open_connection()
            with conn.transaction():
                row = _read_world_binding(conn, world_id, **options)
    except psycopg.Error as exc:
        # Support is optional. Retry the binding alone if its combined read is unavailable.
        if include_graph_support:
            return get_world_binding(world_id, required_owner_subject=required_owner_subject)
        raise ApplicationStateUnavailableError('World binding storage is unavailable.') from exc
    revisions, stored_id, source_root, raw_binding, *generations = row
    assert_observed_schema_at_head(revisions)
    if stored_id is None:
        if required_owner_subject is not None:
            raise ApplicationStateError('Current World ownership required.', status_code=403)
        return None
    try:
        binding = None
        support = None
        if raw_binding is not None:
            model = NativeGraphProvisioningRecord if raw_binding['status'] == 'provisioning' else NativeGraphBindingRecord
            binding = model.model_validate(_binding_payload(raw_binding))
        if (
            generations
            and isinstance(binding, NativeGraphBindingRecord)
            and binding.status == 'active'
            and raw_binding['native_world_id'] == binding.native_world_id
        ):
            local, shared = generations
            if isinstance(local, UUID) and isinstance(shared, UUID):
                support = GraphSupportGeneration(
                    stored_id, binding.native_world_id, binding.binding_version, local, shared,
                )
        return StoredWorldBinding(stored_id, source_root, binding, support)
    except (ValueError, KeyError, TypeError) as exc:
        raise ApplicationStateIntegrityError('stored World binding is invalid') from exc


def get_world_owner(world_id: str) -> str | None:
    """Read the current owner and schema stamp from one statement snapshot."""
    try:
        with world_read_statement() as conn:
            revisions, owner = conn.execute(
                "SELECT ARRAY(SELECT version_num FROM application_state.schema_migrations LIMIT 2), "
                "(SELECT owner_subject FROM workspace.managed_world WHERE world_id=%s)",
                (world_id,),
            ).fetchone()
    except psycopg.Error as exc:
        raise ApplicationStateUnavailableError('World ownership storage is unavailable.') from exc
    assert_observed_schema_at_head(revisions)
    return owner


def _require_writable_identity(conn, record: WorldContainerRecord) -> None:
    # Use a new snapshot after the World lock and, for a new binding, after
    # acquiring the table write lock that conflicts with the purge alias scan.
    binding = record.native_graph_binding
    if conn.execute(
        """SELECT current_setting('transaction_isolation') = 'read committed'
           AND NOT EXISTS (
               SELECT 1 FROM workspace.purge_operation
               WHERE (world_id=%s OR space_id=%s)
                 AND (cleaned_at IS NULL OR request->>'target_kind'='world')
           )""",
        (record.world_id, binding.native_world_id if binding else None),
    ).fetchone() != (True,):
        raise ApplicationStateConflictError("World identity unavailable during or after deletion.")


def _write(conn, record: WorldContainerRecord, *, revision: int) -> None:
    try:
        _persist_record(conn, record, revision=revision)
    except (psycopg.errors.ObjectNotInPrerequisiteState, psycopg.errors.LockNotAvailable) as exc:
        # Catalog triggers can reject the first row before the alias check.
        raise ApplicationStateConflictError("World identity unavailable during or after deletion.") from exc


def _persist_record(conn, record: WorldContainerRecord, *, revision: int) -> None:
    written = conn.execute('''INSERT INTO workspace.managed_world
        (world_id,name,source_root_relpath,created_at,owner_subject,revision)
        VALUES (%s,%s,%s,%s,%s,%s)
        ON CONFLICT(world_id) DO UPDATE SET name=EXCLUDED.name,
            source_root_relpath=EXCLUDED.source_root_relpath,created_at=EXCLUDED.created_at,
            owner_subject=EXCLUDED.owner_subject,revision=EXCLUDED.revision
        WHERE workspace.managed_world.revision=%s AND %s > 0
        RETURNING world_id''',
        (record.world_id, record.name, record.source_root_relpath, record.created_at, record.owner_subject,
         revision, revision - 1, revision - 1)).fetchone()
    if written is None:
        raise ApplicationStateConflictError('World metadata changed; reload before writing')
    conn.execute('DELETE FROM workspace.world_native_binding WHERE world_id=%s', (record.world_id,))
    _require_writable_identity(conn, record)
    binding = record.native_graph_binding
    if binding is not None:
        conn.execute('''INSERT INTO workspace.world_native_binding
            (world_id,native_world_id,status,binding_version,validated_at,validated_head_revision_id,
             provisioning_id,initialization_revision_id) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)''',
            (record.world_id, binding.native_world_id, binding.status, binding.binding_version,
             getattr(binding, 'validated_at', None), getattr(binding, 'validated_head_revision_id', None),
             binding.provisioning_id, getattr(binding, 'initialization_revision_id', None)))
    _replace_grants(conn, record)


def _replace_grants(conn, record: WorldContainerRecord) -> None:
    conn.execute('DELETE FROM workspace.world_access_grant WHERE world_id=%s', (record.world_id,))
    for ordinal, grant in enumerate(record.access_grants):
        conn.execute('''INSERT INTO workspace.world_access_grant
            (world_id,subject,granted_by_subject,ordinal,can_read,can_write,can_manage,can_share)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s)''',
            (record.world_id, grant.subject, grant.granted_by_subject, ordinal,
             *(permission in grant.permissions for permission in _PERMISSIONS)))


def create_world(*, name: str, owner_subject: str | None = None) -> StoredWorld:
    """Atomically reconcile one creator/name or insert its metadata/reservation.

    None identifies the existing unowned local mode, never another creator's
    World. This writes no source directory and grants no native fact authority.
    """
    display = display_world_name(name)
    try:
        owner_subject = _validate_subject(owner_subject)
    except ValueError as exc:
        raise ApplicationStateValidationError("invalid World owner") from exc
    base_world_id = derive_world_id_from_name(display)
    compare_name = normalize_world_name_for_compare(display)
    dsn = load_runtime_dsn()
    assert_at_head(dsn=dsn)
    try:
        with unit_of_work(dsn) as conn:
            # Match across every retained ID, including names whose casefold
            # matches but whose ASCII slugs differ. Serialize with all metadata
            # writers/adoption, not a separate name-lock or identity registry.
            conn.execute('LOCK TABLE workspace.managed_world IN EXCLUSIVE MODE')
            candidates = conn.execute(
                'SELECT world_id, name, owner_subject FROM workspace.managed_world '
                'WHERE owner_subject IS NOT DISTINCT FROM %s OR world_id = %s',
                (owner_subject, base_world_id),
            )
            match = occupied_name = None
            for candidate_id, candidate_name, owner in candidates:
                if candidate_id == base_world_id:
                    occupied_name = candidate_name
                if owner == owner_subject and normalize_world_name_for_compare(candidate_name) == compare_name:
                    if match is not None:
                        raise ApplicationStateConflictError(
                            "World creator/name is ambiguous; retained identities require review"
                        )
                    match = candidate_id
            if match is not None:
                return _records(conn, world_id=match)[0]
            world_id = base_world_id
            if occupied_name is not None:
                if owner_subject is None or normalize_world_name_for_compare(occupied_name) != compare_name:
                    raise ApplicationStateConflictError("That world already exists.")
                # A fresh ID collision fails closed at the revision-one insert.
                world_id = f"{base_world_id[:30].rstrip('-')}-{uuid4().hex}"
            record = _validated_record(_new_world_record(world_id, name=display, owner_subject=owner_subject))
            _write(conn, record, revision=1)
    except psycopg.IntegrityError as exc:
        raise ApplicationStateConflictError('World identity or native reservation conflicts with stored metadata') from exc
    return StoredWorld(record, 1)


def _lock_world_revision(conn, world_id: str) -> int:
    # Consistent table intent before row locks; creation/adoption can queue
    # safely while unrelated ordinary metadata writers remain compatible.
    conn.execute('LOCK TABLE workspace.managed_world IN ROW EXCLUSIVE MODE')
    row = conn.execute('SELECT revision FROM workspace.managed_world WHERE world_id=%s FOR UPDATE',
                       (world_id,)).fetchone()
    return row[0] if row else 0


def update_world_grants(
    world_id: str, transform: Callable[[WorldContainerRecord], list[WorldAccessGrant]],
) -> StoredWorld:
    """Serialize the product's grant policy against the latest World record.

    The internal callback returns grants only. Identity, ownership, binding and
    all other metadata are taken from the locked original, never the callback.
    """
    try:
        with checked_unit_of_work() as conn:
            revision = _lock_world_revision(conn, world_id)
            if revision == 0:
                raise ApplicationStateNotFoundError('World metadata was not found')
            stored = _records(conn, world_id=world_id)[0]
            grants = transform(stored.record.model_copy(deep=True))
            if not isinstance(grants, list):
                raise ApplicationStateValidationError('World grant update requires a grant list')
            record = _validated_record(stored.record.model_copy(update={'access_grants': grants}))
            grants = sorted(record.access_grants, key=lambda grant: grant.subject)
            if grants == sorted(stored.record.access_grants, key=lambda grant: grant.subject):
                return stored
            record = record.model_copy(update={'access_grants': grants})
            # True revocations must remain possible during recovery. A change
            # of grantor or an additional permission is a new authorization.
            existing = {(g.subject, g.granted_by_subject): g.permissions for g in stored.record.access_grants}
            if any(not set(g.permissions).issubset(existing.get((g.subject, g.granted_by_subject), ()))
                   for g in grants):
                _require_writable_identity(conn, record)
            updated = conn.execute(
                "UPDATE workspace.managed_world SET revision=revision+1 WHERE world_id=%s AND revision=%s",
                (world_id, revision),
            )
            if updated.rowcount != 1:
                raise ApplicationStateConflictError("World metadata changed before grant update")
            _replace_grants(conn, record)
    except psycopg.IntegrityError as exc:
        raise ApplicationStateConflictError('World access metadata conflicts with stored state') from exc
    return StoredWorld(record, revision + 1)


def save_world(record: WorldContainerRecord, *, expected_revision: int) -> StoredWorld:
    """One exact metadata CAS; native descriptors are retained data, not verification."""
    record = _validated_record(record)
    if type(expected_revision) is not int or expected_revision < 0:
        raise ApplicationStateValidationError('an exact nonnegative World revision is required')
    dsn = load_runtime_dsn()
    assert_at_head(dsn=dsn)
    try:
        with unit_of_work(dsn) as conn:
            current = _lock_world_revision(conn, record.world_id)
            if current != expected_revision:
                raise ApplicationStateConflictError('World metadata changed; reload before writing')
            _write(conn, record, revision=current + 1)
    except psycopg.IntegrityError as exc:
        raise ApplicationStateConflictError('World identity or native claim conflicts with stored metadata') from exc
    return StoredWorld(record, current + 1)


def adopt_world_catalog(document: WorldContainerRegistryDocument, *, dry_run: bool = True) -> WorldCatalogAdoption:
    """Explicit all-or-nothing import into an empty catalog, or exact no-op replay.

    Files are caller-supplied migration input only. No live reader calls this;
    no source admission, native validation/publication or schema upgrade occurs.
    """
    try:
        document = WorldContainerRegistryDocument.model_validate(document.model_dump(mode='json'))
    except (ValidationError, AttributeError) as exc:
        raise ApplicationStateValidationError('invalid World catalog') from exc
    if document.schema_version != REGISTRY_SCHEMA:
        raise ApplicationStateValidationError('World adoption requires the current explicit catalog format')
    records = sorted((_validated_record(record) for record in document.records), key=lambda record: record.world_id)
    if len({record.world_id for record in records}) != len(records):
        raise ApplicationStateValidationError('World adoption cannot merge duplicate identities')
    dsn = load_runtime_dsn()
    assert_at_head(dsn=dsn)
    try:
        with unit_of_work(dsn) as conn:
            # Serialize adoption with every normal metadata writer. The caller
            # must decide conflicts; this never merges catalogs or repairs rows.
            conn.execute('LOCK TABLE workspace.managed_world IN EXCLUSIVE MODE')
            existing = _records(conn)
            if existing:
                if [row.record for row in existing] != records:
                    raise ApplicationStateConflictError('World catalog is populated with different metadata')
                status = 'already_present'
            elif dry_run:
                status = 'would_adopt'
            else:
                for record in records:
                    _write(conn, record, revision=1)
                status = 'adopted'
    except psycopg.IntegrityError as exc:
        raise ApplicationStateConflictError('World catalog identities conflict; nothing was adopted') from exc
    return WorldCatalogAdoption(status, len(records), sum(len(row.access_grants) for row in records),
                                sum(row.native_graph_binding is not None for row in records))
