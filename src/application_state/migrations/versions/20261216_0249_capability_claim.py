"""Move the retained opening out of the Graph receipt and into the conversation."""
from alembic import op

revision = "20261216_0249"
down_revision = "20261216_0248"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        ALTER TABLE agent.connect_transition RENAME TO objective_transition;
        ALTER TABLE agent.objective_transition
            DROP CONSTRAINT connect_transition_turn_id_fkey,
            ADD FOREIGN KEY (turn_id) REFERENCES agent.turn ON DELETE CASCADE,
            ADD COLUMN capability text NOT NULL DEFAULT 'graph_connect';
        ALTER TABLE agent.objective_transition ALTER COLUMN capability DROP DEFAULT;

        CREATE TABLE agent.capability_claim (
            turn_id uuid PRIMARY KEY REFERENCES agent.turn ON DELETE CASCADE,
            capability text NOT NULL CHECK (length(capability)>0),
            actor_key text,
            origin_turn uuid NOT NULL REFERENCES agent.turn ON DELETE CASCADE,
            answer_to uuid REFERENCES agent.objective_transition DEFERRABLE INITIALLY DEFERRED,
            grant_basis text NOT NULL CHECK (grant_basis IN ('instruction','preview','historical')),
            opening jsonb NOT NULL CHECK (
                jsonb_typeof(opening)='object'
                AND opening ?& ARRAY['attempt','receipt','execution']
                AND opening - ARRAY['attempt','receipt','execution','continuation'] = '{}'::jsonb
                AND jsonb_typeof(opening->'attempt')='number'
                AND jsonb_typeof(opening->'receipt')='object'
                AND jsonb_typeof(opening->'execution')='object'
            ),
            CHECK (grant_basis='historical' OR (actor_key IS NOT NULL AND length(actor_key)>0)),
            CHECK (NOT opening ? 'continuation' OR (
                answer_to IS NOT NULL AND opening #>> '{continuation,turn_id}'=turn_id::text
                AND opening #>> '{continuation,question_turn}'=answer_to::text
            ) IS TRUE)
        );

        -- Only a recorded continuation inherits the earlier grant. A new
        -- instruction can supersede a question without being its answer.
        INSERT INTO agent.capability_claim
            (turn_id, capability, actor_key, origin_turn, answer_to, grant_basis, opening)
        SELECT g.turn_id, 'graph_connect', COALESCE(c.actor_key, prior.actor_key),
               COALESCE((c.pending->>'origin_turn')::uuid,
                        CASE WHEN g.opening ? 'continuation'
                             THEN (prior.pending->>'origin_turn')::uuid ELSE g.turn_id END),
               g.answer_to,
               CASE WHEN COALESCE(c.actor_key, prior.actor_key) IS NULL
                    THEN 'historical' ELSE 'instruction' END, g.opening
          FROM agent.turn_graph_write g
          LEFT JOIN agent.objective_transition c ON c.turn_id=g.turn_id
          LEFT JOIN agent.objective_transition prior ON prior.turn_id=g.answer_to
         WHERE g.opening IS NOT NULL;
        ALTER TABLE agent.turn_graph_write DROP COLUMN opening, DROP COLUMN answer_to;

        DO $$ BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='dmb_app_runtime') THEN
            GRANT SELECT, INSERT ON agent.capability_claim TO dmb_app_runtime;
          END IF;
        END $$;
    """)


def downgrade():
    raise RuntimeError("Reverting the conversation claim would discard authorization history")
