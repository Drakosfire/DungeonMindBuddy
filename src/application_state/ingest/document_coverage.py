"""Read-only saved revision and Build source coordinates."""
from psycopg.rows import dict_row

from application_state.content.pages import page_read_snapshot


def saved_coordinates(world, native_world):
    with page_read_snapshot() as conn, conn.cursor(row_factory=dict_row) as cur:
        pages = cur.execute("""
            SELECT p.work_object_id::text AS document_id, p.object_revision AS revision,
                   p.current_revision_id::text AS work_revision, r.content_sha256 AS sha256,
                   m.document_class, m.visibility_state, m.authority_state,
                   coalesce(m.recap_campaign_id, p.campaign_id) AS campaign, m.recap_session AS session
            FROM content.work_object p
            LEFT JOIN content.page_metadata m USING (work_object_id)
            LEFT JOIN content.work_revision r ON r.work_revision_id=p.current_revision_id
                AND r.world_id=p.world_id AND r.work_object_id=p.work_object_id
            WHERE p.world_id=%s AND p.kind='worldbuilding_source' AND p.status='active'
            ORDER BY p.work_object_id
        """, (world,)).fetchall()
        # Published recap origins are immutable source revisions, not Page IDs.
        # A matching digest or title alone cannot establish the producer.
        links = cur.execute("""
            SELECT a.source_artifact_id AS artifact, s.source_revision_id::text AS revision,
                   s.lineage->>'workspace_document_id' AS document_id,
                   s.lineage->'workspace_document_revision' AS page_revision,
                   a.campaign_id AS campaign, a.session_id AS session, s.content_sha256 AS sha256
            FROM source.artifact a JOIN source.revision s USING(source_artifact_id)
            WHERE a.source_domain='recap' AND a.world_id=%s
              AND s.lineage->>'workspace_document_id' IS NOT NULL
        """, (native_world,)).fetchall()
    return pages, links
