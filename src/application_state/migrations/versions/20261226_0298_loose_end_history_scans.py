"""Retain scoped historical scan progress and model-selected evidence references."""

from alembic import op

revision = "20261226_0298"
down_revision = "20261226_0297"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE loose_ends.history_scan (
            world_id text NOT NULL REFERENCES workspace.managed_world(world_id) ON DELETE CASCADE,
            scan_id uuid NOT NULL,
            actor text NOT NULL,
            question text NOT NULL,
            request_sha256 text NOT NULL CHECK (request_sha256 ~ '^[a-f0-9]{64}$'),
            extraction_recipe text NOT NULL,
            coverage jsonb NOT NULL CHECK (jsonb_typeof(coverage) = 'object'),
            result jsonb CHECK (jsonb_typeof(result) = 'object'),
            synthesis_usage jsonb,
            created_at timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (world_id, scan_id)
        );
        CREATE INDEX history_scan_recent ON loose_ends.history_scan (world_id, created_at DESC, scan_id);

        CREATE TABLE loose_ends.history_source (
            world_id text NOT NULL,
            scan_id uuid NOT NULL,
            ordinal integer NOT NULL CHECK (ordinal > 0),
            reference jsonb NOT NULL CHECK (jsonb_typeof(reference) = 'object'),
            included_chars integer NOT NULL CHECK (included_chars >= 0),
            included_sha256 text NOT NULL CHECK (included_sha256 ~ '^[a-f0-9]{64}$'),
            extraction jsonb CHECK (jsonb_typeof(extraction) = 'object'),
            extraction_usage jsonb,
            reused boolean NOT NULL DEFAULT false,
            PRIMARY KEY (world_id, scan_id, ordinal),
            FOREIGN KEY (world_id, scan_id) REFERENCES loose_ends.history_scan ON DELETE CASCADE
        );

        CREATE TABLE loose_ends.recap_observations (
            world_id text NOT NULL REFERENCES workspace.managed_world(world_id) ON DELETE CASCADE,
            work_revision_id uuid NOT NULL REFERENCES content.work_revision(work_revision_id) ON DELETE CASCADE,
            included_sha256 text NOT NULL CHECK (included_sha256 ~ '^[a-f0-9]{64}$'),
            extraction_recipe text NOT NULL,
            extraction jsonb NOT NULL CHECK (jsonb_typeof(extraction) = 'object'),
            PRIMARY KEY (world_id, work_revision_id, included_sha256, extraction_recipe)
        );
        CREATE INDEX recap_observations_revision ON loose_ends.recap_observations (work_revision_id);
        CREATE TRIGGER fence_world_write AFTER INSERT OR UPDATE OR DELETE ON loose_ends.recap_observations
            FOR EACH ROW EXECUTE FUNCTION content.fence_world_write('direct');
        CREATE TRIGGER fence_world_write AFTER INSERT OR UPDATE OR DELETE ON loose_ends.history_scan
            FOR EACH ROW EXECUTE FUNCTION content.fence_world_write('direct');
        CREATE TRIGGER fence_world_write AFTER INSERT OR UPDATE OR DELETE ON loose_ends.history_source
            FOR EACH ROW EXECUTE FUNCTION content.fence_world_write('direct');
        DO $$ BEGIN
            IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'dmb_app_runtime') THEN
                GRANT SELECT, INSERT, UPDATE ON loose_ends.history_scan, loose_ends.history_source TO dmb_app_runtime;
                GRANT SELECT, INSERT ON loose_ends.recap_observations TO dmb_app_runtime;
            END IF;
        END $$;
    """)


def downgrade():
    conn = op.get_bind()
    conn.exec_driver_sql("LOCK TABLE loose_ends.history_scan IN ACCESS EXCLUSIVE MODE")
    if conn.exec_driver_sql("SELECT EXISTS (SELECT FROM loose_ends.history_scan)").scalar_one():
        raise RuntimeError("Downgrade would discard historical scans")
    op.drop_table("recap_observations", schema="loose_ends")
    op.drop_table("history_source", schema="loose_ends")
    op.drop_table("history_scan", schema="loose_ends")
