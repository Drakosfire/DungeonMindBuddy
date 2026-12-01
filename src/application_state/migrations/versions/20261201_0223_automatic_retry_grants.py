"""Bind automatic retry admission to a server-issued successor identity."""
from alembic import op

revision = "20261201_0223"
down_revision = "20261201_0222"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE agent.automatic_retry_grant (
            predecessor_id UUID NOT NULL,
            world_id TEXT NOT NULL,
            conversation_id UUID NOT NULL,
            predecessor_revision BIGINT NOT NULL CHECK (predecessor_revision > 0),
            client_turn_id UUID NOT NULL,
            idempotency_key UUID NOT NULL,
            expires_at TIMESTAMPTZ NOT NULL,
            consumed_turn_id UUID,
            PRIMARY KEY (world_id, idempotency_key),
            FOREIGN KEY (predecessor_id, world_id, conversation_id)
                REFERENCES agent.turn (turn_id, world_id, conversation_id) ON DELETE CASCADE,
            FOREIGN KEY (consumed_turn_id, world_id, conversation_id)
                REFERENCES agent.turn (turn_id, world_id, conversation_id) ON DELETE CASCADE
        )
    """)
    op.execute("CREATE INDEX automatic_retry_grant_predecessor ON agent.automatic_retry_grant (predecessor_id, expires_at)")


def downgrade():
    op.execute("LOCK TABLE agent.automatic_retry_grant IN ACCESS EXCLUSIVE MODE")
    if op.get_bind().exec_driver_sql(
        "SELECT EXISTS (SELECT 1 FROM agent.automatic_retry_grant)"
    ).scalar_one():
        raise RuntimeError("Automatic retry grants require a compatible forward reader")
    op.execute("DROP TABLE agent.automatic_retry_grant")
