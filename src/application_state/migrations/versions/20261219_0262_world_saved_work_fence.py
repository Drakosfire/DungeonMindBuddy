"""Serialize saved work and working copies with an exact World claim."""

from alembic import op

revision = "20261219_0262"
down_revision = "20261219_0261"
branch_labels = None
depends_on = None

_TABLES = {
    "work_object": "direct",
    "work_revision": "direct",
    "connected_page_operation": "direct",
    "page_metadata": "object",
    "page_layout_writer_profile": "object",
    "working_copy": "object",
    "page_presentation": "revision",
}


def upgrade():
    op.execute("""
        CREATE INDEX world_purge_by_identity ON workspace.purge_operation (world_id)
            WHERE request->>'target_kind' = 'world';

        CREATE FUNCTION workspace.lock_world_claim() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog AS $$
        BEGIN
            IF current_setting('transaction_isolation') <> 'read committed'
               OR NOT pg_try_advisory_xact_lock(hashtextextended('buddy-world:' || NEW.world_id, 0)) THEN
                RAISE EXCEPTION 'World has a concurrent writer' USING ERRCODE = '55P03';
            END IF;
            RETURN NEW;
        END $$;
        CREATE TRIGGER lock_world_claim BEFORE INSERT ON workspace.purge_operation
            FOR EACH ROW WHEN (NEW.request->>'target_kind' = 'world')
            EXECUTE FUNCTION workspace.lock_world_claim();

        CREATE FUNCTION workspace.check_world_write(target text, removing boolean) RETURNS void
        LANGUAGE plpgsql VOLATILE SET search_path = pg_catalog AS $$
        BEGIN
            IF target IS NULL THEN RETURN; END IF;
            IF current_setting('transaction_isolation') <> 'read committed'
               OR NOT pg_try_advisory_xact_lock_shared(hashtextextended('buddy-world:' || target, 0)) THEN
                RAISE EXCEPTION 'World is being claimed' USING ERRCODE = '55P03';
            END IF;
            -- VOLATILE obtains a new snapshot here. Only the transaction
            -- finishing the verified journal may delete the retained rows.
            IF EXISTS (
                SELECT FROM workspace.purge_operation
                WHERE world_id=target AND request->>'target_kind'='world'
                  AND (NOT removing OR cleaned_at IS NULL OR receipt IS NULL
                       OR phase_xid IS DISTINCT FROM pg_current_xact_id_if_assigned())
            ) THEN
                RAISE EXCEPTION 'World is pending removal or removed' USING ERRCODE = '55000';
            END IF;
        END $$;

        REVOKE EXECUTE ON FUNCTION workspace.check_world_write(text,boolean) FROM PUBLIC;
        DO $$ BEGIN
            IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'dmb_app_runtime') THEN
                GRANT EXECUTE ON FUNCTION workspace.check_world_write(text,boolean) TO dmb_app_runtime;
            END IF;
        END $$;

        CREATE FUNCTION content.fence_world_write() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog AS $$
        DECLARE prior text; following text;
        BEGIN
            IF TG_ARGV[0]='direct' THEN
                prior := OLD.world_id;
                following := NEW.world_id;
            ELSIF TG_ARGV[0]='object' THEN
                SELECT world_id INTO prior FROM content.work_object WHERE work_object_id=OLD.work_object_id;
                IF NEW.work_object_id IS NOT DISTINCT FROM OLD.work_object_id THEN
                    following := prior;
                ELSE
                    SELECT world_id INTO following FROM content.work_object WHERE work_object_id=NEW.work_object_id;
                END IF;
            ELSE
                SELECT world_id INTO prior FROM content.work_revision WHERE work_revision_id=OLD.work_revision_id;
                IF NEW.work_revision_id IS NOT DISTINCT FROM OLD.work_revision_id THEN
                    following := prior;
                ELSE
                    SELECT world_id INTO following FROM content.work_revision WHERE work_revision_id=NEW.work_revision_id;
                END IF;
            END IF;
            IF prior IS NOT NULL THEN
                PERFORM workspace.check_world_write(prior, TG_OP='DELETE');
            END IF;
            IF following IS NOT NULL AND following IS DISTINCT FROM prior THEN
                PERFORM workspace.check_world_write(following, false);
            END IF;
            RETURN NULL;
        END $$;
    """)
    for table, kind in _TABLES.items():
        op.execute(f"""CREATE TRIGGER fence_world_write AFTER INSERT OR UPDATE OR DELETE ON content.{table}
            FOR EACH ROW EXECUTE FUNCTION content.fence_world_write('{kind}')""")


def downgrade():
    op.execute("""
        LOCK TABLE workspace.purge_operation IN SHARE MODE;
        DO $$ BEGIN
            IF EXISTS (SELECT FROM workspace.purge_operation WHERE request->>'target_kind'='world') THEN
                RAISE EXCEPTION 'Cannot remove World write protection after a claim';
            END IF;
        END $$;
    """)
    for table in _TABLES:
        op.execute(f"DROP TRIGGER fence_world_write ON content.{table}")
    op.execute("""
        DROP FUNCTION content.fence_world_write();
        DROP FUNCTION workspace.check_world_write(text,boolean);
        DROP TRIGGER lock_world_claim ON workspace.purge_operation;
        DROP FUNCTION workspace.lock_world_claim();
        DROP INDEX workspace.world_purge_by_identity;
    """)
