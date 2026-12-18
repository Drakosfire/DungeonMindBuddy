"""Reserve exact Players requests before publishing PC identities."""
from alembic import op

revision = "20261218_0254"
down_revision = "20261218_0253"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE public.player_sheet_save (
            world_id text NOT NULL,
            native_world_id text NOT NULL,
            operation_id uuid NOT NULL,
            request_hash text NOT NULL,
            PRIMARY KEY (world_id, native_world_id, operation_id)
        )
    """)


def downgrade():
    raise RuntimeError("Keep save reservations during forward recovery.")
