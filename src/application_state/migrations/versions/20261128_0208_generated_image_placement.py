"""Retain typed generated image placement results in native Build history."""

from importlib import import_module

from alembic import op

revision = "20261128_0208"
down_revision = "20261128_0207"
branch_labels = None
depends_on = None


def extend_storage_shape(definition: str, *, pending: bool) -> str:
    completion_anchor = "WHEN completion->>'schema'='dmb_build_authoring_completion_v1' THEN"
    lifecycle_anchor = "AND CASE WHEN status='completed' THEN"
    if definition.count(completion_anchor) != 1 or definition.count(lifecycle_anchor) != 1:
        raise RuntimeError("Native Build turn storage predicate changed")
    schema = "dmb_build_generated_image_completion_v1"
    binding_kind = "build_generated_image_completion_binding_v1"
    binding_present = f"""jsonb_path_exists(graph_context_execution,'$.events[*] ? (@.kind == "{binding_kind}")')"""
    if binding_kind in definition:
        raise RuntimeError("Generated image placement storage shape is already installed")
    definition = definition.replace(
        lifecycle_anchor,
        f"AND ({binding_present} = COALESCE(completion->>'schema'='{schema}', FALSE))\n{lifecycle_anchor}",
        1,
    )
    opening = "(graph_context_execution->'events'->-2)"
    binding = "(graph_context_execution->'events'->-1)"
    placement = "(completion->'placement')"
    capability = "(graph_context_execution#>'{policy,action,write_capability}')"
    pending_pointer = (
        f"AND {placement}->'pointer_revision'=graph_context_receipt#>'{{conversation_observation,pointer_revision}}'"
        if pending else ""
    )
    return definition.replace(completion_anchor, f"""WHEN completion->>'schema'='{schema}' THEN
   surface_id='build' AND answer_composition_kind='base' AND btrim(assistant_text)<>''
   AND jsonb_typeof(completion)='object'
   AND completion ?& ARRAY['schema','context_receipt_sha256','disposition','placement']
   AND completion - ARRAY['schema','context_receipt_sha256','disposition','placement']='{{}}'::jsonb
   AND completion->>'context_receipt_sha256'=graph_context_receipt->>'context_receipt_sha256'
   AND {opening}->>'kind'='build_requested_work_resolved_v1'
   AND {opening}->>'requested_work'='place_generated_image'
   AND {opening}#>>'{{resolution,source_scope}}'='anchored'
   AND {binding}->>'kind'='{binding_kind}'
   AND {binding}->'opening_event_id'={opening}->'event_id'
   AND {binding}->'provider_attempt_id'={opening}->'controller_attempt_id'
   AND {binding}->'claim_graph_event_ids'='{{}}'::jsonb
   AND NOT jsonb_path_exists(graph_context_execution,'$.events[*] ? (@.kind == "completion_binding")')
   AND CASE WHEN completion->>'disposition'='ready' THEN
       jsonb_typeof({placement})='object'
       AND {placement} ?& ARRAY['basis','boundary','conversation_id','pointer_revision','anchor_text','asset_id','alt']
       AND {placement} - ARRAY['basis','boundary','conversation_id','pointer_revision','anchor_text','asset_id','alt']='{{}}'::jsonb
       AND {placement}->'basis'={capability}->'basis'
       AND {placement}->'boundary'={opening}#>'{{paragraph_placement,target}}'
       AND {placement}->'conversation_id'={capability}->'conversation_id'
       AND {placement}->'pointer_revision'={capability}->'expected_pointer_revision'
       {pending_pointer}
       AND {placement}->>'asset_id' ~ '^[0-9a-f]{{8}}(-[0-9a-f]{{4}}){{3}}-[0-9a-f]{{12}}$'
       AND jsonb_typeof({placement}->'anchor_text')='string' AND btrim({placement}->>'anchor_text')<>''
       AND jsonb_typeof({placement}->'alt')='string' AND btrim({placement}->>'alt')<>''
       ELSE completion->>'disposition' IN ('missing_asset','ambiguous_asset','missing_target')
           AND completion->'placement'='null'::jsonb END
 {completion_anchor}""", 1)


def upgrade():
    native = import_module("application_state.migrations.versions.20261109_0142_native_storage_json_owner")
    pending = import_module("application_state.migrations.versions.20261127_0201_pending_build_records")
    pending_signature = pending._FUNCTION + "(" + ",".join(kind for _, kind in pending._ARGS) + ")"
    conn = op.get_bind()
    conn.exec_driver_sql("LOCK TABLE agent.turn IN ACCESS EXCLUSIVE MODE")
    for signature, is_pending in ((native._SIGNATURE, False), (pending_signature, True)):
        definition = conn.exec_driver_sql(
            "SELECT pg_get_functiondef(to_regprocedure(%s))", (signature,),
        ).scalar_one()
        if definition is None:
            raise RuntimeError(f"Expected turn storage owner {signature}")
        conn.exec_driver_sql(extend_storage_shape(definition, pending=is_pending))


def downgrade():
    raise RuntimeError("Stored generated image placements require a compatible forward reader")
