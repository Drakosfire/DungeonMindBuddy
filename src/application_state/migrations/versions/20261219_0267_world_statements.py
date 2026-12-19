"""Prevent late private source proposals after a World claim."""

from alembic import op

revision = "20261219_0267"
down_revision = "20261219_0266"
branch_labels = None
depends_on = None


def _finish_support(*, proposals):
    extra = "OR EXISTS (SELECT FROM ingest.statement_proposal_operation WHERE world_id=NEW.world_id) " if proposals else ""
    op.execute(f"""
        CREATE OR REPLACE FUNCTION workspace.finish_world_support() RETURNS trigger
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
               OR EXISTS (SELECT FROM ingest.document_revision_work WHERE world_id=NEW.world_id)
               {extra}THEN
                RAISE EXCEPTION 'Saved World work remains' USING ERRCODE = '23514';
            END IF;
            DELETE FROM ingest.document_support_work WHERE world_id=NEW.world_id;
            RETURN NULL;
        END $$;
    """)


def upgrade():
    _finish_support(proposals=True)
    op.execute("""
        CREATE TRIGGER fence_world_write AFTER INSERT OR UPDATE OR DELETE ON ingest.statement_proposal_operation
            FOR EACH ROW EXECUTE FUNCTION content.fence_world_write('direct');
    """)


def downgrade():
    op.execute("""
        LOCK TABLE workspace.purge_operation IN SHARE MODE;
        DO $$ BEGIN
            IF EXISTS (SELECT FROM workspace.purge_operation WHERE request->>'target_kind'='world') THEN
                RAISE EXCEPTION 'Cannot remove proposal protection after a World claim';
            END IF;
        END $$;
        DROP TRIGGER fence_world_write ON ingest.statement_proposal_operation;
    """)
    _finish_support(proposals=False)
