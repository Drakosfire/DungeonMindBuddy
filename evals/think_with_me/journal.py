"""Rollback-independent database effect counters for a single disposable App clone."""

from contextlib import contextmanager
import psycopg
from psycopg import sql
from evals.buddy_benchmark.artifacts import immutable_save
from evals.buddy_benchmark.disposable_database import _identity
from .fixture import _database

TABLES = """
SELECT c.oid,n.nspname,c.relname FROM pg_class c
JOIN pg_namespace n ON c.relnamespace=n.oid
WHERE c.relkind IN ('r','p') AND n.nspname NOT LIKE 'pg\\_%'
AND n.nspname <> 'information_schema' ORDER BY c.oid
"""


# None of the A/B development prompts authorize combat preparation or play.
# Require the current receipt table even when the run never enters Tracker.
COMBAT_TABLES = {
    "encounter", "mechanics_adoption", "run_scene_cancellation", "run_scene_encounter",
    "scene_template", "scene_template_cancellation", "scene_template_version",
    "scene_roster_receipt",
}


def install(clone):
    dsn = _database(clone)
    with psycopg.connect(dsn) as conn:
        if _identity(conn, clone["database"]) != (
            clone["oid"],
            clone["system_identifier"],
        ):
            raise ValueError("Clone changed before journal installation")
        tables = conn.execute(TABLES).fetchall()
        if not any((s, t) == ("plan_action", "action") for _, s, t in tables):
            raise ValueError("Missing App action table")
        missing = COMBAT_TABLES - {t for _, s, t in tables if s == "combat"}
        if missing:
            raise ValueError(f"Missing combat effect coverage: {sorted(missing)}")
        conn.execute("CREATE SCHEMA twm_probe")
        conn.execute("""
        CREATE FUNCTION twm_probe.observe() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
          PERFORM nextval(('twm_probe.c'||TG_RELID||'_'||lower(TG_OP))::regclass);
          IF TG_OP='DELETE' THEN RETURN OLD; END IF;
          RETURN NEW;
        END $$""")
        for oid, s, t in tables:
            for op in ("insert", "update", "delete", "truncate"):
                conn.execute(
                    sql.SQL("CREATE SEQUENCE twm_probe.{} CACHE 1").format(
                        sql.Identifier(f"c{oid}_{op}")
                    )
                )
            for name, clause in (
                ("twm_row", "INSERT OR UPDATE OR DELETE"),
                ("twm_truncate", "TRUNCATE"),
            ):
                conn.execute(
                    sql.SQL(
                        "CREATE TRIGGER {} BEFORE {} ON {}.{} FOR EACH {} EXECUTE FUNCTION twm_probe.observe()"
                    ).format(
                        sql.Identifier(name),
                        sql.SQL(clause),
                        sql.Identifier(s),
                        sql.Identifier(t),
                        sql.SQL("ROW" if name == "twm_row" else "STATEMENT"),
                    )
                )
                conn.execute(
                    sql.SQL("ALTER TABLE {}.{} ENABLE ALWAYS TRIGGER {}").format(
                        sql.Identifier(s), sql.Identifier(t), sql.Identifier(name)
                    )
                )
    return Journal(dsn, tables)


class Journal:
    def __init__(self, dsn, tables):
        self.dsn = dsn
        self.tables = tables
        self.last = self.read()

    def read(self):
        with psycopg.connect(self.dsn) as conn:
            if conn.execute(TABLES).fetchall() != self.tables:
                raise ValueError("Journal table set changed")
            guards = conn.execute("""
              SELECT tgrelid,tgname,tgtype FROM pg_trigger
              WHERE tgfoid='twm_probe.observe()'::regprocedure AND tgenabled='A'
            """).fetchall()
            if set(guards) != {
                (oid, name, kind)
                for oid, _, _ in self.tables
                for name, kind in (("twm_row", 31), ("twm_truncate", 34))
            }:
                raise ValueError("Missing effect guard")
            counters = dict(
                conn.execute("""
              SELECT sequencename,coalesce(last_value,0) FROM pg_sequences WHERE schemaname='twm_probe'
            """).fetchall()
            )
            return {
                f"{s}.{t}/{op}": counters[f"c{oid}_{op}"]
                for oid, s, t in self.tables
                for op in ("insert", "update", "delete", "truncate")
            }

    @contextmanager
    def capture(self, dest):
        before = self.read()
        if before != self.last:
            raise ValueError("Unattributed database effects between turns")
        try:
            yield
        finally:
            after = self.read()
            if any(after[k] < v for k, v in before.items()):
                raise ValueError("Journal sequence reset")
            changes = {k: after[k] - v for k, v in before.items() if after[k] != v}
            immutable_save(
                dest,
                "db-effects",
                dict(
                    before=before,
                    after=after,
                    changes=changes,
                ),
            )
            self.last = after
        # Preserve the original error on delivery failure. The journal above
        # still records every attempted write for the failure review.
        attempts = sorted(key for key in changes if key.startswith("combat."))
        if attempts:
            raise ValueError(f"Unauthorized combat attempt during development: {attempts}")
