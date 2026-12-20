"""Protect conversation ownership and evidence during World removal."""

from alembic import op

revision = "20261219_0270"
down_revision = "20261219_0269"
branch_labels = None
depends_on = None

_DIRECT = ["plan_action.action"] + ["agent." + name for name in """
    automatic_retry_grant build_graph_reference_review build_image_move_review build_proposal
    build_proposal_review command_receipt command_resolution composer_draft conversation
    conversation_draft_revision conversation_evidence_file conversation_identity conversation_name
    import_receipt recovery_episode turn turn_retry work_plan world_state
""".split()]

# The erasure outbox remains drainable after deletion. Its identity link
# is retained until all corresponding files have been removed.
_CHILDREN = {
    "turn_id": ("agent.turn", """
        lore_page_confirmation lore_page_save_review
        plan_execution_checkpoint plan_execution_event turn_client_identity turn_context_trace
        turn_graph_write turn_reference turn_reviewed_action turn_rules_execution
        conversation_variant_review conversation_variant_save
    """.split()),
    "claim": ("agent.turn", ["capability_claim"]),
    "transition": ("agent.turn", ["objective_transition"]),
    "draft_id": ("agent.composer_draft", ["draft_reference"]),
    "review_id": ("agent.conversation_variant_review JOIN agent.turn USING (turn_id)",
                  ["conversation_variant_portrait"]),
    "episode_id": ("agent.recovery_episode", ["recovery_attempt"]),
}


def upgrade():
    for table in _DIRECT:
        op.execute(f"""CREATE TRIGGER fence_world_write AFTER INSERT OR UPDATE OR DELETE ON {table}
            FOR EACH ROW EXECUTE FUNCTION content.fence_world_write('direct')""")
    for key, (parent, children) in _CHILDREN.items():
        # Recovery episodes are private even to the runtime role.
        owner, keys = {
            "claim": ("turn_id", ("turn_id", "origin_turn", "answer_to")),
            "transition": ("turn_id", ("turn_id", "previous_question")),
        }.get(key, (key, (key,)))
        refs = ", ".join(f"{row}.{column}" for column in keys for row in ("OLD", "NEW"))
        security = "SECURITY DEFINER" if key == "episode_id" else ""
        op.execute(f"""
            CREATE FUNCTION agent.fence_{key}() RETURNS trigger
            LANGUAGE plpgsql {security} SET search_path = pg_catalog AS $$
            DECLARE target text;
            BEGIN
                FOR target IN SELECT DISTINCT world_id FROM {parent}
                              WHERE {owner} IN ({refs})
                LOOP
                    PERFORM workspace.check_world_write(target, TG_OP='DELETE');
                END LOOP;
                RETURN NULL;
            END $$;
            REVOKE EXECUTE ON FUNCTION agent.fence_{key}() FROM PUBLIC;
        """)
        for child in children:
            op.execute(f"""CREATE TRIGGER fence_world_write AFTER INSERT OR UPDATE OR DELETE ON agent.{child}
                FOR EACH ROW EXECUTE FUNCTION agent.fence_{key}()""")


def downgrade():
    op.execute("""
        LOCK TABLE workspace.purge_operation IN SHARE MODE;
        DO $$ BEGIN
            IF EXISTS (SELECT FROM workspace.purge_operation WHERE request->>'target_kind'='world') THEN
                RAISE EXCEPTION 'Cannot remove conversation protection after a World claim';
            END IF;
        END $$;
    """)
    for table in _DIRECT:
        op.execute(f"DROP TRIGGER fence_world_write ON {table}")
    for key, (_, children) in _CHILDREN.items():
        for child in children:
            op.execute(f"DROP TRIGGER fence_world_write ON agent.{child}")
        op.execute(f"DROP FUNCTION agent.fence_{key}()")
