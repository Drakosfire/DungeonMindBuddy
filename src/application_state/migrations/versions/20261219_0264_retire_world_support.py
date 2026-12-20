"""Retire support work with a completed World purge, including deletion notifications."""

from alembic import op

revision = "20261219_0264"
down_revision = "20261219_0263"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE FUNCTION ingest.fence_world_support() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog AS $$
        BEGIN
            IF TG_OP='UPDATE' AND OLD.world_id IS DISTINCT FROM NEW.world_id THEN
                RAISE EXCEPTION 'Cannot reassign document support work';
            END IF;
            -- Ordinary Page deletion still needs a withdrawal. A verified
            -- World purge already removed the entire native source space.
            PERFORM workspace.check_world_write(NEW.world_id, NEW.status='deleted' AND TG_OP='INSERT');
            IF NEW.status='deleted' AND TG_OP='INSERT' AND EXISTS (
                SELECT FROM workspace.purge_operation p
                WHERE p.world_id=NEW.world_id AND p.request->>'target_kind'='world'
                  AND p.phase_xid=pg_current_xact_id_if_assigned() AND p.cleaned_at IS NOT NULL
            ) THEN
                RETURN NULL;
            END IF;
            RETURN NEW;
        END $$;
        CREATE TRIGGER fence_world_support BEFORE INSERT OR UPDATE ON ingest.document_support_work
            FOR EACH ROW EXECUTE FUNCTION ingest.fence_world_support();

        CREATE FUNCTION workspace.finish_world_support() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog AS $$
        BEGIN
            IF TG_RELID <> 'workspace.purge_operation'::regclass OR TG_OP <> 'UPDATE'
               OR NEW.phase_xid IS DISTINCT FROM pg_current_xact_id_if_assigned()
               OR NEW.cleaned_at IS NULL OR OLD.cleaned_at IS NOT NULL
               OR NEW.receipt IS NULL OR NEW.request->>'target_kind' IS DISTINCT FROM 'world' THEN
                RAISE EXCEPTION 'Expected final World cleanup';
            END IF;
            IF EXISTS (SELECT FROM content.work_object WHERE world_id=NEW.world_id)
               OR EXISTS (SELECT FROM content.work_revision WHERE world_id=NEW.world_id)
               OR EXISTS (SELECT FROM content.connected_page_operation WHERE world_id=NEW.world_id)
               OR EXISTS (SELECT FROM ingest.document_revision_work WHERE world_id=NEW.world_id) THEN
                RAISE EXCEPTION 'Saved World work remains' USING ERRCODE = '23514';
            END IF;
            DELETE FROM ingest.document_support_work WHERE world_id=NEW.world_id;
            RETURN NULL;
        END $$;
        REVOKE EXECUTE ON FUNCTION workspace.finish_world_support() FROM PUBLIC;
        CREATE CONSTRAINT TRIGGER finish_world_support AFTER UPDATE ON workspace.purge_operation
            DEFERRABLE INITIALLY DEFERRED FOR EACH ROW
            WHEN (NEW.cleaned_at IS NOT NULL AND NEW.request->>'target_kind'='world')
            EXECUTE FUNCTION workspace.finish_world_support();
    """)


def downgrade():
    op.execute("""
        LOCK TABLE workspace.purge_operation IN SHARE MODE;
        DO $$ BEGIN
            IF EXISTS (SELECT FROM workspace.purge_operation WHERE request->>'target_kind'='world') THEN
                RAISE EXCEPTION 'Cannot remove support protection after a World claim';
            END IF;
        END $$;
        DROP TRIGGER finish_world_support ON workspace.purge_operation;
        DROP FUNCTION workspace.finish_world_support();
        DROP TRIGGER fence_world_support ON ingest.document_support_work;
        DROP FUNCTION ingest.fence_world_support();
    """)
