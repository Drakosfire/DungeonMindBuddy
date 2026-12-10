"""Permit the deployed runtime to admit and read saved client turn identities."""
from alembic import op

revision = "20261210_0229"
down_revision = "20261210_0228"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        DO $$ BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'dmb_app_runtime') THEN
            GRANT SELECT, INSERT ON agent.turn_client_identity TO dmb_app_runtime;
          END IF;
        END $$
    """)


def downgrade():
    # The role may already have had these privileges.
    pass
