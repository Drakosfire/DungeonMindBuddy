"""Keep independent guest graph allocations and their source snapshots protected."""

from alembic import op

revision = "20261219_0280"
down_revision = "20261219_0279"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        -- A guest operation belongs to its session, never to the hosted
        -- owner of a source snapshot. Index by graph without reading cookies.
        CREATE FUNCTION application_state.guest_graph_id(k text, v text) RETURNS text
        LANGUAGE plpgsql IMMUTABLE STRICT SET search_path=pg_catalog AS $$
        BEGIN
            IF k='space_id' THEN RETURN v; END IF;
            IF k='source_snapshot' THEN
                -- Existing metadata is free text. The guest reader rejects
                -- malformed JSON before opening any source graph.
                BEGIN
                    RETURN v::json->>'space_id';
                EXCEPTION WHEN data_exception THEN
                    RETURN NULL;
                END;
            END IF;
            RETURN NULL;
        END $$;
        CREATE INDEX guest_graph_identity ON application_state.index_graph_bindings
            (application_state.guest_graph_id(key,value)) WHERE key IN ('space_id','source_snapshot');
        CREATE FUNCTION workspace.guest_graph_conflict(target text, native text) RETURNS boolean
        LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
            SELECT EXISTS (
                SELECT FROM application_state.index_graph_bindings
                WHERE key IN ('space_id','source_snapshot')
                  AND application_state.guest_graph_id(key,value)=native
                UNION ALL
                SELECT FROM application_state.index_graph_sessions
                WHERE session_id=CASE WHEN target ~ '^guest-[0-9a-f]{32}$' THEN substr(target,7)::uuid END
            )
        $$;
        CREATE FUNCTION workspace.guest_graph_blocked(actor text, target text, native text) RETURNS boolean
        LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
        BEGIN
            IF has_function_privilege('public','workspace.guest_graph_blocked(text,text,text)','EXECUTE') THEN
                RAISE insufficient_privilege USING MESSAGE='Guest graph permissions require restoration';
            END IF;
            IF NOT EXISTS (SELECT FROM workspace.managed_world w
                           JOIN workspace.world_native_binding b USING (world_id)
                           WHERE w.world_id=target AND w.owner_subject=actor
                             AND b.native_world_id=native AND b.status='active') THEN
                RETURN true;
            END IF;
            RETURN workspace.guest_graph_conflict(target,native);
        END $$;
        REVOKE EXECUTE ON FUNCTION workspace.guest_graph_blocked(text,text,text) FROM PUBLIC;
        DO $$ BEGIN
            IF EXISTS (SELECT FROM pg_roles WHERE rolname='dmb_app_runtime') THEN
                GRANT EXECUTE ON FUNCTION workspace.guest_graph_blocked(text,text,text),
                    application_state.guest_graph_id(text,text) TO dmb_app_runtime;
            END IF;
        END $$;

        CREATE FUNCTION workspace.guard_guest_graph() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
        DECLARE native text;
        BEGIN
            IF TG_RELID='application_state.index_graph_sessions'::regclass THEN
                PERFORM workspace.check_world_write('guest-' || replace(NEW.session_id::text,'-',''),false);
            ELSIF TG_RELID='application_state.index_graph_bindings'::regclass THEN
                native := application_state.guest_graph_id(NEW.key,NEW.value);
                IF native IS NULL OR native='' THEN
                    RAISE check_violation USING MESSAGE='Missing guest graph identity';
                END IF;
                PERFORM workspace.check_native_write(native);
            ELSE
                RAISE EXCEPTION 'Unexpected guest graph table';
            END IF;
            RETURN NULL;
        END $$;
        REVOKE EXECUTE ON FUNCTION workspace.guard_guest_graph() FROM PUBLIC;
        CREATE TRIGGER guard_guest_session AFTER INSERT OR UPDATE OF session_id
            ON application_state.index_graph_sessions
            FOR EACH ROW EXECUTE FUNCTION workspace.guard_guest_graph();
        CREATE TRIGGER guard_guest_binding AFTER INSERT OR UPDATE ON application_state.index_graph_bindings
            FOR EACH ROW WHEN (NEW.key IN ('space_id','source_snapshot'))
            EXECUTE FUNCTION workspace.guard_guest_graph();

        CREATE FUNCTION workspace.protect_guest_graph() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
        BEGIN
            IF NOT pg_try_advisory_xact_lock(hashtextextended('buddy-native:' || NEW.space_id,0)) THEN
                RAISE lock_not_available USING MESSAGE='Concurrent guest graph writer';
            END IF;
            IF workspace.guest_graph_conflict(NEW.world_id,NEW.space_id) THEN
                RAISE check_violation USING MESSAGE='Guest graph or snapshot is protected';
            END IF;
            RETURN NULL;
        END $$;
        REVOKE EXECUTE ON FUNCTION workspace.protect_guest_graph() FROM PUBLIC;
        CREATE TRIGGER protect_guest_graph AFTER INSERT ON workspace.purge_operation
            FOR EACH ROW WHEN (NEW.request->>'target_kind'='world')
            EXECUTE FUNCTION workspace.protect_guest_graph();
    """)


def downgrade():
    op.execute("""
        LOCK TABLE workspace.purge_operation IN SHARE MODE;
        DO $$ BEGIN
            IF EXISTS (SELECT FROM workspace.purge_operation WHERE request->>'target_kind'='world') THEN
                RAISE EXCEPTION 'Cannot remove guest protection after a World claim';
            END IF;
        END $$;
        DROP TRIGGER protect_guest_graph ON workspace.purge_operation;
        DROP FUNCTION workspace.protect_guest_graph();
        DROP TRIGGER guard_guest_session ON application_state.index_graph_sessions;
        DROP TRIGGER guard_guest_binding ON application_state.index_graph_bindings;
        DROP FUNCTION workspace.guard_guest_graph();
        DROP FUNCTION workspace.guest_graph_blocked(text,text,text);
        DROP FUNCTION workspace.guest_graph_conflict(text,text);
        DROP INDEX application_state.guest_graph_identity;
        DROP FUNCTION application_state.guest_graph_id(text,text);
    """)
