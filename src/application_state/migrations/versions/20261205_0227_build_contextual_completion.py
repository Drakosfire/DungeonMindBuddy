"""Admit acknowledged, source-free Build reasoning replies at the storage boundary."""
from importlib import import_module

from alembic import op

revision = "20261205_0227"
down_revision = "20261202_0226"
branch_labels = None
depends_on = None

_shape = import_module("application_state.migrations.versions.20261109_0142_native_storage_json_owner")
_native = import_module("application_state.migrations.versions.20261101_0103_shared_native_turns")
_FUNCTION = "agent.build_contextual_completion_storage_shape"
_CALL = _FUNCTION + "(" + ",".join(name for name, _ in _shape._ARGS) + ")"
_ANCHOR = " ELSE jsonb_typeof(completion)='object'\n"
_CONTEXTUAL = """
 WHEN graph_context_execution#>>'{events,-1,kind}'='build_reasoning_settled_v1' THEN
   surface_id='build' AND answer_composition_kind='base'
   AND graph_context_receipt#>>'{native_query,schema}'='dmb_native_build_request_query_v1'
   AND jsonb_typeof(completion)='object'
   AND completion ?& ARRAY['schema','surface_id','context_receipt_sha256','producing_provider_attempt_id','answer_basis','answer_context_status','answer_segments','collaboration','saved_source_citations','native_body_citations','native_clause_citations','native_assertion_citations']
   AND completion - ARRAY['schema','surface_id','context_receipt_sha256','producing_provider_attempt_id','answer_basis','answer_context_status','answer_segments','collaboration','contextual_choice_requests','saved_source_citations','native_body_citations','native_clause_citations','native_assertion_citations']='{}'::jsonb
   AND completion->>'schema'='dmb_surface_native_completion_v1'
   AND completion->>'surface_id'='build'
   AND completion->>'context_receipt_sha256'=graph_context_receipt->>'context_receipt_sha256'
   AND completion->>'answer_basis'='mixed_evidence'
   AND completion->>'answer_context_status'='discussion'
   AND completion->>'producing_provider_attempt_id'=graph_context_execution#>>'{events,-4,sdk_attempt_id}'
   AND completion->>'producing_provider_attempt_id' ~ '^[0-9a-f-]{36}$'
   AND completion->'saved_source_citations'='[]'::jsonb
   AND completion->'native_body_citations'='[]'::jsonb
   AND completion->'native_clause_citations'='[]'::jsonb
   AND completion->'native_assertion_citations'='[]'::jsonb
   AND completion->'answer_segments'=jsonb_build_array(jsonb_build_object('kind','discussion','text',assistant_text))
   AND btrim(assistant_text)<>''
   AND graph_context_execution#>>'{events,-5,kind}'='build_opening_intent_selected_v1'
   AND graph_context_execution#>>'{events,-5,requested_work}'='discuss'
   AND graph_context_execution#>>'{events,-4,kind}'='build_reasoning_authorized_v1'
   AND graph_context_execution#>>'{events,-4,work_event_id}'=graph_context_execution#>>'{events,-5,event_id}'
   AND graph_context_execution#>>'{events,-3,kind}'='build_reasoning_outcome_v1'
   AND graph_context_execution#>>'{events,-3,outcome}'='sending'
   AND graph_context_execution#>>'{events,-2,kind}'='build_reasoning_outcome_v1'
   AND graph_context_execution#>>'{events,-2,outcome}'='response_received'
   AND graph_context_execution#>>'{events,-3,authorization_id}'=graph_context_execution#>>'{events,-4,event_id}'
   AND graph_context_execution#>>'{events,-2,authorization_id}'=graph_context_execution#>>'{events,-4,event_id}'
   AND graph_context_execution#>>'{events,-1,authorization_id}'=graph_context_execution#>>'{events,-4,event_id}'
   AND graph_context_execution#>>'{events,-1,proposal,input_sha256}'=graph_context_execution#>>'{events,-4,input_sha256}'
   AND COALESCE(graph_context_execution#>'{events,-1,search}'='null'::jsonb, TRUE)
   AND NOT jsonb_path_exists(graph_context_execution,'$.events[*] ? (@.kind == "completion_binding")')
   AND CASE graph_context_execution#>>'{events,-1,proposal,result,route}'
     WHEN 'reply_user' THEN
       assistant_text=graph_context_execution#>>'{events,-1,proposal,result,reply}'
       AND completion->'collaboration'='null'::jsonb
       AND NOT completion ? 'contextual_choice_requests'
     WHEN 'ask_user' THEN
       assistant_text=graph_context_execution#>>'{events,-1,proposal,result,question}'
       AND jsonb_array_length(graph_context_execution#>'{events,-1,proposal,result,options}') BETWEEN 2 AND 5
       AND completion->'contextual_choice_requests'=(
         SELECT jsonb_agg(option_value->'request' ORDER BY ordinal)
         FROM jsonb_array_elements(graph_context_execution#>'{events,-1,proposal,result,options}')
             WITH ORDINALITY AS options(option_value, ordinal))
       AND completion->'collaboration'=jsonb_build_object('kind','questions','questions',
         jsonb_build_array(jsonb_build_object('text',assistant_text,'options',(
           SELECT jsonb_agg(option_value->'label' ORDER BY ordinal)
           FROM jsonb_array_elements(graph_context_execution#>'{events,-1,proposal,result,options}')
               WITH ORDINALITY AS options(option_value, ordinal)))))
     ELSE FALSE END
 ELSE jsonb_typeof(completion)='object'
"""


def upgrade():
    conn = op.get_bind()
    conn.exec_driver_sql("LOCK TABLE agent.turn IN ACCESS EXCLUSIVE MODE")
    if _native._NATIVE.count(_ANCHOR) != 1:
        raise RuntimeError("Native lifecycle predicate changed before contextual completion migration")
    predicate = _native._NATIVE.replace(_ANCHOR, _CONTEXTUAL, 1)
    parameters = ",".join(name + " " + kind for name, kind in _shape._ARGS)
    conn.exec_driver_sql(
        f"CREATE FUNCTION {_FUNCTION}({parameters}) RETURNS boolean "
        "LANGUAGE sql IMMUTABLE CALLED ON NULL INPUT PARALLEL SAFE SECURITY INVOKER "
        f"SET search_path=pg_catalog AS $build_contextual$ SELECT COALESCE(({predicate}), FALSE); $build_contextual$"
    )
    definition = conn.exec_driver_sql(
        "SELECT pg_get_functiondef('agent.validate_turn_graph_write()'::regprocedure)"
    ).scalar_one()
    marker = "CONSTRAINT = 'agent_turn_lifecycle_check',"
    if definition.count(marker) != 1:
        raise RuntimeError("Owning turn lifecycle guard is unavailable")
    location = definition.index(marker)
    check_start = "IF (SELECT ("
    check_end = ") IS FALSE FROM (SELECT NEW.*) AS candidate)"
    start = definition.rfind(check_start, 0, location)
    end = definition.rfind(check_end, start, location)
    if start < 0 or end < 0:
        raise RuntimeError("Owning turn lifecycle predicate is unavailable")
    start += len(check_start)
    prior = definition[start:end]
    replacement = (
        "CASE WHEN status='completed' AND surface_id='build' "
        "AND graph_context_execution#>>'{events,-1,kind}'='build_reasoning_settled_v1' "
        f"THEN (failure_code IS NULL AND {_CALL}) ELSE ({prior}) END"
    )
    conn.exec_driver_sql(definition[:start] + replacement + definition[end:])


def downgrade():
    raise RuntimeError("Retained contextual Build completions require forward recovery")
