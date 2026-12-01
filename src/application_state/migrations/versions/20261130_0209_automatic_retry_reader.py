"""Read and bound future automatic Build retry lineage without enabling it."""

from alembic import op

revision = "20261130_0209"
down_revision = "20261128_0208"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        ALTER TABLE agent.turn_retry
        ADD COLUMN recovery_kind TEXT NOT NULL DEFAULT 'manual'
            CONSTRAINT turn_retry_recovery_kind
            CHECK (recovery_kind IN ('manual', 'automatic_v1'))
    """)
    op.execute("""
        CREATE UNIQUE INDEX turn_retry_one_automatic_per_root
        ON agent.turn_retry (world_id, conversation_id, root_id)
        WHERE recovery_kind = 'automatic_v1'
    """)


def downgrade():
    op.execute("LOCK TABLE agent.turn_retry IN ACCESS EXCLUSIVE MODE")
    if op.get_bind().exec_driver_sql(
        "SELECT EXISTS (SELECT 1 FROM agent.turn_retry WHERE recovery_kind = 'automatic_v1')"
    ).scalar_one():
        raise RuntimeError("Automatic retry lineage requires a compatible reader")
    op.execute("DROP INDEX agent.turn_retry_one_automatic_per_root")
    op.execute("ALTER TABLE agent.turn_retry DROP COLUMN recovery_kind")
