"""Allow rejecting an identity set and looking up a new hint without a write grant."""
from alembic import op

revision = "20261216_0248"
down_revision = "20261215_0247"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        ALTER TABLE agent.turn_graph_write
        DROP CONSTRAINT turn_graph_write_opening_check,
        ADD CONSTRAINT turn_graph_write_opening_check CHECK (opening IS NULL OR (
            jsonb_typeof(opening) = 'object'
            AND opening ?& ARRAY['attempt','receipt','execution']
            AND opening - ARRAY['attempt','receipt','execution','continuation'] = '{}'::jsonb
            AND jsonb_typeof(opening->'attempt') = 'number'
            AND jsonb_typeof(opening->'receipt') = 'object'
            AND jsonb_typeof(opening->'execution') = 'object'
            AND (NOT opening ? 'continuation' OR (
                jsonb_typeof(opening->'continuation') = 'object'
                AND opening->'continuation' ?& ARRAY['turn_id','question_turn','change','participant']
                AND (opening->'continuation') - ARRAY['turn_id','question_turn','change','participant','replacement'] = '{}'::jsonb
                AND opening #>> '{continuation,turn_id}' = turn_id::text
                AND opening #>> '{continuation,question_turn}' = answer_to::text
                AND (opening->'continuation' ? 'replacement') = (opening #>> '{continuation,change}' = 'role')
                AND CASE opening #>> '{continuation,change}'
                    WHEN 'role' THEN jsonb_typeof(opening #> '{continuation,participant}') = 'string'
                        AND jsonb_typeof(opening #> '{continuation,replacement}') = 'string'
                        AND length(opening #>> '{continuation,replacement}') BETWEEN 1 AND 64
                    WHEN 'cancel' THEN opening #> '{continuation,participant}' = 'null'::jsonb
                    WHEN 'reject' THEN opening #> '{continuation,participant}' = 'null'::jsonb
                    WHEN 'search' THEN opening #> '{continuation,participant}' = 'null'::jsonb
                    WHEN 'unresolved' THEN opening #> '{continuation,participant}' = 'null'::jsonb
                    ELSE opening #>> '{continuation,change}' IN ('select','reverse')
                        AND jsonb_typeof(opening #> '{continuation,participant}') = 'string'
                END
            ) IS TRUE)
        ))
    """)


def downgrade():
    raise RuntimeError("Removing scoped decisions would discard saved Graph history")
