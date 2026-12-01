"""Fence older App readers after the serving and main schema convergence."""

revision = "20261201_0224"
down_revision = "20261130_0210"
branch_labels = None
depends_on = None


def upgrade():
    pass


def downgrade():
    raise RuntimeError("Use forward recovery with the reconciled App schema")
