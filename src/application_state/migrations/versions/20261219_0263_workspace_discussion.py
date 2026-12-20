"""Allow opaque workspace instances in the existing draft-free World branch."""

from importlib import import_module

from alembic import op

revision = "20261219_0263"
down_revision = "20261219_0262"
branch_labels = None
depends_on = None


def upgrade():
    conn = op.get_bind()
    owner = import_module("application_state.migrations.versions.20261109_0142_native_storage_json_owner")
    definition = conn.exec_driver_sql(
        f"SELECT pg_get_functiondef('{owner._SIGNATURE}'::regprocedure)"
    ).scalar_one()
    anchor = """WHEN 'world' THEN (surface_id IN ('build','plan') OR (
       surface_id='play'
       AND graph_context_execution#>>'{policy,action,intent,client_work_state}'='none'"""
    if definition.count(anchor) != 1:
        raise RuntimeError("Expected the draft-free World discussion guard from 0258")
    replacement = anchor.replace("surface_id='play'", "surface_id IN ('play','workspace')")
    native = "AND surface_resolution='resolved' AND surface_id IN ('build','plan','play')"
    if definition.count(native) != 1:
        raise RuntimeError("Expected one native origin guard from 0103")
    scoped = """AND surface_resolution='resolved' AND (surface_id IN ('build','plan','play')
        OR (surface_id='workspace' AND graph_context_receipt#>>'{work_context,surface_id}'='world'))"""
    conn.exec_driver_sql(definition.replace(anchor, replacement).replace(native, scoped))


def downgrade():
    raise RuntimeError("Saved workspace discussions require forward recovery")
