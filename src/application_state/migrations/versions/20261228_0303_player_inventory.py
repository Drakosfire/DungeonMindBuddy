"""Append item observations with the private Players sheet lifecycle."""

from alembic import op

revision = "20261228_0303"
down_revision = "20261226_0302"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE public.player_inventory_observation (
            world_id text NOT NULL, native_world_id text NOT NULL,
            binding_version bigint NOT NULL CHECK (binding_version>0),
            pc_id text NOT NULL, campaign text NOT NULL,
            version bigint NOT NULL CHECK (version>0),
            sheet_revision integer NOT NULL, graph_revision text NOT NULL,
            operation_id uuid NOT NULL, payload jsonb NOT NULL CHECK (jsonb_typeof(payload)='object'),
            created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            PRIMARY KEY (world_id,native_world_id,binding_version,pc_id,campaign,version),
            UNIQUE (world_id,native_world_id,binding_version,pc_id,campaign,operation_id),
            FOREIGN KEY (world_id,native_world_id,pc_id,sheet_revision)
                REFERENCES public.player_sheet_revision ON DELETE CASCADE
        );
        CREATE TRIGGER fence_world_write AFTER INSERT OR UPDATE OR DELETE ON public.player_inventory_observation
            FOR EACH ROW EXECUTE FUNCTION content.fence_world_write('direct');
        REVOKE ALL ON public.player_inventory_observation FROM PUBLIC;
        DO $$ BEGIN
            IF EXISTS (SELECT FROM pg_roles WHERE rolname='dmb_app_runtime') THEN
                GRANT USAGE ON SCHEMA public TO dmb_app_runtime;
                REVOKE ALL ON public.player_inventory_observation FROM dmb_app_runtime;
                GRANT SELECT, INSERT ON public.player_inventory_observation TO dmb_app_runtime;
            END IF;
        END $$;
    """)


def downgrade():
    raise RuntimeError("Preserve private item evidence with forward recovery.")
