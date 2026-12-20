"""Checkpoint provider success without releasing the local deletion fence."""

from alembic import op

revision = "20261219_0285"
down_revision = "20261219_0284"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        ALTER TABLE mechanics_revision.purge ADD COLUMN provider_confirmed boolean NOT NULL DEFAULT false
            CHECK (NOT provider_confirmed OR world_operation_id IS NOT NULL);
        DROP TRIGGER fence_world_write ON mechanics_revision.purge;
        CREATE TRIGGER fence_world_write AFTER DELETE OR UPDATE OF statblock_id,world_id,draft_id,
            draft_version,expected_revision_id,complete,world_operation_id ON mechanics_revision.purge
            FOR EACH ROW EXECUTE FUNCTION content.fence_world_write('direct');

        CREATE FUNCTION workspace.ack_world_statblock(op_id uuid, actor text, target text,
            original jsonb, identity_key text, revision_key text) RETURNS void
        LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
        BEGIN
            PERFORM 1 FROM workspace.purge_operation p
                JOIN workspace.managed_world w USING (world_id,owner_subject)
                JOIN workspace.world_native_binding b USING (world_id)
                WHERE p.operation_id=op_id AND p.owner_subject=actor AND p.world_id=target
                  AND p.request->>'target_kind'='world' AND p.receipt=original AND p.cleaned_at IS NULL
                  AND b.native_world_id=p.space_id AND b.status='active'
                FOR SHARE OF p,w,b NOWAIT;
            IF NOT FOUND THEN
                RAISE check_violation USING MESSAGE='Expected current World and verified receipt';
            END IF;
            UPDATE mechanics_revision.purge SET provider_confirmed=true
                WHERE world_operation_id=op_id AND world_id=target AND NOT complete
                  AND statblock_id=identity_key AND expected_revision_id=revision_key;
            IF NOT FOUND THEN
                RAISE check_violation USING MESSAGE='Expected exact reserved statblock revision';
            END IF;
        END $$;
        REVOKE EXECUTE ON FUNCTION workspace.ack_world_statblock FROM PUBLIC;
        DO $$ BEGIN
            IF EXISTS (SELECT FROM pg_roles WHERE rolname='dmb_app_runtime') THEN
                REVOKE UPDATE ON mechanics_revision.purge FROM dmb_app_runtime;
                GRANT EXECUTE ON FUNCTION workspace.ack_world_statblock TO dmb_app_runtime;
            END IF;
        END $$;
    """)


def downgrade():
    op.execute("""
        LOCK TABLE mechanics_revision.purge IN ACCESS EXCLUSIVE MODE;
        DO $$ BEGIN
            IF EXISTS (SELECT FROM mechanics_revision.purge WHERE provider_confirmed) THEN
                RAISE EXCEPTION 'Cannot discard statblock provider acknowledgements';
            END IF;
        END $$;
        DROP FUNCTION workspace.ack_world_statblock;
        DROP TRIGGER fence_world_write ON mechanics_revision.purge;
        CREATE TRIGGER fence_world_write AFTER UPDATE OR DELETE ON mechanics_revision.purge
            FOR EACH ROW EXECUTE FUNCTION content.fence_world_write('direct');
        ALTER TABLE mechanics_revision.purge DROP COLUMN provider_confirmed;
    """)
