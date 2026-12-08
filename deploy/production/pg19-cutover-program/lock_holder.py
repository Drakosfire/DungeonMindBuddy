"""Hold and check bounded APP-STATE locks during a separately supervised backup.

This component does not close admission, supervise processes, publish a backup,
switch a service, or exclude privileged DDL between observations. It is not a
complete cutover operator. The caller must hold the deployment lock, establish
exclusive administrator control, close ordinary database admission, and kill
dependent work if this component fails or becomes unresponsive.
"""

from dataclasses import dataclass
import re

import psycopg
from psycopg import sql


class FenceError(RuntimeError):
    """The bounded source lock or its preconditions are not valid."""


@dataclass(frozen=True)
class SourceIdentity:
    database: str
    database_oid: int
    system_identifier: str
    server_version: int
    admin_role: str


class LockHolder:
    def __init__(self, dsn: str, expected: SourceIdentity, backup_application: str):
        if not re.fullmatch(r'[A-Za-z0-9_-]{16,63}', backup_application):
            raise FenceError('invalid backup application identity')
        self.dsn = dsn
        self.expected = expected
        self.backup_application = backup_application
        self.observer = None
        self.holder = None
        self.observer_pid = None
        self.holder_pid = None
        self.catalog = None

    def _identity(self):
        row = self.observer.execute('''
            SELECT current_database(), d.oid::bigint, s.system_identifier::text,
                   current_setting('server_version_num')::integer, current_user,
                   d.datconnlimit, r.rolsuper
            FROM pg_database d, pg_control_system() s, pg_roles r
            WHERE d.datname=current_database() AND r.rolname=current_user
        ''').fetchone()
        if row is None or tuple(row[:5]) != (
                self.expected.database, self.expected.database_oid,
                self.expected.system_identifier, self.expected.server_version,
                self.expected.admin_role) or row[5] != 0 or row[6] is not True:
            raise FenceError('source identity, administrator, or closed admission differs')

    @staticmethod
    def _relations(connection):
        return connection.execute('''
            SELECT c.oid::bigint, n.nspname, c.relname, c.relkind::text,
                   coalesce(s.seqincrement, 0)::bigint
            FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
            LEFT JOIN pg_sequence s ON s.seqrelid=c.oid
            WHERE n.nspname !~ '^pg_' AND n.nspname <> 'information_schema'
              AND c.relkind IN ('r', 'p', 'S', 'f', 'm')
            ORDER BY c.oid
        ''').fetchall()

    def _quiescent(self, *, allow_backup):
        pending = self.observer.execute(
            'SELECT count(*) FROM pg_prepared_xacts WHERE database=current_database()'
        ).fetchone()[0]
        subscriptions = self.observer.execute('''
            SELECT count(*) FROM pg_subscription
            WHERE subdbid=(SELECT oid FROM pg_database WHERE datname=current_database()) AND subenabled
        ''').fetchone()[0]
        logical_slots = self.observer.execute('''
            SELECT count(*) FROM pg_replication_slots
            WHERE database=current_database() AND slot_type='logical'
        ''').fetchone()[0]
        event_triggers = self.observer.execute(
            "SELECT count(*) FROM pg_event_trigger WHERE evtenabled <> 'D'"
        ).fetchone()[0]
        large_objects = self.observer.execute(
            'SELECT count(*) FROM pg_largeobject_metadata'
        ).fetchone()[0]
        if pending or subscriptions or logical_slots or event_triggers or large_objects:
            raise FenceError('prepared transactions, logical replication, enabled event triggers or large objects require inspection')
        rows = self.observer.execute('''
            SELECT pid, usename, application_name, backend_type FROM pg_stat_activity
            WHERE datid=(SELECT oid FROM pg_database WHERE datname=current_database())
              AND pid <> ALL(%s)
        ''', ([self.holder_pid, self.observer_pid],)).fetchall()
        allowed = [row for row in rows if allow_backup and row[1] == self.expected.admin_role
                   and row[2] == self.backup_application and row[3] == 'client backend']
        if len(rows) != len(allowed) or len(allowed) > 1:
            kinds = sorted({row[3] if row[3] in ('client backend', 'autovacuum worker',
                                                 'logical replication worker', 'walsender')
                            else 'other' for row in rows})
            raise FenceError(f'unexpected source session or background backend: '
                             f'count={len(rows)} allowed={len(allowed)} kinds={kinds}')
        return len(allowed)

    def acquire(self):
        if self.holder is not None or self.observer is not None:
            raise FenceError('lock holder already started')
        try:
            self.observer = psycopg.connect(self.dsn, autocommit=True,
                                            application_name='buddy_pg19_observer')
            self.holder = psycopg.connect(self.dsn, application_name='buddy_pg19_holder')
            self.holder.isolation_level = psycopg.IsolationLevel.REPEATABLE_READ
            self.observer_pid = self.observer.execute('SELECT pg_backend_pid()').fetchone()[0]
            self.holder_pid = self.holder.execute('SELECT pg_backend_pid()').fetchone()[0]
            self._identity()
            self._quiescent(allow_backup=False)
            self.holder.execute("SET LOCAL lock_timeout = '3s'")
            baseline = self._relations(self.observer)
            if not any(row[3] in ('r', 'p') for row in baseline):
                raise FenceError('source has no lockable application tables')
            if any(row[3] in ('f', 'm') for row in baseline):
                raise FenceError('foreign tables or materialized views require separate qualification')
            if self._relations(self.holder) != baseline:
                raise FenceError('source catalog differs from holder snapshot')
            for oid, schema, name, kind, increment in baseline:
                ident = sql.Identifier(schema, name)
                if kind in ('r', 'p'):
                    self.holder.execute(sql.SQL('LOCK TABLE ONLY {} IN SHARE MODE').format(ident))
                else:
                    self.holder.execute(sql.SQL('ALTER SEQUENCE {} INCREMENT BY {}').format(
                        ident, sql.Literal(increment)))
            self.catalog = baseline
            self.check(allow_backup=False)
            return self.holder.execute('SELECT pg_export_snapshot()').fetchone()[0]
        except BaseException:
            self.close()
            raise

    def check(self, *, allow_backup=True):
        if self.holder is None or self.observer is None or self.catalog is None:
            raise FenceError('lock holder is not ready')
        if self.holder.execute('SELECT pg_backend_pid()').fetchone()[0] != self.holder_pid:
            raise FenceError('holder identity changed')
        self._identity()
        backup_sessions = self._quiescent(allow_backup=allow_backup)
        if self._relations(self.observer) != self.catalog:
            raise FenceError('source relation catalog changed')
        oids = [row[0] for row in self.catalog]
        locks = self.observer.execute('''
            SELECT relation::bigint, mode FROM pg_locks
            WHERE pid=%s AND granted AND relation = ANY(%s)
        ''', (self.holder_pid, oids)).fetchall()
        held = set(locks)
        for oid, _schema, _name, kind, _increment in self.catalog:
            mode = 'ShareRowExclusiveLock' if kind == 'S' else 'ShareLock'
            if (oid, mode) not in held:
                raise FenceError('required source relation lock is missing')
        return backup_sessions

    def close(self):
        try:
            if self.holder is not None:
                self.holder.close()
        finally:
            if self.observer is not None:
                self.observer.close()
            self.holder = self.observer = None
            self.catalog = None
