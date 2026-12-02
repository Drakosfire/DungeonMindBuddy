"""Scoped, observational recovery accounting; this module never grants a retry."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from application_state.errors import ApplicationStateIntegrityError
from application_state.unit_of_work import unit_of_work

from .retry import read_automatic_retry_accounting


@dataclass(frozen=True)
class RecoveryEpisode:
    episode_id: UUID
    root_turn_id: UUID
    attempt_limit: int
    created_at: datetime
    deadline: datetime
    attempts: int


def read_build_episode(world_id: str, conversation_id: UUID, turn_id: UUID) -> RecoveryEpisode | None:
    """Read one Build lineage snapshot, or None for legacy/unadopted accounting.

    The caller must authorize its scope before calling. None is not an available
    budget. Neither this snapshot nor a reservation proves an effect is safe.
    """
    from application_state.cli import assert_connection_at_head
    from .service import _ready_dsn

    with unit_of_work(_ready_dsn()) as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        assert_connection_at_head(conn)
        root_id, _ = read_automatic_retry_accounting(
            conn, world_id=world_id, conversation_id=conversation_id, turn_id=turn_id
        )
        row = conn.execute(
            """SELECT e.episode_id, e.format_version, e.original_fingerprint,
                      t.request_fingerprint, e.attempt_limit, e.created_at, e.deadline,
                      count(a.attempt_id), min(a.ordinal), max(a.ordinal),
                      min(a.reserved_at), max(a.reserved_at)
                 FROM agent.recovery_episode e
                 JOIN agent.turn t ON t.turn_id=e.root_turn_id
                      AND t.world_id=e.world_id AND t.conversation_id=e.conversation_id
                 LEFT JOIN agent.recovery_attempt a ON a.episode_id=e.episode_id
                WHERE e.world_id=%s AND e.conversation_id=%s AND e.root_turn_id=%s
                GROUP BY e.episode_id, t.request_fingerprint""",
            (world_id, conversation_id, root_id),
        ).fetchone()
        if row is None:
            return None
        episode_id, version, fingerprint, original, limit, created, deadline, count, first, last, first_at, last_at = row
        if (version != 1 or fingerprint != original or count > limit or deadline <= created
                or (count and (first != 1 or last != count or first_at < created or last_at > deadline))):
            raise ApplicationStateIntegrityError("Recovery accounting is unavailable or inconsistent")
        return RecoveryEpisode(episode_id, root_id, limit, created, deadline, count)
