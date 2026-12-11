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
    binding_version: int


def read_publication_assessment(work_id: int, request_sha256: str) -> dict | None:
    with unit_of_work(make_conninfo(load_runtime_dsn(), connect_timeout=5)) as conn:
        assert_connection_at_head(conn)
        row = conn.execute(
            """SELECT receipt FROM ingest.document_publication_assessment
               WHERE work_id = %s AND request_sha256 = %s""", (work_id, request_sha256),
        ).fetchone()
    return row[0] if row else None


def save_publication_assessment(work_id: int, request_sha256: str, receipt: dict) -> None:
    with unit_of_work(make_conninfo(load_runtime_dsn(), connect_timeout=5)) as conn:
        assert_connection_at_head(conn)
        conn.execute(
            """INSERT INTO ingest.document_publication_assessment (work_id, request_sha256, receipt)
               VALUES (%s, %s, %s)""", (work_id, request_sha256, Jsonb(receipt)),
        )


def read_publication_candidates(work_id: int, *, binding_version: int | None = None) -> dict[tuple[str, str], PublicationCandidate]:
    with unit_of_work(make_conninfo(load_runtime_dsn(), connect_timeout=5)) as conn, conn.cursor(row_factory=dict_row) as cur:
        assert_connection_at_head(conn)
        rows = cur.execute(
            """SELECT work_id, kind, candidate_id, run_id, label, state, generation, payload, binding_version
               FROM ingest.document_publication_candidate WHERE work_id = %s
                 AND binding_version = COALESCE(%s, (SELECT max(binding_version)
                     FROM ingest.document_publication_candidate WHERE work_id = %s))""",
            (work_id, binding_version, work_id),
        ).fetchall()
    return {(row["kind"], row["candidate_id"]): PublicationCandidate(**row) for row in rows}


def search_unresolved_document_mentions(world_id: str, query: str) -> list[dict[str, str]]:
    """Return source links for current GM-only mentions in the already authorized World."""
    with unit_of_work(make_conninfo(load_runtime_dsn(), connect_timeout=5)) as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute("SET LOCAL statement_timeout = '5s'")
        assert_connection_at_head(conn)
        return cur.execute(
            """SELECT DISTINCT work.source_id::text AS document_id, page.title, candidate.label
               FROM ingest.document_publication_candidate candidate
               JOIN ingest.document_revision_work work USING (work_id)
               JOIN ingest.current_document_ingest_input input
                 ON (input.world_id, input.source_id, input.revision_id, input.context_sha256, input.reader_version)
                  = (work.world_id, work.source_id, work.revision_id, work.context_sha256, work.reader_version)
               JOIN content.work_object page ON page.work_object_id = work.source_id
               JOIN content.page_metadata metadata ON metadata.work_object_id = page.work_object_id
               JOIN workspace.world_native_binding binding ON binding.world_id = work.world_id
                 AND binding.status = 'active' AND binding.binding_version = candidate.binding_version
               WHERE work.world_id = %s AND metadata.visibility_state IN ('internal', 'player_safe')
                 AND candidate.kind = 'node' AND candidate.state = 'deferred'
                 AND candidate.payload->>'reason' IN ('ambiguous_identity', 'explicit_identity_unavailable')
                 AND strpos(lower(candidate.label), lower(%s)) > 0
               ORDER BY candidate.label, page.title, document_id LIMIT 20""",
            (world_id, query),
        ).fetchall()


def save_publication_candidate(candidate: PublicationCandidate) -> PublicationCandidate:
    """Persist the initial decision or replace only its expected unpublished generation."""
    dsn = make_conninfo(load_runtime_dsn(), connect_timeout=5)
    with unit_of_work(dsn) as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute("SET LOCAL statement_timeout = '15s'")
        cur.execute("SET LOCAL lock_timeout = '3s'")
        assert_connection_at_head(conn)
        key = candidate.work_id, candidate.binding_version, candidate.kind, candidate.candidate_id
        if candidate.generation == 0:
            row = cur.execute(
                """INSERT INTO ingest.document_publication_candidate
                    (work_id, binding_version, kind, candidate_id, run_id, label, state, payload)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                   ON CONFLICT (work_id, binding_version, kind, candidate_id) DO NOTHING
                   RETURNING work_id, kind, candidate_id, run_id, label, state, generation, payload, binding_version""",
                (*key, candidate.run_id, candidate.label, candidate.state, Jsonb(candidate.payload)),
            ).fetchone()
        else:
            row = cur.execute(
                """UPDATE ingest.document_publication_candidate
                   SET state = %s, payload = %s, generation = generation + 1
                   WHERE (work_id, binding_version, kind, candidate_id) = (%s, %s, %s, %s)
                     AND run_id = %s AND generation = %s AND state NOT IN ('published', 'rejected')
                   RETURNING work_id, kind, candidate_id, run_id, label, state, generation, payload, binding_version""",
                (candidate.state, Jsonb(candidate.payload), *key, candidate.run_id, candidate.generation),
            ).fetchone()
        if row is None:
            raise ValueError("Automatic publication candidate generation changed")
    return PublicationCandidate(**row)
