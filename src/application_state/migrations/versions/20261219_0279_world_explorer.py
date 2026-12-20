"""Retire Explorer history by managed identity after native verification."""

from alembic import op

revision = "20261219_0279"
down_revision = "20261219_0278"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE INDEX explorer_by_world ON application_state.native_graph_explorer_operations(managed_world_id);
        CREATE INDEX explorer_unknown_native ON application_state.native_graph_explorer_operations(native_world_id)
            WHERE status='unknown';

        CREATE FUNCTION workspace.explorer_conflict(target text, native text) RETURNS boolean
        LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
            SELECT EXISTS (SELECT FROM application_state.native_graph_explorer_operations
                WHERE status='unknown' AND (managed_world_id=target OR native_world_id=native))
        $$;
        DO $$ BEGIN
            IF EXISTS (SELECT FROM pg_roles WHERE rolname='dmb_app_runtime') THEN
                GRANT EXECUTE ON FUNCTION workspace.explorer_conflict(text,text) TO dmb_app_runtime;
            END IF;
        END $$;

        CREATE FUNCTION workspace.check_native_write(native text) RETURNS void
        LANGUAGE plpgsql SET search_path=pg_catalog AS $$
        BEGIN
            IF current_setting('transaction_isolation') <> 'read committed'
               OR NOT pg_try_advisory_xact_lock_shared(hashtextextended('buddy-native:' || native,0)) THEN
                RAISE lock_not_available USING MESSAGE='Native World is being claimed';
            END IF;
            IF EXISTS (SELECT FROM workspace.purge_operation
                       WHERE request->>'target_kind'='world' AND space_id=native) THEN
                RAISE object_not_in_prerequisite_state USING MESSAGE='Native World pending removal or removed';
            END IF;
        END $$;
        REVOKE EXECUTE ON FUNCTION workspace.check_native_write(text) FROM PUBLIC;

        CREATE FUNCTION workspace.guard_explorer_write() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
        BEGIN
            IF TG_OP<>'INSERT' THEN
                PERFORM workspace.check_world_write(OLD.managed_world_id,TG_OP='DELETE');
                IF TG_OP='UPDATE' THEN PERFORM workspace.check_native_write(OLD.native_world_id); END IF;
            END IF;
            IF TG_OP<>'DELETE' THEN
                PERFORM workspace.check_world_write(NEW.managed_world_id,false);
                PERFORM workspace.check_native_write(NEW.native_world_id);
            END IF;
            RETURN NULL;
        END $$;
        REVOKE EXECUTE ON FUNCTION workspace.guard_explorer_write() FROM PUBLIC;
        CREATE TRIGGER guard_explorer_write AFTER INSERT OR UPDATE OR DELETE
            ON application_state.native_graph_explorer_operations
            FOR EACH ROW EXECUTE FUNCTION workspace.guard_explorer_write();

        CREATE FUNCTION workspace.guard_world_explorer() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
        BEGIN
            IF TG_RELID <> 'workspace.purge_operation'::regclass
               OR NEW.request->>'target_kind' IS DISTINCT FROM 'world'
               OR NEW.phase_xid IS DISTINCT FROM pg_current_xact_id_if_assigned() THEN
                RAISE EXCEPTION 'Expected current World operation';
            END IF;
            IF NOT pg_try_advisory_xact_lock(hashtextextended('buddy-native:' || NEW.space_id,0)) THEN
                RAISE lock_not_available USING MESSAGE='Concurrent native graph writer';
            END IF;
            IF workspace.explorer_conflict(NEW.world_id,NEW.space_id) THEN
                RAISE check_violation USING MESSAGE='Resolve uncertain Explorer operation before World removal';
            END IF;
            IF TG_OP='INSERT' THEN RETURN NULL; END IF;
            IF OLD.cleaned_at IS NOT NULL OR NEW.cleaned_at IS NULL OR OLD.receipt IS NULL THEN
                RAISE EXCEPTION 'Expected terminal World operation';
            END IF;
            IF NOT EXISTS (SELECT FROM application_state.native_graph_explorer_operations
                           WHERE managed_world_id=NEW.world_id) THEN RETURN NULL; END IF;
            PERFORM 1 FROM workspace.managed_world w JOIN workspace.world_native_binding b USING (world_id)
                WHERE w.world_id=NEW.world_id AND w.owner_subject=NEW.owner_subject
                  AND b.native_world_id=NEW.space_id AND b.status='active'
                FOR UPDATE OF w,b NOWAIT;
            IF NOT FOUND THEN
                RAISE check_violation USING MESSAGE='Explorer World binding changed';
            END IF;
            DELETE FROM application_state.native_graph_explorer_operations WHERE managed_world_id=NEW.world_id;
            RETURN NULL;
        END $$;
        REVOKE EXECUTE ON FUNCTION workspace.guard_world_explorer() FROM PUBLIC;
        CREATE TRIGGER guard_world_explorer AFTER INSERT OR UPDATE OF cleaned_at ON workspace.purge_operation
            FOR EACH ROW WHEN (NEW.request->>'target_kind'='world')
            EXECUTE FUNCTION workspace.guard_world_explorer();
    """)


def downgrade():
    op.execute("""
        LOCK TABLE workspace.purge_operation IN SHARE MODE;
        DO $$ BEGIN
            IF EXISTS (SELECT FROM workspace.purge_operation WHERE request->>'target_kind'='world') THEN
                RAISE EXCEPTION 'Cannot remove Explorer protection after a World claim';
            END IF;
        END $$;
        DROP TRIGGER guard_world_explorer ON workspace.purge_operation;
        DROP FUNCTION workspace.guard_world_explorer();
        DROP TRIGGER guard_explorer_write ON application_state.native_graph_explorer_operations;
        DROP FUNCTION workspace.guard_explorer_write();
        DROP FUNCTION workspace.check_native_write(text);
        DROP FUNCTION workspace.explorer_conflict(text,text);
        DROP INDEX application_state.explorer_unknown_native;
        DROP INDEX application_state.explorer_by_world;
    """)
