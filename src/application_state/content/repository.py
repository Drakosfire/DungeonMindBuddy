"""Content SQL for admitted kinds. Repositories do not commit."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

import psycopg
from psycopg.rows import dict_row, tuple_row

from application_state.media_deletion import guard_links
from application_state.content.types import (
    AuthoredPageObject, DirectionDocument, WorkObject, WorkRevision, WorkingCopy, _StoredContentObject,
)
from application_state.errors import (
    ApplicationStateConflictError, ApplicationStateIntegrityError, ApplicationStateNotFoundError,
)

_WORK_OBJECT_COLUMNS = """
    work_object_id, kind, campaign_id, world_id, title, target_session,
    target_relpath, status, current_revision_id, object_revision, created_at, updated_at
"""


def _now() -> datetime:
    return datetime.now(UTC)


def _work_object_from_row(row: dict) -> _StoredContentObject:
    if row["kind"] == "creative_direction":
        return DirectionDocument.model_validate(row)
    model = AuthoredPageObject if row["kind"] == "worldbuilding_source" else WorkObject
    return model.model_validate(row)


def insert_work_object(conn: psycopg.Connection, obj: _StoredContentObject) -> _StoredContentObject:
    conn.execute(
        f"""
        INSERT INTO content.work_object ({_WORK_OBJECT_COLUMNS})
        VALUES (
            %(work_object_id)s, %(kind)s, %(campaign_id)s, %(world_id)s, %(title)s,
            %(target_session)s, %(target_relpath)s, %(status)s, %(current_revision_id)s,
            %(object_revision)s, %(created_at)s, %(updated_at)s
        )
        """,
        obj.model_dump(),
    )
    loaded = get_work_object(conn, obj.work_object_id)
    if loaded is None:
        raise ApplicationStateIntegrityError("work_object insert did not persist")
    return loaded


def get_work_object(
    conn: psycopg.Connection, work_object_id: UUID
) -> _StoredContentObject | None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"SELECT {_WORK_OBJECT_COLUMNS} FROM content.work_object WHERE work_object_id = %s",
            (work_object_id,),
        )
        row = cur.fetchone()
    return None if row is None else _work_object_from_row(row)


def lock_work_object(
    conn: psycopg.Connection, work_object_id: UUID
) -> _StoredContentObject | None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"""
            SELECT {_WORK_OBJECT_COLUMNS}
            FROM content.work_object
            WHERE work_object_id = %s
            FOR UPDATE
            """,
            (work_object_id,),
        )
        row = cur.fetchone()
    return None if row is None else _work_object_from_row(row)


def first_save_allocation(
    conn: psycopg.Connection, ident: UUID, *, kind: str, world_id: str, title: str, campaign_id: str | None,
) -> _StoredContentObject | None:
    """Serialize retries even before the first row exists. Only replay an untouched allocation."""
    # The unique insert waits for competing creates and survives deletion.
    if conn.execute(
        """INSERT INTO content.first_save_allocation(document_id) VALUES (%s)
           ON CONFLICT (document_id) DO NOTHING RETURNING document_id""", (ident,),
    ).fetchone() is not None:
        return None
    prior = lock_work_object(conn, ident)
    if (prior is None or prior.kind != kind or prior.world_id != world_id or prior.campaign_id != campaign_id
            or prior.title != title.strip() or prior.status != "active" or prior.object_revision != 1
            or prior.current_revision_id is not None or get_working_copy_revision(conn, ident) is not None):
        raise ApplicationStateConflictError("This first save no longer matches the original allocation")
    return prior


def lock_work_objects(conn: psycopg.Connection, ids: list[UUID]) -> dict[UUID, _StoredContentObject]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"""SELECT {_WORK_OBJECT_COLUMNS} FROM content.work_object
                WHERE work_object_id = ANY(%s::uuid[])
                ORDER BY work_object_id FOR UPDATE""",
            (ids,),
        )
        return {row["work_object_id"]: _work_object_from_row(row) for row in cur}


def require_inventory_world(conn: psycopg.Connection, world_id: str) -> None:
    """Distinguish an empty World from an unknown one without loading its metadata."""
    if conn.execute("SELECT 1 FROM workspace.managed_world WHERE world_id = %s", (world_id,)).fetchone() is None:
        raise ApplicationStateNotFoundError(f"world container not found: {world_id}")


def list_world_plan_options(
    conn: psycopg.Connection, *, world_id: str,
) -> list[tuple[str, str, int]]:
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(
            """
            SELECT work_object_id::text, title, object_revision
            FROM content.work_object
            WHERE world_id = %s AND kind = 'plan' AND status = 'active'
              AND campaign_id IS NULL AND target_session IS NULL
            ORDER BY updated_at DESC, work_object_id DESC
            """,
            (world_id,),
        )
        return cur.fetchall()


def campaign_target_owner(conn: psycopg.Connection, target_relpath: str) -> UUID | None:
    """Include discarded owners and preserve Plan precedence for existing collisions."""
    row = conn.execute(
        """SELECT work_object_id FROM content.work_object
           WHERE target_relpath = %s AND kind IN ('plan', 'runbook')
             AND world_id IS NULL AND campaign_id IS NOT NULL
           ORDER BY (kind = 'plan') DESC, updated_at DESC, work_object_id DESC
           LIMIT 1""",
        (target_relpath,),
    ).fetchone()
    return row[0] if row else None


def list_work_objects(
    conn: psycopg.Connection,
    *,
    kind: str,
    campaign_id: str | None = None,
    world_id: str | None = None,
    status: str | None = "active",
    limit: int | None = None,
    before: tuple[datetime, UUID] | None = None,
    title_query: str | None = None,
) -> list[_StoredContentObject]:
    if campaign_id is not None and world_id is not None:
        raise ValueError("campaign_id and world_id are mutually exclusive scopes")
    clauses = ["kind = %s"]
    params: list[object] = [kind]
    if status is not None:
        clauses.append("status = %s")
        params.append(status)
    if world_id is not None:
        clauses.append("world_id = %s")
        if kind != "worldbuilding_source":
            clauses.append("campaign_id IS NULL")
        params.append(world_id)
    else:
        # V1 inventories remain campaign-owned, including the unfiltered legacy
        # inventory. World-owned Plans are visible only through the explicit V2
        # world filter.
        clauses.extend(["world_id IS NULL", "campaign_id IS NOT NULL"])
    if campaign_id is not None:
        clauses.append("campaign_id = %s")
        params.append(campaign_id)
    if title_query:
        clauses.extend(["strpos(lower(title), lower(%s)) > 0", "current_revision_id IS NOT NULL"])
        params.append(title_query)
    if before is not None:
        clauses.append("(updated_at, work_object_id) < (%s, %s)")
        params.extend(before)
    sql = f"""
        SELECT {_WORK_OBJECT_COLUMNS}
        FROM content.work_object
        WHERE {" AND ".join(clauses)}
        ORDER BY updated_at DESC, work_object_id DESC
    """
    if limit is not None:
        sql += " LIMIT %s"
        params.append(limit)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(sql, params)
        rows = cur.fetchall()
    return [_work_object_from_row(row) for row in rows]


def update_work_object(
    conn: psycopg.Connection,
    obj: _StoredContentObject,
    *,
    expected_object_revision: int,
) -> _StoredContentObject | None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"""
            UPDATE content.work_object
            SET
                title = %(title)s,
                target_session = %(target_session)s,
                target_relpath = %(target_relpath)s,
                status = %(status)s,
                current_revision_id = %(current_revision_id)s,
                object_revision = %(object_revision)s,
                updated_at = %(updated_at)s
            WHERE work_object_id = %(work_object_id)s
              AND object_revision = %(expected_object_revision)s
            RETURNING {_WORK_OBJECT_COLUMNS}
            """,
            {
                **obj.model_dump(),
                "expected_object_revision": expected_object_revision,
            },
        )
        row = cur.fetchone()
    return None if row is None else _work_object_from_row(row)


def insert_work_revision(
    conn: psycopg.Connection, revision: WorkRevision
) -> WorkRevision:
    guard_links(conn, revision.markdown)
    owner = get_work_object(conn, revision.work_object_id)
    if owner is None:
        raise ApplicationStateIntegrityError(
            "work_revision owner WorkObject does not exist"
        )
    if revision.world_id != owner.world_id:
        raise ApplicationStateIntegrityError(
            "work_revision World owner does not match its WorkObject"
        )
    conn.execute(
        """
        INSERT INTO content.work_revision (
            work_revision_id, work_object_id, world_id, revision_n, markdown,
            content_sha256, created_at
        )
        VALUES (
            %(work_revision_id)s, %(work_object_id)s, %(world_id)s, %(revision_n)s,
            %(markdown)s, %(content_sha256)s, %(created_at)s
        )
        """,
        revision.model_dump(),
    )
    loaded = get_work_revision(conn, revision.work_revision_id)
    if loaded is None:
        raise ApplicationStateIntegrityError("work_revision insert did not persist")
    return loaded


def get_work_revision(
    conn: psycopg.Connection, work_revision_id: UUID
) -> WorkRevision | None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            SELECT work_revision_id, work_object_id, world_id, revision_n,
                   markdown, content_sha256, created_at
            FROM content.work_revision
            WHERE work_revision_id = %s
            """,
            (work_revision_id,),
        )
        row = cur.fetchone()
    return None if row is None else WorkRevision.model_validate(row)


def get_work_revision_by_n(
    conn: psycopg.Connection, work_object_id: UUID, revision_n: int
) -> WorkRevision | None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            SELECT work_revision_id, work_object_id, world_id, revision_n,
                   markdown, content_sha256, created_at
            FROM content.work_revision
            WHERE work_object_id = %s AND revision_n = %s
            """,
            (work_object_id, revision_n),
        )
        row = cur.fetchone()
    return None if row is None else WorkRevision.model_validate(row)


def next_revision_n(conn: psycopg.Connection, work_object_id: UUID) -> int:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT COALESCE(MAX(revision_n), 0) + 1
            FROM content.work_revision
            WHERE work_object_id = %s
            """,
            (work_object_id,),
        )
        row = cur.fetchone()
    return int(row[0]) if row is not None else 1


_WORKING_COPY_COLUMNS = """
    work_object_id, markdown, content_sha256, base_revision_id,
    working_copy_revision, updated_at
"""


def insert_working_copy(conn: psycopg.Connection, copy: WorkingCopy) -> WorkingCopy:
    guard_links(conn, copy.markdown)
    conn.execute(
        f"""
        INSERT INTO content.working_copy ({_WORKING_COPY_COLUMNS})
        VALUES (
            %(work_object_id)s, %(markdown)s, %(content_sha256)s, %(base_revision_id)s,
            %(working_copy_revision)s, %(updated_at)s
        )
        """,
        copy.model_dump(),
    )
    loaded = get_working_copy(conn, copy.work_object_id)
    if loaded is None:
        raise ApplicationStateIntegrityError("working_copy insert did not persist")
    return loaded


def update_working_copy(
    conn: psycopg.Connection,
    copy: WorkingCopy,
    *,
    expected_working_copy_revision: int,
) -> WorkingCopy | None:
    guard_links(conn, copy.markdown)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"""
            UPDATE content.working_copy
            SET
                markdown = %(markdown)s,
                content_sha256 = %(content_sha256)s,
                base_revision_id = %(base_revision_id)s,
                working_copy_revision = %(working_copy_revision)s,
                updated_at = %(updated_at)s
            WHERE work_object_id = %(work_object_id)s
              AND working_copy_revision = %(expected_working_copy_revision)s
            RETURNING {_WORKING_COPY_COLUMNS}
            """,
            {
                **copy.model_dump(),
                "expected_working_copy_revision": expected_working_copy_revision,
            },
        )
        row = cur.fetchone()
    return None if row is None else WorkingCopy.model_validate(row)


def replace_working_copy(conn: psycopg.Connection, copy: WorkingCopy) -> WorkingCopy:
    guard_links(conn, copy.markdown)
    """Commit-owned WorkingCopy replace. Callers must already hold object CAS."""
    conn.execute(
        f"""
        INSERT INTO content.working_copy ({_WORKING_COPY_COLUMNS})
        VALUES (
            %(work_object_id)s, %(markdown)s, %(content_sha256)s, %(base_revision_id)s,
            %(working_copy_revision)s, %(updated_at)s
        )
        ON CONFLICT (work_object_id) DO UPDATE SET
            markdown = EXCLUDED.markdown,
            content_sha256 = EXCLUDED.content_sha256,
            base_revision_id = EXCLUDED.base_revision_id,
            working_copy_revision = EXCLUDED.working_copy_revision,
            updated_at = EXCLUDED.updated_at
        """,
        copy.model_dump(),
    )
    loaded = get_working_copy(conn, copy.work_object_id)
    if loaded is None:
        raise ApplicationStateIntegrityError("working_copy replace did not persist")
    return loaded


def upsert_working_copy(conn: psycopg.Connection, copy: WorkingCopy) -> WorkingCopy:
    """Import/bootstrap helper. Prefer insert/update/replace at the service boundary."""
    return replace_working_copy(conn, copy)


def working_copy_differs(conn: psycopg.Connection, current: WorkRevision) -> bool:
    """Compare the stored digest without transferring the draft Markdown."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """SELECT EXISTS (
                SELECT 1 FROM content.working_copy
                WHERE work_object_id = %s AND content_sha256 IS DISTINCT FROM %s
            ) AS divergent""",
            (current.work_object_id, current.content_sha256),
        )
        return cur.fetchone()["divergent"]


def get_working_copy_revision(
    conn: psycopg.Connection, work_object_id: UUID
) -> int | None:
    """Read only the CAS revision without materializing working-copy text."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            "SELECT working_copy_revision FROM content.working_copy WHERE work_object_id = %s",
            (work_object_id,),
        )
        row = cur.fetchone()
    return None if row is None else row["working_copy_revision"]


def get_working_copy(
    conn: psycopg.Connection, work_object_id: UUID
) -> WorkingCopy | None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            SELECT work_object_id, markdown, content_sha256, base_revision_id,
                   working_copy_revision, updated_at
            FROM content.working_copy
            WHERE work_object_id = %s
            """,
            (work_object_id,),
        )
        row = cur.fetchone()
    return None if row is None else WorkingCopy.model_validate(row)


def now_utc() -> datetime:
    return _now()
