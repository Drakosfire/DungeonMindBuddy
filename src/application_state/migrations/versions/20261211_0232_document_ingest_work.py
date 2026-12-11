"""Schedule exact authored document revisions durably."""

from alembic import op

revision = "20261211_0232"
down_revision = "20261211_0231"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE ingest.document_revision_work (
            work_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            world_id text NOT NULL,
            source_id uuid NOT NULL REFERENCES content.work_object(work_object_id) ON DELETE CASCADE,
            revision_id uuid NOT NULL REFERENCES content.work_revision(work_revision_id) ON DELETE CASCADE,
            campaign_id text,
            content_sha256 text NOT NULL,
            context_sha256 text NOT NULL,
            reader_version text NOT NULL,
            scheduled_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            completed_at timestamptz,
            UNIQUE (world_id, source_id, revision_id, context_sha256, reader_version)
        );
        CREATE INDEX document_revision_pending_idx
            ON ingest.document_revision_work (work_id) WHERE completed_at IS NULL;

        CREATE VIEW ingest.current_document_ingest_input AS
        SELECT w.world_id, w.work_object_id AS source_id,
            r.work_revision_id AS revision_id, w.campaign_id, r.content_sha256,
            encode(sha256(convert_to(jsonb_build_array(
                w.world_id, w.campaign_id, r.content_sha256
            )::text, 'UTF8')), 'hex') AS context_sha256,
            'buddy-document-markdown-v1'::text AS reader_version
        FROM content.work_object w JOIN content.work_revision r
            ON r.work_revision_id = w.current_revision_id
            AND r.work_object_id = w.work_object_id AND r.world_id = w.world_id
        WHERE w.kind = 'worldbuilding_source' AND w.status = 'active'
            AND w.world_id !~ '^guest-[0-9a-f]{32}$';

        CREATE FUNCTION ingest.schedule_document_revision(source uuid) RETURNS bigint
        LANGUAGE sql VOLATILE SET search_path = pg_catalog AS $$
            WITH added AS (
                INSERT INTO ingest.document_revision_work (
                    world_id, source_id, revision_id, campaign_id,
                    content_sha256, context_sha256, reader_version
                )
                SELECT world_id, source_id, revision_id, campaign_id,
                    content_sha256, context_sha256, reader_version
                FROM ingest.current_document_ingest_input input
                WHERE source IS NULL OR input.source_id = source
                ORDER BY input.source_id
                ON CONFLICT (world_id, source_id, revision_id, context_sha256, reader_version)
                    DO NOTHING
                RETURNING work_id
            ) SELECT count(*) FROM added
        $$;

        CREATE FUNCTION ingest.schedule_saved_document() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog AS $$
        BEGIN
            PERFORM ingest.schedule_document_revision(NEW.work_object_id);
            RETURN NEW;
        END
        $$;

        CREATE TRIGGER schedule_saved_document
        AFTER UPDATE OF current_revision_id, campaign_id, status ON content.work_object
        FOR EACH ROW WHEN (
            NEW.kind = 'worldbuilding_source' AND NEW.current_revision_id IS NOT NULL
            AND (OLD.current_revision_id IS DISTINCT FROM NEW.current_revision_id
                OR OLD.campaign_id IS DISTINCT FROM NEW.campaign_id
                OR OLD.status IS DISTINCT FROM NEW.status)
        ) EXECUTE FUNCTION ingest.schedule_saved_document();

        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'dmb_app_runtime') THEN
                GRANT SELECT ON ingest.current_document_ingest_input TO dmb_app_runtime;
                GRANT SELECT, INSERT ON ingest.document_revision_work TO dmb_app_runtime;
                GRANT UPDATE (completed_at) ON ingest.document_revision_work TO dmb_app_runtime;
                GRANT USAGE ON SEQUENCE ingest.document_revision_work_work_id_seq TO dmb_app_runtime;
            END IF;
        END $$;
    """)


def downgrade():
    raise RuntimeError("Document ingestion work requires forward recovery")
