"""Durable aliases for a revision job. A dispatch marker survives loss of the worker lease."""
from uuid import uuid4

from psycopg.rows import dict_row

from application_state.errors import ApplicationStateConflictError
from application_state.unit_of_work import checked_unit_of_work


def reserve(conn, work, revision, session, request_id, subject, binding, profile):
    if work.completed and not get_operation(work.work_id, conn):
        raise ApplicationStateConflictError("Existing work has no processing receipt")
    conn.execute("""
        INSERT INTO ingest.processing_operation
            (work_id, operation_id, page_revision, subject, binding, session_number, profile)
        VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (work_id) DO NOTHING
    """, (work.work_id, uuid4(), revision, subject, binding, session, profile))
    existing = get_operation(work.work_id, conn)
    if existing["profile"] != profile or existing["subject"] != subject or existing["binding"] != binding:
        raise ApplicationStateConflictError("Processing authority changed")
    if request_id:
        conn.execute("""
            INSERT INTO ingest.processing_request VALUES (%s,%s)
            ON CONFLICT (request_id) DO NOTHING
        """, (request_id, work.work_id))
        if conn.execute("SELECT work_id FROM ingest.processing_request WHERE request_id=%s",
                        (request_id,)).fetchone() != (work.work_id,):
            raise ApplicationStateConflictError("Request already used for another operation")


def get_operation(work_id, conn=None):
    if conn is None:
        with checked_unit_of_work() as connection:
            return get_operation(work_id, connection)
    with conn.cursor(row_factory=dict_row) as cur:
        return cur.execute("SELECT * FROM ingest.processing_operation WHERE work_id=%s",
                           (work_id,)).fetchone()


def lookup(world, document, request_id=None):
    with checked_unit_of_work() as conn, conn.cursor(row_factory=dict_row) as cur:
        return cur.execute("""
            SELECT o.operation_id, o.page_revision, o.binding, o.profile, o.session_number, o.state, o.attempt_id,
                   o.run_id, o.updated_at, w.work_id, w.reader_version, w.content_sha256,
                   w.campaign_id, i.source_id IS NOT NULL AS current_revision
            FROM ingest.processing_operation o JOIN ingest.document_revision_work w USING(work_id)
            LEFT JOIN ingest.current_document_ingest_input i ON
                i.world_id=w.world_id AND i.source_id=w.source_id AND i.revision_id=w.revision_id
                AND i.context_sha256=w.context_sha256 AND i.reader_version=w.reader_version
            WHERE w.world_id=%s AND w.source_id=%s AND
                (%s::uuid IS NULL OR EXISTS (SELECT 1 FROM ingest.processing_request r
                    WHERE r.request_id=%s AND r.work_id=w.work_id))
            ORDER BY w.work_id DESC LIMIT 1
        """, (world, document, request_id, request_id)).fetchone()


def previous_completed(work_id):
    """Most recent completed extraction within this reserved processing authority."""
    with checked_unit_of_work() as conn:
        return conn.execute("""
            SELECT prior.work_id, prior.operation_id, prior.attempt_id
            FROM ingest.document_revision_work w
            JOIN ingest.processing_operation op ON op.work_id=w.work_id
            JOIN ingest.document_revision_work old ON old.world_id=w.world_id
                AND old.source_id=w.source_id AND old.reader_version=w.reader_version
                AND old.campaign_id IS NOT DISTINCT FROM w.campaign_id
                AND old.work_id<w.work_id AND old.completed_at IS NOT NULL
            JOIN ingest.processing_operation prior ON prior.work_id=old.work_id
                AND prior.subject=op.subject AND prior.binding=op.binding
                AND prior.profile=op.profile AND prior.state='finished'
                AND prior.session_number IS NOT DISTINCT FROM op.session_number
            WHERE w.work_id=%s AND op.state='reading'
            ORDER BY old.work_id DESC LIMIT 1
        """, (work_id,)).fetchone()


def begin(work_id, attempt):
    with checked_unit_of_work() as conn:
        return conn.execute("""
            UPDATE ingest.processing_operation SET state='reading', attempt_id=%s,
                updated_at=clock_timestamp() WHERE work_id=%s AND state='queued'
            RETURNING work_id
        """, (attempt, work_id)).fetchone() is not None


def transition(work_id, state, run_id=None, conn=None):
    if conn is None:
        with checked_unit_of_work() as connection:
            return transition(work_id, state, run_id, connection)
    conn.execute("""
        UPDATE ingest.processing_operation SET state=%s, run_id=COALESCE(%s,run_id),
            updated_at=clock_timestamp() WHERE work_id=%s AND
            (state='reading' OR (state='unknown' AND %s IN ('publishing','failed'))
             OR (state='publishing' AND %s IN ('finished','unknown')))
    """, (state, run_id, work_id, state, state))


def claim_assessment(work_id, digest):
    # A saved receipt is the only proof that the preceding batch finished.
    # Legacy work retains its existing dispatch policy.
    with checked_unit_of_work() as conn:
        if get_operation(work_id, conn) is None:
            return
        claimed = conn.execute('''
            UPDATE ingest.processing_operation o SET assessment_digest=%s, updated_at=clock_timestamp()
            WHERE work_id=%s AND state='publishing' AND (assessment_digest IS NULL OR EXISTS (
                SELECT 1 FROM ingest.document_publication_assessment a WHERE a.work_id=o.work_id
                AND a.request_sha256=o.assessment_digest))
            RETURNING work_id
        ''', (digest, work_id)).fetchone()
        if not claimed:
            raise ApplicationStateConflictError("Unconfirmed assessment requires reconciliation")
