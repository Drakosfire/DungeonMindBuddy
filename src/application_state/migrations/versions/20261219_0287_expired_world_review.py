"""Remember unclaimed World operations that cannot be dispatched after recovery."""

from alembic import op

revision = "20261219_0287"
down_revision = "20261219_0286"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE workspace.expired_world_review (
            world_id text NOT NULL REFERENCES workspace.managed_world(world_id) ON DELETE CASCADE,
            operation_id uuid NOT NULL,
            PRIMARY KEY (world_id, operation_id)
        );
        REVOKE ALL ON workspace.expired_world_review FROM PUBLIC;
        DO $$ BEGIN
            IF EXISTS (SELECT FROM pg_roles WHERE rolname='dmb_app_runtime') THEN
                REVOKE ALL ON workspace.expired_world_review FROM dmb_app_runtime;
                GRANT SELECT, INSERT ON workspace.expired_world_review TO dmb_app_runtime;
            END IF;
        END $$;
    """)


def downgrade():
    op.execute("""
        LOCK TABLE workspace.expired_world_review IN ACCESS EXCLUSIVE MODE;
        DO $$ BEGIN
            IF EXISTS (SELECT FROM workspace.expired_world_review) THEN
                RAISE EXCEPTION 'Cannot discard expired World deletion operations';
            END IF;
        END $$;
        DROP TABLE workspace.expired_world_review
    """)
