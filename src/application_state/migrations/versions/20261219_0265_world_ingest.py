"""Exclude pending and removed Worlds from document dispatch and completion."""

from alembic import op

revision = "20261219_0265"
down_revision = "20261219_0264"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE OR REPLACE VIEW ingest.current_document_ingest_input AS
        SELECT i.world_id, i.source_id, i.revision_id, i.campaign_id, i.content_sha256,
            CASE WHEN m.require_processing_intent THEN
                encode(sha256(convert_to(jsonb_build_array(
                    i.target_sha256, m.ready_object_revision
                )::text, 'UTF8')), 'hex')
            ELSE i.context_sha256 END AS context_sha256,
            i.reader_version, m.require_processing_intent
        FROM ingest.document_processing_target i
        JOIN content.page_metadata m ON m.work_object_id = i.source_id
        JOIN content.work_object w ON w.work_object_id = i.source_id
        WHERE NOT EXISTS (
            SELECT FROM workspace.purge_operation p
            WHERE p.world_id=i.world_id AND p.request->>'target_kind'='world'
        ) AND (NOT m.require_processing_intent OR (
            m.ready_object_revision = w.object_revision
            AND m.ready_context_sha256 = i.target_sha256
            AND (m.recap_session IS NULL OR i.binding_status = 'active')
        ));
        CREATE TRIGGER fence_world_write AFTER INSERT OR UPDATE OR DELETE ON ingest.document_revision_work
            FOR EACH ROW EXECUTE FUNCTION content.fence_world_write('direct');
    """)


def downgrade():
    op.execute("""
        LOCK TABLE workspace.purge_operation IN SHARE MODE;
        DO $$ BEGIN
            IF EXISTS (SELECT FROM workspace.purge_operation WHERE request->>'target_kind'='world') THEN
                RAISE EXCEPTION 'Cannot remove ingestion protection after a World claim';
            END IF;
        END $$;
        DROP TRIGGER fence_world_write ON ingest.document_revision_work;
        CREATE OR REPLACE VIEW ingest.current_document_ingest_input AS
        SELECT i.world_id, i.source_id, i.revision_id, i.campaign_id, i.content_sha256,
            CASE WHEN m.require_processing_intent THEN
                encode(sha256(convert_to(jsonb_build_array(
                    i.target_sha256, m.ready_object_revision
                )::text, 'UTF8')), 'hex')
            ELSE i.context_sha256 END AS context_sha256,
            i.reader_version, m.require_processing_intent
        FROM ingest.document_processing_target i
        JOIN content.page_metadata m ON m.work_object_id = i.source_id
        JOIN content.work_object w ON w.work_object_id = i.source_id
        WHERE NOT m.require_processing_intent OR (
            m.ready_object_revision = w.object_revision
            AND m.ready_context_sha256 = i.target_sha256
            AND (m.recap_session IS NULL OR i.binding_status = 'active')
        );
    """)
