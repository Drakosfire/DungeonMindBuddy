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
