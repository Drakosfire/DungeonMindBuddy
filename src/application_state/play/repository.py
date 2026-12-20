"""Play SQL for run / run_manifest. Repositories do not commit."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from application_state.errors import ApplicationStateConflictError, ApplicationStateIntegrityError
from application_state.play.types import PlayActiveRun, PlayRun, PlayRunManifest

LOCAL_ACTIVE_RUN_SCOPE = "local"

_ACTIVE_RUN_COLUMNS = "run_id, selected_at"

_RUN_COLUMNS = """
    run_id, campaign_id, world_id, playable_work_object_id, playable_revision_n,
    playable_work_revision_id, playable_content_sha256, run_revision, progress,
    rebased_from_run_revision, created_at, updated_at, lifecycle_status
"""

_MANIFEST_COLUMNS = """
    run_id, playable_work_object_id, playable_revision_n, playable_work_revision_id,
    playable_content_sha256, manifest, sealed_at
"""


def now_utc() -> datetime:
    return datetime.now(UTC)


def _run_from_row(row: dict) -> PlayRun:
    return PlayRun.model_validate(row)


def _manifest_from_row(row: dict) -> PlayRunManifest:
    return PlayRunManifest.model_validate(row)


def _guard_revision(conn, revision_id):
    from application_state.media_deletion import guard_links

    source = conn.execute(
        "SELECT markdown FROM content.work_revision WHERE work_revision_id=%s", (revision_id,)
    ).fetchone()
    if source:
        guard_links(conn, source[0])


def insert_run(conn: psycopg.Connection, run: PlayRun) -> PlayRun:
    _guard_revision(conn, run.playable_work_revision_id)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"""
            INSERT INTO play.run ({_RUN_COLUMNS})
            VALUES (
                %(run_id)s, %(campaign_id)s, %(world_id)s, %(playable_work_object_id)s,
                %(playable_revision_n)s, %(playable_work_revision_id)s,
                %(playable_content_sha256)s, %(run_revision)s, %(progress)s,
                %(rebased_from_run_revision)s, %(created_at)s, %(updated_at)s,
                %(lifecycle_status)s
            )
            RETURNING {_RUN_COLUMNS}
            """,
            {**run.model_dump(), "progress": Jsonb(run.progress)},
        )
        row = cur.fetchone()
    if row is None:
        raise ApplicationStateIntegrityError("play.run insert did not persist")
    return _run_from_row(row)


def get_run(conn: psycopg.Connection, run_id: UUID) -> PlayRun | None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"SELECT {_RUN_COLUMNS} FROM play.run WHERE run_id = %s",
            (run_id,),
        )
        row = cur.fetchone()
    return None if row is None else _run_from_row(row)


def lock_run(
    conn: psycopg.Connection, run_id: UUID, *, allow_trashed: bool = False
) -> PlayRun | None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"""
            SELECT {_RUN_COLUMNS}
            FROM play.run
            WHERE run_id = %s
            FOR UPDATE
            """,
            (run_id,),
        )
        row = cur.fetchone()
    if row is None:
        return None
    run = _run_from_row(row)
    if not allow_trashed and run.lifecycle_status != "active":
        raise ApplicationStateConflictError("Play session is in Trash")
    return run


def guest_example(conn: psycopg.Connection, world_id: str, title: str) -> tuple[UUID, int] | None:
    """An existing session or ambiguous title suppresses the optional example."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """SELECT work_object_id, object_revision FROM content.work_object
               WHERE world_id = %s AND campaign_id IS NULL AND kind = 'plan'
                 AND status = 'active' AND current_revision_id IS NOT NULL AND title = %s
                 AND NOT EXISTS (
                     SELECT 1 FROM play.run
                     WHERE world_id = %s AND campaign_id IS NULL AND lifecycle_status = 'active'
                 )
               LIMIT 2""",
            (world_id, title, world_id),
        )
        rows = cur.fetchall()
    if len(rows) != 1:
        return None
    return rows[0]["work_object_id"], rows[0]["object_revision"]


def list_runs(
    conn: psycopg.Connection,
    *,
    campaign_id: str | None = None,
    world_id: str | None = None,
    owner: str = "campaign",
    playable_work_object_id: UUID | None = None,
    latest_only: bool = False,
    before: tuple[datetime, UUID] | None = None,
    limit: int | None = None,
) -> list[PlayRun]:
    if owner not in {"campaign", "world"}:
        raise ValueError("owner must be campaign or world")
    if owner == "world" and (world_id is None or not world_id.strip()):
        raise ValueError("world_id is required for World PlayRun listing")
    clauses: list[str] = (
        ["campaign_id IS NOT NULL", "world_id IS NULL"]
        if owner == "campaign"
        else ["world_id IS NOT NULL"]
    )
    params: list[object] = []
    if owner == "campaign" and campaign_id is not None:
        clauses.append("campaign_id = %s")
        params.append(campaign_id)
    if owner == "world":
        clauses.append("world_id = %s")
        params.append(world_id)
    if playable_work_object_id is not None:
        clauses.append("playable_work_object_id = %s")
        params.append(playable_work_object_id)
    clauses.append("lifecycle_status = 'active'")
    if before is not None:
        clauses.append("(created_at < %s OR (created_at = %s AND run_id > %s))")
        params.extend((before[0], before[0], before[1]))
    where = "WHERE " + " AND ".join(clauses)
    order = "updated_at DESC, run_id ASC LIMIT 1" if latest_only else "created_at DESC, run_id ASC"
    if limit is not None:
        order += " LIMIT %s"
        params.append(limit)
    sql = f"""
        SELECT {_RUN_COLUMNS}
        FROM play.run
        {where}
        ORDER BY {order}
    """
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(sql, params)
        rows = cur.fetchall()
    return [_run_from_row(row) for row in rows]


def insert_manifest(conn: psycopg.Connection, manifest: PlayRunManifest) -> PlayRunManifest:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"""
            INSERT INTO play.run_manifest ({_MANIFEST_COLUMNS})
            VALUES (
                %(run_id)s, %(playable_work_object_id)s, %(playable_revision_n)s,
                %(playable_work_revision_id)s, %(playable_content_sha256)s,
                %(manifest)s, %(sealed_at)s
            )
            RETURNING {_MANIFEST_COLUMNS}
            """,
            {**manifest.model_dump(), "manifest": Jsonb(manifest.manifest)},
        )
        row = cur.fetchone()
    if row is None:
        raise ApplicationStateIntegrityError("play.run_manifest insert did not persist")
    return _manifest_from_row(row)


def ended_run_ids(conn: psycopg.Connection, run_ids: list[UUID]) -> set[UUID]:
    """Read only the latest review status for each scoped chooser candidate."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            SELECT candidate.run_id FROM unnest(%s::uuid[]) AS candidate(run_id)
            WHERE (
                SELECT payload->>'status' FROM play.session_review_revision AS review
                WHERE review.run_id = candidate.run_id
                ORDER BY revision_n DESC LIMIT 1
            ) = 'ended'
            """,
            (run_ids,),
        )
        return {row["run_id"] for row in cur}


def list_manifests(conn: psycopg.Connection, run_ids: list[UUID]) -> dict[UUID, PlayRunManifest]:
    if not run_ids:
        return {}
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"SELECT {_MANIFEST_COLUMNS} FROM play.run_manifest WHERE run_id = ANY(%s)",
            (run_ids,),
        )
        return {row["run_id"]: _manifest_from_row(row) for row in cur}


def get_manifest(conn: psycopg.Connection, run_id: UUID) -> PlayRunManifest | None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"SELECT {_MANIFEST_COLUMNS} FROM play.run_manifest WHERE run_id = %s",
            (run_id,),
        )
        row = cur.fetchone()
    return None if row is None else _manifest_from_row(row)


def replace_manifest(conn: psycopg.Connection, manifest: PlayRunManifest) -> PlayRunManifest:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"""
            UPDATE play.run_manifest
            SET playable_work_object_id = %(playable_work_object_id)s,
                playable_revision_n = %(playable_revision_n)s,
                playable_work_revision_id = %(playable_work_revision_id)s,
                playable_content_sha256 = %(playable_content_sha256)s,
                manifest = %(manifest)s,
                sealed_at = %(sealed_at)s
            WHERE run_id = %(run_id)s
            RETURNING {_MANIFEST_COLUMNS}
            """,
            {**manifest.model_dump(), "manifest": Jsonb(manifest.manifest)},
        )
        row = cur.fetchone()
    if row is None:
        raise ApplicationStateIntegrityError("play.run_manifest replace did not persist")
    return _manifest_from_row(row)


def cas_replace_progress(
    conn: psycopg.Connection,
    *,
    run_id: UUID,
    expected_run_revision: int,
    progress: dict,
    updated_at: datetime,
) -> PlayRun | None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"""
            UPDATE play.run
            SET progress = %(progress)s,
                run_revision = run_revision + 1,
                updated_at = %(updated_at)s,
                rebased_from_run_revision = NULL
            WHERE run_id = %(run_id)s
              AND run_revision = %(expected_run_revision)s
            RETURNING {_RUN_COLUMNS}
            """,
            {
                "run_id": run_id,
                "expected_run_revision": expected_run_revision,
                "progress": Jsonb(progress),
                "updated_at": updated_at,
            },
        )
        row = cur.fetchone()
    return None if row is None else _run_from_row(row)


def _active_run_from_row(row: dict) -> PlayActiveRun:
    return PlayActiveRun.model_validate(row)


def get_active_run(conn: psycopg.Connection, *, scope_key: str = LOCAL_ACTIVE_RUN_SCOPE) -> PlayActiveRun | None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"""
            SELECT {_ACTIVE_RUN_COLUMNS}
            FROM play.active_run
            WHERE scope_key = %s
            """,
            (scope_key,),
        )
        row = cur.fetchone()
    return None if row is None else _active_run_from_row(row)


def lock_active_run(conn: psycopg.Connection, *, scope_key: str = LOCAL_ACTIVE_RUN_SCOPE) -> PlayActiveRun | None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"""
            SELECT {_ACTIVE_RUN_COLUMNS}
            FROM play.active_run
            WHERE scope_key = %s
            FOR UPDATE
            """,
            (scope_key,),
        )
        row = cur.fetchone()
    return None if row is None else _active_run_from_row(row)


def upsert_active_run(
    conn: psycopg.Connection,
    *,
    run_id: UUID,
    selected_at: datetime,
    scope_key: str = LOCAL_ACTIVE_RUN_SCOPE,
) -> PlayActiveRun:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"""
            INSERT INTO play.active_run (scope_key, run_id, selected_at)
            VALUES (%(scope_key)s, %(run_id)s, %(selected_at)s)
            ON CONFLICT (scope_key) DO UPDATE SET
                run_id = EXCLUDED.run_id,
                selected_at = EXCLUDED.selected_at
            RETURNING {_ACTIVE_RUN_COLUMNS}
            """,
            {
                "scope_key": scope_key,
                "run_id": run_id,
                "selected_at": selected_at,
            },
        )
        row = cur.fetchone()
    if row is None:
        raise ApplicationStateIntegrityError("play.active_run upsert did not persist")
    return _active_run_from_row(row)


def delete_active_run(conn: psycopg.Connection) -> None:
    conn.execute(
        "DELETE FROM play.active_run WHERE scope_key = %s",
        (LOCAL_ACTIVE_RUN_SCOPE,),
    )


def update_run_binding(
    conn: psycopg.Connection,
    *,
    run_id: UUID,
    expected_run_revision: int,
    playable_revision_n: int,
    playable_work_revision_id: UUID,
    playable_content_sha256: str,
    rebased_from_run_revision: int,
    updated_at: datetime,
) -> PlayRun | None:
    _guard_revision(conn, playable_work_revision_id)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"""
            UPDATE play.run
            SET playable_revision_n = %(playable_revision_n)s,
                playable_work_revision_id = %(playable_work_revision_id)s,
                playable_content_sha256 = %(playable_content_sha256)s,
                run_revision = run_revision + 1,
                rebased_from_run_revision = %(rebased_from_run_revision)s,
                updated_at = %(updated_at)s
            WHERE run_id = %(run_id)s
              AND run_revision = %(expected_run_revision)s
            RETURNING {_RUN_COLUMNS}
            """,
            {
                "run_id": run_id,
                "expected_run_revision": expected_run_revision,
                "playable_revision_n": playable_revision_n,
                "playable_work_revision_id": playable_work_revision_id,
                "playable_content_sha256": playable_content_sha256,
                "rebased_from_run_revision": rebased_from_run_revision,
                "updated_at": updated_at,
            },
        )
        row = cur.fetchone()
    return None if row is None else _run_from_row(row)
