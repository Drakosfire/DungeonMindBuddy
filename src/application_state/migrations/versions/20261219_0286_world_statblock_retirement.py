"""Retire saved mechanics only after provider and local file acknowledgements."""

from alembic import op

revision = "20261219_0286"
down_revision = "20261219_0285"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        ALTER TABLE mechanics_revision.purge ADD COLUMN files_removed boolean NOT NULL DEFAULT false
            CHECK (NOT files_removed OR provider_confirmed);

        CREATE FUNCTION workspace.ack_world_statblock_files(op_id uuid, actor text, target text,
            original jsonb, manifest jsonb) RETURNS void
        LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
        BEGIN
            PERFORM 1 FROM workspace.purge_operation p
                JOIN workspace.managed_world w USING (world_id,owner_subject)
                JOIN workspace.world_native_binding b USING (world_id)
                WHERE p.operation_id=op_id AND p.owner_subject=actor AND p.world_id=target
                  AND p.request->>'target_kind'='world' AND p.receipt=original AND p.cleaned_at IS NULL
                  AND p.owner_preview->'statblock_files'=manifest AND jsonb_typeof(manifest)='object'
                  AND b.native_world_id=p.space_id AND b.status='active'
                FOR UPDATE OF p,w,b NOWAIT;
            IF NOT FOUND THEN
                RAISE check_violation USING MESSAGE='Expected current World and exact statblock file manifest';
            END IF;
            UPDATE mechanics_revision.purge SET files_removed=true
                WHERE world_operation_id=op_id AND world_id=target AND NOT files_removed;
        END $$;
        REVOKE EXECUTE ON FUNCTION workspace.ack_world_statblock_files FROM PUBLIC;
        DO $$ BEGIN
            IF EXISTS (SELECT FROM pg_roles WHERE rolname='dmb_app_runtime') THEN
                GRANT EXECUTE ON FUNCTION workspace.ack_world_statblock_files TO dmb_app_runtime;
            END IF;
        END $$;

        DROP TRIGGER fence_world_write ON mechanics_revision.purge;
        CREATE TRIGGER fence_world_write AFTER DELETE OR UPDATE OF statblock_id,world_id,draft_id,
            draft_version,expected_revision_id,world_operation_id ON mechanics_revision.purge
            FOR EACH ROW EXECUTE FUNCTION content.fence_world_write('direct');
        CREATE FUNCTION workspace.check_statblock_completion() RETURNS trigger
        LANGUAGE plpgsql SET search_path=pg_catalog AS $$
        BEGIN
            IF NEW.world_operation_id IS NULL THEN
                PERFORM workspace.check_world_write(NEW.world_id, false);
            ELSIF NOT NEW.complete OR NOT NEW.files_removed OR NOT EXISTS (
                SELECT FROM workspace.purge_operation p WHERE p.operation_id=NEW.world_operation_id
                    AND p.world_id=NEW.world_id AND p.receipt IS NOT NULL AND p.cleaned_at IS NOT NULL
                    AND p.phase_xid=pg_current_xact_id_if_assigned()
            ) THEN
                RAISE EXCEPTION 'World is pending removal or removed' USING ERRCODE='55000';
            END IF;
            RETURN NULL;
        END $$;
        REVOKE EXECUTE ON FUNCTION workspace.check_statblock_completion FROM PUBLIC;
        CREATE TRIGGER check_statblock_completion AFTER UPDATE OF complete ON mechanics_revision.purge
            FOR EACH ROW EXECUTE FUNCTION workspace.check_statblock_completion();

        CREATE FUNCTION workspace.retire_world_statblocks() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
        BEGIN
            IF TG_RELID <> 'workspace.purge_operation'::regclass OR OLD.receipt IS NULL
                OR OLD.cleaned_at IS NOT NULL OR NEW.cleaned_at IS NULL
                OR NEW.phase_xid IS DISTINCT FROM pg_current_xact_id_if_assigned() THEN
                RAISE check_violation USING MESSAGE='Expected terminal World receipt';
            END IF;
            WITH retired AS (
                UPDATE mechanics_revision.purge SET complete=true
                WHERE world_operation_id=NEW.operation_id AND world_id=NEW.world_id
                  AND files_removed AND provider_confirmed AND NOT complete
                RETURNING statblock_id,world_id,draft_id
            )
            DELETE FROM mechanics_revision.operation o USING retired r
                WHERE o.statblock_id=r.statblock_id AND o.world_id=r.world_id AND o.draft_id=r.draft_id;
            RETURN NULL;
        END $$;
        REVOKE EXECUTE ON FUNCTION workspace.retire_world_statblocks FROM PUBLIC;
        -- Run before claim_world_statblocks rejects any outstanding reservations.
        CREATE TRIGGER apply_world_statblock_retirement AFTER UPDATE OF cleaned_at ON workspace.purge_operation
            FOR EACH ROW WHEN (NEW.request->>'target_kind'='world')
            EXECUTE FUNCTION workspace.retire_world_statblocks();
    """)


def downgrade():
    op.execute("""
        LOCK TABLE workspace.purge_operation IN SHARE MODE;
        LOCK TABLE mechanics_revision.purge IN ACCESS EXCLUSIVE MODE;
        DO $$ BEGIN
            IF EXISTS (SELECT FROM mechanics_revision.purge WHERE files_removed) THEN
                RAISE EXCEPTION 'Cannot discard statblock file acknowledgements';
            END IF;
        END $$;
        DROP TRIGGER apply_world_statblock_retirement ON workspace.purge_operation;
        DROP FUNCTION workspace.retire_world_statblocks();
        DROP TRIGGER check_statblock_completion ON mechanics_revision.purge;
        DROP FUNCTION workspace.check_statblock_completion();
        DROP TRIGGER fence_world_write ON mechanics_revision.purge;
        CREATE TRIGGER fence_world_write AFTER DELETE OR UPDATE OF statblock_id,world_id,draft_id,
            draft_version,expected_revision_id,complete,world_operation_id ON mechanics_revision.purge
            FOR EACH ROW EXECUTE FUNCTION content.fence_world_write('direct');
        DROP FUNCTION workspace.ack_world_statblock_files;
        ALTER TABLE mechanics_revision.purge DROP COLUMN files_removed;
    """)
