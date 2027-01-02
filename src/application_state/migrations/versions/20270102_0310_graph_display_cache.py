"""Store a bounded set of reusable current owner Graph presentations."""

from alembic import op

revision = "20270102_0310"
down_revision = "20270102_0309"
branch_labels = depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE workspace.graph_display_cache (
            slot smallint PRIMARY KEY CHECK (slot BETWEEN 0 AND 3),
            world_id text NOT NULL REFERENCES workspace.managed_world(world_id) ON DELETE CASCADE,
            scope_key text NOT NULL CHECK (scope_key ~ '^[0-9a-f]{64}$'),
            display_token text NOT NULL CHECK (display_token ~ '^[0-9a-f]{64}$'),
            validator text NOT NULL CHECK (validator ~ '^[0-9a-f]{64}$'),
            revalidation text NOT NULL CHECK (revalidation ~ '^[0-9a-f]{64}$'),
            body bytea NOT NULL CHECK (octet_length(body) BETWEEN 1 AND 8388608),
            started_ns bigint NOT NULL CHECK (started_ns > 0)
        );
        REVOKE ALL ON workspace.graph_display_cache FROM PUBLIC;
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='dmb_app_runtime') THEN
                GRANT SELECT, INSERT, UPDATE ON workspace.graph_display_cache TO dmb_app_runtime;
            END IF;
        END $$;
    """)


def downgrade():
    op.execute("DROP TABLE workspace.graph_display_cache")
