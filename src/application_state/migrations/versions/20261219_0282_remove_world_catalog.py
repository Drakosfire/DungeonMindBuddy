"""Allow exact terminal catalog cleanup without granting general table deletion."""

from alembic import op

revision = "20261219_0282"
down_revision = "20261219_0281"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        -- The runtime has SELECT and INSERT on admission. FOR SHARE needs
        -- UPDATE authority, which must not be handed to the calling role.
        CREATE FUNCTION workspace.lock_world_admission(actor text, target text) RETURNS boolean
        LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
        DECLARE admitted boolean;
        BEGIN
            IF NOT EXISTS (SELECT FROM workspace.managed_world WHERE world_id=target AND owner_subject=actor) THEN
                RETURN false;
            END IF;
            SELECT creator_subject=actor AND revoked_at IS NULL INTO admitted
                FROM workspace.hosted_world_admission WHERE world_id=target FOR SHARE NOWAIT;
            IF NOT FOUND THEN RETURN true; END IF;
            RETURN admitted AND EXISTS (
                SELECT FROM workspace.hosted_world_creation_policy WHERE singleton AND enabled FOR SHARE NOWAIT
            );
        END $$;
        REVOKE EXECUTE ON FUNCTION workspace.lock_world_admission(text,text) FROM PUBLIC;

        CREATE FUNCTION workspace.remove_world_catalog(op_id uuid, actor text, target text,
                                                        native text, catalog_rev bigint, binding_rev bigint)
        RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
        BEGIN
            PERFORM 1 FROM workspace.purge_operation p
            JOIN workspace.managed_world w USING (world_id,owner_subject)
            JOIN workspace.world_native_binding b USING (world_id)
            WHERE p.operation_id=op_id AND p.owner_subject=actor AND p.world_id=target AND p.space_id=native
              AND p.request->>'target_kind'='world' AND p.receipt IS NOT NULL AND p.cleaned_at IS NOT NULL
              AND p.phase_xid=pg_current_xact_id_if_assigned()
              AND w.revision=catalog_rev AND b.binding_version=binding_rev
              AND b.native_world_id=native AND b.status='active'
            FOR UPDATE OF p,w,b NOWAIT;
            IF NOT FOUND THEN
                RAISE check_violation USING MESSAGE='Expected current terminal World binding';
            END IF;

            -- The managed row lock excludes Create's EXCLUSIVE table lock.
            -- Retain the owner-scoped replay key without reserving name or quota.
            PERFORM 1 FROM workspace.hosted_world_admission WHERE world_id=target FOR UPDATE NOWAIT;
            IF FOUND THEN
                IF NOT EXISTS (
                    SELECT FROM workspace.hosted_world_admission a
                    JOIN workspace.hosted_world_creation_policy c ON c.singleton
                    WHERE a.world_id=target AND a.creator_subject=actor AND a.revoked_at IS NULL AND c.enabled
                    FOR SHARE OF c NOWAIT
                ) THEN
                    RAISE check_violation USING MESSAGE='World admission changed';
                END IF;
                UPDATE workspace.hosted_world_creation_receipt SET world_id=NULL
                    WHERE world_id=target AND creator_subject=actor;
                DELETE FROM workspace.hosted_world_admission WHERE world_id=target AND creator_subject=actor;
            END IF;
            DELETE FROM workspace.world_native_binding WHERE world_id=target AND native_world_id=native;
            DELETE FROM workspace.managed_world WHERE world_id=target AND owner_subject=actor;
            IF NOT FOUND THEN
                RAISE check_violation USING MESSAGE='World catalog removal did not complete';
            END IF;
        END $$;
        REVOKE EXECUTE ON FUNCTION workspace.remove_world_catalog(uuid,text,text,text,bigint,bigint) FROM PUBLIC;
        DO $$ BEGIN
            IF EXISTS (SELECT FROM pg_roles WHERE rolname='dmb_app_runtime') THEN
                GRANT EXECUTE ON FUNCTION workspace.lock_world_admission(text,text) TO dmb_app_runtime;
                GRANT EXECUTE ON FUNCTION workspace.remove_world_catalog(uuid,text,text,text,bigint,bigint)
                    TO dmb_app_runtime;
            END IF;
        END $$;
    """)


def downgrade():
    op.execute("DROP FUNCTION workspace.lock_world_admission(text,text)")
    op.execute("DROP FUNCTION workspace.remove_world_catalog(uuid,text,text,text,bigint,bigint)")
