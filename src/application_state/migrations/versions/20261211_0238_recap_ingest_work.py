"""Schedule the exact saved recap revision, campaign and session."""

from alembic import op

revision = "20261211_0238"
down_revision = "20261211_0237"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        ALTER TABLE content.page_metadata ADD COLUMN recap_source_revision_floor integer
            CHECK (recap_source_revision_floor > 0);
        UPDATE content.page_metadata AS metadata
           SET recap_source_revision_floor = page.object_revision
          FROM content.work_object AS page
         WHERE page.work_object_id = metadata.work_object_id AND metadata.recap_session IS NOT NULL;
        UPDATE ingest.document_support_work AS work
           SET generation = DEFAULT, completed_at = NULL
          FROM content.page_metadata AS metadata
         WHERE work.source_id = metadata.work_object_id AND metadata.recap_session IS NOT NULL;

        CREATE FUNCTION ingest.pin_recap_source_revision() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog AS $$
        BEGIN
            SELECT page.object_revision INTO NEW.recap_source_revision_floor
              FROM content.work_object AS page WHERE page.work_object_id = NEW.work_object_id;
            UPDATE ingest.document_support_work SET generation = DEFAULT, completed_at = NULL
              WHERE source_id = NEW.work_object_id;
            RETURN NEW;
        END
        $$;
        CREATE TRIGGER pin_recap_source_revision
        BEFORE UPDATE OF recap_campaign_id, recap_session ON content.page_metadata
        FOR EACH ROW WHEN (
            (OLD.recap_campaign_id, OLD.recap_session)
            IS DISTINCT FROM (NEW.recap_campaign_id, NEW.recap_session)
        ) EXECUTE FUNCTION ingest.pin_recap_source_revision();

        CREATE OR REPLACE VIEW ingest.current_document_ingest_input AS
        SELECT w.world_id, w.work_object_id AS source_id,
            r.work_revision_id AS revision_id,
            coalesce(m.recap_campaign_id, w.campaign_id) AS campaign_id,
            r.content_sha256,
            encode(sha256(convert_to(
                CASE WHEN m.recap_session IS NULL THEN
                    jsonb_build_array(w.world_id, w.campaign_id, r.content_sha256)
                ELSE
                    jsonb_build_array(
                        w.world_id, m.recap_campaign_id, m.recap_session,
                        m.recap_source_revision_floor, r.content_sha256
                    )
                END::text, 'UTF8'
            )), 'hex') AS context_sha256,
            CASE WHEN m.recap_session IS NULL THEN
                'buddy-document-markdown-v1'
            ELSE 'buddy-document-recap-v1' END::text AS reader_version
        FROM content.work_object w
        JOIN content.work_revision r
            ON r.work_revision_id = w.current_revision_id
            AND r.work_object_id = w.work_object_id AND r.world_id = w.world_id
        JOIN content.page_metadata m ON m.work_object_id = w.work_object_id
        WHERE w.kind = 'worldbuilding_source' AND w.status = 'active'
            AND w.world_id !~ '^guest-[0-9a-f]{32}$';

        CREATE TRIGGER schedule_saved_recap
        AFTER UPDATE OF recap_campaign_id, recap_session ON content.page_metadata
        FOR EACH ROW WHEN (
            (OLD.recap_campaign_id, OLD.recap_session)
            IS DISTINCT FROM (NEW.recap_campaign_id, NEW.recap_session)
        ) EXECUTE FUNCTION ingest.schedule_saved_document();

        SELECT ingest.schedule_document_revision(NULL);
    """)


def downgrade():
    raise RuntimeError("Automatic recap work requires forward recovery")
