"""Keep retry edges within the original World discussion or ordinary Build lane."""
from alembic import op

revision = "20261220_0290"
down_revision = "20261219_0289"
branch_labels = None
depends_on = None

_BUILD = "p.surface_id<>'build' OR s.surface_id<>'build'"
_WORLD = """(CASE WHEN p.graph_context_execution#>>'{policy,action,surface_id}'='world'
                  OR s.graph_context_execution#>>'{policy,action,surface_id}'='world'
           THEN NOT COALESCE((
                p.graph_context_execution#>>'{policy,action,surface_id}'='world'
            AND s.graph_context_execution#>>'{policy,action,surface_id}'='world'
            AND p.surface_id=s.surface_id
            AND p.surface_instance_id=s.surface_instance_id
            AND (p.graph_context_execution#>'{policy,action,intent}') - 'client_thread_id'
                = (s.graph_context_execution#>'{policy,action,intent}') - 'client_thread_id'
           ),false) ELSE p.surface_id<>'build' OR s.surface_id<>'build' END)"""


def _replace(old, new):
    sql = op.get_bind().exec_driver_sql(
        "SELECT pg_get_functiondef('agent.validate_turn_retry()'::regprocedure)"
    ).scalar_one()
    if sql.count(old) != 1:
        raise RuntimeError("Unexpected retry guard definition")
    op.get_bind().exec_driver_sql(sql.replace(old, new))


def upgrade():
    _replace(_BUILD, _WORLD)


def downgrade():
    conn = op.get_bind()
    conn.exec_driver_sql("LOCK TABLE agent.turn_retry IN ACCESS EXCLUSIVE MODE")
    if conn.exec_driver_sql("""
        SELECT EXISTS(SELECT FROM agent.turn_retry r JOIN agent.turn p ON p.turn_id=r.predecessor_id
            WHERE p.graph_context_execution#>>'{policy,action,surface_id}'='world')
    """).scalar_one():
        raise RuntimeError("Retain the World retry guard while discussion retries exist")
    _replace(_WORLD, _BUILD)
