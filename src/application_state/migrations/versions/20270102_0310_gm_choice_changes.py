"""Keep GM edits with their source-dependent private decision."""

from alembic import op

revision = "20270102_0310"
down_revision = "20270102_0309"
branch_labels = depends_on = None


def upgrade():
    op.execute("""
        ALTER TABLE agent.creative_revision ADD COLUMN gm_edits jsonb NOT NULL
            DEFAULT '[]'::jsonb CHECK (jsonb_typeof(gm_edits)='array');
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='dmb_app_runtime') THEN
                GRANT UPDATE (gm_edits) ON agent.creative_revision TO dmb_app_runtime;
            END IF;
        END $$;
    """)


def downgrade():
    raise RuntimeError("Downgrade would discard GM edits")
