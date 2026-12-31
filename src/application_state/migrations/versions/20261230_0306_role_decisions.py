"""Retain the history of scoped corpus role decisions."""

from alembic import op

revision = "20261230_0306"
down_revision = "20261228_0305"
branch_labels = depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE ingest.role_decision (
            world_id text NOT NULL REFERENCES workspace.managed_world(world_id) ON DELETE CASCADE,
            native_world_id text NOT NULL,
            binding_version bigint NOT NULL CHECK (binding_version > 0),
            identifier text NOT NULL CHECK (btrim(identifier) <> ''),
            payload jsonb NOT NULL CHECK (jsonb_typeof(payload) = 'object'),
            recorded_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (world_id, native_world_id, binding_version, identifier)
        );
        CREATE TRIGGER fence_world_write AFTER INSERT OR UPDATE OR DELETE ON ingest.role_decision
            FOR EACH ROW EXECUTE FUNCTION content.fence_world_write('direct');
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='dmb_app_runtime') THEN
                GRANT SELECT, INSERT ON ingest.role_decision TO dmb_app_runtime;
            END IF;
        END $$;
    """)


def downgrade():
    raise RuntimeError("Role decision history requires forward recovery")
