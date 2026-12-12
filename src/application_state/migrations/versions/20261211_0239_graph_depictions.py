"""Record explicit links to immutable saved image assets."""

from alembic import op

revision = "20261211_0239"
down_revision = "20261211_0238"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE media.graph_depiction (
            world_id text NOT NULL REFERENCES workspace.managed_world(world_id),
            native_world_id text NOT NULL CHECK (btrim(native_world_id) <> ''),
            binding_version bigint NOT NULL CHECK (binding_version > 0),
            entity_id text NOT NULL CHECK (btrim(entity_id) <> ''),
            asset_id uuid NOT NULL REFERENCES media.asset(asset_id),
            created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            PRIMARY KEY (world_id, binding_version, entity_id, asset_id)
        );
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'dmb_app_runtime') THEN
                GRANT SELECT, INSERT, DELETE ON media.graph_depiction TO dmb_app_runtime;
            END IF;
        END $$;
    """)


def downgrade():
    raise RuntimeError("Saved Graph depictions require forward recovery")
