"""Keep confirmed native purge identity through local World removal."""

from alembic import op

revision = "20261212_0242"
down_revision = "20261212_0241"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE workspace.purge_operation (
            operation_id uuid PRIMARY KEY,
            owner_subject text NOT NULL CHECK (btrim(owner_subject) <> ''),
            world_id text NOT NULL CHECK (btrim(world_id) <> ''),
            space_id text NOT NULL CHECK (btrim(space_id) <> ''),
            request jsonb NOT NULL,
            native_preview jsonb NOT NULL,
            owner_preview jsonb NOT NULL,
            confirmation jsonb NOT NULL,
            request_sha256 text NOT NULL CHECK (request_sha256 ~ '^[0-9a-f]{64}$'),
            preview_sha256 text NOT NULL CHECK (preview_sha256 ~ '^[0-9a-f]{64}$'),
            purge_id text NOT NULL UNIQUE CHECK (purge_id ~ '^purge:[0-9a-f]{64}$'),
            confirmed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            acknowledgement_sha256 text CHECK (acknowledgement_sha256 ~ '^[0-9a-f]{64}$'),
            receipt jsonb,
            phase_xid xid8 NOT NULL,
            cleaned_at timestamptz,
            CHECK (request @> jsonb_build_object(
                'operation_id', operation_id::text, 'owner_subject', owner_subject,
                'managed_world_id', world_id, 'space_id', space_id)),
            CHECK (jsonb_typeof(native_preview) = 'object' AND native_preview <> '{}'::jsonb),
            CHECK (jsonb_typeof(owner_preview) = 'object' AND owner_preview <> '{}'::jsonb),
            CHECK (jsonb_typeof(confirmation) = 'object' AND confirmation <> '{}'::jsonb),
            CHECK (receipt IS NULL OR receipt @> jsonb_build_object(
                'request_sha256', request_sha256, 'preview_sha256', preview_sha256,
                'purge_id', purge_id)),
            CHECK (cleaned_at IS NULL OR receipt IS NOT NULL)
        );
        CREATE UNIQUE INDEX purge_pending_world ON workspace.purge_operation(world_id)
            WHERE cleaned_at IS NULL;
        CREATE UNIQUE INDEX purge_pending_space ON workspace.purge_operation(space_id)
            WHERE cleaned_at IS NULL;

        CREATE FUNCTION workspace.advance_purge_operation() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            IF TG_OP = 'INSERT' THEN
                NEW.phase_xid := pg_current_xact_id();
                IF NEW.acknowledgement_sha256 IS NOT NULL OR NEW.receipt IS NOT NULL OR NEW.cleaned_at IS NOT NULL THEN
                    RAISE EXCEPTION 'Purge must start pending';
                END IF;
            ELSIF OLD.phase_xid = pg_current_xact_id()
                OR OLD.cleaned_at IS NOT NULL
                OR (to_jsonb(OLD) - 'receipt' - 'cleaned_at' - 'acknowledgement_sha256') IS DISTINCT FROM
                   (to_jsonb(NEW) - 'receipt' - 'cleaned_at' - 'acknowledgement_sha256')
                OR (OLD.acknowledgement_sha256 IS NOT NULL AND
                    NEW.acknowledgement_sha256 IS DISTINCT FROM OLD.acknowledgement_sha256)
                OR (OLD.acknowledgement_sha256 IS NULL AND NEW.receipt IS NOT NULL)
                OR (OLD.receipt IS NOT NULL AND NEW.receipt IS DISTINCT FROM OLD.receipt)
                OR (OLD.receipt IS NULL AND NEW.cleaned_at IS NOT NULL) THEN
                RAISE EXCEPTION 'Invalid purge operation transition';
            ELSE
                NEW.phase_xid := pg_current_xact_id();
            END IF;
            RETURN NEW;
        END $$;
        CREATE TRIGGER advance_purge_operation BEFORE INSERT OR UPDATE
            ON workspace.purge_operation FOR EACH ROW
            EXECUTE FUNCTION workspace.advance_purge_operation();

        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'dmb_app_runtime') THEN
                GRANT SELECT, INSERT, UPDATE (acknowledgement_sha256, receipt, cleaned_at)
                    ON workspace.purge_operation TO dmb_app_runtime;
            END IF;
        END $$;
    """)


def downgrade():
    raise RuntimeError("Confirmed purge operations require forward recovery")
