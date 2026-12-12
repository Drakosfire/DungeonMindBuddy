"""Record the source session for saved recap pages."""

from alembic import op

revision = "20261211_0237"
down_revision = "20261211_0236"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        ALTER TABLE content.page_metadata
            ADD COLUMN recap_campaign_id text CHECK (recap_campaign_id ~ '^[A-Za-z0-9][A-Za-z0-9._-]*$'),
            ADD COLUMN recap_session integer CHECK (recap_session > 0),
            ADD CONSTRAINT recap_source_binding_pair
                CHECK ((recap_campaign_id IS NULL) = (recap_session IS NULL))
    """)


def downgrade():
    raise RuntimeError("Saved recap sessions require forward recovery")
