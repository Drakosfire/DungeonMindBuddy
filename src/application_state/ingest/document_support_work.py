"""Current durable reconciliation input for authored document support."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from psycopg import Connection
from psycopg.rows import dict_row

from application_state.cli import assert_connection_at_head
from application_state.unit_of_work import unit_of_work


@dataclass(frozen=True, slots=True)
class DocumentSupportWork:
    world_id: str
    source_id: UUID
    generation: int
    revision_id: UUID | None
    status: Literal["active", "discarded", "deleted"]
    visibility: Literal["internal", "player_safe"] | None


_WORK_FIELDS = "world_id, source_id, generation, revision_id, status, visibility"


def pending_document_support_work(*, limit: int = 100) -> list[DocumentSupportWork]:
    """Read current pending document support operations in oldest-first order."""
    if not 1 <= limit <= 1000:
        raise ValueError("limit must be between 1 and 1000")
    with unit_of_work() as conn, conn.cursor(row_factory=dict_row) as cur:
        assert_connection_at_head(conn)
        cur.execute(
            f"""SELECT {_WORK_FIELDS} FROM ingest.document_support_work
                WHERE completed_at IS NULL ORDER BY generation LIMIT %s""",
            (limit,),
        )
        return [DocumentSupportWork(**row) for row in cur.fetchall()]


def complete_document_support_work(
    work: DocumentSupportWork,
    apply: Callable[[Connection, DocumentSupportWork], None],
) -> bool:
    """Commit an App State result only while the observed support input owns the row."""
    with unit_of_work() as conn, conn.cursor(row_factory=dict_row) as cur:
        assert_connection_at_head(conn)
        # World binding writers lock this row before replacing the binding.
        # Keep the binding stable through the exact source withdrawal.
        conn.execute(
            "SELECT 1 FROM workspace.managed_world WHERE world_id = %s FOR SHARE",
            (work.world_id,),
        )
        # Match the save owner's lock order. A deleted document has no owner
        # row, but its support tombstone keeps the generation check durable.
        conn.execute(
            """SELECT 1 FROM content.work_object
                WHERE world_id = %s AND work_object_id = %s FOR UPDATE""",
            (work.world_id, work.source_id),
        )
        cur.execute(
            f"""UPDATE ingest.document_support_work SET completed_at = clock_timestamp()
                WHERE world_id = %s AND source_id = %s AND generation = %s
                AND completed_at IS NULL RETURNING {_WORK_FIELDS}""",
            (work.world_id, work.source_id, work.generation),
        )
        row = cur.fetchone()
        if row is None:
            return False
        # A callback may apply idempotent withdrawal of an exact retired
        # source while this transaction holds the document and work locks.
        # It must not publish claims or address a mutable source alias.
        apply(conn, DocumentSupportWork(**row))
        return True
