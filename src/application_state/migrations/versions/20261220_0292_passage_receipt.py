"""Append-only passage edits and their inverses belong to the original conversation turn."""
from alembic import op

revision = "20261220_0292"
down_revision = "20261220_0291"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE agent.passage_receipt (
            turn_id uuid NOT NULL REFERENCES agent.capability_claim ON DELETE CASCADE,
            inverse boolean NOT NULL,
            operation_id uuid UNIQUE NOT NULL,
            payload jsonb NOT NULL CHECK (jsonb_typeof(payload)='object'),
            PRIMARY KEY (turn_id, inverse),
            CHECK (inverse = (turn_id <> operation_id))
        );
        CREATE TRIGGER fence_world_write AFTER INSERT OR UPDATE OR DELETE ON agent.passage_receipt
            FOR EACH ROW EXECUTE FUNCTION agent.fence_turn_id();
        REVOKE ALL ON agent.passage_receipt FROM PUBLIC;
        DO $$ BEGIN
            IF EXISTS (SELECT FROM pg_roles WHERE rolname='dmb_app_runtime') THEN
                REVOKE ALL ON agent.passage_receipt FROM dmb_app_runtime;
                GRANT SELECT, INSERT ON agent.passage_receipt TO dmb_app_runtime;
            END IF;
        END $$;
    """)


def downgrade():
    conn = op.get_bind()
    conn.exec_driver_sql("LOCK TABLE agent.passage_receipt IN ACCESS EXCLUSIVE MODE")
    if conn.exec_driver_sql("SELECT EXISTS (SELECT FROM agent.passage_receipt)").scalar_one():
        raise RuntimeError("Downgrade would discard saved passage history")
    op.drop_table("passage_receipt", schema="agent")
