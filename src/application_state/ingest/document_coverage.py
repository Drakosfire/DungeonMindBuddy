"""Read-only saved revision and Build source coordinates."""
from psycopg.rows import dict_row

from application_state.content.pages import page_read_snapshot


def saved_coordinates(world, native_world, *, catalog=False):
    with page_read_snapshot() as conn, conn.cursor(row_factory=dict_row) as cur:
        pages = cur.execute("""
            SELECT CASE WHEN %s THEN p.title END AS catalog_title, m.require_processing_intent, p.work_object_id::text AS document_id, p.object_revision AS revision,
                   p.current_revision_id::text AS work_revision, r.content_sha256 AS sha256,
                   m.document_class, m.visibility_state, m.authority_state,
                   coalesce(m.recap_campaign_id, p.campaign_id) AS campaign, m.recap_session AS session
            FROM content.work_object p
            LEFT JOIN content.page_metadata m USING (work_object_id)
            LEFT JOIN content.work_revision r ON r.work_revision_id=p.current_revision_id
                AND r.world_id=p.world_id AND r.work_object_id=p.work_object_id
            WHERE p.world_id=%s AND p.kind='worldbuilding_source' AND p.status='active'
            ORDER BY p.work_object_id
        """, (catalog, world)).fetchall()
        if catalog:
            pages = [page for page in pages if page["work_revision"] and (
                page["document_class"] or page["document_class"] is None and page["require_processing_intent"])]
        else:
            for page in pages:
                del page["catalog_title"], page["require_processing_intent"]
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


def active_build_recap_links(native_world: str, artifacts: set[str]):
    """Read only the requested immutable origins and their active Page owners."""
    if not artifacts:
        return []
    with page_read_snapshot() as conn, conn.cursor(row_factory=dict_row) as cur:
        return cur.execute("""
            SELECT a.source_artifact_id AS artifact, s.source_revision_id::text AS revision,
                   s.lineage->>'workspace_document_id' AS document_id,
                   s.lineage->'workspace_document_revision' AS page_revision,
                   a.campaign_id AS campaign, a.session_id AS session, s.content_sha256 AS sha256,
                   p.world_id, p.object_revision, m.visibility_state, r.content_sha256 AS current_sha256,
                   m.recap_campaign_id, m.recap_session
            FROM source.artifact a JOIN source.revision s USING(source_artifact_id)
            JOIN workspace.world_native_binding b ON b.native_world_id = a.world_id
            JOIN content.work_object p ON p.world_id = b.world_id
                AND p.work_object_id::text = s.lineage->>'workspace_document_id'
            JOIN content.page_metadata m ON m.work_object_id = p.work_object_id
            JOIN content.work_revision r ON r.work_revision_id = p.current_revision_id
                AND r.world_id = p.world_id AND r.work_object_id = p.work_object_id
            WHERE a.source_domain = 'recap' AND a.world_id = %s AND a.source_artifact_id = ANY(%s)
              AND b.status IN ('active','provisioning')
              AND p.kind = 'worldbuilding_source' AND p.status = 'active'
              AND NOT EXISTS (SELECT FROM workspace.purge_operation op
                  WHERE op.world_id = p.world_id AND op.request->>'target_kind' = 'world')
        """, (native_world, list(artifacts))).fetchall()


def has_committed_pages(world):
    with page_read_snapshot() as conn:
        return conn.execute("""
                SELECT EXISTS (SELECT FROM content.work_object WHERE world_id=%s
                    AND kind='worldbuilding_source' AND status='active' AND current_revision_id IS NOT NULL)
        """, (world,)).fetchone()[0]
