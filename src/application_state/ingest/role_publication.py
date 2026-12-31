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
        pins, owners, batches, recaps = _snapshot(cur, world, native_world, version, include_recaps=True)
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
        return project(edges, assignments, recaps=recaps)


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
            cur.execute(
                """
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
            """,
                (world, run, version),
            )
        except LockNotAvailable as exc:
            raise ApplicationStateConflictError(
                "Cited document is being edited"
            ) from exc
        snapshot = _snapshot(cur, world, native_world, version, document=document)
        _lock_sources(
            cur,
            world,
            {
                d
                for _, _, m, _ in snapshot[2] or ()
                for c in m["claims"].values()
                for d in c["pins"]
            },
        )
        snapshot = _snapshot(cur, world, native_world, version, document=document)
        if not snapshot[2] or _gaps(world, *snapshot):
            raise ApplicationStateConflictError(
                "Prior publication needs evidence review"
            )


def finish_repair(
    conn, *, world, native_world, version, document, work_id, identity, seal_key
):
    """Trusted worker only. Install all recovered batches in one transaction."""
    from psycopg.types.json import Jsonb

    with conn.transaction(), conn.cursor(row_factory=tuple_row) as cur:
        lock_binding(cur, (world, native_world, version))
        scope = [world, native_world, version, document]
        sealed = cur.execute(
            """
            SELECT receipt->'repair_complete' FROM ingest.document_publication_assessment
            WHERE work_id=%s AND request_sha256=%s
        """,
            (work_id, seal_key),
        ).fetchone()
        if (
            not sealed
            or not sealed[0]
            or sealed[0]["scope"] != scope
            or sealed[0]["identity"] != identity
        ):
            raise ValueError("Missing completed repair")
        retained, retired, additions = (
            sealed[0][k] for k in ("retained", "retired", "additions")
        )
        existing = cur.execute(
            """
            SELECT receipt->'corpus_repair_snapshot_v1'
            FROM ingest.document_publication_assessment
            WHERE work_id=%s AND request_sha256=%s
        """,
            (work_id, identity),
        ).fetchone()
        if existing:
            if not existing[0] or existing[0]["scope"] != [
                world,
                native_world,
                version,
                document,
            ]:
                raise ValueError("Repair receipt scope mismatch")
            return
        pins, owners, batches = _snapshot(
            cur, world, native_world, version, document, work_id
        )
        if (
            not batches
            or not retired
            or {gap.claim for gap in _gaps(world, pins, owners, batches)}
            != set(retired)
        ):
            raise ValueError("Stale repair gaps")
        kept = {}
        merged = []
        campaigns = {campaign for _, campaign, _, _ in batches}
        (campaign,) = campaigns
        for _, _, manifest, objects in batches:
            live = {
                r["client_op_id"]: r["durable_object_id"]
                for r in objects
                if r["client_op_id"] in manifest["claims"]
                and r["durable_object_id"] not in retired
            }
            kept.update(live)
            if live:
                roles = [r for r in manifest["roles"] if r["claim"] in live]
                keys = set(live) | {r["locator"] for r in roles}
                filtered = dict(
                    manifest,
                    roles=roles,
                    claims={k: manifest["claims"][k] for k in live},
                )
                merged.append(
                    [filtered, [r for r in objects if r["client_op_id"] in keys]]
                )
        if kept != retained:
            raise ValueError("Unexpected repair survivors")
        merged.extend(additions)
        docs = {d for m, _ in merged for c in m["claims"].values() for d in c["pins"]}
        docs.update(
            d for _, _, m, _ in batches for c in m["claims"].values() for d in c["pins"]
        )
        _lock_sources(cur, world, docs)
        pins, owners, current = _snapshot(
            cur, world, native_world, version, document, work_id
        )
        if not current or {g.claim for g in _gaps(world, pins, owners, current)} != set(
            retired
        ):
            raise ValueError("Stale repair publication")
        seen = set()
        durable = set(retired)
        for manifest, objects in merged:
            ids, gaps = _receipt(
                world,
                document,
                None if campaign == world else campaign,
                manifest,
                objects,
                pins,
                owners,
            )
            if gaps or seen.intersection(ids) or durable.intersection(ids.values()):
                raise ValueError("Invalid repair snapshot")
            seen.update(ids)
            durable.update(ids.values())
        (seq,) = cur.execute(
            """
            SELECT count(*) FROM ingest.document_publication_assessment
            WHERE work_id=%s AND receipt#>'{corpus_repair_snapshot_v1,scope}'=%s
        """,
            (work_id, Jsonb(scope)),
        ).fetchone()
        receipt = dict(scope=scope, sequence=seq + 1, batches=merged)
        cur.execute(
            """
            INSERT INTO ingest.document_publication_assessment(work_id,request_sha256,receipt)
            VALUES (%s,%s,%s)
        """,
            (work_id, identity, Jsonb({"corpus_repair_snapshot_v1": receipt})),
        )


def _lock_sources(cur, world, docs):
    try:
        cur.execute(
            """
            SELECT w.work_object_id FROM content.work_object w
            JOIN content.page_metadata m USING(work_object_id)
            WHERE w.world_id=%s AND w.work_object_id=ANY(%s::uuid[])
            ORDER BY w.work_object_id FOR SHARE OF w,m NOWAIT
        """,
            (world, sorted(docs)),
        )
    except LockNotAvailable as exc:
        raise ApplicationStateConflictError("Cited document is being edited") from exc


def _snapshot(cur, world, native_world, version, document=None, work_id=None, *, include_recaps=False):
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
                    jsonb_object_agg(input.source_id::text,p.campaign_id) AS owners,
                    jsonb_object_agg(input.source_id::text,
                        jsonb_build_array(m.recap_campaign_id,m.recap_session))
                        FILTER (WHERE m.document_class='recap') AS recaps
                FROM readable input
                JOIN content.work_object p ON p.work_object_id=input.source_id
                JOIN content.page_metadata m ON m.work_object_id=p.work_object_id
                WHERE input.world_id=%s
            ), original AS (
                SELECT work.source_id::text,work.campaign_id,c.work_id,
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
                  AND (%s::bigint IS NULL OR c.work_id=%s)
            ), latest AS (
                SELECT DISTINCT ON (o.work_id) o.work_id,o.source_id,o.campaign_id,
                    a.receipt#>'{{corpus_repair_snapshot_v1,batches}}' AS replacements
                FROM (SELECT DISTINCT work_id,source_id,campaign_id FROM original) o
                JOIN ingest.document_publication_assessment a ON a.work_id=o.work_id
                WHERE a.receipt#>'{{corpus_repair_snapshot_v1,scope}}' =
                    jsonb_build_array(%s::text,%s::text,%s::bigint,o.source_id)
                ORDER BY o.work_id,(a.receipt#>>'{{corpus_repair_snapshot_v1,sequence}}')::bigint DESC
            ), batches AS (
                SELECT source_id,campaign_id,manifest,receipts FROM original o
                WHERE NOT EXISTS (SELECT 1 FROM latest l WHERE l.work_id=o.work_id)
                UNION ALL
                SELECT source_id,campaign_id,b.value->0,b.value->1 FROM latest
                CROSS JOIN LATERAL jsonb_array_elements(replacements) b
            )
            SELECT pages,owners,(SELECT jsonb_agg(jsonb_build_array(source_id,campaign_id,manifest,receipts))
                FROM batches),recaps FROM pins
        """,
        (
            world,
            world,
            world,
            world,
            document,
            document,
            version,
            native_world,
            work_id,
            work_id,
            world,
            native_world,
            version,
        ),
    )
    row = cur.fetchone()
    return row if include_recaps else row[:3]


def reviewed_events(conn, world, native_world, version, admitted):
    """Intersect an authorized Core catalogue with one read-only App snapshot.

    Do not take the writer lock or load mentions into the navigation index.
    Review anchors and internal endpoint metadata never leave this function.
    """
    from graph_memory.extraction.corpus_reader.event_groups import event_groups
    from .role_decisions import _decision, resolve

    binding = (world, native_world, version)
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(
            """SELECT 1 FROM workspace.world_native_binding
               WHERE world_id=%s AND native_world_id=%s AND binding_version=%s
                 AND status='active'""",
            binding,
        )
        if cur.fetchone() is None:
            return []
        pins, owners, batches = _snapshot(cur, *binding)
        edges = tuple(
            e
            for doc, campaign, manifest, receipts in batches or ()
            if campaign and campaign != world
            for e in endpoints(world, doc, campaign, manifest, receipts, pins, owners)
            if e.occurrence.key.role in ("actor", "target")
        )
        if not edges:
            return []
        cur.execute(
            """SELECT identifier,payload FROM ingest.role_decision
               WHERE world_id=%s AND native_world_id=%s AND binding_version=%s""",
            binding,
        )
        history = tuple(_decision(i, body) for i, body in cur)
    if any(d.occurrence.world != world for d in history):
        raise ValueError("Foreign stored decision")
    assignments = resolve(tuple(reviewable(edges)), history)
    return event_groups(project(edges, assignments), admitted)
