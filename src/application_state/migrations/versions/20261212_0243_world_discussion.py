"""Allow an explicitly work-free question through the native storage guard."""
from importlib import import_module

from alembic import op

revision = "20261212_0243"
down_revision = "20261212_0242"
branch_labels = None
depends_on = None


def upgrade():
    owner = import_module("application_state.migrations.versions.20261109_0142_native_storage_json_owner")
    conn = op.get_bind()
    definition = conn.exec_driver_sql(
        f"SELECT pg_get_functiondef('{owner._SIGNATURE}'::regprocedure)"
    ).scalar_one()
    # Keep the shared row, intent, authority, lifecycle and completion checks.
    # The action and context discriminators must agree, including on saved rows.
    work = "graph_context_receipt#>>'{work_context,surface_id}'"
    action = "graph_context_execution#>>'{policy,action,surface_id}'"
    changes = {
        f"AND {work}=surface_id": f"AND {work}={action}",
        f"AND {action}=surface_id": f"AND ({action}=surface_id OR {action}='world')",
        "AND CASE surface_id\n WHEN 'build'": f"""AND CASE {work}
 WHEN 'world' THEN surface_id IN ('build','plan') AND play_context_receipt IS NULL
   AND graph_context_receipt->'work_context'=jsonb_build_object(
       'surface_id','world','origin_surface_id',surface_id,'world_id',world_id)
   AND graph_context_execution#>>'{{policy,action,intent,schema}}'='dmb_world_question_intent_v1'
   AND graph_context_execution#>'{{policy,action,intent,primary_work}}'='null'::jsonb
   AND graph_context_execution#>>'{{policy,action,intent,client_work_state}}' IN ('none','new_unsaved')
   AND graph_context_execution#>>'{{policy,action,intent,graph_request,mode}}'='world'
   AND graph_context_execution#>>'{{policy,action,intent,graph_request,world_id}}'=world_id
   AND (completion IS NULL OR (completion->>'schema'='dmb_surface_native_completion_v1'
       AND completion->'collaboration'='null'::jsonb AND completion->'saved_source_citations'='[]'::jsonb))
 WHEN 'build'""",
    }
    for anchor, replacement in changes.items():
        if definition.count(anchor) != 1:
            raise RuntimeError(f"Native lifecycle predicate changed at {anchor}")
        definition = definition.replace(anchor, replacement)
    conn.exec_driver_sql(definition)


def downgrade():
    raise RuntimeError("World discussion receipts require a World-aware reader")
