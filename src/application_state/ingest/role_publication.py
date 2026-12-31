"""Internal authorized World snapshot from completed corpus publication receipts."""

from dataclasses import dataclass

from psycopg.errors import LockNotAvailable
from psycopg.rows import tuple_row
from application_state.errors import ApplicationStateConflictError
from graph_memory.extraction.corpus_reader.identity import RoleKey, Occurrence
from graph_memory.extraction.corpus_reader.role_graph import (
    Endpoint,
    project,
    reviewable,
)
from .role_decisions import lock_binding, replay
from .document_work import _CURRENT_INPUT
from .processing_operation import PUBLICATION_ORIGINS


def _supported(pin, current):
    if current is None or pin[1] != current[1]:
        return False
    # Offline snapshots without a revision floor require exact pins.
    if len(current) == 2:
        return pin == current
    # Metadata edits advance the object counter without replacing evidence.
    revision = pin[0]
    return (
        isinstance(revision, str)
        and revision.isascii()
        and revision.isdecimal()
        and len(revision) <= 10
        and (current[2] or 1) <= int(revision) <= int(current[0])
    )


@dataclass(frozen=True, order=True)
class EvidenceGap:
    document: str
    claim: str
    sources: tuple[str, ...]


def _receipt(world, document, campaign, manifest, receipts, pins, owners):
    if manifest["document"] != document or (
        campaign is not None and manifest["campaign"] != campaign
    ):
        raise ValueError("Wrong publication scope")
    objects = {r["client_op_id"]: r["durable_object_id"] for r in receipts}
    roles = manifest["roles"]
    claims = manifest["claims"]
    if (
        len(objects) != len(receipts)
        or any(r.get("claim") not in claims for r in roles)
        or len(set(objects.values())) != len(objects)
        or set(objects) != set(claims) | {r["locator"] for r in roles}
        or len(objects) != len(claims) + len(roles)
    ):
        raise ValueError("Inconsistent object receipts")
    gaps = {}
    for locator, c in claims.items():
        if document not in c["pins"]:
            raise ValueError("No current source")
        missing = tuple(
            sorted(
                doc
                for doc, pin in c["pins"].items()
                if not _supported(pin, pins.get(doc))
            )
        )
        if missing:
            gaps[locator] = EvidenceGap(document, objects[locator], missing)
            continue
        scopes = {campaign} if campaign else set()
        if owners is not None:
            scopes.update(
                owners[d] for d in c["pins"] if owners[d] not in (None, world)
            )
        if len(scopes) > 1 or manifest["campaign"] != next(iter(scopes), None):
            raise ValueError("Publication scope differs from pinned evidence")
    return objects, gaps


def endpoints(world, document, campaign, manifest, receipts, pins, owners=None):
    objects, gaps = _receipt(
        world, document, campaign, manifest, receipts, pins, owners
    )
    for role in manifest["roles"]:
        if role["claim"] in gaps:
            continue
        c = manifest["claims"][role["claim"]]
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
        pins, owners, batches = _snapshot(cur, world, native_world, version)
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


def evidence_gaps(conn, *, world, native_world, version):
    """Internal whole-World review only. Never grants permission to reprocess."""
    with conn.transaction(), conn.cursor(row_factory=tuple_row) as cur:
        lock_binding(cur, (world, native_world, version))
        pins, owners, batches = _snapshot(cur, world, native_world, version)
        return _gaps(world, pins, owners, batches)


def _gaps(world, pins, owners, batches):
    results = set()
    for doc, campaign, manifest, receipts in batches or ():
        _, gaps = _receipt(
            world,
            doc,
            None if campaign == world else campaign,
            manifest,
            receipts,
            pins,
            owners,
        )
        results.update(gaps.values())
    return tuple(sorted(results))


def require_supported_publication(conn, world, native_world, version, document, run):
    """Caller holds the target and binding. Fence cited pages through commit."""
    with conn.cursor(row_factory=tuple_row) as cur:
        try:
            cur.execute("""
                SELECT w.work_object_id
                FROM content.work_object w
                JOIN content.page_metadata m USING(work_object_id)
                WHERE w.world_id=%s AND w.work_object_id IN (
                    SELECT pin.key::uuid
                    FROM ingest.processing_operation op
                    JOIN ingest.document_publication_candidate c USING(work_id)
                    CROSS JOIN LATERAL jsonb_each(
                        c.payload#>'{assessment,corpus_roles_v1,claims}') claim
                    CROSS JOIN LATERAL jsonb_object_keys(claim.value->'pins') pin(key)
                    WHERE op.operation_id=%s AND c.binding_version=%s
                      AND c.state='published' AND c.kind='source_observation'
                )
                ORDER BY w.work_object_id FOR SHARE OF w,m NOWAIT
            """, (world, run, version))
        except LockNotAvailable as exc:
            raise ApplicationStateConflictError("Cited document is being edited") from exc
        snapshot = _snapshot(cur, world, native_world, version, document=document)
        if not snapshot[2] or _gaps(world, *snapshot):
            raise ApplicationStateConflictError("Prior publication needs evidence review")


def _snapshot(cur, world, native_world, version, document=None):
    cur.execute(
        f"""
            WITH readable AS (
                SELECT world_id,source_id,revision_id,content_sha256,context_sha256,reader_version
                FROM ingest.current_document_ingest_input WHERE world_id=%s
                UNION ALL
                -- Metadata-only revisions cannot authorize new processing. Reconstruct
                -- the last authorized key (0251/0265) for completed receipts only.
                SELECT t.world_id,t.source_id,t.revision_id,t.content_sha256,
                       encode(sha256(convert_to(jsonb_build_array(
                           t.target_sha256,m.ready_object_revision
                       )::text,'UTF8')),'hex'),t.reader_version
                FROM ingest.document_processing_target t
                JOIN content.page_metadata m ON m.work_object_id=t.source_id
                JOIN content.work_object w ON w.work_object_id=t.source_id
                WHERE t.world_id=%s AND m.require_processing_intent
                  AND t.binding_status='active'
                  AND m.ready_object_revision<w.object_revision
                  AND m.ready_object_revision>=coalesce(m.recap_source_revision_floor,1)
                  AND m.ready_context_sha256=t.target_sha256
                  AND NOT EXISTS (
                      SELECT FROM workspace.purge_operation p
                      WHERE p.world_id=t.world_id AND p.request->>'target_kind'='world'
                  )
            ), pins AS (
                SELECT jsonb_object_agg(input.source_id::text,
                    jsonb_build_array(p.object_revision::text,input.content_sha256,
                        -- A legacy page without a cutoff may have reverted to old
                        -- bytes. Require an exact pin if it has divergent history.
                        coalesce(m.recap_source_revision_floor, CASE WHEN EXISTS (
                            SELECT 1 FROM content.work_revision prior
                            WHERE prior.work_object_id=p.work_object_id
                              AND prior.content_sha256<>input.content_sha256
                        ) THEN p.object_revision ELSE 1 END))) AS pages,
                    jsonb_object_agg(input.source_id::text,p.campaign_id) AS owners
                FROM readable input
                JOIN content.work_object p ON p.work_object_id=input.source_id
                JOIN content.page_metadata m ON m.work_object_id=p.work_object_id
                WHERE input.world_id=%s
            ), batches AS (
                SELECT work.source_id::text,work.campaign_id,
                    c.payload->'assessment'->'corpus_roles_v1' AS manifest,
                    c.payload->'result'->'object_results' AS receipts
                FROM ingest.document_revision_work work
                JOIN readable input ON {_CURRENT_INPUT}
                LEFT JOIN ({PUBLICATION_ORIGINS}) origin ON origin.work_id=work.work_id
                JOIN ingest.document_publication_candidate c
                  ON c.work_id=coalesce(origin.publication_work_id,work.work_id)
                WHERE work.world_id=%s AND work.completed_at IS NOT NULL
                  AND (%s::uuid IS NULL OR work.source_id=%s)
                  AND c.binding_version=%s AND c.state='published'
                  AND c.kind='source_observation'
                  AND c.payload->'binding'->>'native_world_id'=%s
                  AND c.payload->'assessment' ? 'corpus_roles_v1'
            )
            SELECT pages,owners,(SELECT jsonb_agg(jsonb_build_array(source_id,campaign_id,manifest,receipts))
                FROM batches) FROM pins
        """,
        (world, world, world, world, document, document, version, native_world),
    )
    return cur.fetchone()
