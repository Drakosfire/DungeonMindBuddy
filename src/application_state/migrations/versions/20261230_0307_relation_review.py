"""Retain the history of scoped corpus relationships."""

from alembic import op

revision = "20261230_0307"
down_revision = "20261230_0306"
branch_labels = depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE ingest.relation_review (
            world_id text NOT NULL REFERENCES workspace.managed_world(world_id) ON DELETE CASCADE,
            native_world_id text NOT NULL,
            binding_version bigint NOT NULL CHECK (binding_version > 0),
            identifier text NOT NULL CHECK (btrim(identifier) <> ''),
            withdrawn boolean NOT NULL,
            payload jsonb NOT NULL CHECK (jsonb_typeof(payload) = 'object'),
            recorded_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (world_id, native_world_id, binding_version, identifier, withdrawn)
        );
        CREATE TRIGGER fence_world_write AFTER INSERT OR UPDATE OR DELETE ON ingest.relation_review
            FOR EACH ROW EXECUTE FUNCTION content.fence_world_write('direct');
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='dmb_app_runtime') THEN
                GRANT SELECT, INSERT ON ingest.relation_review TO dmb_app_runtime;
            END IF;
        END $$;
    """)


def downgrade():
    raise RuntimeError("Relationship history requires forward recovery")
