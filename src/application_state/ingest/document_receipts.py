"""Read committed document, operation, attempt and publication evidence without taking a worker lease."""
from hashlib import sha256
import re

from psycopg.rows import dict_row

from application_state.content.pages import page_read_snapshot
from .processing_operation import PUBLICATION_ORIGINS


def document(world, document_id):
    with page_read_snapshot() as conn, conn.cursor(row_factory=dict_row) as cur:
        return cur.execute("""
            SELECT p.object_revision AS revision, r.content_sha256, p.campaign_id AS page_campaign, m.document_class AS classification,
                   COALESCE(m.recap_campaign_id,p.campaign_id) AS campaign_id, m.recap_session AS session,
                   m.require_processing_intent AS enrolled,
                   EXISTS (SELECT FROM ingest.current_document_ingest_input i
                      WHERE i.source_id=p.work_object_id AND i.world_id=p.world_id) AS ready_input, target.source_id IS NOT NULL AS eligible_input,
                   m.visibility_state AS visibility, m.recap_source_revision_floor AS support_floor
            FROM content.work_object p JOIN content.page_metadata m USING(work_object_id)
            LEFT JOIN content.work_revision r ON r.work_revision_id=p.current_revision_id
                AND r.world_id=p.world_id AND r.work_object_id=p.work_object_id
            LEFT JOIN ingest.document_processing_target target
                ON target.world_id=p.world_id AND target.source_id=p.work_object_id
            WHERE p.world_id=%s AND p.work_object_id=%s AND p.kind='worldbuilding_source'
                AND p.status='active' AND m.visibility_state IN ('internal','player_safe')
        """, (world, document_id)).fetchone()


def evidence(world, document_id, subject, binding, token, reference):
    """Bound the history window, always including the work selected by the current input view."""
    with page_read_snapshot() as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute("SET LOCAL statement_timeout = '5s'")
        jobs = cur.execute(f"""
            SELECT w.work_id, w.revision_id, w.context_sha256, w.content_sha256, w.reader_version,
                   w.campaign_id, w.scheduled_at, w.completed_at, o.operation_id, o.page_revision,
                   o.session_number, o.profile, o.state, o.run_id, o.attempt_id, o.updated_at,
                   origin.publication_work_id, origin.publication_revision,
                   i.source_id IS NOT NULL AS current,
                   EXISTS (SELECT FROM pg_locks WHERE locktype='advisory' AND objsubid=1
                      AND database=(SELECT oid FROM pg_database WHERE datname=current_database())
                      AND classid::bigint=lease.key >> 32 & 4294967295
                      AND objid::bigint=lease.key & 4294967295 AND granted) AS leased
            FROM ingest.document_revision_work w LEFT JOIN ingest.processing_operation o USING(work_id)
            LEFT JOIN ({PUBLICATION_ORIGINS}) origin ON origin.work_id=w.work_id
            CROSS JOIN LATERAL (SELECT hashtextextended('buddy-markdown-reader:' || w.work_id::text,0) AS key) lease
            LEFT JOIN ingest.current_document_ingest_input i ON i.world_id=w.world_id AND i.source_id=w.source_id
                AND i.revision_id=w.revision_id AND i.context_sha256=w.context_sha256 AND i.reader_version=w.reader_version
            WHERE w.world_id=%s AND w.source_id=%s AND (w.markdown_import OR w.authored_markdown OR o.work_id IS NOT NULL)
                AND (o.work_id IS NULL OR (o.subject IS NOT DISTINCT FROM %s AND o.binding IS NOT DISTINCT FROM %s))
                AND (%s::uuid IS NULL OR o.operation_id=%s OR EXISTS (
                  SELECT FROM ingest.processing_request a WHERE a.work_id=o.work_id AND a.request_id=%s))
            ORDER BY current DESC,w.work_id DESC LIMIT 20
        """, (world, document_id, subject, token, reference, reference, reference)).fetchall()
        runs = cur.execute("""
            SELECT r.run_id, r.source_artifact_id, r.status, r.updated_at, r.profile_id, r.source_domain,
                   r.lineage->'build_launch' AS launch
            FROM ingest.run r JOIN source.artifact a USING(source_artifact_id)
            WHERE r.lineage#>>'{build_launch,request,managed_world_id}'=%s
              AND r.lineage#>>'{build_launch,request,document_id}'=%s
              AND a.source_domain=r.source_domain AND a.campaign_id IS NOT DISTINCT FROM r.campaign_id
              AND a.session_id IS NOT DISTINCT FROM r.session_id
              AND r.lineage#>>'{build_launch,request,expected_content_sha256}' ~ '^[a-f0-9]{64}$'
              AND r.lineage#>>'{build_launch,request,request_id}' ~ '^[a-f0-9]{8}(-[a-f0-9]{4}){3}-[a-f0-9]{12}$'
              AND r.lineage#>>'{build_launch,schema}'='dmb_build_' || r.source_domain || '_launch_v1'
              AND ((a.source_domain='worldbuilding' AND a.world_id=%s)
                OR (a.source_domain='recap' AND a.world_id=%s AND a.session_id='session-' ||
                  (r.lineage#>>'{build_launch,request,session}') AND
                  r.lineage#>>'{world_campaign_ingest_context,native_world_id}'=a.world_id AND
                  r.lineage#>>'{world_campaign_ingest_context,binding_version}'=%s AND
                  r.lineage#>>'{build_launch,request,campaign_id}'=a.campaign_id))
            ORDER BY (r.run_id=ANY(%s)) DESC, r.created_at DESC LIMIT 60
        """, (world, str(document_id), world, binding.native_world_id, str(binding.binding_version),
              [w["run_id"] for w in jobs if w["run_id"]])).fetchall()
        rows = cur.execute("""
            SELECT work_id,run_id,kind,candidate_id,state,payload->>'reason' AS reason,payload->'result' AS result
            FROM ingest.document_publication_candidate
            WHERE binding_version=%s AND work_id=ANY(%s) AND (state <> 'published' OR
                (payload#>>'{binding,native_world_id}'=%s AND
                 COALESCE(payload#>>'{binding,managed_world_id}',%s)=%s))
        """, (binding.binding_version, [w["publication_work_id"] or w["work_id"] for w in jobs], binding.native_world_id, world, world)).fetchall()
    return jobs, runs, rows


def earlier_mentions(world, campaign, session, label, subject, token):
    """Read only committed earlier recaps in the selected campaign. Never open a draft."""
    pattern = re.compile(r"(?<!\w)" + re.escape(label) + r"(?!\w)", re.IGNORECASE)
    # Fetch in small batches. A substring hit or stale digest does not consume a result slot.
    with page_read_snapshot() as conn, conn.cursor(name="earlier_mentions", row_factory=dict_row) as cur:
        conn.execute("SET LOCAL statement_timeout = '5s'")
        cur.itersize = 8
        cur.execute("""
            SELECT p.work_object_id, p.object_revision, m.recap_session, r.markdown, r.content_sha256
            FROM content.work_object p JOIN content.page_metadata m USING(work_object_id)
            JOIN content.work_revision r ON r.work_revision_id=p.current_revision_id
                AND r.world_id=p.world_id AND r.work_object_id=p.work_object_id
            JOIN ingest.current_document_ingest_input i ON i.source_id=p.work_object_id
                AND i.world_id=p.world_id AND i.revision_id=r.work_revision_id
            WHERE p.world_id=%s AND p.kind='worldbuilding_source' AND p.status='active'
                AND m.visibility_state IN ('internal','player_safe')
                AND m.recap_campaign_id=%s AND m.recap_session < %s
                AND (p.campaign_id IS NULL OR p.campaign_id IN (p.world_id,m.recap_campaign_id))
                AND (NOT m.require_processing_intent OR EXISTS (
                    SELECT FROM ingest.document_revision_work w
                    JOIN ingest.processing_operation o USING(work_id)
                    WHERE (w.world_id,w.source_id,w.revision_id,w.context_sha256,w.reader_version)
                        = (i.world_id,i.source_id,i.revision_id,i.context_sha256,i.reader_version)
                        AND o.page_revision=p.object_revision AND o.session_number=m.recap_session
                        AND o.subject IS NOT DISTINCT FROM %s AND o.binding=%s
                ))
                AND strpos(lower(r.markdown),lower(%s)) > 0
            ORDER BY m.recap_session DESC,p.work_object_id
        """, (world, campaign, session, subject, token, label))
        results = []
        for row in cur:
            text = row.pop("markdown")
            match = pattern.search(text)
            if not match or sha256(text.encode()).hexdigest() != row["content_sha256"]:
                continue
            results.append(dict(row, quote=text[max(0, match.start()-90):match.end()+90]))
            if len(results) == 12:
                break
        return results
