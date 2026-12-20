"""Retain World action openings submitted from Adventure with an active session."""
from alembic import op

revision = "20261220_0293"
down_revision = "20261220_0292"
branch_labels = None
depends_on = None


_PLAY = """AND c.opening#>'{receipt,work_context,play_basis}'=NEW.play_context_receipt
          AND c.opening#>>'{execution,policy,action,surface_id}'='play'"""

# APP 0250 covered a native session question with a frozen play basis. An
# ordinary World request originating there has no such basis. Authenticate
# the saved World intent instead, inside the same exact-opening check.
_BOTH = """AND (
              (NEW.play_context_receipt IS NOT NULL
               AND c.opening#>'{receipt,work_context,play_basis}'=NEW.play_context_receipt
               AND c.opening#>>'{execution,policy,action,surface_id}'='play')
              OR
              (NEW.play_context_receipt IS NULL
               AND c.opening#>>'{receipt,schema}'='dmb_surface_native_context_receipt_v1'
               AND c.opening#>>'{receipt,assembled_input,assembler_version}'='surface_native_initial_v1'
               AND c.opening#>>'{receipt,context_receipt_sha256}'=c.opening#>>'{execution,context_receipt_sha256}'
               AND c.opening#>'{receipt,source_authority}'=c.opening#>'{receipt,native_query}'
               AND c.opening#>'{receipt,work_context}'=jsonb_build_object(
                   'surface_id','world','origin_surface_id','play','world_id',NEW.world_id)
               AND c.opening#>'{receipt,native_query}'=jsonb_build_object(
                   'schema','dmb_native_play_world_pending_v1','managed_world_id',NEW.world_id,
                   'question',NEW.user_text)
               AND c.opening#>>'{execution,policy,action,surface_id}'='world'
               AND c.opening#>>'{execution,policy,action,intent,schema}'='dmb_world_question_intent_v1'
               AND c.opening#>>'{execution,policy,action,intent,surface_id}'='play'
               AND c.opening#>>'{execution,policy,action,intent,surface_instance_id}'=NEW.surface_instance_id
               AND c.opening#>>'{execution,policy,action,intent,world_id}'=NEW.world_id
               AND c.opening#>>'{execution,policy,action,intent,message}'=NEW.user_text
               AND c.opening#>>'{execution,policy,action,intent,client_work_state}'='none'
               AND c.opening#>>'{execution,policy,action,intent,primary_work}' IS NULL
               AND c.opening#>>'{execution,policy,action,intent,working_text}' IS NULL
               AND c.opening#>>'{execution,policy,action,intent,graph_request,focus,kind}'='none'
               AND c.opening#>>'{execution,policy,action,intent,graph_request,campaign_id}' IS NULL
               AND c.opening#>>'{execution,policy,action,intent,graph_request,revision_pin}' IS NULL
               AND c.opening#>>'{execution,policy,action,intent,graph_request,mode}'='world'
               AND c.opening#>>'{execution,policy,action,intent,graph_request,world_id}'=NEW.world_id)
          )"""


def upgrade():
    conn = op.get_bind()
    body = conn.exec_driver_sql("""
        SELECT prosrc FROM pg_proc
        WHERE oid='agent.validate_turn_row(text,anyelement,anyelement)'::regprocedure
    """).scalar_one()
    # Change only the transfer predicate. The original three graph checks,
    # the identity/attempt fence and the unconditional lifecycle check remain.
    if body.count("IF (SELECT (") != 4 or "$guard$" in body:
        raise RuntimeError("Unexpected turn validation function")
    for before, after in (
        ("AND NEW.completion IS NULL AND NEW.play_context_receipt IS NOT NULL",
         "AND NEW.completion IS NULL"),
        (_PLAY, _BOTH),
        ("AND OLD.play_context_receipt IS NOT NULL AND OLD.completion IS NULL",
         "AND OLD.completion IS NULL"),
    ):
        if body.count(before) != 1:
            raise RuntimeError("Expected the retained session opening guard")
        body = body.replace(before, after)
    conn.exec_driver_sql(f"""
        CREATE OR REPLACE FUNCTION agent.validate_turn_row(tg_op text, old anyelement, new anyelement)
        RETURNS boolean LANGUAGE plpgsql AS $guard${body}$guard$
    """)


def downgrade():
    raise RuntimeError("Transferred World questions require forward recovery")
