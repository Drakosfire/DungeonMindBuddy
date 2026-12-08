"""Snapshot-bound backup while a separately supervised source holder is alive.

This is a component, not a cutover operator. Ordinary admission and exclusive
administrator/DDL control must already be established and remain in force.
The caller must continue checking the holder during later transfer and switch
work, and must not expose published files to consumers before the full operator
has accepted the backup and its own final checks.
"""

from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import select
import signal
import stat
import subprocess
import sys
import tempfile
import time
from urllib.parse import urlparse

from psycopg import Error as PsycopgError
from psycopg.conninfo import conninfo_to_dict, make_conninfo

from application_state.authority import (
    _postgres_client_error, _world_dsns_from_env, assert_dsn_is_not_world_graph,
    assert_safe_application_state_dsn,
)


class BackupFailure(RuntimeError):
    """The holder, backup, or safe publication check failed."""


def _stop(process):
    if process is None or process.poll() is not None:
        return
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    try:
        process.wait(timeout=3)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        process.wait(timeout=3)


class SupervisedBackup:
    def __init__(self, dsn, identity, backup_application, *, start_timeout=300,
                 heartbeat_timeout=5, heartbeat_interval=0.5):
        if min(start_timeout, heartbeat_timeout, heartbeat_interval) <= 0:
            raise BackupFailure('timeouts and heartbeat interval must be positive')
        assert_safe_application_state_dsn(dsn)
        assert_dsn_is_not_world_graph(dsn, world_dsns=_world_dsns_from_env())
        if urlparse(dsn).query or urlparse(dsn).fragment:
            raise BackupFailure('source DSN options require separate transport qualification')
        try:
            params = conninfo_to_dict(dsn)
        except (PsycopgError, ValueError):
            raise BackupFailure('invalid source DSN') from None
        if (not params.get('host') or ',' in params['host']
                or params.get('dbname') != identity.database or params.get('user') != identity.admin_role
                or set(params) - {'host', 'port', 'dbname', 'user', 'password'}):
            raise BackupFailure('source DSN must name one explicit, matching server and identity')
        self.dsn, self.identity, self.backup_application = dsn, identity, backup_application
        self.start_timeout, self.heartbeat_timeout = start_timeout, heartbeat_timeout
        self.heartbeat_interval = heartbeat_interval
        self.worker = None
        self.ready = None
        self.buffer = b''

    def _send(self, value, *, timeout=None):
        if self.worker is None or self.worker.poll() is not None:
            raise BackupFailure('lock holder exited')
        payload = memoryview(json.dumps(value, separators=(',', ':')).encode() + b'\n')
        if len(payload) > 16384:
            raise BackupFailure('lock holder request exceeds limit')
        deadline = time.monotonic() + (timeout or self.heartbeat_timeout)
        fd = self.worker.stdin.fileno()
        os.set_blocking(fd, False)
        try:
            while payload:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise BackupFailure('lock holder input timed out')
                _, writable, _ = select.select([], [fd], [], min(remaining, 0.25))
                if writable:
                    payload = payload[os.write(fd, payload):]
                elif self.worker.poll() is not None:
                    raise BackupFailure('lock holder exited')
        except (BrokenPipeError, OSError) as error:
            raise BackupFailure('lock holder input closed') from error

    def _receive(self, timeout):
        deadline = time.monotonic() + timeout
        fd = self.worker.stdout.fileno()
        while b'\n' not in self.buffer:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise BackupFailure('lock holder heartbeat timed out')
            readable, _, _ = select.select([fd], [], [], min(remaining, 0.25))
            if readable:
                chunk = os.read(fd, 65536)
                if not chunk:
                    raise BackupFailure('lock holder output closed')
                self.buffer += chunk
                if len(self.buffer) > 1024 * 1024:
                    raise BackupFailure('lock holder response exceeded limit')
            elif self.worker.poll() is not None:
                raise BackupFailure('lock holder exited')
        line, self.buffer = self.buffer.split(b'\n', 1)
        try:
            return json.loads(line)
        except (UnicodeError, json.JSONDecodeError) as error:
            raise BackupFailure('invalid lock holder response') from error

    def start(self):
        if self.worker is not None:
            raise BackupFailure('lock holder already started')
        script = Path(__file__).with_name('holder_worker.py')
        env = {key: value for key, value in os.environ.items() if not key.startswith('PG')}
        self.worker = subprocess.Popen([sys.executable, str(script), str(os.getpid())], stdin=subprocess.PIPE,
                                       stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                       env=env, bufsize=0, start_new_session=True)
        try:
            self._send({'dsn': self.dsn, 'identity': asdict(self.identity),
                        'backup_application': self.backup_application}, timeout=self.start_timeout)
            ready = self._receive(self.start_timeout)
            if (type(ready) is not dict or set(ready) != {'type', 'snapshot', 'fingerprint'}
                    or ready['type'] != 'ready' or type(ready['snapshot']) is not str
                    or not re.fullmatch(r'[0-9A-Fa-f-]{1,128}', ready['snapshot'])
                    or type(ready['fingerprint']) is not str):
                raise BackupFailure('invalid lock holder readiness')
            self.ready = ready
            self.check()
            return self
        except BaseException as error:
            _stop(self.worker)
            diagnostic = self._diagnostic()
            self.close()
            if isinstance(error, BackupFailure) and diagnostic:
                raise BackupFailure(f'{error}; holder diagnostic: {diagnostic}') from None
            raise

    def _diagnostic(self):
        if self.worker is None or self.worker.poll() is None:
            return ''
        return self.worker.stderr.read(16384).decode('utf-8', errors='replace').strip()

    def check(self, *, timeout=None):
        nonce = secrets.token_hex(16)
        limit = min(timeout, self.heartbeat_timeout) if timeout is not None else self.heartbeat_timeout
        if limit <= 0:
            raise BackupFailure('guarded operation timed out')
        try:
            self._send({'op': 'check', 'nonce': nonce}, timeout=limit)
            response = self._receive(limit)
            if (type(response) is not dict or set(response) != {'type', 'nonce', 'backup_sessions'}
                    or response['type'] != 'ok' or response['nonce'] != nonce
                    or type(response['backup_sessions']) is not int or response['backup_sessions'] not in (0, 1)):
                raise BackupFailure('lock holder heartbeat differs')
            if self.worker.poll() is not None:
                raise BackupFailure('lock holder exited after heartbeat')
            return response['backup_sessions']
        except BackupFailure as error:
            diagnostic = self._diagnostic()
            if diagnostic:
                raise BackupFailure(f'{error}; holder diagnostic: {diagnostic}') from None
            raise

    def run_guarded(self, argv, *, env, stderr, timeout):
        """Supervise a single non-parallel pg_dump, not an arbitrary process tree."""
        if self.ready is None or timeout <= 0:
            raise BackupFailure('holder is not ready or timeout is invalid')
        if not argv or argv[0] != 'pg_dump' or any(
                arg.startswith('-j') or arg == '--jobs' or arg.startswith('--jobs=') for arg in argv):
            raise BackupFailure('only a single-process pg_dump is supported')
        self.check()
        child = Path(__file__).with_name('pg_dump_child.py')
        process = subprocess.Popen([sys.executable, str(child), str(os.getpid()), *argv],
                                   env=env, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.DEVNULL, stderr=stderr,
                                   start_new_session=True)
        deadline = time.monotonic() + timeout
        observed_backup = False
        try:
            while True:
                if time.monotonic() >= deadline:
                    raise BackupFailure('guarded operation timed out')
                observed_backup |= self.check(timeout=deadline - time.monotonic()) == 1
                result = process.poll()
                if result is not None:
                    if result:
                        raise BackupFailure(f'guarded operation failed with exit status {result}')
                    self.check(timeout=deadline - time.monotonic())
                    if not observed_backup:
                        raise BackupFailure('no backup session was observed on the fenced source')
                    return
                time.sleep(min(self.heartbeat_interval, max(0, deadline - time.monotonic())))
        except BackupFailure as error:
            _stop(process)
            diagnostic = self._diagnostic()
            if diagnostic:
                raise BackupFailure(f'{error}; holder diagnostic: {diagnostic}') from None
            raise
        finally:
            _stop(process)

    def backup(self, output, *, timeout=600):
        if self.ready is None:
            raise BackupFailure('holder is not ready')
        output = Path(output)
        directory = output.parent.resolve(strict=True)
        info = directory.stat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077:
            raise BackupFailure('backup directory must be private and owned by this user')
        output = directory / output.name
        destinations = (directory / (output.name + '.sha256'),
                        directory / (output.name + '.fingerprint.json'), output)
        marker = directory / (output.name + '.accepted.json')
        if any(os.path.lexists(path) for path in (*destinations, marker)):
            raise BackupFailure('backup destination already exists')
        version = subprocess.run(['pg_dump', '--version'], check=True, capture_output=True,
                                 text=True, timeout=self.heartbeat_timeout).stdout.strip()
        match = re.fullmatch(r'pg_dump \(PostgreSQL\) ([0-9]+)(?:\.[0-9]+)*(?:[ \t][^\r\n]*)?', version)
        source_major = self.identity.server_version // 10000
        if not match or int(match.group(1)) not in (16, 19) or int(match.group(1)) < source_major:
            raise BackupFailure('pg_dump major is incompatible with the source')
        params = conninfo_to_dict(self.dsn)
        password = params.pop('password', None)
        if params.get('dbname') != self.identity.database or params.get('user') != self.identity.admin_role:
            raise BackupFailure('backup connection identity differs from the holder')
        params['application_name'] = self.backup_application
        env = {key: value for key, value in os.environ.items() if not key.startswith('PG')}
        if password is not None:
            env['PGPASSWORD'] = password
        env['PGAPPNAME'] = self.backup_application
        published = []
        try:
            with tempfile.TemporaryDirectory(prefix='.pg19-supervised-', dir=directory) as scratch:
                scratch = Path(scratch)
                archive = scratch / output.name
                with tempfile.TemporaryFile(mode='w+b', dir=directory) as errors:
                    try:
                        self.run_guarded(['pg_dump', '--format=custom', '--snapshot', self.ready['snapshot'],
                                          '--file', str(archive), '--dbname', make_conninfo(**params)],
                                         env=env, stderr=errors, timeout=timeout)
                    except BackupFailure as error:
                        errors.seek(0)
                        detail = errors.read(8192).decode('utf-8', errors='replace')
                        if detail:
                            encoded_password = urlparse(self.dsn).password
                            if encoded_password:
                                detail = detail.replace(encoded_password, '***')
                            raise BackupFailure(f'{error}: {_postgres_client_error("pg_dump", detail, self.dsn)}') from None
                        raise
                self.check()
                digest = hashlib.sha256()
                with archive.open('rb') as stream:
                    for block in iter(lambda: stream.read(1024 * 1024), b''):
                        digest.update(block)
                sha = digest.hexdigest()
                (scratch / destinations[0].name).write_text(f'{sha}  {output.name}\n')
                (scratch / destinations[1].name).write_text(self.ready['fingerprint'])
                for path in (archive, scratch / destinations[0].name, scratch / destinations[1].name):
                    os.chmod(path, 0o600)
                    with path.open('rb') as stream:
                        os.fsync(stream.fileno())
                self.check()
                for destination in destinations:
                    os.link(scratch / destination.name, destination, follow_symlinks=False)
                    published.append(destination)
                dir_fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
                try:
                    os.fsync(dir_fd)
                finally:
                    os.close(dir_fd)
                self.check()
                marker_staged = scratch / marker.name
                with marker_staged.open('x', encoding='utf-8') as stream:
                    os.chmod(marker_staged, 0o600)
                    json.dump({'schema': 'buddy_pg19_supervised_backup_v1',
                               'archive': output.name, 'sha256': sha}, stream, sort_keys=True)
                    stream.write('\n')
                    stream.flush()
                    os.fsync(stream.fileno())
                os.link(marker_staged, marker, follow_symlinks=False)
                published.append(marker)
                dir_fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
                try:
                    os.fsync(dir_fd)
                finally:
                    os.close(dir_fd)
                return sha
        except BaseException:
            for path in reversed(published):
                path.unlink(missing_ok=True)
            raise

    def close(self):
        if self.worker is not None:
            try:
                if self.worker.poll() is None:
                    self._send({'op': 'close'})
                    self.worker.wait(timeout=3)
            except (BackupFailure, subprocess.TimeoutExpired):
                _stop(self.worker)
            finally:
                _stop(self.worker)
                for stream in (self.worker.stdin, self.worker.stdout, self.worker.stderr):
                    if stream is not None:
                        stream.close()
                self.worker = None
                self.ready = None
