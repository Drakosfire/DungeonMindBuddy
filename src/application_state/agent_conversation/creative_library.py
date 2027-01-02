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
    can_undo: bool


def entries(conn, scope: Scope, authorize: Authorize) -> tuple[Entry, ...]:
    """Return live heads newest first. Never expose transcript or hidden counts."""
    scope = Scope.model_validate(scope)
    rows = conn.execute(
        """
        SELECT r.adoption_id, r.turn_id, a.completed_at,
               COALESCE((r.gm_edits->-1->>'at')::timestamptz, t.completed_at),
               r.gm_edits->-1->'decision'->>'edit_id', r.gm_edits->-1->>'back' IS NOT NULL
        FROM agent.creative_revision r
        JOIN agent.creative_origin o USING (turn_id, world_id)
        JOIN agent.turn t USING (turn_id, world_id)
        JOIN agent.turn a ON a.turn_id=r.adoption_id AND a.world_id=r.world_id
        WHERE r.world_id=%s AND o.scope_sha256=%s AND NOT r.superseded
          AND r.payload->'choice' <> 'null'::jsonb
        ORDER BY 4 DESC, r.adoption_id
        """,
        (scope.world, digest(scope)),
    ).fetchall()
    visible = []
    versions = {}
    for adoption, head, adopted_at, revised_at, edit, undo in rows:
        decision = current(conn, scope, adoption, authorize)
        if (
            decision is None
            or decision.sources[-1].turn != head
            or (str(decision.edit_id) if decision.edit_id else None) != edit
        ):
            continue
        versions[head] = edit or ""
        visible.append(
            Entry(
                adoption_id=adoption,
                revision_sha256=digest(decision),
                adopted_at=adopted_at,
                revised_at=revised_at,
                origins=tuple(
                    Origin(
                        conversation=s.conversation, turn=s.turn, sequence=s.sequence
                    )
                    for s in decision.sources
                ),
                choice=decision.choice,
                can_undo=undo,
            )
        )
    if not visible:
        return ()
    # A later authorization may race withdrawal or trash of an earlier row.
    # Take a single final snapshot of all head and source lifetimes.
    active = dict(
        conn.execute(
            """
        SELECT t.turn_id, CASE WHEN r.turn_id IS NOT NULL THEN
                COALESCE(r.gm_edits->-1->'decision'->>'edit_id','') END
        FROM agent.turn t JOIN agent.conversation c USING (conversation_id, world_id)
        LEFT JOIN agent.creative_revision r ON r.turn_id=t.turn_id
          AND r.world_id=t.world_id AND NOT r.superseded
        WHERE t.world_id=%s AND t.turn_id=ANY(%s) AND t.status='completed'
          AND c.status IN ('active','archived')
        """,
            (scope.world, [o.turn for item in visible for o in item.origins]),
        ).fetchall()
    )
    return tuple(
        item
        for item in visible
        if active.get(item.origins[-1].turn) == versions[item.origins[-1].turn]
        and all(o.turn in active for o in item.origins)
    )
