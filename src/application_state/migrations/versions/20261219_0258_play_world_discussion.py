"""Allow a Play origin for World discussion without Run or editor authority."""

from importlib import import_module

from alembic import op

revision = "20261219_0258"
down_revision = "20261218_0257"
branch_labels = None
depends_on = None


def upgrade():
    conn = op.get_bind()
    owner = import_module("application_state.migrations.versions.20261109_0142_native_storage_json_owner")
    definition = conn.exec_driver_sql(
        f"SELECT pg_get_functiondef('{owner._SIGNATURE}'::regprocedure)"
    ).scalar_one()
    # Narrowly extend the World branch installed by 0243. Retain the exact
    # origin, intent, absent work and completion checks and all Run checks.
    anchor = "WHEN 'world' THEN surface_id IN ('build','plan') AND play_context_receipt IS NULL"
    if definition.count(anchor) != 1:
        raise RuntimeError("Expected the installed World discussion guard")
    replacement = """WHEN 'world' THEN (surface_id IN ('build','plan') OR (
       surface_id='play'
       AND graph_context_execution#>>'{policy,action,intent,client_work_state}'='none'
       AND graph_context_execution#>'{policy,action,intent,working_text}' IS NULL
    )) AND play_context_receipt IS NULL"""
    conn.exec_driver_sql(definition.replace(anchor, replacement))


def downgrade():
    raise RuntimeError("Play World discussion requires forward recovery")
