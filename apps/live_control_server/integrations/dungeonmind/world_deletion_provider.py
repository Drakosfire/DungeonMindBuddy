"""Hosted opt-in for separately provisioned World deletion roles."""

import os

from psycopg.conninfo import conninfo_to_dict, make_conninfo

from application_state.config import load_runtime_dsn
from application_state.unit_of_work import checked_unit_of_work
from apps.live_control_server.config import world_graph_authority_database_url
from apps.live_control_server.routes.world_deletion import WorldDeletionProvider


def _login(runtime: str, role: str, password_name: str) -> str:
    # Use the exact runtime database and transport. Never accept a second
    # database target or inherit an override of the effective role.
    params = conninfo_to_dict(runtime)
    password = os.environ.get(password_name)
    if (not password or not params.get("user") or params["user"] == role
            or not params.get("dbname") or "options" in params or "service" in params):
        raise ValueError
    return make_conninfo(runtime, user=role, password=password, connect_timeout=5)


def hosted_world_deletion() -> WorldDeletionProvider | None:
    if os.environ.get("DMB_WORLD_DELETION_ENABLED") != "1":
        return None
    try:
        return _verified_provider()
    except Exception:
        # Driver errors and DSNs must never enter startup logs.
        raise RuntimeError("World deletion configuration or permissions unavailable") from None


def _verified_provider() -> WorldDeletionProvider:
    from dungeonmind.infrastructure.postgres import PostgresDatabase
    from dungeonmind.infrastructure.postgres.vnext_deletion import PostgresDeletionAuthority
    from worldkeeper import OwnerScopedPurgeCoordinator, VerifiedPurgeCancellation

    if not (VerifiedPurgeCancellation and callable(OwnerScopedPurgeCoordinator.purge_decision)
            and callable(PostgresDeletionAuthority.cancel)):
        raise ValueError
    native_dsn = _login(world_graph_authority_database_url() or "", "dmb_world_purge",
                        "DMB_WORLD_PURGE_PASSWORD")
    runtime = load_runtime_dsn()
    app_dsn = _login(runtime, "dmb_world_settlement", "DMB_WORLD_SETTLEMENT_PASSWORD")
    with checked_unit_of_work(app_dsn) as conn:
        ok, = conn.execute("""
            SELECT current_user=session_user AND current_user='dmb_world_settlement'
              AND NOT (rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb)
              AND NOT has_function_privilege('public', f, 'EXECUTE')
              AND NOT has_function_privilege(%s::name, f, 'EXECUTE')
              AND has_function_privilege(current_user, f, 'EXECUTE')
              AND NOT has_table_privilege(current_user,'workspace.purge_operation','DELETE,TRUNCATE')
            FROM pg_roles, (SELECT 'workspace.release_world_claim(uuid,text,text,jsonb)'::regprocedure AS f) fn
            WHERE rolname=current_user
        """, (conninfo_to_dict(runtime)["user"],)).fetchone()
        if not ok:
            raise ValueError
    database = PostgresDatabase(native_dsn)
    with database.transaction() as conn:
        conn.execute("SET TRANSACTION READ ONLY")
        if not conn.execute("""
            SELECT current_user=session_user AND current_user='dmb_world_purge'
              AND NOT (rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb)
              AND NOT has_schema_privilege(current_user,'dungeonmind','CREATE')
              AND has_table_privilege(current_user,'dungeonmind.world_identity_claim','SELECT')
              AND NOT has_any_column_privilege(current_user,'dungeonmind.world_identity_claim','INSERT,UPDATE')
              AND NOT has_table_privilege(current_user,'dungeonmind.world_identity_claim','DELETE,TRUNCATE,TRIGGER')
              AND has_table_privilege(current_user,r,'SELECT')
              AND has_table_privilege(current_user,r,'INSERT')
              AND has_table_privilege(current_user,d,'SELECT')
              AND NOT EXISTS (SELECT FROM unnest(ARRAY['operation_id','purge_id','cancellation','fingerprint']) k
                              WHERE NOT has_column_privilege(current_user,d,k,'INSERT'))
              AND NOT has_column_privilege(current_user,d,'committed','INSERT')
              AND NOT has_any_column_privilege(current_user,r,'UPDATE')
              AND NOT has_any_column_privilege(current_user,d,'UPDATE')
              AND NOT has_table_privilege(current_user,r,'DELETE,TRUNCATE,TRIGGER')
              AND NOT has_table_privilege(current_user,d,'DELETE,TRUNCATE,TRIGGER') AS ready
            FROM pg_roles, (SELECT 'dungeonmind.knowledge_deletion_receipts'::regclass AS r,
                                    'dungeonmind.deletion_decision'::regclass AS d) ledgers
            WHERE rolname=current_user
        """).fetchone()["ready"]:
            raise ValueError
    return WorldDeletionProvider.native(database, allow_cancel=True, settlement_dsn=app_dsn)
