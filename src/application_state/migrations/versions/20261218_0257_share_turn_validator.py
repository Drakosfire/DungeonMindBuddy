"""Compile the turn guard once across insert and update in a session."""

from alembic import op

revision = "20261218_0257"
down_revision = "20261218_0256"
branch_labels = None
depends_on = None


def upgrade():
    conn = op.get_bind()
    body = conn.exec_driver_sql("""
        SELECT prosrc FROM pg_proc
        WHERE oid = 'agent.validate_turn_graph_write()'::regprocedure
    """).scalar_one()
    if (body.count("IF (SELECT (") != 4 or not body.rstrip().endswith("RETURN NULL; END;")
            or "$guard$" in body):
        raise RuntimeError("Expected the installed graph and lifecycle checks")

    # PostgreSQL plans a trigger function separately for each trigger. Preserve
    # the body verbatim, including RETURN NULL, in an ordinary invoker function.
    # Both arguments resolve to the same concrete row type, including on INSERT
    # where OLD is null. This also supports the isolated table clones in tests.
    conn.exec_driver_sql(f"""
        CREATE FUNCTION agent.validate_turn_row(tg_op text, old anyelement, new anyelement)
        RETURNS boolean LANGUAGE plpgsql AS $guard${body}$guard$
    """)
    conn.exec_driver_sql("""
        DO $grant$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='dmb_app_runtime') THEN
                GRANT EXECUTE ON FUNCTION agent.validate_turn_row(text,anyelement,anyelement)
                    TO dmb_app_runtime;
            END IF;
        END;
        $grant$
    """)
    conn.exec_driver_sql("""
        CREATE OR REPLACE FUNCTION agent.validate_turn_graph_write()
        RETURNS trigger LANGUAGE plpgsql AS $wrapper$
        BEGIN
            PERFORM agent.validate_turn_row(TG_OP, OLD, NEW);
            RETURN NULL;
        END;
        $wrapper$
    """)


def downgrade():
    raise RuntimeError("Shared turn validation requires forward recovery")
