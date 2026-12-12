"""Journal map-label facts backed by exact private image regions."""

from alembic import op


revision = "20261212_0241"
down_revision = "20261211_0240"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE media.map_original (
            asset_id uuid PRIMARY KEY REFERENCES media.asset(asset_id)
        );
        CREATE TABLE media.map_publication (
            world_id text NOT NULL REFERENCES workspace.managed_world(world_id),
            native_world_id text NOT NULL,
            binding_version bigint NOT NULL CHECK (binding_version > 0),
            entity_id text NOT NULL,
            asset_id uuid NOT NULL REFERENCES media.asset(asset_id),
            origin_id text NOT NULL UNIQUE,
            content_sha256 text NOT NULL CHECK (content_sha256 ~ '^[a-f0-9]{64}$'),
            region_id text NOT NULL CHECK (region_id ~ '^[a-f0-9]{64}$'),
            state text NOT NULL CHECK (state IN ('held', 'ready', 'prepared', 'published')),
            parent_revision_id text NOT NULL,
            packet jsonb,
            PRIMARY KEY (world_id, binding_version, entity_id, asset_id, region_id),
            CHECK ((state IN ('held', 'ready')) = (packet IS NULL))
        );
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'dmb_app_runtime') THEN
                GRANT SELECT, INSERT ON media.map_original TO dmb_app_runtime;
                GRANT SELECT, INSERT, UPDATE ON media.map_publication TO dmb_app_runtime;
            END IF;
        END $$;
    """)


def downgrade():
    raise RuntimeError("Saved map publication receipts require forward recovery")
