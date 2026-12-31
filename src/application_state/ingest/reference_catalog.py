"""Immutable reference selections attached to a trusted import's work journal."""

import json
from hashlib import sha256
from uuid import UUID

from psycopg.types.json import Jsonb

CATALOG_KEY = sha256(b"buddy-reference-catalog-v1").hexdigest()


def binding_token(world, native_world, version):
    return sha256(json.dumps((world, native_world, version)).encode()).hexdigest()


def _validate(target, earlier):
    if (not isinstance(earlier, list)
            or any(not isinstance(d, str) or str(UUID(d)) != d for d in earlier)
            or target in earlier or len(set(earlier)) != len(earlier)):
        raise ValueError("Invalid reference selection")
    return earlier


def install(conn, *, world, subject, binding, profile, entries):
    """Trusted import only. Entries in arrival order are (source, original work, prior IDs).

    Caller owns the transaction, verifies the active binding and source packet,
    and installs only while processing is quiescent. Never accept request data.
    """
    if not entries or not all((world, subject, binding, profile)):
        raise ValueError("Incomplete reference catalog")
    rows = {}
    positions = {}
    for target, job, earlier in entries:
        _validate(target, earlier)
        if str(UUID(target)) != target or target in rows or any(d not in rows for d in earlier):
            raise ValueError("Expected distinct references in arrival order")
        if earlier != sorted(earlier, key=positions.__getitem__):
            raise ValueError("Expected selection in arrival order")
        positions[target] = len(rows)
        rows[target] = (job, earlier)

    active = conn.execute(
        """SELECT native_world_id, binding_version FROM workspace.world_native_binding
           WHERE world_id=%s AND status='active' FOR UPDATE""", (world,)
    ).fetchone()
    if not active or binding_token(world, *active) != binding:
        raise ValueError("Missing active binding")
    existing = selections(conn, world, subject, binding, profile)
    if existing is not None:
        if existing != rows:
            raise ValueError("Different reference catalog already installed")
        return
    with conn.transaction():
        _insert(conn, world, subject, binding, profile, rows)


def _insert(conn, world, subject, binding, profile, rows):
    for target, (job, earlier) in rows.items():
        result = conn.execute(
            """INSERT INTO ingest.document_publication_assessment
                (work_id, request_sha256, receipt)
               SELECT w.work_id, %s, %s FROM ingest.document_revision_work w
               JOIN ingest.processing_operation o USING(work_id)
               WHERE w.world_id=%s AND w.source_id=%s AND w.work_id=%s
                 AND o.subject=%s AND o.binding=%s AND o.profile=%s
                 AND o.session_number IS NULL AND o.run_id=o.operation_id::text
                 AND o.state='finished' AND w.completed_at IS NOT NULL""",
            (CATALOG_KEY, Jsonb({"references": earlier}), world, target, job,
             subject, binding, profile),
        )
        if result.rowcount != 1:
            raise ValueError("Unverified reference import")


def selections(conn, world, subject, binding, profile):
    stored = conn.execute(
        """SELECT w.source_id::text, w.work_id, a.receipt
           FROM ingest.document_publication_assessment a
           JOIN ingest.document_revision_work w USING(work_id)
           JOIN ingest.processing_operation o USING(work_id)
           WHERE a.request_sha256=%s AND w.world_id=%s AND o.subject=%s
             AND o.binding=%s AND o.profile=%s""",
        (CATALOG_KEY, world, subject, binding, profile),
    ).fetchall()
    if not stored:
        return None
    result = {}
    for doc, job, receipt in stored:
        if doc in result:
            raise ValueError("Ambiguous reference catalog")
        result[doc] = (job, _validate(doc, receipt["references"]))
    return result
