"""Retain visual readings and recover interrupted work on immutable images."""

from alembic import op

revision = "20261211_0240"
down_revision = "20261211_0239"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE media.visual_reading (
            asset_id uuid NOT NULL REFERENCES media.asset(asset_id),
            reader_version text NOT NULL CHECK (btrim(reader_version) <> ''),
            state text NOT NULL DEFAULT 'pending' CHECK (state IN ('pending', 'running', 'complete', 'failed')),
            attempts integer NOT NULL DEFAULT 0 CHECK (attempts >= 0),
            due_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            lease_id uuid,
            reading jsonb,
            PRIMARY KEY (asset_id, reader_version),
            CHECK ((state = 'running') = (lease_id IS NOT NULL)),
            CHECK ((state = 'complete') = (reading IS NOT NULL))
        );
        CREATE INDEX visual_reading_due_idx ON media.visual_reading(reader_version, due_at, asset_id)
            WHERE state IN ('pending', 'running');
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'dmb_app_runtime') THEN
                GRANT SELECT, INSERT, UPDATE ON media.visual_reading TO dmb_app_runtime;
            END IF;
        END $$;
    """)


def downgrade():
    raise RuntimeError("Saved visual evidence requires forward recovery")
