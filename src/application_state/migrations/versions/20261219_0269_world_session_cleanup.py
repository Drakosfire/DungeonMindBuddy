"""Preserve immutable rolls except during the exact World cleanup transaction."""

from alembic import op

revision = "20261219_0269"
down_revision = "20261219_0268"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE FUNCTION play.guard_roll_removal() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog AS $$
        BEGIN
            IF NOT EXISTS (
                SELECT FROM play.run r JOIN workspace.purge_operation p USING (world_id)
                WHERE r.run_id=OLD.run_id AND p.request->>'target_kind'='world'
                  AND p.receipt IS NOT NULL AND p.cleaned_at IS NOT NULL
                  AND p.phase_xid=pg_current_xact_id_if_assigned()
            ) THEN
                RAISE EXCEPTION 'prepared table receipts are append-only';
            END IF;
            RETURN OLD;
        END $$;
        DROP TRIGGER prepared_table_receipt_immutable ON play.prepared_table_receipt;
        CREATE TRIGGER prepared_table_receipt_immutable BEFORE UPDATE OR TRUNCATE ON play.prepared_table_receipt
            FOR EACH STATEMENT EXECUTE FUNCTION play.reject_prepared_table_receipt_mutation();
        CREATE TRIGGER guard_roll_removal BEFORE DELETE ON play.prepared_table_receipt
            FOR EACH ROW EXECUTE FUNCTION play.guard_roll_removal();

        CREATE FUNCTION workspace.verify_session_cleanup() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog AS $$
        BEGIN
            IF EXISTS (SELECT FROM play.run WHERE world_id=NEW.world_id)
               OR EXISTS (SELECT FROM play.run_edition WHERE world_id=NEW.world_id)
               OR EXISTS (SELECT FROM play.session_creation_cancellation WHERE world_id=NEW.world_id)
               OR EXISTS (SELECT FROM combat.encounter WHERE world_id=NEW.world_id)
               OR EXISTS (SELECT FROM combat.mechanics_adoption WHERE world_id=NEW.world_id)
               OR EXISTS (SELECT FROM combat.scene_template_cancellation WHERE world_id=NEW.world_id)
               OR EXISTS (SELECT FROM play.active_run WHERE scope_key='world:' || NEW.world_id) THEN
                RAISE EXCEPTION 'World session or encounter remains' USING ERRCODE='23514';
            END IF;
            RETURN NULL;
        END $$;
        CREATE CONSTRAINT TRIGGER verify_session_cleanup AFTER UPDATE ON workspace.purge_operation
            DEFERRABLE INITIALLY DEFERRED FOR EACH ROW
            WHEN (NEW.cleaned_at IS NOT NULL AND NEW.request->>'target_kind'='world')
            EXECUTE FUNCTION workspace.verify_session_cleanup();
    """)


def downgrade():
    op.execute("""
        LOCK TABLE workspace.purge_operation IN SHARE MODE;
        DO $$ BEGIN
            IF EXISTS (SELECT FROM workspace.purge_operation WHERE request->>'target_kind'='world') THEN
                RAISE EXCEPTION 'Cannot remove session cleanup after a World claim';
            END IF;
        END $$;
        DROP TRIGGER verify_session_cleanup ON workspace.purge_operation;
        DROP FUNCTION workspace.verify_session_cleanup();
        DROP TRIGGER guard_roll_removal ON play.prepared_table_receipt;
        DROP FUNCTION play.guard_roll_removal();
        DROP TRIGGER prepared_table_receipt_immutable ON play.prepared_table_receipt;
        CREATE TRIGGER prepared_table_receipt_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON play.prepared_table_receipt
            FOR EACH STATEMENT EXECUTE FUNCTION play.reject_prepared_table_receipt_mutation();
    """)
