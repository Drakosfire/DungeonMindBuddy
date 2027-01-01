"""Core search publication for committed Pages, independent of Graph enrollment."""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
import re
from threading import Lock
from typing import Literal
from uuid import UUID

from psycopg.conninfo import make_conninfo

from application_state.cli import assert_connection_at_head
from application_state.config import load_runtime_dsn
from application_state.ingest.document_support_work import _UNCLAIMED
from application_state.unit_of_work import after_commit, unit_of_work


@dataclass(frozen=True, slots=True)
class DocumentSearchWork:
    world_id: str
    source_id: UUID
    generation: int
    revision_id: UUID
    object_revision: int
    native_world_id: str
    binding_version: int
    content_sha256: str
    campaign_id: str | None
    document_class: str | None
    recap_session: int | None
    recap_campaign_id: str | None
    visibility: str
    authority_state: str
    binding_recheck: bool = False


@dataclass(frozen=True, slots=True)
class SavedDocument:
    world_id: str
    source_id: UUID

    def __call__(self) -> None:
        # Value equality coalesces repeated hints for this document in one commit.
        with _listener_lock:
            listeners = tuple(_listeners)
        for wake in listeners:
            wake(self)


_listeners: set[Callable[[SavedDocument], None]] = set()
_listener_lock = Lock()


@contextmanager
def watch_document_search_work(wake: Callable[[SavedDocument], None]) -> Iterator[None]:
    """Subscribe to in-process save hints. The durable work table stays authoritative."""
    with _listener_lock:
        _listeners.add(wake)
    try:
        yield
    finally:
        with _listener_lock:
            _listeners.discard(wake)


def wake_search_after_page_save(conn, *, world_id: str, source_id: UUID) -> None:
    if re.fullmatch(r"guest-[0-9a-f]{32}", world_id) is None:
        after_commit(conn, SavedDocument(world_id, source_id))


# The save generation covers revision, visibility and lifecycle. The Page
# version also covers metadata-only edits. Never transfer proof across Worlds.
_PENDING = f"""
    SELECT page.world_id, source_id, generation, revision_id, page.object_revision,
           binding.native_world_id, binding.binding_version, rev.content_sha256,
           page.campaign_id, meta.document_class, meta.recap_session, meta.recap_campaign_id,
           visibility, meta.authority_state,
           coalesce(indexed_generation = generation
               AND indexed_object_revision = page.object_revision
               AND indexed_native_world_id = binding.native_world_id
               AND indexed_binding_version IS DISTINCT FROM binding.binding_version, false) AS binding_recheck
    FROM ingest.document_support_work
    JOIN content.work_object page ON page.world_id = document_support_work.world_id
        AND page.work_object_id = source_id AND page.current_revision_id = revision_id
    JOIN content.page_metadata meta ON meta.work_object_id = source_id
    JOIN content.work_revision rev ON rev.work_revision_id = revision_id
        AND rev.work_object_id = source_id AND rev.world_id = page.world_id
    JOIN workspace.world_native_binding binding ON binding.world_id = page.world_id
    WHERE page.status = 'active' AND page.kind = 'worldbuilding_source'
      AND document_support_work.status = 'active' AND visibility = meta.visibility_state
      AND binding.status IN ('active', 'provisioning') AND {_UNCLAIMED}
      AND (indexed_generation, indexed_object_revision, indexed_native_world_id, indexed_binding_version)
          IS DISTINCT FROM (generation, page.object_revision, binding.native_world_id, binding.binding_version)
"""


@contextmanager
def _transaction():
    with unit_of_work(make_conninfo(load_runtime_dsn(), connect_timeout=5)) as conn:
        conn.execute("SET LOCAL statement_timeout = '15s'")
        conn.execute("SET LOCAL lock_timeout = '3s'")
        assert_connection_at_head(conn)
        yield conn


def pending_document_search_work(
    *, world_id: str | None = None, source_id: UUID | None = None,
    after_generation: int = 0, limit: int = 100,
    through_generation: int | None = None, newest_first: bool = False,
) -> list[DocumentSearchWork]:
    """Read a batch of identities without loading any Page text."""
    if limit < 1:
        raise ValueError("Expected a positive batch size")
    with _transaction() as conn:
        order = "DESC" if newest_first else "ASC"
        rows = conn.execute(
            _PENDING + f""" AND (%s::text IS NULL OR page.world_id = %s)
                AND (%s::uuid IS NULL OR source_id = %s)
                AND generation > %s AND (%s::bigint IS NULL OR generation <= %s)
                ORDER BY generation {order} LIMIT %s""",
            (world_id, world_id, source_id, source_id, after_generation, through_generation, through_generation, limit),
        ).fetchall()
    return [DocumentSearchWork(*row) for row in rows]


def document_search_publication_status(
    world_id: str,
) -> Literal["saved_changes", "binding_recheck", "current"]:
    """Distinguish outstanding saved changes from previously indexed bindings."""
    with _transaction() as conn:
        return conn.execute(
            f"""WITH pending AS NOT MATERIALIZED ({_PENDING} AND page.world_id = %s)
                SELECT CASE
                    WHEN EXISTS (SELECT 1 FROM pending WHERE NOT binding_recheck) THEN 'saved_changes'
                    WHEN EXISTS (SELECT 1 FROM pending) THEN 'binding_recheck'
                    ELSE 'current'
                END""",
            (world_id,),
        ).fetchone()[0]


def complete_document_search_work(work: DocumentSearchWork) -> bool:
    """Acknowledge only the observed Page after complete Core publication."""
    with _transaction() as conn:
        key = work.world_id, work.source_id
        # Use the same lock order as withdrawal. Keep slow Core I/O outside.
        conn.execute("SELECT 1 FROM workspace.managed_world WHERE world_id = %s FOR SHARE", key[:1])
        conn.execute(
            "SELECT 1 FROM content.work_object WHERE world_id = %s AND work_object_id = %s FOR UPDATE",
            key,
        )
        row = conn.execute(
            _PENDING + " AND page.world_id = %s AND source_id = %s FOR UPDATE OF document_support_work",
            key,
        ).fetchone()
        if row is None or DocumentSearchWork(*row) != work:
            return False
        conn.execute(
            """UPDATE ingest.document_support_work
               SET indexed_generation = generation, indexed_object_revision = %s,
                   indexed_native_world_id = %s, indexed_binding_version = %s
               WHERE world_id = %s AND source_id = %s""",
            (work.object_revision, work.native_world_id, work.binding_version, *key),
        )
        return True
