"""One physical App identity, fresh serial fixture states and fail-closed ownership."""
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import json
import os
import secrets
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
from urllib.parse import urlsplit

import psycopg
import pytest

from application_state import cli
from application_state.errors import ApplicationStateMigrationError
from scripts import ci_app_database as database
from tests.application_state import database_fixture as owner


def test_benchmark_admission_rejects_duplicate_physical_cluster():
    from evals.buddy_benchmark.database_admission import Cluster, _validate_registry

    first = Cluster("a", "host=127.0.0.1 port=1234 dbname=postgres", "123", "/pg", "disk-a")
    copied = Cluster("b", "host=127.0.0.1 port=1235 dbname=postgres", "123", "/pg", "disk-b")
    with pytest.raises(ValueError, match="Duplicate"):
        _validate_registry((first, copied))


@pytest.mark.parametrize("endpoint", [
    "host=example.com port=1234 dbname=postgres",
    "host=127.0.0.1 dbname=postgres",
    "host=127.0.0.1 port=1234 dbname=other",
    "host=127.0.0.1 hostaddr=127.0.0.1 port=1234 dbname=postgres",
])
def test_benchmark_admission_rejects_unpinned_endpoints(endpoint):
    from evals.buddy_benchmark.database_admission import Cluster, _validate_registry

    with pytest.raises(ValueError, match="pinned local"):
        _validate_registry((Cluster("a", endpoint, "123", "/pg", "disk-a"),))


def test_benchmark_admission_refuses_nonprivate_lock_before_database_io(tmp_path, monkeypatch):
    from evals.buddy_benchmark import database_admission as admission

    lock = tmp_path / "lock"
    lock.touch(mode=0o644)
    lock.chmod(0o644)
    pin = admission.Cluster("a", "host=127.0.0.1 port=1234 dbname=postgres", "123", "/pg", "disk-a")
    monkeypatch.setattr(admission.psycopg, "connect", lambda *a, **kw: pytest.fail("unsafe database IO"))
    with pytest.raises(ValueError, match="private file"):
        with admission.locked_registry((pin,), str(lock), lambda _: True):
            pytest.fail("unsafe lock accepted")


@pytest.mark.skipif(os.environ.get("DMB_ADMISSION_POSTGRES_PROBE") != "1", reason="explicit disposable Docker probe")
def test_benchmark_admission_real_postgres():
    probe = Path(__file__).with_name("_benchmark_admission_probe.py")
    projects = Path.home() / "Projects"
    uuid = subprocess.check_output(["findmnt", "-T", str(projects), "-nr", "-o", "UUID"], text=True).split()
    assert set(uuid) == {"48fa5d10-fe99-4557-9fc9-d8a2a4b41ac8"}
    assert shutil.disk_usage(projects).free > 10 * 1024**3
    root = Path(tempfile.mkdtemp(prefix="buddy-check.admission.", dir=projects / ".codex"))
    probe_id = secrets.token_hex(8)
    env = os.environ | {"DMB_ADMISSION_PROBE_ROOT": str(root), "DMB_ADMISSION_PROBE_ID": probe_id}
    proc = None
    try:
        proc = subprocess.Popen([sys.executable, str(probe)], text=True, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, env=env, start_new_session=True)
        try:
            stdout, stderr = proc.communicate(timeout=120)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            stdout, stderr = proc.communicate()
            pytest.fail("PostgreSQL probe timed out: " + stdout + stderr)
        assert proc.returncode == 0, stdout + stderr
    finally:
        if proc is not None and proc.poll() is None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.communicate()
        errors = []
        for suffix in ("a", "b"):
            name = f"buddy-admit-{probe_id}-{suffix}"
            result = subprocess.run(["docker", "rm", "-f", "-v", name], text=True, capture_output=True)
            if result.returncode and "No such container" not in result.stderr:
                errors.append(result.stderr.strip())
        shutil.rmtree(root)
        if errors:
            pytest.fail("Disposable PostgreSQL cleanup failed: " + "; ".join(errors))


def fake_prepared(tmp_path):
    pin = {"host": "127.0.0.1", "port": 54329, "database": "benchmark_run_fixture",
           "oid": "123", "system_identifier": "456"}
    receipt = tmp_path / "owner.json"
    receipt.write_text(json.dumps({"owner": "test", "role": "per-run App", "database": pin,
                                   "cleanup_complete": False}))
    dsn = "postgresql://fixture:private-test-password@127.0.0.1:54329/benchmark_run_fixture"
    assignment = database.AppAssignment(dsn, database.replace_database(dsn, "postgres"), pin, receipt)
    snapshot = tmp_path / "snapshot.dump"
    snapshot.write_bytes(b"owned pristine fixture")
    return owner.PreparedTestDatabase(assignment, cli._alembic_head(), snapshot,
                                      sha256(snapshot.read_bytes()).hexdigest())


def test_fixture_reuses_its_real_owned_database_at_head(application_state_dsn,
                                                       application_state_database):
    prepared = application_state_database
    assert urlsplit(application_state_dsn).path == "/" + prepared.assignment.locator["database"]
    assert cli._read_current_revision(application_state_dsn) == prepared.revision == cli._alembic_head()


def test_serial_cases_keep_identity_but_reset_rows_and_schema(application_state_database):
    prepared = application_state_database
    with owner._case_database(prepared) as first:
        with psycopg.connect(first) as connection:
            connection.execute("CREATE SCHEMA fixture_probe")
            connection.execute("CREATE TABLE fixture_probe.marker(value text)")
            connection.execute("INSERT INTO fixture_probe.marker VALUES ('first state')")
    with owner._case_database(prepared) as second:
        assert first == second
        with psycopg.connect(second) as connection:
            assert connection.execute("SELECT to_regnamespace('fixture_probe')").fetchone() == (None,)
            assert connection.execute("SELECT count(*) FROM content.work_object").fetchone() == (0,)
    database.verify_assignment(prepared.assignment, idle=True)


def test_failed_body_resets_state_without_dropping_database(application_state_database):
    prepared = application_state_database
    with pytest.raises(RuntimeError, match="body failed"):
        with owner._case_database(prepared) as dsn:
            with psycopg.connect(dsn) as connection:
                connection.execute("CREATE SCHEMA failed_case")
            raise RuntimeError("body failed")
    with owner._case_database(prepared) as dsn:
        with psycopg.connect(dsn) as connection:
            assert connection.execute("SELECT to_regnamespace('failed_case')").fetchone() == (None,)
    database.verify_assignment(prepared.assignment, idle=True)


def test_nested_case_refuses_before_reset(tmp_path, monkeypatch):
    prepared = fake_prepared(tmp_path)
    prepared.active_thread = threading.get_ident()
    monkeypatch.setattr(owner, "_restore_prepared", lambda *a: pytest.fail("Nested reset"))
    with pytest.raises(RuntimeError, match="Concurrent or nested"):
        with owner._case_database(prepared):
            pytest.fail("Nested case admitted")


def test_snapshot_corruption_refuses_before_database_io(tmp_path, monkeypatch):
    prepared = replace(fake_prepared(tmp_path), snapshot_sha256="0" * 64)
    monkeypatch.setattr(database, "_CONNECT", lambda *a, **k: pytest.fail("Unbound database IO"))
    with pytest.raises(ValueError, match="snapshot changed"):
        with owner._case_database(prepared):
            pytest.fail("Corrupt snapshot admitted")


@pytest.mark.parametrize("fault", ["url", "admin", "name", "oid", "cluster", "role", "released"])
def test_changed_assignment_refuses_before_database_io(tmp_path, monkeypatch, fault):
    prepared = fake_prepared(tmp_path)
    assignment = prepared.assignment
    if fault == "url":
        assignment = replace(assignment, dsn=database.replace_database(assignment.dsn, "another_database"))
    elif fault == "admin":
        assignment = replace(assignment, admin_dsn=assignment.admin_dsn + "?application_name=changed")
    elif fault in {"name", "oid", "cluster"}:
        key = {"name": "database", "oid": "oid", "cluster": "system_identifier"}[fault]
        assignment = replace(assignment, locator=assignment.locator | {key: "foreign"})
    else:
        record = json.loads(assignment.receipt.read_text())
        record["role" if fault == "role" else "cleanup_complete"] = "read-only Core" if fault == "role" else True
        assignment.receipt.write_text(json.dumps(record))
    monkeypatch.setattr(database, "_CONNECT", lambda *a, **k: pytest.fail("Unbound database IO"))
    with pytest.raises(ValueError):
        database.verify_assignment(assignment)


def test_changed_installed_head_refuses_before_reset(tmp_path, monkeypatch):
    prepared = replace(fake_prepared(tmp_path), revision="different-installed-head")
    monkeypatch.setattr(owner, "_restore_prepared", lambda *a: pytest.fail("Stale source reset"))
    with pytest.raises(RuntimeError, match="installed schema head"):
        with owner._case_database(prepared):
            pytest.fail("Stale source admitted")


def test_local_ci_never_allocates_or_falls_back_without_owner(monkeypatch):
    monkeypatch.delenv(database.OWNER_ENV, raising=False)
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.setattr(database, "_CONNECT", lambda *a, **k: pytest.fail("Operator database IO"))
    with pytest.raises(RuntimeError, match="never falls back"):
        with database.app_workstream():
            pytest.fail("Unassigned App admitted")


def test_pg_clients_clear_ambient_routing_and_keep_password_out_of_argv(tmp_path, monkeypatch):
    prepared = fake_prepared(tmp_path)
    seen = []
    monkeypatch.setattr(database, "verify_assignment", lambda *a, **k: None)
    monkeypatch.setenv("PGHOSTADDR", "192.0.2.1")
    monkeypatch.setenv("PGSERVICE", "operator")
    monkeypatch.setenv("PGPASSFILE", "/operator/passwords")
    monkeypatch.setenv("PGOPTIONS", "-c default_transaction_read_only=on")
    def run(argv, **kwargs):
        seen.append((argv, kwargs))
        return subprocess.CompletedProcess(argv, 0, b"", b"")
    monkeypatch.setattr(database, "_RUN", run)
    database.postgres_client("pg_dump", prepared.assignment, ["--format=custom"])
    argv, options = seen[0]
    assert "private-test-password" not in repr(argv)
    assert {key for key in options["env"] if key.startswith("PG")} == {
        "PGHOST", "PGPORT", "PGDATABASE", "PGUSER", "PGPASSWORD",
    }
    assert options["env"]["PGDATABASE"] == prepared.assignment.locator["database"]


def test_pg_client_failure_preserves_diagnostic_without_password(tmp_path, monkeypatch):
    prepared = fake_prepared(tmp_path)
    monkeypatch.setattr(database, "verify_assignment", lambda *a, **k: None)
    monkeypatch.setattr(database, "_RUN", lambda *a, **k: subprocess.CompletedProcess(
        a[0], 1, b"", b"SQL failure private-test-password"))
    with pytest.raises(RuntimeError, match="SQL failure") as error:
        database.postgres_client("pg_restore", prepared.assignment, [])
    assert "private-test-password" not in str(error.value)


def test_live_connection_refuses_fixture_reset(application_state_database, monkeypatch):
    prepared = application_state_database
    monkeypatch.setattr(owner, "clear_fixture_state", lambda *a: pytest.fail("Reset with live connection"))
    with psycopg.connect(prepared.dsn):
        with pytest.raises(RuntimeError, match="connections must close"):
            owner._restore_prepared(prepared)


def test_empty_phase_uses_same_database_and_restores_head(application_state_dsn,
                                                         application_state_database):
    prepared = application_state_database
    with owner.empty_app_state(prepared) as empty:
        assert empty == application_state_dsn
        with pytest.raises(ApplicationStateMigrationError):
            cli.assert_at_head(dsn=empty)
    cli.assert_at_head(dsn=application_state_dsn)


def test_empty_phase_requires_one_serial_case(tmp_path):
    prepared = fake_prepared(tmp_path)
    with pytest.raises(RuntimeError, match="one active serial"):
        with owner.empty_app_state(prepared):
            pytest.fail("Unowned empty state")


def test_migration_failure_closes_owned_engine(application_state_dsn,
                                              application_state_database, monkeypatch):
    from alembic.runtime.environment import EnvironmentContext
    prepared = application_state_database
    with owner.empty_app_state(prepared) as dsn:
        def fail(*args, **kwargs):
            raise RuntimeError("injected migration failure")
        with monkeypatch.context() as patch:
            patch.setattr(EnvironmentContext, "run_migrations", fail)
            with pytest.raises(RuntimeError, match="injected migration failure"):
                cli.upgrade_to_head(dsn=dsn)
        database.verify_assignment(prepared.assignment, idle=True)


def test_concurrent_case_refuses_before_reset_during_head_lookup(tmp_path, monkeypatch):
    prepared = fake_prepared(tmp_path)
    reached = threading.Event()
    release = threading.Event()
    resets = []
    failures = []
    def head():
        if threading.current_thread().name == "first-fixture-owner":
            reached.set()
            assert release.wait(3)
        return prepared.revision
    def enter():
        try:
            with owner._case_database(prepared):
                pass
        except BaseException as error:
            failures.append((threading.current_thread().name, error))
    monkeypatch.setattr(cli, "_alembic_head", head)
    monkeypatch.setattr(owner, "_restore_prepared", lambda *a: resets.append(threading.current_thread().name))
    first = threading.Thread(target=enter, name="first-fixture-owner")
    second = threading.Thread(target=enter, name="second-fixture-owner")
    first.start()
    try:
        assert reached.wait(2)
        second.start()
        second.join(2)
        assert not second.is_alive()
        assert not resets
        assert len(failures) == 1 and failures[0][0] == "second-fixture-owner"
        assert isinstance(failures[0][1], RuntimeError)
    finally:
        release.set()
        first.join(3)
        if second.ident is not None:
            second.join(3)
    assert not first.is_alive() and not second.is_alive()
    assert resets == ["first-fixture-owner", "first-fixture-owner"]


@pytest.mark.parametrize("outcome", ["accepted", "abandoned", "error", "interrupt", "drop-error", "closure-error"])
def test_managed_job_owns_one_clone_through_verified_teardown(tmp_path, monkeypatch, outcome):
    from contextlib import contextmanager
    from evals.buddy_benchmark import disposable_database
    events = []
    seed = {"host": "127.0.0.1", "port": 54329,
            "database": "dungeonbuddy_app_state_test_seed", "oid": "1", "system_identifier": "456"}
    clone = {**seed, "database": "benchmark_run_managed", "oid": "2"}
    monkeypatch.delenv(database.OWNER_ENV, raising=False)
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv(database.ADMIN_ENV, "postgresql://fixture@127.0.0.1:54329/postgres")
    monkeypatch.setenv(database.TEMPLATE_ENV, seed["database"])
    monkeypatch.setenv(database.ROOT_ENV, str(tmp_path))
    class Connection:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def execute(self, query, args=None):
            self.query, self.args = query, args
            return self
        def fetchone(self):
            if "WHERE datname" in self.query:
                if self.args[0] == seed["database"]:
                    return ("1", "456")
                return ("2", "456") if outcome == "drop-error" else None
            return ("456",)
    monkeypatch.setattr(database, "_CONNECT", lambda *args, **kwargs: Connection())
    @contextmanager
    def disposable(admin, pin):
        assert pin == seed
        events.append("allocate")
        try:
            yield clone
        finally:
            events.append("drop")
            if outcome == "drop-error":
                raise RuntimeError("exact clone teardown failed")
    monkeypatch.setattr(disposable_database, "disposable_benchmark_database", disposable)
    def verify(assignment, *, idle=False):
        assert assignment.locator == clone
        assert idle
        events.append("closed")
        if outcome == "closure-error":
            raise RuntimeError("connections remain")
    monkeypatch.setattr(database, "verify_assignment", verify)
    def run():
        with database.app_workstream(accepted=lambda: outcome == "accepted") as assignment:
            assert assignment.locator == clone
            with pytest.raises(RuntimeError, match="existing CI workstream receipt"):
                with database.app_workstream():
                    pytest.fail("Concurrent aggregate allocated another clone")
            events.append("body")
            if outcome == "interrupt":
                raise KeyboardInterrupt
            if outcome == "error":
                raise RuntimeError("worker failed")
    if outcome == "interrupt":
        with pytest.raises(KeyboardInterrupt):
            run()
    elif outcome in {"error", "drop-error", "closure-error"}:
        with pytest.raises(RuntimeError):
            run()
    else:
        run()
    receipt = json.loads((tmp_path / "app-owner.json").read_text())
    assert receipt["stage"] == ("job_accepted" if outcome == "accepted" else "job_abandoned")
    assert receipt["cleanup_complete"] is (outcome != "drop-error")
    assert events == ["allocate", "body", "closed", "drop"]


def test_managed_job_refuses_existing_receipt_before_database_io(tmp_path, monkeypatch):
    monkeypatch.delenv(database.OWNER_ENV, raising=False)
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv(database.ADMIN_ENV, "postgresql://fixture@127.0.0.1:54329/postgres")
    monkeypatch.setenv(database.TEMPLATE_ENV, "dungeonbuddy_app_state_test_seed")
    monkeypatch.setenv(database.ROOT_ENV, str(tmp_path))
    (tmp_path / "app-owner.json").write_text("{}")
    monkeypatch.setattr(database, "_CONNECT", lambda *a, **k: pytest.fail("Uninspected clone allocation"))
    with pytest.raises(RuntimeError, match="existing CI workstream receipt"):
        with database.app_workstream():
            pytest.fail("Replaced retained owner")


def test_fixture_io_survives_product_path_open_guard(application_state_dsn,
                                                    application_state_database, monkeypatch):
    from pathlib import Path
    # Product tests deliberately reject all Path.open calls. Their patch remains
    # active during fixture teardown, which must restore its private snapshot.
    monkeypatch.setattr(Path, "open", lambda *a, **k: pytest.fail("Product path hook reached fixture IO"))
    assert database.snapshot_digest(application_state_database.snapshot) == application_state_database.snapshot_sha256
    database.verify_assignment(application_state_database.assignment, idle=True)


@pytest.mark.parametrize("backend_type", ["autovacuum worker", "client backend", "parallel worker", None])
def test_idle_check_ignores_only_autovacuum_in_real_sql(application_state_database,
                                                      monkeypatch, backend_type):
    assignment = application_state_database.assignment
    original = database._CONNECT
    # Evaluate the ownership predicate on PostgreSQL itself, without starting a
    # maintenance worker, changing settings, or creating another database.
    class Connection:
        def __init__(self, connection): self.connection = connection
        def __enter__(self):
            self.connection.__enter__()
            return self
        def __exit__(self, *args): return self.connection.__exit__(*args)
        def execute(self, query, parameters=None):
            if "pg_stat_activity" in query:
                query = (
                    "WITH pg_stat_activity(datname,pid,backend_type,state,application_name) AS "
                    "(VALUES (%s::text,111,'autovacuum worker'::text,'active'::text,''::text),"
                    "(%s::text,222,%s::text,'active'::text,''::text)) " + query
                )
                parameters = (assignment.locator["database"], assignment.locator["database"],
                              backend_type, *parameters)
            return self.connection.execute(query, parameters)
    monkeypatch.setattr(database, "_CONNECT", lambda *a, **k: Connection(original(*a, **k)))
    ticks = iter([0, 10])
    monkeypatch.setattr(database, "_MONOTONIC", lambda: next(ticks))
    if backend_type == "autovacuum worker":
        database.verify_assignment(assignment, idle=True)
    else:
        with pytest.raises(RuntimeError, match="workers/connections must close"):
            database.verify_assignment(assignment, idle=True)
