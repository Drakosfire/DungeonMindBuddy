"""Retain consumed first-save identities independently of document lifetime."""
from alembic import op

revision = "20261212_0244"
down_revision = "20261212_0243"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("CREATE TABLE content.first_save_allocation (document_id uuid PRIMARY KEY)")


def downgrade():
    raise RuntimeError("Dropping consumed identities could resurrect deleted documents")
