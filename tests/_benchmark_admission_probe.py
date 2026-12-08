import concurrent.futures
from dataclasses import replace
import json
import os
import shutil
import subprocess
import time
import sys
from pathlib import Path

import psycopg
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from evals.buddy_benchmark.database_admission import Cluster, count_databases, locked_registry, create_benchmark_database, drop_benchmark_database, reconcile_reserved_database

projects = Path.home() / "Projects"
assert set(subprocess.check_output(["findmnt", "-T", str(projects), "-nr", "-o", "UUID"], text=True).split()) == {"48fa5d10-fe99-4557-9fc9-d8a2a4b41ac8"}
assert shutil.disk_usage(projects).free > 10 * 1024**3
root = Path(os.environ["DMB_ADMISSION_PROBE_ROOT"])
assert root.parent == projects / ".codex" and root.name.startswith("buddy-check.admission.")
probe_id = os.environ["DMB_ADMISSION_PROBE_ID"]
assert len(probe_id) == 16 and all(c in "0123456789abcdef" for c in probe_id)
names = [f"buddy-admit-{probe_id}-{suffix}" for suffix in ("a", "b")]

def command(*args):
    return subprocess.check_output(args, text=True, stderr=subprocess.PIPE).strip()

try:
    pins = []
    for name in names:
        command("docker", "run", "-d", "--rm", "--name", name, "-p", "127.0.0.1::5432", "--tmpfs", "/var/lib/postgresql/data:rw,size=128m", "-e", "POSTGRES_HOST_AUTH_METHOD=trust", "postgres:16")
        for _ in range(200):
            p = subprocess.run(["docker", "exec", name, "pg_isready", "-U", "postgres"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if p.returncode == 0:
                break
            time.sleep(.1)
        else:
            raise RuntimeError("isolated postgres did not start")
        port = command("docker", "port", name, "5432/tcp").rsplit(":", 1)[1]
        dsn = f"host=127.0.0.1 port={port} dbname=postgres user=postgres"
        for attempt in range(100):
            try:
                conn = psycopg.connect(dsn, autocommit=True, connect_timeout=1)
                break
            except psycopg.OperationalError:
                time.sleep(.1)
        else:
            raise RuntimeError("isolated postgres was not reachable")
        with conn:
            identity = conn.execute("SELECT system_identifier::text, current_setting('data_directory') FROM pg_control_system()").fetchone()
        pins.append(Cluster(name, dsn, *identity, "isolated-test-bind-" + name))
    pins = tuple(pins)
    lock = root / "lock"
    lock.touch(mode=0o600)
    with locked_registry(pins, str(lock), lambda _: True) as conns:
        assert count_databases(conns) == 0
        conns[pins[0].name].execute("CREATE DATABASE disabled_probe ALLOW_CONNECTIONS false")
        assert count_databases(conns) == 1
        def compete():
            try:
                with locked_registry(pins, str(lock), lambda _: True):
                    return "entered"
            except BlockingIOError:
                return "refused"
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            assert list(pool.map(lambda _: compete(), range(4))) == ["refused"] * 4
    try:
        with locked_registry(pins, str(lock), lambda _: False):
            raise AssertionError("unverified storage accepted")
    except RuntimeError as exc:
        assert "storage binding" in str(exc)
    with psycopg.connect(pins[1].admin_dsn, autocommit=True) as foreign:
        foreign.execute("SELECT pg_advisory_lock(%s, %s)", (1145913922, 1145193027))
        try:
            with locked_registry(pins, str(lock), lambda _: True):
                raise AssertionError("foreign DDL lock accepted")
        except RuntimeError as exc:
            assert "PostgreSQL DDL lock" in str(exc)
    with locked_registry(pins, str(lock), lambda _: True) as conns:
        assert count_databases(conns) == 1
        conns[pins[0].name].execute("DROP DATABASE disabled_probe")
        conns[pins[0].name].execute("CREATE ROLE admitted_worker LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE")
        conns[pins[0].name].execute("CREATE DATABASE app_fixture OWNER admitted_worker")
        oid = conns[pins[0].name].execute("SELECT oid::text FROM pg_database WHERE datname='app_fixture'").fetchone()[0]
    receipts = root / "receipts"
    receipts.mkdir(mode=0o700)
    args = (pins, str(lock), str(receipts), lambda _: True)
    with locked_registry(pins, str(lock), lambda _: True) as conns:
        conns[pins[0].name].execute("CREATE ROLE dangerous_group NOLOGIN")
        conns[pins[0].name].execute("GRANT pg_execute_server_program TO dangerous_group")
        conns[pins[0].name].execute("GRANT dangerous_group TO admitted_worker")
    try:
        create_benchmark_database(*args, target=pins[0].name, template="app_fixture", template_oid=oid, worker_role="admitted_worker", worker_scope="unit-test-scope")
        raise AssertionError("transitively privileged worker accepted")
    except RuntimeError as exc:
        assert "privileged role" in str(exc)
    with locked_registry(pins, str(lock), lambda _: True) as conns:
        conns[pins[0].name].execute("REVOKE dangerous_group FROM admitted_worker")
    allocation = create_benchmark_database(*args, target=pins[0].name, template="app_fixture", template_oid=oid, worker_role="admitted_worker", worker_scope="unit-test-scope")
    assert allocation["stage"] == "ready" and allocation["oid"].isdigit()
    rebound = (replace(pins[0], storage_binding="different-physical-storage"), pins[1])
    try:
        drop_benchmark_database(rebound, str(lock), str(receipts), lambda _: True, database=allocation["database"], verify_scope_closed=lambda _: True)
        raise AssertionError("rebound physical cluster accepted")
    except RuntimeError as exc:
        assert "cluster binding" in str(exc)
    try:
        create_benchmark_database(*args, target=pins[0].name, template="app_fixture", template_oid=oid, worker_role="admitted_worker", worker_scope="unit-test-scope")
        raise AssertionError("outstanding receipt accepted")
    except RuntimeError as exc:
        assert "outstanding" in str(exc)
    try:
        drop_benchmark_database(*args, database=allocation["database"], verify_scope_closed=lambda _: False)
        raise AssertionError("active scope accepted")
    except RuntimeError as exc:
        assert "scope" in str(exc)
    worker_dsn = pins[0].admin_dsn.replace("dbname=postgres", "dbname=" + allocation["database"]).replace("user=postgres", "user=admitted_worker")
    interrupted_temp = receipts / (".receipt-" + allocation["database"] + ".json-interrupted")
    interrupted_temp.touch(mode=0o600)
    with psycopg.connect(worker_dsn, autocommit=True) as worker:
        try:
            worker.execute("CREATE DATABASE forbidden_worker_bypass")
            raise AssertionError("restricted worker created a database")
        except psycopg.errors.InsufficientPrivilege:
            pass
        try:
            drop_benchmark_database(*args, database=allocation["database"], verify_scope_closed=lambda _: True)
            raise AssertionError("live session accepted")
        except RuntimeError as exc:
            assert "active connections" in str(exc)
    assert not interrupted_temp.exists()
    drop_benchmark_database(*args, database=allocation["database"], verify_scope_closed=lambda _: True)
    assert not list(receipts.iterdir())
    with locked_registry(pins, str(lock), lambda _: True) as conns:
        assert conns[pins[0].name].execute("SELECT count(*) FROM pg_database WHERE datname=%s", (allocation["database"],)).fetchone() == (0,)
        assert count_databases(conns) == 1
        for i in range(4):
            conns[pins[1].name].execute("CREATE DATABASE cap_fixture_" + str(i))
    try:
        create_benchmark_database(*args, target=pins[0].name, template="app_fixture", template_oid=oid, worker_role="admitted_worker", worker_scope="unit-test-scope")
        raise AssertionError("five-database cap accepted a sixth database")
    except RuntimeError as exc:
        assert "cap is full" in str(exc)
    with locked_registry(pins, str(lock), lambda _: True) as conns:
        for i in range(4):
            conns[pins[1].name].execute("DROP DATABASE cap_fixture_" + str(i))
    setup = root / "crash.json"
    setup.write_text(json.dumps({"pins": [dict(name=p.name, admin_dsn=p.admin_dsn, system_identifier=p.system_identifier, data_directory=p.data_directory, storage_binding=p.storage_binding) for p in pins], "lock": str(lock), "receipts": str(receipts), "oid": oid}))
    script = '''import json, os, sys
from evals.buddy_benchmark import database_admission as a
c=json.load(open(sys.argv[1])); pins=tuple(a.Cluster(**x) for x in c["pins"])
original=a._write_receipt
def fault(directory,name,record,*,replace):
    if replace: os._exit(77)
    return original(directory,name,record,replace=replace)
a._write_receipt=fault
a.create_benchmark_database(pins,c["lock"],c["receipts"],lambda _: True,target=pins[0].name,template="app_fixture",template_oid=c["oid"],worker_role="admitted_worker",worker_scope="crashed-test")
'''
    child = subprocess.run([os.sys.executable, "-c", script, str(setup)])
    assert child.returncode == 77
    pending = list(receipts.glob("*.json"))
    assert len(pending) == 1
    pending_record = json.loads(pending[0].read_text())
    assert pending_record["stage"] == "reserved"
    try:
        create_benchmark_database(*args, target=pins[0].name, template="app_fixture", template_oid=oid, worker_role="admitted_worker", worker_scope="unit-test-scope")
        raise AssertionError("ambiguous crashed creation accepted")
    except RuntimeError as exc:
        assert "outstanding" in str(exc)
    try:
        reconcile_reserved_database(rebound, str(lock), str(receipts), lambda _: True, database=pending_record["database"], verify_scope_closed=lambda _: True)
        raise AssertionError("crashed allocation rebound to different storage")
    except RuntimeError as exc:
        assert "cluster binding" in str(exc)
    try:
        reconcile_reserved_database(*args, database=pending_record["database"], verify_scope_closed=lambda _: False)
        raise AssertionError("crashed allocation recovered with active scope")
    except RuntimeError as exc:
        assert "scope" in str(exc)
    recovered = reconcile_reserved_database(*args, database=pending_record["database"], verify_scope_closed=lambda _: True)
    assert recovered["stage"] == "ready" and recovered["oid"].isdigit()
    drop_benchmark_database(*args, database=pending_record["database"], verify_scope_closed=lambda _: True)
    absent_name = "benchmark_run_" + "f" * 32
    absent_record = pending_record | {"database": absent_name}
    from evals.buddy_benchmark.database_admission import _write_receipt
    _write_receipt(receipts, absent_name + ".json", absent_record, replace=False)
    (receipts / (".receipt-" + absent_name + ".json-interrupted")).touch(mode=0o600)
    assert reconcile_reserved_database(*args, database=absent_name, verify_scope_closed=lambda _: True) is None
    assert not list(receipts.iterdir())
    with locked_registry(pins, str(lock), lambda _: True) as conns:
        conns[pins[0].name].execute("DROP DATABASE app_fixture")
    print("two real isolated clusters: verified disabled count, contention, DDL locks, restricted-owner create/drop, active-session refusal, five-db refusal and crash-reservation refusal")
finally:
    removal_errors = []
    for name in names:
        result = subprocess.run(["docker", "rm", "-f", "-v", name], text=True, capture_output=True)
        if result.returncode and "No such container" not in result.stderr:
            removal_errors.append(result.stderr.strip())
    if removal_errors:
        raise RuntimeError("Disposable PostgreSQL cleanup failed: " + "; ".join(removal_errors))
