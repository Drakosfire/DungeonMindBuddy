"""Fail-closed serialization primitives for local benchmark DB allocation.

This module is not a global cap by itself.  The operator must make the broker
the sole effective database creator and supply a complete, trusted registry.
Never give the connection strings used here to a benchmark worker.
"""

from contextlib import ExitStack, contextmanager
from dataclasses import dataclass, field
import fcntl
import json
import os
from pathlib import Path
import re
import stat
import tempfile
from typing import Callable, Iterator
from uuid import uuid4

import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict


_LOCK_KEY = (1145913922, 1145193027)
_SYSTEM_DATABASES = ("postgres", "template0", "template1")


@dataclass(frozen=True)
class Cluster:
    """Operator-pinned local cluster; storage_binding is checked by the host."""

    name: str
    admin_dsn: str = field(repr=False)
    system_identifier: str
    data_directory: str
    storage_binding: str


def _validate_registry(clusters: tuple[Cluster, ...]) -> None:
    if not clusters:
        raise ValueError("An empty benchmark cluster registry cannot establish a limit")
    names, endpoints, identifiers = set(), set(), set()
    for cluster in clusters:
        endpoint = conninfo_to_dict(cluster.admin_dsn)
        if (not cluster.name or not cluster.storage_binding or not cluster.data_directory
                or not cluster.system_identifier.isdecimal()
                or endpoint.get("host") not in {"127.0.0.1", "::1"}
                or endpoint.get("hostaddr") or endpoint.get("service")
                or endpoint.get("dbname") != "postgres" or not endpoint.get("port")):
            raise ValueError("Cluster must have an explicitly pinned local administrative endpoint")
        address = (endpoint["host"], endpoint["port"])
        if cluster.name in names or address in endpoints or cluster.system_identifier in identifiers:
            raise ValueError("Duplicate cluster name, endpoint or physical-cluster identifier")
        names.add(cluster.name)
        endpoints.add(address)
        identifiers.add(cluster.system_identifier)


@contextmanager
def locked_registry(
    clusters: tuple[Cluster, ...], lock_path: str,
    verify_storage: Callable[[Cluster], bool],
) -> Iterator[dict[str, psycopg.Connection]]:
    """Hold the existing host lock and each cluster's DDL session lock.

    The lock must be a pre-provisioned, private file in a trusted directory;
    its pathname and parent cannot be writable by workers.  Storage binding
    verification belongs to the trusted host owner, not the cluster itself:
    a physical copy of PostgreSQL can have the same system identifier.
    All connections are held until the caller finishes its DDL and receipt.
    A competing caller receives an error instead of silently proceeding.
    """
    _validate_registry(clusters)
    lock_parent = Path(lock_path).parent
    parent = lock_parent.lstat()
    if (not stat.S_ISDIR(parent.st_mode) or parent.st_uid != os.getuid()
            or parent.st_mode & 0o077 or lock_parent.resolve() != lock_parent):
        raise ValueError("Benchmark allocation lock parent must be private and not redirected")
    fd = os.open(lock_path, os.O_RDWR | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        opened = os.fstat(fd)
        current = os.lstat(lock_path)
        if (not stat.S_ISREG(opened.st_mode) or opened.st_uid != os.getuid()
                or opened.st_nlink != 1 or opened.st_mode & 0o077
                or (opened.st_dev, opened.st_ino) != (current.st_dev, current.st_ino)):
            raise ValueError("Benchmark allocation lock is not the pinned private file")
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with ExitStack() as stack:
            connections = {}
            for cluster in sorted(clusters, key=lambda item: item.name):
                if verify_storage(cluster) is not True:
                    raise RuntimeError("Benchmark cluster storage binding is not verified")
                conn = stack.enter_context(psycopg.connect(
                    cluster.admin_dsn, autocommit=True, connect_timeout=5,
                ))
                identity = conn.execute(
                    "SELECT system_identifier::text, current_setting('data_directory') "
                    "FROM pg_control_system()"
                ).fetchone()
                if identity != (cluster.system_identifier, cluster.data_directory):
                    raise RuntimeError("Benchmark cluster identity differs from its pin")
                acquired = conn.execute("SELECT pg_try_advisory_lock(%s, %s)", _LOCK_KEY).fetchone()
                if acquired != (True,):
                    raise RuntimeError("Another allocator holds the PostgreSQL DDL lock")
                connections[cluster.name] = conn
            # Check the host lock has not been replaced while sessions opened.
            current = os.lstat(lock_path)
            if (opened.st_dev, opened.st_ino) != (current.st_dev, current.st_ino):
                raise RuntimeError("Benchmark allocation lock changed")
            yield connections
    finally:
        os.close(fd)


def count_databases(connections: dict[str, psycopg.Connection]) -> int:
    """Count all non-system databases, including those disallowing connections."""
    if not connections:
        raise ValueError("Cannot count an empty registry")
    return sum(conn.execute(
        "SELECT count(*) FROM pg_database WHERE NOT (datname = ANY(%s))",
        (list(_SYSTEM_DATABASES),),
    ).fetchone()[0] for conn in connections.values())


def _receipt_directory(path: str) -> Path:
    directory = Path(path)
    info = directory.lstat()
    if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid()
            or info.st_mode & 0o077 or directory.resolve() != directory):
        raise ValueError("Allocation receipt directory must be private and not redirected")
    return directory


def _binding(cluster: Cluster) -> dict[str, str]:
    return {"system_identifier": cluster.system_identifier,
            "data_directory": cluster.data_directory,
            "storage_binding": cluster.storage_binding}


def _verify_receipt_binding(record: dict, clusters: tuple[Cluster, ...]) -> None:
    matches = [cluster for cluster in clusters if cluster.name == record.get("cluster")]
    if len(matches) != 1 or record.get("cluster_binding") != _binding(matches[0]):
        raise RuntimeError("Allocation receipt cluster binding differs from the registry")


def _remove_receipt_temporaries(directory: Path, receipt_name: str) -> None:
    # A terminated atomic writer may leave an incomplete private temp file.
    for temp in directory.glob(".receipt-" + receipt_name + "-*"):
        info = temp.lstat()
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                or info.st_nlink != 1 or info.st_mode & 0o077):
            raise RuntimeError("Untrusted temporary allocation receipt")
        temp.unlink()
    # Persist those removals before the canonical receipt can be unlinked.
    directory_fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory_fd)
    finally:
        os.close(directory_fd)


def _write_receipt(directory: Path, name: str, record: dict, *, replace: bool) -> None:
    """Synchronize the receipt and its directory before releasing DDL locks."""
    if replace:
        fd, temp = tempfile.mkstemp(prefix=".receipt-" + name + "-", dir=directory)
        destination = directory / name
    else:
        destination = directory / name
        fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        temp = None
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(record, stream, sort_keys=True)
            stream.flush()
            os.fsync(stream.fileno())
        if replace:
            os.replace(temp, destination)
            temp = None
        directory_fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    finally:
        if temp is not None:
            os.unlink(temp)


def create_benchmark_database(
    clusters: tuple[Cluster, ...], lock_path: str, receipt_directory: str,
    verify_storage: Callable[[Cluster], bool], *, target: str, template: str,
    template_oid: str, worker_role: str, worker_scope: str,
) -> dict:
    """Reserve and create one DB, retaining a durable receipt on every error.

    At most one allocation may be outstanding.  This is deliberate: an
    interrupted or ambiguous allocation blocks admission rather than being
    guessed away.  The broker must supervise the named worker scope, never
    disclose the admin DSNs and require restricted credentials for workers.
    """
    if (not worker_scope or not worker_role or not template or not template_oid.isdecimal()
            or target not in {cluster.name for cluster in clusters}):
        raise ValueError("A pinned template, worker role, scope and target are required")
    directory = _receipt_directory(receipt_directory)
    with locked_registry(clusters, lock_path, verify_storage) as connections:
        if any(directory.iterdir()):
            raise RuntimeError("An outstanding or uncertain allocation must be settled first")
        if count_databases(connections) >= 5:
            raise RuntimeError("The five-database benchmark cap is full")
        conn = connections[target]
        template_identity = conn.execute(
            "SELECT oid::text FROM pg_database WHERE datname = %s", (template,)
        ).fetchone()
        if template_identity != (template_oid,):
            raise RuntimeError("Benchmark template identity differs from its pin")
        role = conn.execute("""
            SELECT r.rolcanlogin, EXISTS (
              SELECT 1 FROM pg_roles privileged
              WHERE (privileged.rolsuper OR privileged.rolcreatedb OR privileged.rolcreaterole
                     OR privileged.rolreplication OR privileged.rolbypassrls
                     OR left(privileged.rolname, 3) = 'pg_')
                AND pg_has_role(r.oid, privileged.oid, 'MEMBER')
            ) FROM pg_roles r WHERE r.rolname = %s
        """, (worker_role,)).fetchone()
        if role != (True, False):
            raise RuntimeError("Benchmark worker role is missing or can assume a privileged role")
        name = "benchmark_run_" + uuid4().hex
        receipt_name = name + ".json"
        record = {"version": 1, "stage": "reserved", "cluster": target,
                  "database": name, "oid": None, "worker_role": worker_role,
                  "worker_scope": worker_scope,
                  "cluster_binding": _binding(next(c for c in clusters if c.name == target))}
        _write_receipt(directory, receipt_name, record, replace=False)
        conn.execute(sql.SQL("CREATE DATABASE {} TEMPLATE {} OWNER {}").format(
            sql.Identifier(name), sql.Identifier(template), sql.Identifier(worker_role),
        ))
        identity = conn.execute("SELECT oid::text FROM pg_database WHERE datname = %s", (name,)).fetchone()
        if identity is None:
            raise RuntimeError("Created benchmark database could not be pinned; reservation retained")
        record.update(stage="ready", oid=identity[0])
        _write_receipt(directory, receipt_name, record, replace=True)
        return record


def reconcile_reserved_database(
    clusters: tuple[Cluster, ...], lock_path: str, receipt_directory: str,
    verify_storage: Callable[[Cluster], bool], *, database: str,
    verify_scope_closed: Callable[[dict], bool],
) -> dict | None:
    """Reconcile a creator crash under sole DDL authority and a dead scope.

    All database creators and owners capable of renaming an allocation must
    be supervised by this authority.  In particular, a session-count check
    alone is not proof that the worker scope is closed.  Advisory locks fence
    completion of a CREATE issued by an earlier allocator session.
    """
    if re.fullmatch(r"benchmark_run_[0-9a-f]{32}", database) is None:
        raise ValueError("Invalid benchmark database identity")
    directory = _receipt_directory(receipt_directory)
    receipt_name = database + ".json"
    receipt = directory / receipt_name
    with locked_registry(clusters, lock_path, verify_storage) as connections:
        fd = os.open(receipt, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        with os.fdopen(fd, encoding="utf-8") as stream:
            info = os.fstat(stream.fileno())
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                    or info.st_nlink != 1 or info.st_mode & 0o077):
                raise ValueError("Allocation receipt is not private")
            record = json.load(stream)
        if (not isinstance(record, dict) or record.get("version") != 1
                or record.get("stage") != "reserved" or record.get("database") != database
                or record.get("oid") is not None or record.get("cluster") not in connections
                or not record.get("worker_scope") or not record.get("worker_role")):
            raise RuntimeError("Allocation receipt requires manual reconciliation")
        _verify_receipt_binding(record, clusters)
        if verify_scope_closed(record.copy()) is not True:
            raise RuntimeError("Benchmark worker scope is still active or cannot be verified")
        conn = connections[record["cluster"]]
        identity = conn.execute("""
            SELECT d.oid::text, r.rolname FROM pg_database d
            JOIN pg_roles r ON r.oid = d.datdba WHERE d.datname = %s
        """, (database,)).fetchone()
        _remove_receipt_temporaries(directory, receipt_name)
        if identity is None:
            receipt.unlink()
            result = None
        else:
            if identity[1] != record["worker_role"]:
                raise RuntimeError("Reserved benchmark database owner differs from its receipt")
            record.update(stage="ready", oid=identity[0])
            _write_receipt(directory, receipt_name, record, replace=True)
            result = record
        directory_fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
        return result


def drop_benchmark_database(
    clusters: tuple[Cluster, ...], lock_path: str, receipt_directory: str,
    verify_storage: Callable[[Cluster], bool], *, database: str,
    verify_scope_closed: Callable[[dict], bool],
) -> None:
    """Tear down an exactly pinned allocation after its worker scope is gone.

    ``verify_scope_closed`` is a trusted external supervisor, not a worker's
    assertion or a check for zero database sessions.  Reserved allocations
    without an OID are intentionally retained for explicit reconciliation.
    """
    if re.fullmatch(r"benchmark_run_[0-9a-f]{32}", database) is None:
        raise ValueError("Invalid benchmark database identity")
    directory = _receipt_directory(receipt_directory)
    receipt = directory / (database + ".json")
    with locked_registry(clusters, lock_path, verify_storage) as connections:
        fd = os.open(receipt, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        with os.fdopen(fd, encoding="utf-8") as stream:
            info = os.fstat(stream.fileno())
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                    or info.st_nlink != 1 or info.st_mode & 0o077):
                raise ValueError("Allocation receipt is not private")
            record = json.load(stream)
        if (not isinstance(record, dict) or record.get("version") != 1
                or record.get("stage") != "ready" or record.get("database") != database
                or not isinstance(record.get("oid"), str) or not record["oid"].isdecimal()
                or record.get("cluster") not in connections or not record.get("worker_scope")):
            raise RuntimeError("Allocation receipt requires manual reconciliation")
        _verify_receipt_binding(record, clusters)
        if verify_scope_closed(record.copy()) is not True:
            raise RuntimeError("Benchmark worker scope is still active or cannot be verified")
        _remove_receipt_temporaries(directory, receipt.name)
        conn = connections[record["cluster"]]
        identity = conn.execute(
            "SELECT oid::text, datallowconn FROM pg_database WHERE datname = %s", (database,)
        ).fetchone()
        if identity is not None:
            if identity[0] != record["oid"]:
                raise RuntimeError("Benchmark database identity differs from its receipt")
            was_allowed = identity[1]
            fenced = False
            try:
                conn.execute(sql.SQL("ALTER DATABASE {} ALLOW_CONNECTIONS false").format(sql.Identifier(database)))
                fenced = True
                sessions = conn.execute(
                    "SELECT count(*) FROM pg_stat_activity WHERE datname = %s", (database,)
                ).fetchone()[0]
                if sessions:
                    raise RuntimeError("Benchmark database still has active connections")
                conn.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(database)))
                fenced = False
            finally:
                if fenced and was_allowed:
                    conn.execute(sql.SQL("ALTER DATABASE {} ALLOW_CONNECTIONS true").format(sql.Identifier(database)))
        receipt.unlink()
        directory_fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
