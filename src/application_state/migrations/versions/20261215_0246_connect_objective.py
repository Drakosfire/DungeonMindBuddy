"""Persist a Connect question or its resolution with the owning turn."""
from alembic import op

revision = "20261215_0246"
down_revision = "20261215_0245"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE agent.connect_transition (
            turn_id uuid PRIMARY KEY REFERENCES agent.turn_graph_write ON DELETE CASCADE,
            actor_key text NOT NULL,
            previous_question uuid UNIQUE REFERENCES agent.connect_transition ON DELETE CASCADE,
            outcome text NOT NULL CHECK (outcome IN ('question', 'cancelled', 'committed', 'rejected')),
            pending jsonb,
            CHECK ((outcome = 'question') = (pending IS NOT NULL)),
            CHECK (pending IS NULL OR (jsonb_typeof(pending) = 'object'
                AND pending ? 'question_turn' AND pending->>'question_turn' = turn_id::text))
        );
        ALTER TABLE agent.turn_graph_write ADD COLUMN answer_to uuid
            REFERENCES agent.connect_transition ON DELETE SET NULL;
        DO $$ BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'dmb_app_runtime') THEN
            GRANT SELECT, INSERT ON agent.connect_transition TO dmb_app_runtime;
          END IF;
        END $$;
    """)


def downgrade():
    raise RuntimeError("Dropping Connect transitions would discard saved questions")
