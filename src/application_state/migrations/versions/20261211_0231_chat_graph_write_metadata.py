"""Move Graph write metadata out of the protected turn row."""

from alembic import op

revision = "20261211_0231"
down_revision = "20261211_0230"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE agent.turn_graph_write (
            turn_id uuid PRIMARY KEY REFERENCES agent.turn(turn_id) ON DELETE CASCADE,
            root_turn_id uuid NOT NULL,
            receipt jsonb CHECK (
                jsonb_typeof(receipt) = 'object'
                AND receipt ?& ARRAY['node_id', 'assertion_id']
            )
        );
        INSERT INTO agent.turn_graph_write (turn_id, root_turn_id, receipt)
        SELECT turn_id, graph_write_root_turn_id, graph_write_receipt
        FROM agent.turn WHERE graph_write_root_turn_id IS NOT NULL;
        ALTER TABLE agent.turn
            DROP CONSTRAINT agent_turn_graph_write_receipt_check,
            DROP COLUMN graph_write_receipt,
            DROP COLUMN graph_write_root_turn_id;
        DO $$ BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'dmb_app_runtime') THEN
            GRANT SELECT, INSERT ON agent.turn_graph_write TO dmb_app_runtime;
            GRANT UPDATE (receipt) ON agent.turn_graph_write TO dmb_app_runtime;
          END IF;
        END $$;
    """)


def downgrade():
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
            );
        UPDATE agent.turn t
        SET graph_write_root_turn_id = g.root_turn_id, graph_write_receipt = g.receipt
        FROM agent.turn_graph_write g WHERE g.turn_id = t.turn_id;
        DROP TABLE agent.turn_graph_write;
    """)
