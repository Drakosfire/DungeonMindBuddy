"""Retain the original Graph operation identity across chat retries."""

from alembic import op

revision = "20261211_0230"
down_revision = "20261210_0229"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        ALTER TABLE agent.turn
            ADD COLUMN graph_write_root_turn_id uuid,
            ADD COLUMN graph_write_receipt jsonb,
            ADD CONSTRAINT agent_turn_graph_write_receipt_check CHECK (
                graph_write_receipt IS NULL OR (
                    status = 'completed' AND graph_write_root_turn_id IS NOT NULL
                    AND jsonb_typeof(graph_write_receipt) = 'object'
                    AND graph_write_receipt ?& ARRAY['node_id', 'assertion_id']
                )
            )
    """)


def downgrade():
    op.execute("""
        ALTER TABLE agent.turn
            DROP CONSTRAINT agent_turn_graph_write_receipt_check,
            DROP COLUMN graph_write_receipt,
            DROP COLUMN graph_write_root_turn_id
    """)
