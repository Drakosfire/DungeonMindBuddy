"""Accept draft-free World records with their original Index identity."""

from importlib import import_module

from alembic import op

revision = "20261225_0295"
down_revision = "20261225_0294"
branch_labels = None
depends_on = None


def upgrade():
    owner = import_module("application_state.migrations.versions.20261109_0142_native_storage_json_owner")
    conn = op.get_bind()
    definition = conn.exec_driver_sql(
        f"SELECT pg_get_functiondef('{owner._SIGNATURE}'::regprocedure)"
    ).scalar_one()
    # Preserve the exact work_context and draft restrictions installed by
    # 0243, 0258 and 0263. Do not admit Index to a Build, Plan or Run receipt.
    branch = """WHEN 'world' THEN (surface_id IN ('build','plan') OR (
       surface_id IN ('play','workspace')
       AND graph_context_execution#>>'{policy,action,intent,client_work_state}'='none'
       AND graph_context_execution#>'{policy,action,intent,working_text}' IS NULL"""
    receipt = "surface_id='workspace' AND graph_context_receipt#>>'{work_context,surface_id}'='world'"
    if definition.count(branch) != 1 or definition.count(receipt) != 1:
        raise RuntimeError("Expected the two World origin guards from 0263")
    expanded = branch.replace("'play','workspace'", "'play','workspace','index'")
    scoped = receipt.replace("surface_id='workspace'", "surface_id IN ('workspace','index')")
    conn.exec_driver_sql(definition.replace(branch, expanded).replace(receipt, scoped))


def downgrade():
    raise RuntimeError("Index World records require forward recovery")
