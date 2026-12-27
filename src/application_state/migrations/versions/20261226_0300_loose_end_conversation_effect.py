"""Retain explicit Buddy conversation pin and track receipts under their original turn."""

from alembic import op

revision = "20261226_0300"
down_revision = "20261226_0299"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE loose_ends.conversation_effect (
            turn_id uuid PRIMARY KEY,
            world_id text NOT NULL,
            conversation_id uuid NOT NULL,
            receipt jsonb NOT NULL,
            FOREIGN KEY (turn_id, world_id, conversation_id)
                REFERENCES agent.turn(turn_id, world_id, conversation_id) ON DELETE CASCADE
        );
        CREATE TRIGGER fence_world_write AFTER INSERT OR UPDATE OR DELETE ON loose_ends.conversation_effect
            FOR EACH ROW EXECUTE FUNCTION content.fence_world_write('direct');
        DO $$ BEGIN
            IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'dmb_app_runtime') THEN
                GRANT SELECT, INSERT, UPDATE, DELETE ON loose_ends.conversation_effect TO dmb_app_runtime;
            END IF;
        END $$;
    """)


def downgrade():
    conn = op.get_bind()
    conn.exec_driver_sql("LOCK TABLE loose_ends.conversation_effect IN ACCESS EXCLUSIVE MODE")
    if conn.exec_driver_sql("SELECT EXISTS (SELECT FROM loose_ends.conversation_effect)").scalar_one():
        raise RuntimeError("Downgrade would discard saved Loose Ends action receipts")
    op.drop_table("conversation_effect", schema="loose_ends")
