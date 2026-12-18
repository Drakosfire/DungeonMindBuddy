"""Permit the hosted App role to read and append private player records."""
from alembic import op

revision = "20261218_0255"
down_revision = "20261218_0254"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'dmb_app_runtime') THEN
                GRANT USAGE ON SCHEMA public TO dmb_app_runtime;
                REVOKE ALL ON public.player_sheet_source, public.player_sheet_revision,
                    public.player_sheet_save FROM dmb_app_runtime;
                GRANT SELECT, INSERT ON public.player_sheet_source, public.player_sheet_revision,
                    public.player_sheet_save TO dmb_app_runtime;
            END IF;
        END $$;
    """)


def downgrade():
    raise RuntimeError("Retain player sheet access controls during forward recovery.")
