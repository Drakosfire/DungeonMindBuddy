"""Manage the disposable App database and run focused local pytest cases."""

from __future__ import annotations

import argparse
import fcntl
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import tempfile
import time
from typing import BinaryIO
from urllib.parse import urlsplit

import yaml


ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / ".run" / "dev-app-db"
DATABASE = "dungeonbuddy_application_state"
ROLE = "buddy"
DSN_ENV = "DUNGEONBUDDY_APPLICATION_STATE_DATABASE_URL"
LABEL = "com.dungeonmind.buddy.dev-app-lease"
SCHEMA = "dmb_dev_app_db_v1"


def private_write(path: Path, text: str) -> None:
    temporary = path.with_name(f".{path.name}.{secrets.token_hex(8)}")
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(text)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def checkout_revision() -> str:
    return subprocess.check_output(
        ["git", "--no-replace-objects", "rev-parse", "HEAD"], cwd=ROOT, text=True,
    ).strip()


def docker_environment(env: dict[str, str] | None = None) -> dict[str, str]:
    return {
        key: value for key, value in (os.environ | (env or {})).items()
        if key not in ("DOCKER_CONTEXT", "DOCKER_HOST", "DOCKER_TLS_VERIFY", "DOCKER_CERT_PATH", "DOCKER_TLS")
    }


def docker(
    socket: Path, *args: str, env: dict[str, str] | None = None,
    accept_missing: bool = False, lock_fd: int | None = None,
) -> str | None:
    result = subprocess.run(
        ["docker", "--host", f"unix://{socket}", *args],
        cwd=ROOT, env=docker_environment(env), capture_output=True, text=True, timeout=60, check=False,
        pass_fds=() if lock_fd is None else (lock_fd,),
    )
    if result.returncode:
        message = result.stderr.strip()
        if accept_missing and "no such container" in message.lower():
            return None
        raise RuntimeError(f"Docker {args[0]} failed: {message}")
    return result.stdout.strip()


def container_name(owner: dict) -> str:
    return f"buddy-dev-app-{owner['lease']}"


def read_owner(path: Path, socket: Path) -> dict:
    if path.is_symlink() or path.stat().st_uid != os.getuid() or path.stat().st_mode & 0o077:
        raise ValueError("The database receipt must be owned by this user and private")
    owner = json.loads(path.read_text(encoding="utf-8"))
    if (
        not isinstance(owner, dict)
        or owner.get("schema") != SCHEMA
        or owner.get("checkout") != str(ROOT)
        or owner.get("socket") != str(socket)
        or not re.fullmatch(r"[a-f0-9]{24}", owner.get("lease", ""))
        or owner.get("engine") != docker(socket, "info", "--format", "{{.ID}}")
    ):
        raise ValueError("The database receipt does not match this checkout and local Docker engine")
    return owner


def inspect_owned(socket: Path, owner: dict) -> dict | None:
    identity = owner.get("container") or container_name(owner)
    raw = docker(socket, "container", "inspect", identity, accept_missing=True)
    if raw is None:
        return None
    (container,) = json.loads(raw)
    if (
        not re.fullmatch(r"[a-f0-9]{64}", container["Id"])
        or container["Name"] != f"/{container_name(owner)}"
        or (container["Config"]["Labels"] or {}).get(LABEL) != owner["lease"]
        or (owner.get("container") and container["Id"] != owner["container"])
        or any(mount["Type"] != "tmpfs" for mount in container["Mounts"])
    ):
        raise ValueError("The inspected container does not match the checkout's disposable database lease")
    return container


def loopback_port(container: dict) -> int:
    bindings = container["NetworkSettings"]["Ports"].get("5432/tcp")
    (binding,) = bindings or ()
    if binding["HostIp"] != "127.0.0.1" or not 0 < int(binding["HostPort"]) < 65536:
        raise ValueError("Expected a single loopback-only PostgreSQL listener")
    return int(binding["HostPort"])


def wait_ready(socket: Path, container_id: str) -> None:
    for attempt in range(30):
        try:
            docker(socket, "exec", container_id, "pg_isready", "-h", "127.0.0.1", "-U", ROLE, "-d", DATABASE)
            return
        except RuntimeError:
            if attempt == 29:
                raise
            time.sleep(1)


def run_owned_python(job: str, code: str, dsn: str, lock_fd: int, *args: str) -> str:
    environment = {
        "PATH": os.environ.get("PATH", os.defpath),
        "PYTHONPATH": str(ROOT / "src"),
        "PYTHONDONTWRITEBYTECODE": "1",
        "DMB_DOTENV_ROOT": str(STATE / "environment"),
        DSN_ENV: dsn,
    }
    result = subprocess.run(
        [sys.executable, "-c", code, *args], cwd=ROOT, env=environment,
        capture_output=True, text=True, timeout=120, check=False, pass_fds=(lock_fd,),
    )
    log = STATE / f"{job}.log"
    password = urlsplit(dsn).password
    output = (result.stdout + result.stderr).replace(dsn, "<disposable App DSN>")
    private_write(log, output.replace(password, "<redacted>") if password else output)
    if result.returncode:
        raise RuntimeError(f"Disposable App {job} failed; see {log}")
    return result.stdout.splitlines()[-1]


def restore_schema(dsn: str, lock_fd: int) -> str:
    code = """
from application_state.local_play_bootstrap import apply_bootstrap, format_report
report = apply_bootstrap(load_env=False)
print(format_report(report, command="disposable development database"))
if report.schema_status != "ready" or report.schema_current != report.schema_head:
    raise SystemExit(1)
print(report.schema_current)
"""
    return run_owned_python("bootstrap", code, dsn, lock_fd)


def running_container(socket: Path, owner: dict) -> dict:
    container = inspect_owned(socket, owner)
    if (
        owner.get("removal_requested")
        or owner["revision"] != checkout_revision()
        or not owner.get("schema_revision")
        or container is None
        or not container["State"]["Running"]
        or container["State"]["StartedAt"] != owner.get("started_at")
        or loopback_port(container) != owner.get("port")
    ):
        raise ValueError("Start this checkout's disposable App database first")
    return container


def seed_world_fixture(socket: Path, owner: dict, lock_fd: int) -> dict:
    running_container(socket, owner)
    root = STATE / "fixture"
    validate_private_directory(root, create=True)
    code = """
import json
from pathlib import Path
import sys
from scripts.dev_offline_fixture import seed_fixture
print(json.dumps(seed_fixture(Path(sys.argv[1]))))
"""
    result = run_owned_python("seed", code, app_dsn(owner), lock_fd, str(root))
    return {"status": "seeded", **json.loads(result)}


def app_dsn(owner: dict) -> str:
    return f"postgresql://{ROLE}:{owner['password']}@127.0.0.1:{owner['port']}/{DATABASE}"


def start_db(socket: Path, receipt: Path, owner: dict | None, lock_fd: int) -> dict:
    revision = checkout_revision()
    if owner is None:
        engine = docker(socket, "info", "--format", "{{.ID}}")
        if not engine:
            raise ValueError("Local Docker engine has no identity")
        owner = {
            "schema": SCHEMA, "checkout": str(ROOT), "revision": revision, "socket": str(socket),
            "engine": engine, "lease": secrets.token_hex(12), "password": secrets.token_urlsafe(24),
            "allocation": "claimed",
        }
        private_write(receipt, json.dumps(owner))
    if owner.get("removal_requested"):
        raise RuntimeError("The lease is being removed; retry down before starting a new database")
    if owner["revision"] != revision:
        raise ValueError("The lease belongs to a different checkout revision; remove it before starting here")
    container = inspect_owned(socket, owner)
    if container is None:
        if owner.get("allocation") == "unconfirmed":
            raise RuntimeError("Database allocation is unconfirmed; retain the lease and inspect the exact container")
        if owner.get("container"):
            raise ValueError("The recorded container is missing; clear the old lease with down")
        compose = yaml.safe_load((ROOT / "compose.postgres.app-state.yml").read_text(encoding="utf-8"))
        image = compose["services"]["app-state-postgres-pg19"]["image"]
        if not re.fullmatch(r"postgres:[^@]+@sha256:[a-f0-9]{64}", image):
            raise ValueError("The App-state PostgreSQL image must be digest-pinned")
        docker(socket, "image", "inspect", image, "--format", "{{.Id}}")
        owner["allocation"] = "unconfirmed"
        private_write(receipt, json.dumps(owner))
        container_id = docker(
            socket, "run", "--detach", "--pull=never", "--name", container_name(owner),
            "--label", f"{LABEL}={owner['lease']}", "--publish", "127.0.0.1::5432",
            "--tmpfs", "/var/lib/postgresql", "--env", "POSTGRES_PASSWORD",
            "--env", f"POSTGRES_DB={DATABASE}", "--env", f"POSTGRES_USER={ROLE}", image,
            env={"POSTGRES_PASSWORD": owner["password"]}, lock_fd=lock_fd,
        )
        if not re.fullmatch(r"[a-f0-9]{64}", container_id or ""):
            raise ValueError("Docker did not return a confirmed container identity")
        owner.update(container=container_id, allocation="confirmed")
        private_write(receipt, json.dumps(owner))
        container = inspect_owned(socket, owner)
    if container is None or not container["State"]["Running"]:
        raise RuntimeError("The owned container is not running; inspect it or remove it with down")
    container_id = container["Id"]
    port = loopback_port(container)
    started_at = container["State"]["StartedAt"]
    if owner.get("started_at", started_at) != started_at:
        raise ValueError("The disposable container restarted; clear its lease with down before recreating it")
    owner.update(container=container_id, port=port, started_at=started_at,
                 allocation="confirmed", schema_revision=None)
    private_write(receipt, json.dumps(owner))
    wait_ready(socket, container_id)
    dsn = app_dsn(owner)
    schema = restore_schema(dsn, lock_fd)
    current = inspect_owned(socket, owner)
    if current is None or not current["State"]["Running"] or current["State"]["StartedAt"] != started_at:
        raise RuntimeError("The owned database stopped or restarted during bootstrap")
    environment = STATE / "environment"
    private_write(environment / ".env", f"{DSN_ENV}={dsn}\n")
    owner["schema_revision"] = schema
    private_write(receipt, json.dumps(owner))
    return {"status": "ready", "revision": revision, "container": container_id, "port": port,
            "schema_revision": schema, "dotenv_root": str(environment)}


def validate_private_directory(directory: Path, *, create: bool) -> None:
    if directory.resolve() != directory:
        raise ValueError(f"The disposable {directory.name} directory cannot be a symlink")
    if create:
        directory.mkdir(mode=0o700, exist_ok=True)
    if directory.exists() and (
        not directory.is_dir() or directory.stat().st_uid != os.getuid()
        or directory.stat().st_mode & 0o077
    ):
        raise ValueError(f"The disposable {directory.name} directory must be private and owned by this user")


def run_container_postgres_client(
    socket: Path, port: int, argv: list[str], env: dict[str, str], stdout: int | BinaryIO,
) -> subprocess.CompletedProcess[bytes]:
    owner = read_owner(STATE / "owner.json", socket)
    container = running_container(socket, owner)
    if owner["port"] != port:
        raise ValueError("Test database port differs from the active App lease")
    # The fixture verifies the clone on the host endpoint. The server-matched
    # clients use that same container's internal port, even on hosts without pg tools.
    client_env = docker_environment(env | {"PGPORT": "5432"})
    command = ["docker", "--host", f"unix://{socket}", "exec"]
    for key in ("PGHOST", "PGPORT", "PGDATABASE", "PGUSER", "PGPASSWORD"):
        if key in client_env:
            command += ["--env", key]
    if argv[0] == "pg_restore":
        with Path(argv[-1]).open("rb") as archive:
            return subprocess.run(
                [*command, "-i", container["Id"], *argv[:-1]], cwd=ROOT, env=client_env,
                stdin=archive, stdout=stdout, stderr=subprocess.PIPE, check=False,
            )
    return subprocess.run(
        [*command, container["Id"], *argv], cwd=ROOT, env=client_env, stdin=subprocess.DEVNULL,
        stdout=stdout, stderr=subprocess.PIPE, check=False,
    )


def run_focused_tests(socket: Path, owner: dict, lock_fd: int, selectors: list[str]) -> int:
    from scripts.ci_app_database import assignment_variables, owned_app_workstream, replace_database
    from scripts.ci_contract import _run_worker

    running_container(socket, owner)
    work = Path(tempfile.mkdtemp(prefix="app-test-", dir=STATE))
    dotenv_root = work / "environment"
    dotenv_root.mkdir(mode=0o700)
    admin = replace_database(app_dsn(owner), "postgres")
    status = None
    with owned_app_workstream(
        admin, DATABASE, work, owner="Buddy local pytest",
        accepted=lambda: status == 0, local_socket=socket,
    ) as assignment:
        environment = {
            "PATH": os.environ.get("PATH", os.defpath),
            "DMB_DOTENV_ROOT": str(dotenv_root),
            "PYTHONDONTWRITEBYTECODE": "1",
            **assignment_variables(assignment),
        }
        status = _run_worker(
            [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
             "--basetemp", str(work / "pytest"), *selectors],
            ROOT, env=environment, pass_fds=(lock_fd,),
        )
    return status


def operate(action: str, socket: Path, selectors: list[str] | None = None) -> dict | int:
    receipt = STATE / "owner.json"
    if not receipt.exists():
        if action in {"seed", "test"}:
            raise ValueError("Start this checkout's disposable App database first")
        if action != "start":
            return {"status": "absent"}
    if STATE.resolve() != STATE:
        raise ValueError("The checkout's App database state directory cannot be a symlink")
    STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    if STATE.stat().st_uid != os.getuid() or STATE.stat().st_mode & 0o077:
        raise ValueError("The App database state directory must be private")
    with (STATE / "lock").open("a") as lock:
        mode = fcntl.LOCK_SH if action == "status" else fcntl.LOCK_EX
        fcntl.flock(lock, mode | fcntl.LOCK_NB)
        owner = read_owner(receipt, socket) if receipt.exists() else None
        validate_private_directory(STATE / "environment", create=action == "start")
        if action == "start":
            return start_db(socket, receipt, owner, lock.fileno())
        if action == "seed":
            if owner is None:
                raise ValueError("Start this checkout's disposable App database before seeding")
            return seed_world_fixture(socket, owner, lock.fileno())
        if action == "test":
            if owner is None or not selectors:
                raise ValueError("Start the disposable App database and supply focused pytest node IDs")
            return run_focused_tests(socket, owner, lock.fileno(), selectors)
        if owner is None:
            return {"status": "absent"}
        container = inspect_owned(socket, owner)
        if action == "status":
            if owner.get("removal_requested"):
                status = "removal-requested"
            elif container is None and owner.get("allocation") == "unconfirmed":
                status = "allocation-unconfirmed"
            elif container is None or not container["State"]["Running"]:
                status = "unavailable"
            elif owner.get("started_at") != container["State"]["StartedAt"]:
                status = "unverified"
            else:
                status = "running"
            return {
                "status": status,
                "revision": owner["revision"], "revision_matches_checkout": checkout_revision() == owner["revision"],
                "schema_revision": owner.get("schema_revision") if status == "running" else None,
                "port": loopback_port(container) if status == "running" else None,
            }
        if container is None and owner.get("allocation") == "unconfirmed":
            raise RuntimeError("Database allocation is unconfirmed; retain the lease and inspect the exact container")
        if container is not None:
            owner.update(container=container["Id"], allocation="confirmed", removal_requested=True)
            private_write(receipt, json.dumps(owner))
            docker(socket, "rm", "-f", container["Id"], lock_fd=lock.fileno())
            if inspect_owned(socket, owner) is not None:
                raise RuntimeError("Owned container remains after removal")
        (STATE / "environment/.env").unlink(missing_ok=True)
        receipt.unlink()
        return {"status": "removed"}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("start", "seed", "status", "down", "test"))
    parser.add_argument("--socket", type=Path, default=Path("/var/run/docker.sock"))
    parser.add_argument("selectors", nargs="*")
    args = parser.parse_args()
    if args.action == "test":
        if not args.selectors or not all("::" in node and node.startswith("tests/") for node in args.selectors):
            parser.error("Supply focused pytest node IDs such as tests/path.py::test_case")
    elif args.selectors:
        parser.error("Only app-db test accepts pytest node IDs")
    try:
        socket = args.socket.resolve()
        if not socket.is_socket():
            raise ValueError("Use a local Docker Unix socket")
        result = operate(args.action, socket, args.selectors)
        if isinstance(result, int):
            raise SystemExit(result)
        print(json.dumps(result, indent=2))
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError) as error:
        parser.exit(1, f"Disposable App database operation failed: {error}\n")


if __name__ == "__main__":
    main()
