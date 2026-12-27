"""Resolve numbered alternatives from the admitted history of one Send."""
from uuid import UUID

from psycopg.rows import tuple_row
from pydantic import Field

from application_state.errors import ApplicationStateConflictError as Conflict
from .collaboration import Closed
from .conversation_drafts import DraftAddress, verified_passages
from .repository import get_turn
from .types import Turn


class DraftTarget(Closed):
    """An omitted producing sequence means the latest set, never an older matching number."""
    draft_number: int = Field(strict=True, gt=0, le=2147483647)
    answer_sequence: int | None = Field(strict=True, gt=0, le=2**63 - 1)


def resolve(conn, turn: Turn, admitted: tuple[UUID, ...], target: DraftTarget):
    """Only the host supplies admitted turn IDs. No draft text enters the choice menu."""
    with conn.cursor(row_factory=tuple_row) as cur:
        row = cur.execute("""
            SELECT t.turn_id FROM agent.turn t
            WHERE t.world_id=%s AND t.conversation_id=%s AND t.sequence<%s
              AND t.status='completed' AND t.turn_id=ANY(%s::uuid[])
              AND (%s::bigint IS NULL OR t.sequence=%s)
              AND EXISTS (SELECT FROM agent.conversation_draft_revision d
                          WHERE d.world_id=t.world_id AND d.conversation_id=t.conversation_id
                            AND d.turn_id=t.turn_id)
            ORDER BY t.sequence DESC LIMIT 1
            """, (turn.world_id, turn.conversation_id, turn.sequence, list(admitted),
                  target.answer_sequence, target.answer_sequence)).fetchone()
    if not row:
        raise Conflict("No matching draft answer in this conversation")
    producer = get_turn(conn, turn.world_id, row[0])
    if (not isinstance(producer, Turn) or producer.status != "completed"
            or producer.provenance.primary_work.resolution != "absent"
            or not producer.completion or target.draft_number > len(
                verified_passages(producer.graph_context_execution, producer.completion))):
        raise Conflict("Expected a numbered World chat draft")
    return DraftAddress(world_id=turn.world_id, conversation_id=turn.conversation_id,
                        turn_id=producer.turn_id, draft_number=target.draft_number).read(conn)
