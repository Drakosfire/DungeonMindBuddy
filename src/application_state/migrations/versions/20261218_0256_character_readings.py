"""Private drafts and immutable decisions scoped to a specific sheet revision."""

from alembic import op

revision = "20261218_0256"
down_revision = "20261218_0255"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE public.character_draft (
            world_id text NOT NULL,
            native_world_id text NOT NULL,
            pc_id text NOT NULL,
            revision integer NOT NULL,
            owner_id text NOT NULL,
            base text NOT NULL,
            original jsonb NOT NULL,
            created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            PRIMARY KEY (world_id,native_world_id,pc_id,revision,owner_id,base),
            FOREIGN KEY (world_id,native_world_id,pc_id,revision)
                REFERENCES public.player_sheet_revision
        );
        CREATE TABLE public.character_decision (
            world_id text NOT NULL,
            native_world_id text NOT NULL,
            pc_id text NOT NULL,
            revision integer NOT NULL,
            owner_id text NOT NULL,
            base text NOT NULL,
            sequence integer NOT NULL CHECK (sequence > 0),
            version text NOT NULL,
            operation_id uuid NOT NULL,
            decision jsonb NOT NULL,
            PRIMARY KEY (world_id,native_world_id,pc_id,revision,owner_id,sequence),
            UNIQUE (world_id,native_world_id,owner_id,operation_id),
            UNIQUE (world_id,native_world_id,pc_id,revision,owner_id,version),
            FOREIGN KEY (world_id,native_world_id,pc_id,revision,owner_id,base)
                REFERENCES public.character_draft
        );
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='dmb_app_runtime') THEN
                REVOKE ALL ON public.character_draft, public.character_decision FROM dmb_app_runtime;
                GRANT SELECT, INSERT ON public.character_draft, public.character_decision TO dmb_app_runtime;
            END IF;
        END $$;
    """)


def downgrade():
    raise RuntimeError("Retain character decisions during forward recovery.")
