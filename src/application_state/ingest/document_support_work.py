"""Current durable reconciliation input for authored document support."""

from collections.abc import Callable, Collection
from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from psycopg import Connection
from psycopg.conninfo import make_conninfo
from psycopg.rows import dict_row, tuple_row

from application_state.cli import assert_connection_at_head
from application_state.config import load_runtime_dsn
from application_state.unit_of_work import unit_of_work
from application_state.world_catalog.service import world_read_transaction


@dataclass(frozen=True, slots=True)
class DocumentSupportWork:
    world_id: str
    source_id: UUID
    generation: int
    revision_id: UUID | None
    status: Literal["active", "discarded", "deleted"]
    visibility: Literal["internal", "player_safe"] | None


_WORK_FIELDS = "world_id, source_id, generation, revision_id, status, visibility"


@dataclass(frozen=True, slots=True)
class DocumentSupportPolicy:
    visibility: Literal["internal", "player_safe"]
    recap_source_revision_floor: int | None


def document_origin_is_current(revision_id: str, floor: int | None) -> bool:
    """A recap binding replaces all previous interpretations of that page."""
    if floor is None:
        return True
    revision = revision_id.removeprefix("registry-revision:")
    return (
        revision != revision_id and len(revision) <= 10 and revision.isascii()
        and revision.isdecimal() and int(revision) >= floor
    )


def current_document_support_policy(
    native_world_id: str, document_ids: Collection[UUID],
) -> dict[tuple[UUID, str], DocumentSupportPolicy]:
    """Read the saved digest, audience and recap source revision floor together."""
    if not document_ids:
        return {}
    # Each projection must see current visibility, even on a reused Send session.
    with world_read_transaction() as conn, conn.cursor(row_factory=tuple_row) as cur:
        rows = cur.execute(
            """SELECT page.work_object_id, revision.content_sha256, metadata.visibility_state,
                       metadata.recap_source_revision_floor
                FROM workspace.world_native_binding AS binding
                JOIN content.work_object AS page ON page.world_id = binding.world_id
                JOIN content.page_metadata AS metadata ON metadata.work_object_id = page.work_object_id
                JOIN content.work_revision AS revision
                  ON revision.work_revision_id = page.current_revision_id
                  AND revision.work_object_id = page.work_object_id
                  AND revision.world_id = page.world_id
                WHERE binding.native_world_id = %s AND binding.status IN ('active', 'provisioning')
                  AND page.work_object_id = ANY(%s) AND page.status = 'active'
                  AND page.kind = 'worldbuilding_source'""",
            (native_world_id, list(document_ids)),
        ).fetchall()
    return {
        (document_id, digest): DocumentSupportPolicy(visibility, floor)
        for document_id, digest, visibility, floor in rows
    }


def current_document_support_visibility(
    native_world_id: str, document_ids: Collection[UUID],
) -> dict[tuple[UUID, str], Literal["internal", "player_safe"]]:
    return {
        key: policy.visibility
        for key, policy in current_document_support_policy(native_world_id, document_ids).items()
    }


# A native World purge supersedes per-Page withdrawal. Recheck after
# locking the World even for work dispatched before the claim.
_UNCLAIMED = """NOT EXISTS (
    SELECT FROM workspace.purge_operation p
    WHERE p.world_id=document_support_work.world_id AND p.request->>'target_kind'='world'
)"""


def pending_document_support_work(
    *, after_generation: int = 0, through_generation: int | None = None,
    limit: int = 100, newest_first: bool = False,
) -> list[DocumentSupportWork]:
    """Read current pending document support operations in oldest-first order."""
    if not 1 <= limit <= 1000:
        raise ValueError("limit must be between 1 and 1000")
    with unit_of_work(make_conninfo(load_runtime_dsn(), connect_timeout=5)) as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute("SET LOCAL statement_timeout = '15s'")
        assert_connection_at_head(conn)
        order = "DESC" if newest_first else "ASC"
        cur.execute(
            f"""SELECT {_WORK_FIELDS} FROM ingest.document_support_work
                WHERE completed_at IS NULL AND {_UNCLAIMED} AND generation > %s
                AND (%s::bigint IS NULL OR generation <= %s)
                ORDER BY generation {order} LIMIT %s""",
            (after_generation, through_generation, through_generation, limit),
        )
        return [DocumentSupportWork(**row) for row in cur.fetchall()]


def complete_document_support_work(
    work: DocumentSupportWork,
    apply: Callable[[Connection, DocumentSupportWork], None],
) -> bool:
    """Commit an App State result only while the observed support input owns the row."""
    with unit_of_work(make_conninfo(load_runtime_dsn(), connect_timeout=5)) as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute("SET LOCAL statement_timeout = '15s'")
        cur.execute("SET LOCAL lock_timeout = '3s'")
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
                AND completed_at IS NULL AND {_UNCLAIMED} RETURNING {_WORK_FIELDS}""",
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
