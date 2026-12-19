"""Keep the original transport thread after operation transfer."""
from alembic import op

revision = "20261219_0273"
down_revision = "20261219_0272"
branch_labels = None
depends_on = None


def upgrade():
    # Some original commands have no recorded opening. Never invent their key.
    op.execute("""
        ALTER TABLE agent.turn_client_identity
        ADD COLUMN client_thread_id varchar(128)
            CHECK (length(btrim(client_thread_id)) > 0)
    """)


def downgrade():
    raise RuntimeError("Downgrade would discard original thread identities")
