"""Private Players sources and append-only character revisions."""
from alembic import op

revision = "20261218_0253"
down_revision = "20261217_0252"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE public.player_sheet_source (
            world_id text NOT NULL,
            native_world_id text NOT NULL,
            digest text NOT NULL,
            pdf bytea NOT NULL CHECK (octet_length(pdf) BETWEEN 5 AND 20971520),
            PRIMARY KEY (world_id, native_world_id, digest)
        );
        CREATE TABLE public.player_sheet_revision (
            world_id text NOT NULL,
            native_world_id text NOT NULL,
            pc_id text NOT NULL,
            revision integer NOT NULL CHECK (revision > 0),
            operation_id uuid NOT NULL,
            digest text NOT NULL,
            sheet jsonb NOT NULL,
            created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            PRIMARY KEY (world_id, native_world_id, pc_id, revision),
            UNIQUE (world_id, native_world_id, operation_id),
            FOREIGN KEY (world_id, native_world_id, digest)
                REFERENCES public.player_sheet_source
        );
    """)


def downgrade():
    raise RuntimeError("Preserve private player sheets with forward recovery.")
