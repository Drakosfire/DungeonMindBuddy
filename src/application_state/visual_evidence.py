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


def settle_visual_reading(work: VisualReadingWork, reading: dict | None, *, retryable: bool = False) -> bool:
    state = "complete" if reading is not None else "pending" if retryable and work.attempt < _MAX_ATTEMPTS else "failed"
    with unit_of_work() as conn:
        result = conn.execute(
            """UPDATE media.visual_reading
               SET state = %s, lease_id = NULL, reading = %s,
                   due_at = clock_timestamp() + interval '1 minute'
               WHERE asset_id = %s AND reader_version = %s AND lease_id = %s AND state = 'running'
                 AND due_at > clock_timestamp()""",
            (state, Jsonb(reading) if reading is not None else None, work.asset_id, READER_VERSION, work.lease_id),
        )
        return result.rowcount == 1
