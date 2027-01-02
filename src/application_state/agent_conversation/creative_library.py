"""Private inspection of current GM prep, independent of topic matching.

The caller supplies the authenticated scope and live source authorization.
Times are when Buddy recorded a choice, never when an event happened in play.
"""

from datetime import datetime
from uuid import UUID

from .creative_decisions import Choice, Exclusion, Hash, Scope
from .creative_store import Authorize, current
from .native_statement_input import Strict, digest


class Origin(Strict):
    conversation: UUID
    turn: UUID
    sequence: int


class Entry(Strict):
    adoption_id: UUID
    revision_sha256: Hash
    adopted_at: datetime
    revised_at: datetime
    origins: tuple[Origin, ...]
    choice: Choice | Exclusion


def entries(conn, scope: Scope, authorize: Authorize) -> tuple[Entry, ...]:
    """Return live heads newest first. Never expose transcript or hidden counts."""
    scope = Scope.model_validate(scope)
    rows = conn.execute(
        """
        SELECT r.adoption_id, r.turn_id, a.completed_at, t.completed_at
        FROM agent.creative_revision r
        JOIN agent.creative_origin o USING (turn_id, world_id)
        JOIN agent.turn t USING (turn_id, world_id)
        JOIN agent.turn a ON a.turn_id=r.adoption_id AND a.world_id=r.world_id
        WHERE r.world_id=%s AND o.scope_sha256=%s AND NOT r.superseded
          AND r.payload->'choice' <> 'null'::jsonb
        ORDER BY t.completed_at DESC, r.adoption_id
        """,
        (scope.world, digest(scope)),
    ).fetchall()
    visible = []
    for adoption, head, adopted_at, revised_at in rows:
        decision = current(conn, scope, adoption, authorize)
        if decision is None or decision.sources[-1].turn != head:
            continue
        visible.append(
            Entry(
                adoption_id=adoption,
                revision_sha256=digest(decision),
                adopted_at=adopted_at,
                revised_at=revised_at,
                origins=tuple(
                    Origin(conversation=s.conversation, turn=s.turn, sequence=s.sequence)
                    for s in decision.sources
                ),
                choice=decision.choice,
            )
        )
    return tuple(visible)
