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
