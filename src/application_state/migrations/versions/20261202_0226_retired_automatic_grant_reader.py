"""Permit the runtime to reject retained automatic grant identities."""
from alembic import op

revision = "20261202_0226"
down_revision = "20261202_0225"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        DO $$ BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'dmb_app_runtime') THEN
            GRANT SELECT ON agent.automatic_retry_grant TO dmb_app_runtime;
          END IF;
        END $$
    """)


def downgrade():
    # Do not revoke: the role may already have had this privilege.
    pass
