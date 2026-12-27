"""Retain synthesis between the historical scan's two guarded model steps."""

from alembic import op

revision = "20261226_0302"
down_revision = "20261226_0301"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        ALTER TABLE loose_ends.history_scan
            ADD COLUMN synthesis_draft jsonb CHECK (jsonb_typeof(synthesis_draft) = 'object'),
            ADD COLUMN link_review_usage jsonb;
    """)


def downgrade():
    raise RuntimeError("Historical link review requires forward recovery")
