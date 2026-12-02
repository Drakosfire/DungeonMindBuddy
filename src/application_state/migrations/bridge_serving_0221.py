"""Converge the verified serving App schema inside the normal upgrade transaction."""

from hashlib import sha256
from importlib import import_module

from alembic.operations import Operations

from application_state.errors import ApplicationStateMigrationError
from application_state.migrations.app_catalog_digest import app_catalog_digest


_SOURCE = "20261130_0221"
# Production stores array-level casts on two validated Graph operation status
# checks. PostgreSQL restore rewrites those casts onto the array elements. The
# remaining catalog entries match exactly, so permit both complete signatures.
_SOURCE_CATALOGS = frozenset({
    "1927d86ca97d521823a64f6ff12f6bddf5e8d142731321eb06a3dfa1eedf066c",  # restored
    "c68aca4513031f6aa757107c38570dc8bcbcbe5ddfc384724cd547cccadbeb6e",  # production
})
# At this point in main, every catalog difference except the retry migrations
# is reconciled by this bridge. Alembic then owns the canonical suffix.
_MAIN_BEFORE_RETRY = "20261128_0208"
_CHECK_DIGESTS = {
    "agent_turn_graph_completion_check": "cc9291b62d79230cf72a0caa41d2a01201c1f7f4d28c8c13b8dd48f3dee159d2",
    "agent_turn_graph_context_execution_check": "2d347a008e305f00956eab3431208179a42be5c65a534a5efcc7635f6350ec49",
    "agent_turn_graph_context_receipt_check": "423dbf01fad25ea30d3e27f4a34d4a9fe676255f3ed3b2e351680bc7be56a86a",
    "agent_turn_lifecycle_check": "cf6dcfc4a4d108983a87d0daf2431315a259db2502b690c757180d5bbb8ffc32",
}


def _migration(name):
    return import_module("application_state.migrations.versions." + name)


def _digest(value):
    return sha256(value.encode("utf-8")).hexdigest()


def _replace_storage_functions(conn, migration_context):
    pending = _migration("20261127_0201_pending_build_records")
    image = _migration("20261128_0203_pending_build_image_review")
    placement = _migration("20261128_0208_generated_image_placement")
    plan = _migration("20261128_0205_plan_graph_clarification")
    for module, args, before, after in (
        (
            pending, pending._ARGS,
            "c3a9fdc7fe92d74b37356b1f5855b559f97aded57309452ef56eeb0c2602c7a1",
            "be1bbb189a8c79411951a6729f2d28935aff7d17e20467d97e7efb22f1f17c87",
        ),
        (
            plan, plan._shape._ARGS,
            "40acf7dfe2a2d483ea3b070b309bc2d5bade3930b28c05d77807a520592d72eb",
            "68326b323485adaed7a348d72aef45664c956c609fee2348c5aa14341eb63384",
        ),
    ):
        signature = module._FUNCTION + "(" + ",".join(kind for _, kind in args) + ")"
        statement = "SELECT pg_get_functiondef(to_regprocedure(%s))"
        original = conn.exec_driver_sql(statement, (signature,)).scalar_one()
        if original is None or _digest(original) != before:
            raise ApplicationStateMigrationError(f"Unexpected 0221 storage function: {signature}")
        conn.exec_driver_sql(
            module.storage_definition().replace("CREATE FUNCTION", "CREATE OR REPLACE FUNCTION", 1)
        )
        if module is pending:
            with Operations.context(migration_context):
                image.upgrade()
            definition = conn.exec_driver_sql(statement, (signature,)).scalar_one()
            conn.exec_driver_sql(placement.extend_storage_shape(definition, pending=True))
        if _digest(conn.exec_driver_sql(statement, (signature,)).scalar_one()) != after:
            raise ApplicationStateMigrationError(f"Canonical storage function differs: {signature}")


def reconcile_serving_0221(conn, migration_context):
    """Recognize the exact deployed lineage and promote it to the canonical suffix."""
    version_table = "application_state.schema_migrations"
    if conn.exec_driver_sql("SELECT to_regclass(%s)", (version_table,)).scalar_one() is None:
        return
    if not conn.exec_driver_sql(
        f"SELECT EXISTS (SELECT FROM {version_table} WHERE version_num = %s)", (_SOURCE,)
    ).scalar_one():
        return
    conn.exec_driver_sql(f"LOCK TABLE {version_table} IN ACCESS EXCLUSIVE MODE")
    versions = conn.exec_driver_sql(f"SELECT version_num FROM {version_table}").scalars().all()
    if versions != [_SOURCE]:
        raise ApplicationStateMigrationError("Expected one serving 0221 stamp")
    conn.exec_driver_sql("LOCK TABLE agent.turn IN ACCESS EXCLUSIVE MODE")
    if app_catalog_digest(conn) not in _SOURCE_CATALOGS:
        raise ApplicationStateMigrationError("Unexpected 0221 App catalog")
    constraints = conn.exec_driver_sql(
        """SELECT conname, pg_get_constraintdef(oid), pg_get_expr(conbin, conrelid)
        FROM pg_constraint WHERE conrelid='agent.turn'::regclass
        AND contype='c' AND convalidated"""
    ).all()
    expected = {
        name: (ddl, predicate) for name, ddl, predicate in constraints if name in _CHECK_DIGESTS
    }
    if {name: _digest(ddl) for name, (ddl, _) in expected.items()} != _CHECK_DIGESTS:
        raise ApplicationStateMigrationError("Unexpected 0221 turn constraints")
    _replace_storage_functions(conn, migration_context)
    for name, (_, predicate) in expected.items():
        if conn.exec_driver_sql(
            f"SELECT EXISTS (SELECT FROM agent.turn WHERE ({predicate}) IS FALSE)"
        ).scalar_one():
            raise ApplicationStateMigrationError(f"Retained turn violates canonical {name}")
    with Operations.context(migration_context):
        _migration("20261123_0195_turn_graph_write_guards").upgrade()
        _migration("20261123_0196_turn_lifecycle_write_guard").upgrade()
    conn.exec_driver_sql(
        f"UPDATE {version_table} SET version_num = %s WHERE version_num = %s",
        (_MAIN_BEFORE_RETRY, _SOURCE),
    )
