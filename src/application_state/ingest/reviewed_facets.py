"""Type evidence from a trusted import. Never create or extend a decision."""

from hashlib import sha256
from psycopg.rows import tuple_row

KEY = sha256(b"buddy-reviewed-occurrence-facets-v1").hexdigest()
KINDS = frozenset({"character", "place", "collective", "creature"})


def current_types(conn, binding, graph):
    """Caller holds the current journal snapshot and checks native visibility."""
    world, native, version = binding
    with conn.cursor(row_factory=tuple_row) as cursor:
        cursor.execute(
            """
            SELECT w.source_id::text, a.work_id, a.receipt,
                   c.payload->'result'->'object_results'
            FROM ingest.document_publication_assessment a
            JOIN ingest.document_revision_work w USING(work_id)
            JOIN ingest.document_publication_candidate c USING(work_id)
            WHERE a.request_sha256=%s AND w.world_id=%s AND w.completed_at IS NOT NULL
              AND c.binding_version=%s AND c.state='published'
              AND c.kind='source_observation'
              AND c.payload->'binding'->>'native_world_id'=%s
              AND c.payload->'assessment' ? 'corpus_roles_v1'
            """,
            (KEY, world, version, native),
        )
        return active_types(binding, graph, cursor)


def active_types(binding, graph, rows):
    result = {}
    for doc, work, receipt, objects in rows:
        if receipt.get("scope") != [*binding, doc, work]:
            continue
        published = {obj["durable_object_id"] for obj in objects}
        for rid, decision, kind in receipt["facets"]:
            if rid not in published or rid not in graph.roles or rid in graph.components:
                continue
            link = graph.roles[rid]
            a = link.assignment
            if (
                kind in KINDS
                and a.occurrence.world == binding[0]
                and a.occurrence.key.document == doc
                and a.identity
                and a.active_decisions == (decision,)
            ):
                if result.setdefault(rid, kind) != kind:
                    raise ValueError("Conflicting occurrence review types")
    return result
