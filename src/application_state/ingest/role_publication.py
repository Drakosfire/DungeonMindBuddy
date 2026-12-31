"""Internal authorized World snapshot from completed corpus publication receipts."""

from psycopg.rows import tuple_row
from graph_memory.extraction.corpus_reader.identity import RoleKey, Occurrence
from graph_memory.extraction.corpus_reader.role_graph import (
    Endpoint,
    project,
    reviewable,
)
from .role_decisions import lock_binding, replay
from .document_work import _CURRENT_INPUT


def endpoints(world, document, campaign, manifest, receipts, pins, owners=None):
    if manifest["document"] != document or (
        campaign is not None and manifest["campaign"] != campaign
    ):
        raise ValueError("Wrong publication scope")
    objects = {r["client_op_id"]: r["durable_object_id"] for r in receipts}
    roles = manifest["roles"]
    claims = manifest["claims"]
    if (
        len(objects) != len(receipts)
        or len(set(objects.values())) != len(objects)
        or set(objects) != set(claims) | {r["locator"] for r in roles}
        or len(objects) != len(claims) + len(roles)
    ):
        raise ValueError("Inconsistent object receipts")
    for role in roles:
        c = claims[role["claim"]]
        if document not in c["pins"]:
            raise ValueError("No current source")
        if any(pins.get(doc) != pin for doc, pin in c["pins"].items()):
            continue
        scopes = {campaign} if campaign else set()
        if owners is not None:
            scopes.update(
                owners[d] for d in c["pins"] if owners[d] not in (None, world)
            )
        if len(scopes) > 1 or manifest["campaign"] != next(iter(scopes), None):
            raise ValueError("Publication scope differs from pinned evidence")
        key = RoleKey(document, c["local"], role["role"], role["index"])
        o = Occurrence(
            key, world, manifest["campaign"], c["fingerprint"], role["surface"]
        )
        yield Endpoint(
            objects[role["claim"]],
            objects[role["locator"]],
            o,
            tuple(c["evidence"]),
            c.get("text", ""),
        )


def current_graph(conn, *, world, native_world, version, additions=()):
    """Trusted whole-World operation. Read saved pins and receipts in one SQL snapshot.

    A receipt proves publication, not ongoing Core visibility. Do not expose
    these indexes to clients or use them to authorize a graph operation.
    """
    with conn.transaction(), conn.cursor(row_factory=tuple_row) as cur:
        lock_binding(cur, (world, native_world, version))
        cur.execute(
            f"""
            WITH pins AS (
                SELECT jsonb_object_agg(input.source_id::text,
                    jsonb_build_array(p.object_revision::text,input.content_sha256)) AS pages,
                    jsonb_object_agg(input.source_id::text,p.campaign_id) AS owners
                FROM ingest.current_document_ingest_input input
                JOIN content.work_object p ON p.work_object_id=input.source_id
                WHERE input.world_id=%s
            ), batches AS (
                SELECT work.source_id::text,work.campaign_id,
                    c.payload->'assessment'->'corpus_roles_v1' AS manifest,
                    c.payload->'result'->'object_results' AS receipts
                FROM ingest.document_revision_work work
                JOIN ingest.current_document_ingest_input input ON {_CURRENT_INPUT}
                JOIN ingest.document_publication_candidate c ON c.work_id=work.work_id
                WHERE work.world_id=%s AND work.completed_at IS NOT NULL
                  AND c.binding_version=%s AND c.state='published'
                  AND c.kind='source_observation'
                  AND c.payload->'binding'->>'native_world_id'=%s
                  AND c.payload->'assessment' ? 'corpus_roles_v1'
            )
            SELECT pages,owners,(SELECT jsonb_agg(jsonb_build_array(source_id,campaign_id,manifest,receipts))
                FROM batches) FROM pins
        """,
            (world, world, version, native_world),
        )
        pins, owners, batches = cur.fetchone()
        edges = tuple(
            e
            for doc, campaign, manifest, receipts in batches or []
            for e in endpoints(
                world,
                doc,
                None if campaign == world else campaign,
                manifest,
                receipts,
                pins,
                owners,
            )
        )
        assignments = replay(
            conn,
            world=world,
            native_world=native_world,
            version=version,
            current=reviewable(edges),
            endpoints=edges,
            additions=additions,
        )
        return project(edges, assignments)
