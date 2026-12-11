"""Retain the original Graph operation identity across chat retries."""

from alembic import op

revision = "20261211_0230"
down_revision = "20261210_0229"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("ALTER TABLE agent.turn ADD COLUMN graph_write_root_turn_id uuid")


def downgrade():
    op.execute("ALTER TABLE agent.turn DROP COLUMN graph_write_root_turn_id")
