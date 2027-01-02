"""Private GM plans in App. Caller owns the transaction and live authorization.

Origin pins belong to the acceptance transaction, never to historical backfill.
The host must authorize the active scope and project each allowed pair anew.
A missing, hidden or changed source invalidates the entire current record.
"""

import json
from collections.abc import Callable
from uuid import UUID

from psycopg.types.json import Jsonb

from . import repository
from .creative_decisions import Decision, Revision, Scope, Source, bind_source, revise
from .native_statement_input import digest
from .service import ConversationAdmission
from .types import world_turn_key

Authorize = Callable[[Scope, object], dict | None]


def _pin_origin(conn, admission: ConversationAdmission, scope: Scope, turn_id: UUID):
    """Only a new, still accepted Send may acquire its original GM binding."""
    scope = Scope.model_validate(scope)
    if not isinstance(admission, ConversationAdmission) or (
        admission.world_id,
        admission.actor,
    ) != (scope.world, scope.actor):
        raise ValueError("Wrong GM admission")
    result = conn.execute(
        """
        INSERT INTO agent.creative_origin (turn_id,world_id,conversation_id,scope_sha256)
        SELECT turn_id, world_id, conversation_id, %s FROM agent.turn WHERE turn_id=%s AND world_id=%s
          AND conversation_id=%s AND idempotency_key=%s AND status='accepted' AND xmin=pg_current_xact_id()::xid
        ON CONFLICT DO NOTHING
    """,
        (
            digest(scope),
            turn_id,
            scope.world,
            admission.conversation.conversation_id,
            world_turn_key(scope.world, admission.client_turn_id),
        ),
    )
    if result.rowcount != 1:
        raise ValueError("Missing or already pinned original Send")


def source(conn, scope: Scope, turn_id: UUID, authorize: Authorize) -> Source | None:
    scope = Scope.model_validate(scope)
    if not conn.execute(
        """
        SELECT 1 FROM agent.creative_origin o JOIN agent.turn t USING (turn_id,world_id,conversation_id)
        JOIN agent.conversation c USING (conversation_id,world_id)
        WHERE o.turn_id=%s AND o.world_id=%s AND o.scope_sha256=%s
        AND t.status='completed' AND c.status IN ('active','archived')
    """,
        (turn_id, scope.world, digest(scope)),
    ).fetchone():
        return None
    turn = repository.get_turn(conn, scope.world, turn_id)
    if turn is None or (pair := authorize(scope, turn)) is None:
        return None
    return bind_source(turn, scope=scope, origin_actor=scope.actor, admitted_pair=pair)


def _valid(conn, scope, decision, authorize):
    return all(
        s.scope == scope and source(conn, scope, s.turn, authorize) == s
        for s in decision.sources
    )


def _head(
    conn, scope: Scope, adoption: UUID, authorize: Authorize
) -> Decision | None:
    """Return only a reauthorized live head. Never reconstruct one from history."""
    scope = Scope.model_validate(scope)
    row = conn.execute(
        """
        SELECT COALESCE(r.gm_edits->-1->'decision', r.payload),r.turn_id,r.offer_id FROM agent.creative_revision r
        JOIN agent.creative_origin o USING (turn_id,world_id)
        WHERE r.world_id=%s AND o.scope_sha256=%s AND r.adoption_id=%s AND NOT r.superseded
    """,
        (scope.world, digest(scope), adoption),
    ).fetchone()
    if not row:
        return None
    decision = Decision.model_validate_json(json.dumps(row[0]))
    if (
        decision.choice is None
        or decision.sources[-1].turn != row[1]
        or decision.sources[0].turn != row[2]
        or decision.sources[1].turn != adoption
        or not _valid(conn, scope, decision, authorize)
    ):
        return None
    return decision


def lineage(conn, scope: Scope, adoption: UUID, authorize: Authorize) -> tuple[Decision, ...]:
    """Follow the actual recalled revisions, never re-run lexical matching.

    Only sequence one may receive a recall. Even a later offer may draw on
    that opening through dialogue. Walk iteratively across conversations.
    """
    from .dialogue_projection import prior_base
    from .creative_decisions import writer_reference

    chain = []
    seen = set()
    pin = None
    while adoption not in seen:
        seen.add(adoption)
        decision = _head(conn, scope, adoption, authorize)
        if decision is None:
            return ()
        if pin is not None:
            reference = writer_reference(decision, selected=pin.decision_sha256,
                                         scope=scope, authorized_sources=decision.sources)
            if reference is None or digest(reference) != pin.reference_sha256:
                return ()
        chain.append(decision)
        conversation = decision.sources[0].conversation
        row = conn.execute(
            "SELECT turn_id, status FROM agent.turn WHERE world_id=%s AND conversation_id=%s AND sequence=1",
            (scope.world, conversation),
        ).fetchone()
        if not row:
            return ()
        if row[1] != "completed":
            return tuple(chain)
        opening = repository.get_turn(conn, scope.world, row[0])
        # A later offer can depend on any passage in the opening.
        if opening is None or (decision.sources[0].sequence != 1 and authorize(scope, opening) is None):
            return ()
        _, base, _ = prior_base(opening)
        execution = getattr(base, "graph_context_execution", None)
        pins = {event.creative_recall for event in getattr(execution, "events", ())
                if getattr(event, "creative_recall", None) is not None}
        if not pins:
            return tuple(chain)
        if len(pins) != 1:
            return ()
        pin, = pins
        adoption = pin.adoption_id
    return ()


def active_heads(conn, scope, chains):
    """Check all selected revisions and source lifetimes in one final snapshot."""
    turns = {s.turn for chain in chains for d in chain for s in d.sources}
    active = dict(conn.execute(
        """
        SELECT t.turn_id, COALESCE(r.gm_edits->-1->'decision', r.payload)
        FROM agent.turn t JOIN agent.conversation c USING (conversation_id,world_id)
        LEFT JOIN agent.creative_revision r ON r.turn_id=t.turn_id
          AND r.world_id=t.world_id AND NOT r.superseded
        WHERE t.world_id=%s AND t.turn_id=ANY(%s) AND t.status='completed'
          AND c.status IN ('active','archived')
        """, (scope.world, list(turns)),
    ).fetchall())
    return {
        chain[0].sources[-1].turn for chain in chains if chain and all(
            active.get(d.sources[-1].turn) == d.model_dump(mode="json")
            and all(s.turn in active for s in d.sources) for d in chain
        )
    }


def current(conn, scope: Scope, adoption: UUID, authorize: Authorize) -> Decision | None:
    chain = lineage(conn, scope, adoption, authorize)
    return chain[0] if chain and active_heads(conn, scope, [chain]) else None


def _append(conn, decision):
    if decision.edit_id is not None:
        raise ValueError("A chat turn cannot originate a direct GM edit")
    sources = decision.sources
    conn.execute(
        """
        INSERT INTO agent.creative_revision (turn_id,world_id,offer_id,adoption_id,previous_id,payload)
        VALUES (%s,%s,%s,%s,%s,%s)
    """,
        (
            sources[-1].turn,
            sources[0].scope.world,
            sources[0].turn,
            sources[1].turn,
            sources[-2].turn if len(sources) > 2 else None,
            Jsonb(decision.model_dump(mode="json")),
        ),
    )


def save(conn, scope: Scope, decision: Decision, authorize: Authorize):
    decision = Decision.model_validate(decision)
    if len(decision.sources) != 2 or not _valid(conn, scope, decision, authorize):
        raise ValueError("Invalid creative adoption")
    _append(conn, decision)


def change(
    conn,
    scope: Scope,
    adoption: UUID,
    authorize: Authorize,
    *,
    expected: str,
    turn_id: UUID,
    revision: Revision,
) -> Decision:
    with conn.transaction():
        old = current(conn, scope, adoption, authorize)
        gm = source(conn, scope, turn_id, authorize)
        if old is None or gm is None:
            raise ValueError("Missing creative decision or source")
        updated = revise(old, expected=expected, gm=gm, change=revision)
        result = conn.execute(
            """
            UPDATE agent.creative_revision SET superseded=true
            WHERE turn_id=%s AND NOT superseded AND gm_edits='[]'::jsonb
        """,
            (old.sources[-1].turn,),
        )
        if result.rowcount != 1:
            raise ValueError("Stale creative decision")
        _append(conn, updated)
    return updated
