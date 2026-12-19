"""Retain the owner's creation key after verified removal of a hosted World."""

from alembic import op

revision = "20261219_0260"
down_revision = "20261219_0259"
branch_labels = None
depends_on = None


def upgrade():
    # Keep ON DELETE RESTRICT. Cleanup must explicitly detach a verified receipt
    # in the same transaction that removes the admission and the catalog row.
    op.execute("ALTER TABLE workspace.hosted_world_creation_receipt ALTER COLUMN world_id DROP NOT NULL")


def downgrade():
    # PostgreSQL refuses this if even one detached receipt exists.
    op.execute("ALTER TABLE workspace.hosted_world_creation_receipt ALTER COLUMN world_id SET NOT NULL")
