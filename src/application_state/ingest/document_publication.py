"""Compare-and-swap journal for automatic document publication decisions."""

from dataclasses import dataclass
from typing import Literal

from psycopg.conninfo import make_conninfo
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from application_state.cli import assert_connection_at_head
from application_state.config import load_runtime_dsn
from application_state.unit_of_work import unit_of_work

CandidateKind = Literal["node", "edge", "source_observation"]
CandidateState = Literal["deferred", "rejected", "prepared", "published"]


@dataclass(frozen=True)
class PublicationCandidate:
    work_id: int
    kind: CandidateKind
    candidate_id: str
    run_id: str
    label: str
    state: CandidateState
    generation: int
    payload: dict


def read_publication_candidates(work_id: int) -> dict[tuple[str, str], PublicationCandidate]:
    with unit_of_work(make_conninfo(load_runtime_dsn(), connect_timeout=5)) as conn, conn.cursor(row_factory=dict_row) as cur:
        assert_connection_at_head(conn)
        rows = cur.execute(
            """SELECT work_id, kind, candidate_id, run_id, label, state, generation, payload
               FROM ingest.document_publication_candidate WHERE work_id = %s""",
            (work_id,),
        ).fetchall()
    return {(row["kind"], row["candidate_id"]): PublicationCandidate(**row) for row in rows}


def save_publication_candidate(candidate: PublicationCandidate) -> PublicationCandidate:
    """Persist the initial decision or replace only its expected unpublished generation."""
    dsn = make_conninfo(load_runtime_dsn(), connect_timeout=5)
    with unit_of_work(dsn) as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute("SET LOCAL statement_timeout = '15s'")
        cur.execute("SET LOCAL lock_timeout = '3s'")
        assert_connection_at_head(conn)
        key = candidate.work_id, candidate.kind, candidate.candidate_id
        if candidate.generation == 0:
            row = cur.execute(
                """INSERT INTO ingest.document_publication_candidate
                    (work_id, kind, candidate_id, run_id, label, state, payload)
                   VALUES (%s, %s, %s, %s, %s, %s, %s)
                   ON CONFLICT (work_id, kind, candidate_id) DO NOTHING
                   RETURNING work_id, kind, candidate_id, run_id, label, state, generation, payload""",
                (*key, candidate.run_id, candidate.label, candidate.state, Jsonb(candidate.payload)),
            ).fetchone()
        else:
            row = cur.execute(
                """UPDATE ingest.document_publication_candidate
                   SET state = %s, payload = %s, generation = generation + 1
                   WHERE (work_id, kind, candidate_id) = (%s, %s, %s)
                     AND run_id = %s AND generation = %s AND state NOT IN ('published', 'rejected')
                   RETURNING work_id, kind, candidate_id, run_id, label, state, generation, payload""",
                (candidate.state, Jsonb(candidate.payload), *key, candidate.run_id, candidate.generation),
            ).fetchone()
        if row is None:
            raise ValueError("Automatic publication candidate generation changed")
    return PublicationCandidate(**row)
