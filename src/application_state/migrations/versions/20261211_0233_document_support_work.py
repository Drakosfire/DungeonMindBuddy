"""Durably capture saved document and access changes for support reconciliation."""

from alembic import op

revision = "20261211_0233"
down_revision = "20261211_0232"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE ingest.document_support_work (
            world_id text NOT NULL,
            source_id uuid NOT NULL,
            generation bigint GENERATED ALWAYS AS IDENTITY,
            revision_id uuid,
            status text NOT NULL CHECK (status IN ('active', 'discarded', 'deleted')),
            visibility text CHECK (visibility IN ('internal', 'player_safe')),
            completed_at timestamptz,
            PRIMARY KEY (world_id, source_id),
            CHECK ((status = 'deleted' AND revision_id IS NULL AND visibility IS NULL)
                OR (status <> 'deleted' AND revision_id IS NOT NULL AND visibility IS NOT NULL))
        );
        CREATE INDEX document_support_pending_idx ON ingest.document_support_work (generation)
            WHERE completed_at IS NULL;

        CREATE FUNCTION ingest.queue_document_support_work(
            owner_world text, document uuid, saved_revision uuid, page_status text, audience text
        ) RETURNS void LANGUAGE sql VOLATILE SET search_path = pg_catalog AS $$
            INSERT INTO ingest.document_support_work AS work
                (world_id, source_id, revision_id, status, visibility)
            SELECT owner_world, document, saved_revision, page_status, audience
            WHERE owner_world IS NOT NULL AND owner_world !~ '^guest-[0-9a-f]{32}$'
            ON CONFLICT (world_id, source_id) DO UPDATE
            SET generation = DEFAULT, revision_id = EXCLUDED.revision_id,
                status = EXCLUDED.status, visibility = EXCLUDED.visibility, completed_at = NULL
            WHERE (work.revision_id, work.status, work.visibility)
                IS DISTINCT FROM (EXCLUDED.revision_id, EXCLUDED.status, EXCLUDED.visibility)
        $$;

        CREATE FUNCTION ingest.queue_saved_document_support() RETURNS trigger
        LANGUAGE plpgsql VOLATILE SET search_path = pg_catalog AS $$
        BEGIN
            IF TG_OP = 'DELETE' THEN
                IF OLD.kind = 'worldbuilding_source' AND OLD.current_revision_id IS NOT NULL THEN
                    PERFORM ingest.queue_document_support_work(
                        OLD.world_id, OLD.work_object_id, NULL, 'deleted', NULL
                    );
                END IF;
            ELSE
                IF NEW.current_revision_id IS NULL THEN
                    PERFORM ingest.queue_document_support_work(
                        NEW.world_id, NEW.work_object_id, NULL, 'deleted', NULL
                    );
                ELSE
                    PERFORM ingest.queue_document_support_work(
                        NEW.world_id, NEW.work_object_id, NEW.current_revision_id,
                        NEW.status, metadata.visibility_state
                    ) FROM content.page_metadata AS metadata
                      WHERE metadata.work_object_id = NEW.work_object_id;
                END IF;
            END IF;
            RETURN NULL;
        END
        $$;

        CREATE TRIGGER queue_saved_document_support
        AFTER UPDATE OF current_revision_id, status ON content.work_object
        FOR EACH ROW WHEN (
            NEW.kind = 'worldbuilding_source'
            AND (OLD.current_revision_id IS NOT NULL OR NEW.current_revision_id IS NOT NULL)
            AND (OLD.current_revision_id, OLD.status)
                IS DISTINCT FROM (NEW.current_revision_id, NEW.status)
        ) EXECUTE FUNCTION ingest.queue_saved_document_support();
        CREATE TRIGGER queue_deleted_document_support AFTER DELETE ON content.work_object
        FOR EACH ROW EXECUTE FUNCTION ingest.queue_saved_document_support();

        CREATE FUNCTION ingest.queue_document_support_visibility() RETURNS trigger
        LANGUAGE plpgsql VOLATILE SET search_path = pg_catalog AS $$
        BEGIN
            PERFORM ingest.queue_document_support_work(
                page.world_id, page.work_object_id, page.current_revision_id,
                page.status, NEW.visibility_state
            ) FROM content.work_object AS page
              WHERE page.work_object_id = NEW.work_object_id
                AND page.kind = 'worldbuilding_source' AND page.current_revision_id IS NOT NULL;
            RETURN NULL;
        END
        $$;

        CREATE TRIGGER queue_document_support_visibility
        AFTER UPDATE OF visibility_state ON content.page_metadata
        FOR EACH ROW WHEN (OLD.visibility_state IS DISTINCT FROM NEW.visibility_state)
        EXECUTE FUNCTION ingest.queue_document_support_visibility();

        INSERT INTO ingest.document_support_work (world_id, source_id, revision_id, status, visibility)
        SELECT page.world_id, page.work_object_id, page.current_revision_id, page.status, metadata.visibility_state
        FROM content.work_object AS page JOIN content.page_metadata AS metadata USING (work_object_id)
        WHERE page.kind = 'worldbuilding_source' AND page.current_revision_id IS NOT NULL
            AND page.world_id !~ '^guest-[0-9a-f]{32}$';

        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'dmb_app_runtime') THEN
                GRANT SELECT, INSERT ON ingest.document_support_work TO dmb_app_runtime;
                GRANT UPDATE (generation, revision_id, status, visibility, completed_at)
                    ON ingest.document_support_work TO dmb_app_runtime;
            END IF;
        END $$;
    """)


def downgrade():
    raise RuntimeError("Document support reconciliation requires forward recovery")
