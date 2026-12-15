"""Preserve the governed opening when a turn transfers to the Graph owner."""
from alembic import op

revision = "20261215_0245"
down_revision = "20261212_0244"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        ALTER TABLE agent.turn_graph_write ADD COLUMN opening jsonb
        CHECK (opening IS NULL OR (
            jsonb_typeof(opening) = 'object'
            AND opening ?& ARRAY['attempt','receipt','execution']
            AND opening - ARRAY['attempt','receipt','execution'] = '{}'::jsonb
            AND jsonb_typeof(opening->'attempt') = 'number'
            AND jsonb_typeof(opening->'receipt') = 'object'
            AND jsonb_typeof(opening->'execution') = 'object'
        ))
    """)


def downgrade():
    raise RuntimeError("Dropping the Graph opening would discard saved decision evidence")
