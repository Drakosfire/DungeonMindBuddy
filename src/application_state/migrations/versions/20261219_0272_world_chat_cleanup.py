"""Retire conversation identities only after binding pending files to the purge."""

from alembic import op

revision = "20261219_0272"
down_revision = "20261219_0271"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        ALTER TABLE agent.conversation_erasure_file ADD COLUMN world_operation_id uuid
            REFERENCES workspace.purge_operation(operation_id);
        CREATE INDEX conversation_erasure_by_operation ON agent.conversation_erasure_file(world_operation_id)
            WHERE world_operation_id IS NOT NULL;

        -- The normal erasure trigger requires the trashed status, including
        -- during a purge. Permit just this transition in the final transaction.
        CREATE FUNCTION agent.guard_conversation_update() RETURNS trigger
        LANGUAGE plpgsql SET search_path=pg_catalog AS $$
        BEGIN
            PERFORM workspace.check_world_write(OLD.world_id,
                NEW.status='trashed' AND OLD.status<>'trashed' AND
                (to_jsonb(NEW)-'status'-'archived_at')=(to_jsonb(OLD)-'status'-'archived_at'));
            IF NEW.world_id IS DISTINCT FROM OLD.world_id THEN
                PERFORM workspace.check_world_write(NEW.world_id,false);
            END IF;
            RETURN NULL;
        END $$;
        DROP TRIGGER fence_world_write ON agent.conversation;
        CREATE TRIGGER fence_world_write AFTER INSERT OR DELETE ON agent.conversation
            FOR EACH ROW EXECUTE FUNCTION content.fence_world_write('direct');
        CREATE TRIGGER guard_conversation_update AFTER UPDATE ON agent.conversation
            FOR EACH ROW EXECUTE FUNCTION agent.guard_conversation_update();

        CREATE OR REPLACE FUNCTION agent.reject_command_resolution_mutation() RETURNS trigger
        LANGUAGE plpgsql SET search_path=pg_catalog AS $$
        BEGIN
            IF TG_OP='DELETE' AND EXISTS (
                SELECT FROM workspace.purge_operation p WHERE p.world_id=OLD.world_id
                AND p.request->>'target_kind'='world' AND p.receipt IS NOT NULL
                AND p.cleaned_at IS NOT NULL AND p.phase_xid=pg_current_xact_id_if_assigned()
            ) THEN
                RETURN OLD;
            END IF;
            RAISE EXCEPTION 'terminal command resolution records are immutable';
        END $$;

        CREATE FUNCTION workspace.finish_world_conversations() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
        BEGIN
            IF TG_RELID <> 'workspace.purge_operation'::regclass OR TG_OP <> 'UPDATE'
               OR NEW.phase_xid IS DISTINCT FROM pg_current_xact_id_if_assigned()
               OR NEW.cleaned_at IS NULL OR OLD.cleaned_at IS NOT NULL OR NEW.receipt IS NULL
               OR NEW.request->>'target_kind' IS DISTINCT FROM 'world' THEN
                RAISE EXCEPTION 'Expected terminal World cleanup';
            END IF;
            IF EXISTS (SELECT FROM agent.conversation WHERE world_id=NEW.world_id)
               OR EXISTS (SELECT FROM agent.world_state WHERE world_id=NEW.world_id)
               OR EXISTS (SELECT FROM plan_action.action WHERE world_id=NEW.world_id) THEN
                RAISE EXCEPTION 'World conversations remain' USING ERRCODE='23514';
            END IF;
            -- Include previously deleted chats whose file removal is retrying.
            UPDATE agent.conversation_erasure_file f SET world_operation_id=NEW.operation_id
                FROM agent.conversation_identity i
                WHERE i.world_id=NEW.world_id AND i.conversation_id=f.conversation_id
                AND f.world_operation_id IS NULL;
            IF EXISTS (
                SELECT FROM agent.conversation_erasure_file f
                JOIN agent.conversation_evidence_file e USING (kind,evidence_id)
                WHERE f.world_operation_id=NEW.operation_id
            ) THEN
                RAISE EXCEPTION 'Conversation evidence still referenced' USING ERRCODE='23514';
            END IF;
            DELETE FROM agent.conversation_identity WHERE world_id=NEW.world_id;
            RETURN NULL;
        END $$;
        REVOKE EXECUTE ON FUNCTION workspace.finish_world_conversations() FROM PUBLIC;
        CREATE CONSTRAINT TRIGGER finish_world_conversations AFTER UPDATE ON workspace.purge_operation
            DEFERRABLE INITIALLY DEFERRED FOR EACH ROW
            WHEN (NEW.cleaned_at IS NOT NULL AND NEW.request->>'target_kind'='world')
            EXECUTE FUNCTION workspace.finish_world_conversations();
    """)


def downgrade():
    raise RuntimeError("World conversation erasure requires forward recovery")
