"""Durable intake for committed Buddy documents.

Document tags belong to the exact Markdown revision. Readers must resolve the
saved revision by ID rather than using the current editor buffer.
"""

import asyncio
import logging
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass
from uuid import UUID

from psycopg import Connection
from psycopg.conninfo import make_conninfo
from psycopg.rows import dict_row

from application_state.cli import assert_connection_at_head
from application_state.config import load_runtime_dsn
from application_state.engine import connect
from application_state.unit_of_work import unit_of_work


@dataclass(frozen=True)
class DocumentRevisionWork:
    work_id: int
    world_id: str
    source_id: UUID
    revision_id: UUID
    campaign_id: str | None
    content_sha256: str
    context_sha256: str
    reader_version: str
    markdown_import: bool = False
    authored_markdown: bool = False
    completed: bool = False

    @property
    def is_recap(self) -> bool:
        return self.reader_version == "buddy-document-recap-v1"


_WORK_FIELDS = """
    work.work_id, work.world_id, work.source_id, work.revision_id,
    work.campaign_id, work.content_sha256, work.context_sha256, work.reader_version,
    work.markdown_import, work.authored_markdown, work.completed_at IS NOT NULL AS completed
"""
_CURRENT_INPUT = """
    input.world_id = work.world_id
    AND input.source_id = work.source_id
    AND input.revision_id = work.revision_id
    AND input.context_sha256 = work.context_sha256
    AND input.reader_version = work.reader_version
"""


def reconcile_document_work() -> int:
    """Recover missing work for current saved documents on a new process."""
    with unit_of_work(make_conninfo(load_runtime_dsn(), connect_timeout=5)) as conn:
        conn.execute("SET LOCAL statement_timeout = '15s'")
        conn.execute("SET LOCAL lock_timeout = '3s'")
        assert_connection_at_head(conn)
        return conn.execute("SELECT ingest.schedule_document_revision(NULL)").fetchone()[0]


async def reconcile_document_work_on_startup(stop: asyncio.Event, *, retry_seconds: float = 5) -> None:
    """Retry unavailable App State without delaying startup or shutdown."""
    while not stop.is_set():
        try:
            await asyncio.to_thread(reconcile_document_work)
            return
        except Exception:
            logging.getLogger(__name__).exception("Document ingestion reconciliation failed")
        try:
            await asyncio.wait_for(stop.wait(), timeout=retry_seconds)
        except TimeoutError:
            continue


def pending_document_work(
    *, limit: int = 100, markdown_import_only: bool = False,
    automatic_reader_only: bool = False,
    after_work_id: int = 0, through_work_id: int | None = None, newest_first: bool = False,
) -> list[DocumentRevisionWork]:
    """Read eligible pending work without assigning process-local ownership."""
    if not 1 <= limit <= 1000:
        raise ValueError("limit must be between 1 and 1000")
    dsn = make_conninfo(load_runtime_dsn(), connect_timeout=5)
    with unit_of_work(dsn) as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute("SET LOCAL statement_timeout = '15s'")
        assert_connection_at_head(conn)
        order = "DESC" if newest_first else "ASC"
        cur.execute(
            f"""SELECT {_WORK_FIELDS}
                FROM ingest.document_revision_work work
                JOIN ingest.current_document_ingest_input input ON {_CURRENT_INPUT}
                WHERE work.completed_at IS NULL AND work.work_id > %s
                AND (%s::bigint IS NULL OR work.work_id <= %s)
                AND (NOT %s OR work.markdown_import)
                AND (NOT %s OR work.markdown_import OR work.authored_markdown
                         OR work.reader_version = 'buddy-document-recap-v1')
                ORDER BY work.work_id {order} LIMIT %s""",
            (after_work_id, through_work_id, through_work_id, markdown_import_only, automatic_reader_only, limit),
        )
        return [DocumentRevisionWork(**row) for row in cur.fetchall()]


def _reader_work(conn, world_id: str, source_id: UUID) -> DocumentRevisionWork | None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"""SELECT {_WORK_FIELDS}
                FROM ingest.document_revision_work work
                JOIN ingest.current_document_ingest_input input ON {_CURRENT_INPUT}
                WHERE work.world_id = %s AND work.source_id = %s
                  AND (work.markdown_import OR work.authored_markdown
                       OR work.reader_version = 'buddy-document-recap-v1')""",
            (world_id, source_id),
        )
        row = cur.fetchone()
        return DocumentRevisionWork(**row) if row is not None else None


def current_markdown_reader_work(world_id: str, source_id: UUID) -> DocumentRevisionWork | None:
    """Find the automatic reader job for the current committed source, including finished work."""
    with unit_of_work(load_runtime_dsn()) as conn:
        assert_connection_at_head(conn)
        return _reader_work(conn, world_id, source_id)


def current_markdown_reader_input(world_id: str, source_id: UUID, *, pending: DocumentRevisionWork | None = None):
    """Match a job to its saved Page without holding a transaction during recovery."""
    from application_state.content.pages import saved_page_in_transaction

    dsn = make_conninfo(load_runtime_dsn(), connect_timeout=5)
    with unit_of_work(dsn) as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        conn.execute("SET LOCAL statement_timeout = '15s'")
        assert_connection_at_head(conn)
        work = _reader_work(conn, world_id, source_id)
        if work is None or (pending is not None and (work.completed or work != pending)):
            return None
        saved = saved_page_in_transaction(conn, source_id, world_id=world_id)
        if (saved is None or saved.revision is None
                or saved.revision.work_revision_id != work.revision_id
                or saved.revision.content_sha256 != work.content_sha256):
            return None
        return work, saved


@contextmanager
def claim_markdown_import_work(work: DocumentRevisionWork):
    """Serialize reader dispatch across replicas without an open transaction."""
    dsn = make_conninfo(load_runtime_dsn(), connect_timeout=5)
    with connect(dsn) as conn:
        conn.autocommit = True
        conn.execute("SET statement_timeout = '15s'")
        claimed, = conn.execute(
            "SELECT pg_try_advisory_lock(hashtextextended('buddy-markdown-reader:' || %s::text, 0))",
            (work.work_id,),
        ).fetchone()
        yield claimed


def complete_document_work(
    work: DocumentRevisionWork,
    apply: Callable[[Connection, DocumentRevisionWork], None],
) -> bool:
    """Apply a prepared APP-STATE result once, under the source revision lock.

    The consumer may write through this transaction only. A remote publisher
    needs its own revision gate and cannot use this callback for external writes.
    """
    dsn = make_conninfo(load_runtime_dsn(), connect_timeout=5)
    with unit_of_work(dsn) as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute("SET LOCAL statement_timeout = '15s'")
        cur.execute("SET LOCAL lock_timeout = '3s'")
        assert_connection_at_head(conn)
        owner = conn.execute(
            """SELECT 1 FROM content.work_object
               WHERE work_object_id = %s AND world_id = %s FOR UPDATE""",
            (work.source_id, work.world_id),
        ).fetchone()
        if owner is None:
            return False
        cur.execute(
            f"""UPDATE ingest.document_revision_work work SET completed_at = clock_timestamp()
                FROM ingest.current_document_ingest_input input
                WHERE {_CURRENT_INPUT}
                AND work.work_id = %s AND work.world_id = %s AND work.source_id = %s
                AND work.revision_id = %s AND work.context_sha256 = %s
                AND work.reader_version = %s AND work.completed_at IS NULL
                RETURNING {_WORK_FIELDS}""",
            (work.work_id, work.world_id, work.source_id, work.revision_id,
             work.context_sha256, work.reader_version),
        )
        matched = cur.fetchone()
        if matched is None:
            return False
        apply(conn, DocumentRevisionWork(**matched))
        return True
