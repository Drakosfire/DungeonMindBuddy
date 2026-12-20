"""Release an unacknowledged World claim only after verified native cancellation."""

from alembic import op

revision = "20261219_0289"
down_revision = "20261219_0288"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE workspace.world_cancellation (
            operation_id uuid PRIMARY KEY,
            purge_id text NOT NULL UNIQUE,
            owner_subject text NOT NULL,
            world_id text NOT NULL,
            space_id text NOT NULL,
            proof jsonb NOT NULL,
            cancelled_at timestamptz NOT NULL DEFAULT clock_timestamp()
        );
        REVOKE ALL ON workspace.world_cancellation FROM PUBLIC;

        -- After the unique checks, a fresh snapshot sees even an archive
        -- committed while this INSERT waited on the old journal entry.
        CREATE FUNCTION workspace.reject_cancelled_operation() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
        BEGIN
            IF current_setting('transaction_isolation') <> 'read committed'
               OR EXISTS (SELECT FROM workspace.world_cancellation
                          WHERE operation_id=NEW.operation_id OR purge_id=NEW.purge_id) THEN
                RAISE check_violation USING MESSAGE='Expected a fresh purge operation';
            END IF;
            RETURN NULL;
        END $$;
        REVOKE EXECUTE ON FUNCTION workspace.reject_cancelled_operation FROM PUBLIC;
        CREATE TRIGGER reject_cancelled_operation AFTER INSERT ON workspace.purge_operation
            FOR EACH ROW EXECUTE FUNCTION workspace.reject_cancelled_operation();

        -- The host independently verifies Core's decision under the owner
        -- guard. This function binds that proof to the still-pending claim.
        CREATE FUNCTION workspace.release_world_claim(op_id uuid, actor text, target text, evidence jsonb)
        RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
        DECLARE claim workspace.purge_operation%ROWTYPE;
        BEGIN
            IF has_function_privilege('public','workspace.release_world_claim(uuid,text,text,jsonb)','EXECUTE') THEN
                RAISE insufficient_privilege USING MESSAGE='World cancellation permissions require restoration';
            END IF;
            IF current_setting('transaction_isolation') <> 'read committed'
               OR NOT pg_try_advisory_xact_lock(hashtextextended('buddy-world:' || target,0)) THEN
                RAISE lock_not_available USING MESSAGE='World claim is busy';
            END IF;
            SELECT p.* INTO claim FROM workspace.purge_operation p
            JOIN workspace.managed_world w USING (world_id,owner_subject)
            JOIN workspace.world_native_binding b USING (world_id)
            WHERE p.operation_id=op_id AND p.owner_subject=actor AND p.world_id=target
              AND p.phase_xid IS DISTINCT FROM pg_current_xact_id_if_assigned()
              AND p.acknowledgement_sha256 IS NULL AND p.receipt IS NULL AND p.cleaned_at IS NULL
              AND p.space_id=b.native_world_id
              AND p.request @> jsonb_build_object('target_kind','world','target_id',p.space_id,
                    'binding_version',b.binding_version,'catalog_revision',w.revision)
              AND ((b.status='active' AND NOT (p.request ? 'absent_provisioning_id')
                    AND jsonb_typeof(p.request->'expected_revision_id')='string')
                OR (b.status='provisioning' AND b.provisioning_id IS NOT NULL
                    AND NOT (p.request ? 'expected_revision_id')
                    AND p.request @> jsonb_build_object('absent_provisioning_id',b.provisioning_id)))
            FOR UPDATE OF p,w,b NOWAIT;
            IF NOT FOUND OR evidence IS DISTINCT FROM jsonb_build_object(
                'schema_version','dm_deletion_cancellation_v1',
                'operation_id',op_id::text,'purge_id',claim.purge_id,
                'request_sha256',claim.request_sha256,'preview_sha256',claim.preview_sha256) THEN
                RAISE check_violation USING MESSAGE='Expected cancellation of the exact pending World claim';
            END IF;
            INSERT INTO workspace.world_cancellation
                (operation_id,purge_id,owner_subject,world_id,space_id,proof)
            VALUES (op_id,claim.purge_id,actor,target,claim.space_id,evidence);

            -- Release only untouched reservations. Any progressed reservation
            -- or image/conversation cleanup reference keeps its foreign key
            -- and aborts the whole transition. AFTER triggers see both deletes.
            WITH released AS (
                DELETE FROM mechanics_revision.purge
                WHERE world_operation_id=op_id AND world_id=target
                  AND NOT provider_confirmed AND NOT files_removed AND NOT complete
                RETURNING statblock_id
            )
            DELETE FROM workspace.purge_operation WHERE operation_id=op_id;
        END $$;
        REVOKE EXECUTE ON FUNCTION workspace.release_world_claim FROM PUBLIC;
        DO $$ BEGIN
            IF EXISTS (SELECT FROM pg_roles WHERE rolname='dmb_app_runtime') THEN
                REVOKE EXECUTE ON FUNCTION workspace.release_world_claim FROM dmb_app_runtime;
                REVOKE ALL ON workspace.world_cancellation FROM dmb_app_runtime;
                GRANT SELECT ON workspace.world_cancellation TO dmb_app_runtime;
            END IF;
        END $$;
    """)


def downgrade():
    op.execute("""
        LOCK TABLE workspace.world_cancellation IN ACCESS EXCLUSIVE MODE;
        DO $$ BEGIN
            IF EXISTS (SELECT FROM workspace.world_cancellation) THEN
                RAISE EXCEPTION 'Cannot discard terminal World cancellations';
            END IF;
        END $$;
        DROP FUNCTION workspace.release_world_claim;
        DROP TRIGGER reject_cancelled_operation ON workspace.purge_operation;
        DROP FUNCTION workspace.reject_cancelled_operation;
        DROP TABLE workspace.world_cancellation;
    """)
