"""Refuse a World claim before it can strand an in-flight reply or save."""

from alembic import op

revision = "20261219_0271"
down_revision = "20261219_0270"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        -- Match the blockers in agent.erase_trashed_conversation across the
        -- entire World, including standalone Plan actions. Run after the
        -- exclusive claim lock, with a fresh READ COMMITTED snapshot.
        CREATE FUNCTION workspace.check_world_activity() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog AS $$
        BEGIN
            IF TG_RELID <> 'workspace.purge_operation'::regclass OR TG_OP <> 'INSERT' THEN
                RAISE EXCEPTION 'Expected World claim';
            END IF;
            IF EXISTS (SELECT FROM agent.turn WHERE world_id=NEW.world_id AND
                     (status='accepted' OR (status='running' AND claim_expires_at > clock_timestamp())))
               OR EXISTS (SELECT FROM plan_action.action WHERE world_id=NEW.world_id
                          AND status='pending' AND lease_expires_at > clock_timestamp())
               OR EXISTS (SELECT FROM agent.build_proposal WHERE world_id=NEW.world_id
                          AND payload->>'state' IN ('reserved','authorized','sdk_entered','response_received')
                          AND (payload->>'claim_expires_at')::timestamptz > clock_timestamp())
               OR EXISTS (SELECT FROM agent.build_proposal_review r
                          JOIN agent.build_proposal p USING (world_id,action_id)
                          JOIN agent.world_state w USING (world_id)
                          WHERE r.world_id=NEW.world_id AND r.payload->>'state'='applying'
                          AND w.active_conversation_id=p.conversation_id
                          AND p.payload #>> '{reservation,expected_pointer_revision}'=w.pointer_revision::text)
               OR EXISTS (SELECT FROM agent.conversation_variant_save s JOIN agent.turn t USING (turn_id)
                          WHERE t.world_id=NEW.world_id AND s.receipt IS NULL)
               OR EXISTS (SELECT FROM agent.conversation_variant_portrait p
                          JOIN agent.conversation_variant_review r USING (review_id)
                          JOIN agent.turn t USING (turn_id)
                          WHERE t.world_id=NEW.world_id AND p.receipt IS NULL AND p.refusal IS NULL)
               OR EXISTS (SELECT FROM agent.build_graph_reference_review WHERE world_id=NEW.world_id
                          AND payload->>'state'='applying')
               OR EXISTS (SELECT FROM agent.build_image_move_review WHERE world_id=NEW.world_id
                          AND payload->>'state'='claimed') THEN
                RAISE check_violation USING CONSTRAINT='conversation_erasure_in_flight',
                    MESSAGE='The World has a reply or save still in progress';
            END IF;
            RETURN NULL;
        END $$;
        REVOKE EXECUTE ON FUNCTION workspace.check_world_activity() FROM PUBLIC;
        CREATE TRIGGER check_world_activity AFTER INSERT ON workspace.purge_operation
            FOR EACH ROW WHEN (NEW.request->>'target_kind'='world')
            EXECUTE FUNCTION workspace.check_world_activity();
    """)


def downgrade():
    op.execute("""
        DROP TRIGGER check_world_activity ON workspace.purge_operation;
        DROP FUNCTION workspace.check_world_activity();
    """)
