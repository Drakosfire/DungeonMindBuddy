"""Durable intake for committed Buddy documents.

Document tags belong to the exact Markdown revision. Readers must resolve the
saved revision by ID rather than using the current editor buffer.
"""

import asyncio
import logging
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass, replace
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
        # Status reads need only the page. Dispatch must see its processing
        # operation in the same snapshot and release the connection before IO.
        from .processing_operation import get_operation
        operation = get_operation(work.work_id, conn) if pending is not None else None
        return work, saved, operation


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


def schedule_verified_page(
    *, world_id: str, document_id: UUID, expected_revision: int,
    expected_content_sha256: str, campaign_id: str | None, session: int | None,
    recap_binding: tuple[str, int] | None,
    validate_worldbuilding_class: Callable[[str | None], None],
    profile: str, request_id=None, subject=None, binding=None,
    validate_new: Callable[[], None] | None = None,
) -> DocumentRevisionWork:
    """Commit a pre-authorized, verified target and its work in one transaction."""
    from application_state.content.pages import lock_saved_page
    from application_state.errors import ApplicationStateConflictError
    from application_state.unit_of_work import checked_unit_of_work

    with checked_unit_of_work() as conn:
        if recap_binding is not None:
            active = conn.execute(
                """SELECT native_world_id, binding_version FROM workspace.world_native_binding
                   WHERE world_id = %s AND status = 'active' FOR SHARE""",
                (world_id,),
            ).fetchone()
            if active is None or active != recap_binding:
                raise ApplicationStateConflictError("Verified recap World changed")
        saved = lock_saved_page(conn, document_id, world_id=world_id)
        if (
            saved.page.object_revision != expected_revision
            or saved.revision is None
            or saved.revision.content_sha256 != expected_content_sha256
            or saved.metadata.recap_session != session
            or (session is not None and saved.metadata.recap_campaign_id != campaign_id)
            or (session is None and saved.page.campaign_id != campaign_id)
            or (session is not None and saved.page.campaign_id not in {None, world_id, campaign_id})
        ):
            raise ApplicationStateConflictError("Saved page or processing target changed")
        if session is None:
            validate_worldbuilding_class(saved.metadata.document_class)
        from .processing_operation import metadata_publication, acknowledge_publication
        prior_run, metadata_only = None, False
        if request_id and subject and binding and recap_binding:
            prior_run, metadata_only = metadata_publication(
                conn, world_id, document_id, subject, binding, profile, session, recap_binding[1], request_id
            )
            if prior_run:
                from .role_publication import _snapshot, _gaps
                with conn.cursor() as cur:
                    snapshot = _snapshot(cur, world_id, *recap_binding, document=document_id)
                if not snapshot[2] or _gaps(world_id, *snapshot):
                    raise ApplicationStateConflictError("Prior publication needs evidence review")
        eligible = conn.execute(
            """UPDATE content.page_metadata m
               SET ready_object_revision = %s, ready_context_sha256 = i.target_sha256
               FROM ingest.document_processing_target i
               WHERE m.work_object_id = %s AND m.require_processing_intent
                 AND i.source_id = m.work_object_id AND i.world_id = %s
                 AND i.revision_id = %s AND i.content_sha256 = %s
               RETURNING m.work_object_id""",
            (expected_revision, document_id, world_id, saved.revision.work_revision_id, expected_content_sha256),
        ).fetchone()
        if eligible is None:
            raise ApplicationStateConflictError("Page is unavailable for explicit processing")
        conn.execute("SELECT ingest.schedule_document_revision(%s)", (document_id,))
        work = _reader_work(conn, world_id, document_id)
        if work is None or work.is_recap != (session is not None):
            raise ApplicationStateConflictError("Could not confirm processing work")
        from application_state.ingest.processing_operation import get_operation, reserve
        existing = get_operation(work.work_id, conn)
        if existing:
            # Retry aliases must keep the original reader across deployment and rollback.
            profile = existing["profile"]
        elif validate_new is not None:
            validate_new()
        reserve(conn, work, expected_revision, session, request_id, subject, binding, profile)
        if metadata_only:
            acknowledge_publication(conn, work, prior_run)
            return replace(work, completed=True)
        return work


def requires_processing_intent(world_id: str, document_id: UUID) -> bool:
    """Enrolment is fixed at allocation and independent of the current revision."""
    from application_state.unit_of_work import checked_unit_of_work

    with checked_unit_of_work() as conn:
        return conn.execute(
            """SELECT EXISTS (SELECT 1 FROM content.page_metadata
               JOIN content.work_object USING (work_object_id)
               WHERE world_id = %s AND work_object_id = %s AND require_processing_intent)""",
            (world_id, document_id),
        ).fetchone()[0]
