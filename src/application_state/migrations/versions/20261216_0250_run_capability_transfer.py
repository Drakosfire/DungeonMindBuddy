"""Allow a retained Run opening to transfer without manufacturing Graph evidence."""
from alembic import op

revision = "20261216_0250"
down_revision = "20261216_0249"
branch_labels = None
depends_on = None

# A v2 Run fingerprint historically implied a Graph execution. On transfer
# the claim owns that exact opening instead. Never relax the lifecycle check.
_TRANSFER = """
IF NOT COALESCE((
    TG_OP = 'UPDATE' AND NEW.surface_id = 'play'
    AND NEW.submitted_intent_fingerprint_v2 IS NOT NULL
    AND NEW.graph_context_receipt IS NULL AND NEW.graph_context_execution IS NULL
    AND NEW.completion IS NULL AND NEW.play_context_receipt IS NOT NULL
    AND (NEW.turn_id, NEW.world_id, NEW.conversation_id, NEW.idempotency_key, NEW.surface_id,
         NEW.surface_instance_id, NEW.submitted_intent_fingerprint_v2, NEW.play_context_receipt, NEW.user_text)
      IS NOT DISTINCT FROM
        (OLD.turn_id, OLD.world_id, OLD.conversation_id, OLD.idempotency_key, OLD.surface_id,
         OLD.surface_instance_id, OLD.submitted_intent_fingerprint_v2, OLD.play_context_receipt, OLD.user_text)
    AND EXISTS (
        SELECT 1 FROM agent.capability_claim c
        WHERE c.turn_id=NEW.turn_id AND c.grant_basis IN ('instruction','preview')
          AND (NEW.attempt=OLD.attempt OR (
              NEW.attempt=OLD.attempt+1 AND NEW.status='running'
              AND (OLD.status IN ('failed','interrupted')
                   OR (OLD.status='running' AND OLD.claim_expires_at<=clock_timestamp()))
              AND NEW.claim_expires_at>clock_timestamp()))
          AND (c.opening->>'attempt')::numeric BETWEEN 1 AND OLD.attempt
          AND c.opening#>>'{receipt,native_query,schema}'='dmb_native_play_world_pending_v1'
          AND c.opening#>'{receipt,work_context,play_basis}'=NEW.play_context_receipt
          AND c.opening#>>'{execution,policy,action,surface_id}'='play'
          AND ((OLD.graph_context_receipt IS NULL AND OLD.graph_context_execution IS NULL)
            OR (OLD.status='running' AND NEW.status='running'
                AND c.opening->'attempt'=to_jsonb(NEW.attempt)
                AND c.opening->'receipt'=OLD.graph_context_receipt
                AND c.opening->'execution'=OLD.graph_context_execution))
    )
), FALSE) THEN
    IF TG_OP='UPDATE' AND OLD.surface_id='play' AND OLD.submitted_intent_fingerprint_v2 IS NOT NULL
       AND OLD.graph_context_receipt IS NULL AND OLD.graph_context_execution IS NULL
       AND OLD.play_context_receipt IS NOT NULL AND OLD.completion IS NULL
       AND EXISTS (SELECT 1 FROM agent.capability_claim WHERE turn_id=OLD.turn_id) THEN
        RAISE check_violation USING CONSTRAINT='agent_turn_run_transfer_check',
            MESSAGE='Transferred Run request no longer matches its opening';
    END IF;
"""


def upgrade():
    conn = op.get_bind()
    conn.exec_driver_sql("LOCK TABLE agent.turn IN ACCESS EXCLUSIVE MODE")
    definition = conn.exec_driver_sql(
        "SELECT pg_get_functiondef('agent.validate_turn_graph_write()'::regprocedure)"
    ).scalar_one()
    checks = definition.split("IF (SELECT (")
    names = ("graph_completion", "graph_context_execution", "graph_context_receipt", "lifecycle")
    if len(checks) != 5 or any(
        f"CONSTRAINT = 'agent_turn_{name}_check'," not in check
        for name, check in zip(names, checks[1:])
    ):
        raise RuntimeError("Expected the three Graph checks followed by lifecycle")
    # The original trigger only watches columns referenced by the legacy checks.
    # Also validate changes to the transferred opening's identity.
    trigger = conn.exec_driver_sql("""
        SELECT pg_get_triggerdef(oid) FROM pg_trigger
        WHERE tgrelid='agent.turn'::regclass AND tgname='turn_graph_validate_update'
    """).scalar_one()
    columns = ("turn_id", "world_id", "conversation_id", "attempt", "idempotency_key",
               "surface_id", "surface_instance_id", "submitted_intent_fingerprint_v2",
               "play_context_receipt", "user_text")
    changed = " OR ".join(f"OLD.{col} IS DISTINCT FROM NEW.{col}" for col in columns)
    if trigger.count(" WHEN (") != 1:
        raise RuntimeError("Expected a conditional turn update guard")
    trigger = trigger.replace(" WHEN (", f" WHEN ((OLD.surface_id='play' AND ({changed})) OR ")
    conn.exec_driver_sql(trigger.replace("CREATE TRIGGER", "CREATE OR REPLACE TRIGGER", 1))
    conn.exec_driver_sql("ALTER TABLE agent.turn ENABLE ALWAYS TRIGGER turn_graph_validate_update")
    checks[0] += _TRANSFER
    checks[3] += "END IF;\n"
    conn.exec_driver_sql("IF (SELECT (".join(checks))


def downgrade():
    raise RuntimeError("Transferred Run openings require forward recovery")
