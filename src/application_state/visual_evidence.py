"""Durable, versioned reading of retained media originals."""

from dataclasses import dataclass
from uuid import UUID, uuid4

from psycopg.types.json import Jsonb

from application_state.unit_of_work import unit_of_work


READER_VERSION = "visual-evidence-v1"
_MAX_ATTEMPTS = 3


@dataclass(frozen=True, slots=True)
class VisualReadingWork:
    asset_id: UUID
    owner: str
    content_sha256: str
    lease_id: UUID
    attempt: int


def admit_visual_reading(conn, asset_id: UUID) -> None:
    """Schedule once in the transaction that retains the authorized original."""
    conn.execute(
        """INSERT INTO media.visual_reading(asset_id, reader_version)
           VALUES (%s, %s) ON CONFLICT DO NOTHING""",
        (asset_id, READER_VERSION),
    )


def claim_visual_reading() -> VisualReadingWork | None:
    with unit_of_work() as conn:
        conn.execute(
            """UPDATE media.visual_reading r SET state = 'failed', lease_id = NULL
               FROM media.asset a
               WHERE a.asset_id=r.asset_id AND reader_version = %s AND state = 'running' AND due_at <= clock_timestamp()
                 AND attempts >= %s
                 AND NOT EXISTS (SELECT FROM workspace.purge_operation p
                                 WHERE p.request->>'target_kind'='world'
                                   AND a.owner_id='hosted_world:' || p.world_id)""",
            (READER_VERSION, _MAX_ATTEMPTS),
        )
        row = conn.execute(
            """SELECT a.asset_id, a.owner_id, a.content_sha256, r.attempts
               FROM media.visual_reading AS r
               JOIN media.asset AS a USING (asset_id)
               JOIN media.storage AS s USING (asset_id)
               WHERE r.reader_version = %s AND r.state IN ('pending', 'running')
                 AND r.due_at <= clock_timestamp() AND r.attempts < %s
                 AND s.state IN ('staged', 'ready')
                 AND NOT EXISTS (SELECT FROM workspace.purge_operation p
                                 WHERE p.request->>'target_kind'='world'
                                   AND a.owner_id='hosted_world:' || p.world_id)
               ORDER BY r.due_at, r.asset_id
               LIMIT 1 FOR UPDATE OF r SKIP LOCKED""",
            (READER_VERSION, _MAX_ATTEMPTS),
        ).fetchone()
        if row is None:
            return None
        asset, owner, digest, attempt = row
        lease = uuid4()
        conn.execute(
            """UPDATE media.visual_reading
               SET state = 'running', lease_id = %s, due_at = clock_timestamp() + interval '3 minutes',
                   attempts = attempts + 1
               WHERE asset_id = %s AND reader_version = %s""",
            (lease, asset, READER_VERSION),
        )
        return VisualReadingWork(asset, owner, digest, lease, attempt + 1)


def renew_visual_reading(work: VisualReadingWork) -> bool:
    """Fence paid dispatch and allow the full request deadline from this point."""
    with unit_of_work() as conn:
        result = conn.execute(
            """UPDATE media.visual_reading SET due_at = clock_timestamp() + interval '3 minutes'
               WHERE asset_id = %s AND reader_version = %s AND lease_id = %s AND state = 'running'
                 AND due_at > clock_timestamp()""",
            (work.asset_id, READER_VERSION, work.lease_id),
        )
        return result.rowcount == 1


def settle_visual_reading(work: VisualReadingWork, reading: dict | None, *, retryable: bool = False, diagnostic: dict | None = None) -> bool:
    state = "complete" if reading is not None else "pending" if retryable and work.attempt < _MAX_ATTEMPTS else "failed"
    with unit_of_work() as conn:
        # Lock in deletion order before writing a child referencing this asset.
        if diagnostic is not None and not conn.execute(
            "SELECT 1 FROM media.asset a JOIN media.storage s USING(asset_id) WHERE a.asset_id=%s AND a.owner_id=%s AND a.content_sha256=%s FOR UPDATE OF s",
            (work.asset_id, work.owner, work.content_sha256),
        ).fetchone():
            return False
        result = conn.execute(
            """UPDATE media.visual_reading
               SET state = %s, lease_id = NULL, reading = %s,
                   due_at = clock_timestamp() + interval '1 minute'
               WHERE asset_id = %s AND reader_version = %s AND lease_id = %s AND state = 'running'
                 AND due_at > clock_timestamp()""",
            (state, Jsonb(reading) if reading is not None else None, work.asset_id, READER_VERSION, work.lease_id),
        )
        if result.rowcount != 1:
            return False
        if diagnostic is not None:
            # A separate version per attempt follows the same asset deletion
            # and World purge transaction. Never join it as candidate regions.
            import logging
            try:
                with conn.transaction():
                    conn.execute(
                        """INSERT INTO media.visual_reading(asset_id,reader_version,state,attempts,reading)
                           SELECT a.asset_id,%s,'complete',%s,%s FROM media.asset a
                           WHERE a.asset_id=%s AND a.owner_id=%s AND a.content_sha256=%s""",
                        (_trace_version(work.attempt), work.attempt, Jsonb(diagnostic),
                         work.asset_id, work.owner, work.content_sha256),
                    )
            except Exception:
                logging.getLogger(__name__).warning("Visual diagnostics unavailable")
        return True


def _trace_version(attempt):
    return f"{READER_VERSION}:private-transcript-v1:{attempt}"


def visual_diagnostics(asset_id: UUID, owner: str):
    """Read only the authorized asset, including explicit historical gaps."""
    with unit_of_work() as conn:
        rows = conn.execute(
            """SELECT r.state,r.attempts,t.attempts,t.reading
               FROM media.asset a JOIN media.visual_reading r USING(asset_id)
               LEFT JOIN media.visual_reading t ON t.asset_id=a.asset_id AND t.reader_version=ANY(%s)
               WHERE a.asset_id=%s AND a.owner_id=%s AND r.reader_version=%s
               ORDER BY t.attempts""",
            ([_trace_version(i) for i in range(1, _MAX_ATTEMPTS+1)], asset_id, owner, READER_VERSION)
        ).fetchall()
    if not rows:
        return {"state": "unavailable", "attempts": 0, "records": []}
    state, attempts = rows[0][:2]
    return {"state": state, "attempts": attempts,
            "records": [{"attempt": n, "trace": record} for _, _, n, record in rows if record]}
