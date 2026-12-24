"""Serve the real Buddy UI and API with only checkout-owned fixture data."""

from __future__ import annotations

import argparse
import asyncio
from contextlib import contextmanager
import fcntl
import hashlib
from http.client import HTTPConnection, HTTPException
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import signal
import socket
import subprocess
import tempfile
import time

from scripts.dev_app_database import (
    DSN_ENV, ROOT, STATE as APP_DB, app_dsn, checkout_revision, inspect_owned,
    loopback_port, private_write, read_owner, validate_private_directory,
)


STATE = ROOT / ".run" / "dev-fixture-web"
RECEIPT = STATE / "owner.json"
READY_PATH = "/.buddy-fixture-ready"
SCHEMA = "dmb_dev_fixture_web_v1"


def clean_revision() -> str:
    revision = checkout_revision()
    changes = subprocess.check_output(
        ["git", "status", "--porcelain", "--untracked-files=normal"], cwd=ROOT,
    )
    if changes or revision != checkout_revision():
        raise ValueError("Fixture web requires a clean checkout at a fixed revision")
    return revision


@contextmanager
def launcher_lock():
    if STATE.parent.resolve() != STATE.parent:
        raise ValueError("The checkout's .run directory cannot be a symlink")
    flags = os.O_CREAT | os.O_NOFOLLOW | os.O_RDWR
    fd = os.open(STATE.parent / "launcher.lock", flags, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield fd
    finally:
        os.close(fd)


@contextmanager
def serving_locks():
    validate_private_directory(STATE, create=True)
    validate_private_directory(APP_DB, create=False)
    if not (APP_DB / "owner.json").exists():
        raise ValueError("Run ./run app-db start and ./run app-db seed first")
    with launcher_lock() as launch:
        db_lock = os.open(APP_DB / "lock", os.O_NOFOLLOW | os.O_RDWR)
        try:
            fcntl.flock(db_lock, fcntl.LOCK_SH | fcntl.LOCK_NB)
            yield launch, db_lock
        finally:
            os.close(db_lock)


def fixture_database(revision: str) -> str:
    receipt = APP_DB / "owner.json"
    if not receipt.exists():
        raise ValueError("Run ./run app-db start and ./run app-db seed first")
    # The standalone App database helper validates the stored engine, lease,
    # exact container ID, mount types and port before we accept any address.
    socket_path = Path(json.loads(receipt.read_text())["socket"])
    if not socket_path.is_absolute() or not socket_path.is_socket():
        raise ValueError("The disposable App database must use a local Docker Unix socket")
    owner = read_owner(receipt, socket_path)
    container = inspect_owned(socket_path, owner)
    if (
        owner["revision"] != revision or owner.get("removal_requested")
        or not owner.get("schema_revision") or container is None
        or not container["State"]["Running"]
        or container["State"]["StartedAt"] != owner.get("started_at")
        or loopback_port(container) != owner.get("port")
    ):
        raise ValueError("The disposable App database does not match this checkout revision")
    return app_dsn(owner)


def build_frontend(work: Path, environment: dict[str, str], locks: tuple[int, ...]) -> Path:
    dist = work / "dist"
    ui = ROOT / "apps/live-control-ui"
    stamp = ui / "node_modules/.buddy-package-lock.sha256"
    lock_fingerprint = subprocess.check_output(
        ["sha256sum", str(ui / "package-lock.json")], text=True,
    )
    if not stamp.is_file() or stamp.read_text() != lock_fingerprint:
        raise ValueError("Run ./run setup before building the fixture frontend")
    subprocess.run(
        ["node", "--input-type=module", "-e",
         """import { build } from 'vite'; await build({ envDir: false, logLevel: "error",
           build: { outDir: process.argv[1], emptyOutDir: false } });""",
         str(dist)],
        cwd=ui, env=environment, check=True, timeout=120, pass_fds=locks,
    )
    return dist


def serve() -> None:
    with serving_locks() as locks:
        if RECEIPT.exists():
            raise ValueError("Run ./run fixture-web down to recover the previous lease")
        revision = clean_revision()
        dsn = fixture_database(revision)
        validate_private_directory(APP_DB / "fixture", create=False)
        try:
            with tempfile.TemporaryDirectory(dir=STATE, prefix="web-") as temporary:
                work = Path(temporary)
                receipt = {
                    "schema": SCHEMA, "checkout": str(ROOT), "pid": os.getpid(),
                    "revision": revision,
                    "work": work.name, "token": secrets.token_urlsafe(32),
                }
                private_write(RECEIPT, json.dumps(receipt))
                for name in ("config", "tmp", "cache", "home", "artifacts", "sessions", "graph"):
                    (work / name).mkdir(mode=0o700)
                environment = {
                    "PATH": os.environ.get("PATH", os.defpath),
                    "HOME": str(work / "home"),
                    "TMPDIR": str(work / "tmp"),
                    "XDG_CACHE_HOME": str(work / "cache"),
                }
                dist = build_frontend(work, environment, locks)
                if clean_revision() != revision:
                    raise ValueError("The checkout changed during the frontend build")
                os.environ.clear()
                os.environ.update(
                    environment, DMB_DOTENV_ROOT=str(work / "config"),
                    DMB_DEPLOYMENT_ENVIRONMENT="local", DMB_AUTH_MODE="local_operator",
                    DMB_MANAGED_WORLD_DATA_ROOT=str(APP_DB / "fixture"),
                    DMB_ARTIFACT_DATA_ROOT=str(work / "artifacts"),
                    DUNGEONMIND_LIVE_SESSION_DIR=str(work / "sessions"),
                    DUNGEONMIND_WORLD_GRAPH_ROOT=str(work / "graph"),
                    **{DSN_ENV: dsn},
                )
                tempfile.tempdir = work / "tmp"
                if not stop_requested(work, receipt):
                    run_server(dist, work, receipt)
        finally:
            RECEIPT.unlink(missing_ok=True)


def stop_requested(work: Path, receipt: dict) -> bool:
    try:
        return (work / "stop").read_text() == receipt["token"]
    except FileNotFoundError:
        return False


async def serve_with_shutdown(server, listener: socket.socket, work: Path, receipt: dict) -> None:
    async def watch_for_shutdown():
        while not stop_requested(work, receipt):
            await asyncio.sleep(0.1)
        server.should_exit = True

    monitor = asyncio.create_task(watch_for_shutdown())
    try:
        await server.serve(sockets=[listener])
    finally:
        monitor.cancel()
        await asyncio.gather(monitor, return_exceptions=True)


def install_fixture_write_boundary(application, origin: str) -> None:
    from fastapi import HTTPException, Request
    from starlette.responses import JSONResponse
    from apps.live_control_server.services.trusted_cookie_origin import require_cookie_write_origin

    @application.middleware("http")
    async def fixture_write_origin(request: Request, call_next):
        try:
            require_cookie_write_origin(request, trusted_origins=(origin,))
        except HTTPException:
            return JSONResponse({"detail": {"code": "fixture_web_origin_required"}}, status_code=403)
        return await call_next(request)


def fixture_plan_available() -> bool:
    from application_state.content.service import snapshot_plan
    from application_state.errors import ApplicationStateNotFoundError
    from scripts.dev_offline_fixture import PLAN_ID

    try:
        plan = snapshot_plan(PLAN_ID).work_object
    except ApplicationStateNotFoundError:
        return False
    return (
        plan.status == "active" and plan.world_id is not None and plan.campaign_id is None
        and plan.current_revision_id is not None
    )


def run_server(dist: Path, work: Path, receipt: dict) -> None:
    from starlette.middleware.trustedhost import TrustedHostMiddleware
    from starlette.responses import JSONResponse, Response
    from starlette.routing import Route
    import uvicorn

    from apps.live_control_server.main import create_app
    from apps.live_control_server.services.agent_graph_auth import (
        AUTH_ENVIRONMENT_ENV, AUTH_MODE_ENV, LOCAL_OPERATOR_TOKEN_ENV,
    )
    from apps.live_control_server.services.agent_graph_local_session import HOST_ENV, ORIGIN_ENV, STORE_ENV
    from scripts.dev_fixture_replay import turn_runtime

    if not fixture_plan_available():
        raise ValueError("Start and seed a disposable App database with the active fixture Plan")
    token = receipt["token"]
    application = create_app(local_frontend=dist)
    application.state.agent_turn_runtime_factory = turn_runtime
    application.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1"])

    def ready(request):
        presented = request.headers.get("X-Buddy-Fixture-Token", "").encode("latin-1")
        if not secrets.compare_digest(presented, token.encode("ascii")):
            return Response(status_code=404)
        if not fixture_plan_available():
            return Response(status_code=503)
        return JSONResponse({"revision": receipt["revision"]})

    application.router.routes.insert(0, Route(READY_PATH, ready))
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        host = f"127.0.0.1:{port}"
        origin = f"http://{host}"
        os.environ.update({
            AUTH_MODE_ENV: "local_operator",
            AUTH_ENVIRONMENT_ENV: "local",
            LOCAL_OPERATOR_TOKEN_ENV: secrets.token_urlsafe(32),
            HOST_ENV: host,
            ORIGIN_ENV: origin,
            STORE_ENV: str(work / "sessions" / "graph-session.json"),
        })
        install_fixture_write_boundary(application, origin)
        receipt.update(
            port=port, index_sha256=hashlib.sha256((dist / "index.html").read_bytes()).hexdigest(),
        )
        private_write(RECEIPT, json.dumps(receipt))
        print(f"Fixture web starting at http://127.0.0.1:{port}/adventure", flush=True)
        # Uvicorn replays signals after graceful shutdown. Let the outer
        # launcher remove the bundle and receipt before it releases the locks.
        stop_signals = (signal.SIGTERM, signal.SIGINT)
        handlers = {sig: signal.signal(sig, lambda *_: None) for sig in stop_signals}
        try:
            server = uvicorn.Server(uvicorn.Config(
                application, proxy_headers=False, access_log=False, timeout_graceful_shutdown=5,
            ))
            asyncio.run(serve_with_shutdown(server, listener, work, receipt))
        finally:
            for sig, handler in handlers.items():
                signal.signal(sig, handler)


def request(receipt: dict, path: str, headers: dict[str, str]) -> bytes:
    connection = HTTPConnection("127.0.0.1", receipt["port"], timeout=2)
    try:
        connection.request("GET", path, headers=headers)
        response = connection.getresponse()
        payload = response.read(1024 * 1024 + 1)
        if response.status != 200 or len(payload) > 1024 * 1024:
            raise RuntimeError(f"Fixture web probe {path} returned HTTP {response.status} or exceeded its limit")
        return payload
    finally:
        connection.close()


def read_runtime_receipt() -> dict | None:
    validate_private_directory(STATE, create=False)
    try:
        fd = os.open(RECEIPT, os.O_NOFOLLOW | os.O_RDONLY)
    except FileNotFoundError:
        return None
    with os.fdopen(fd) as stream:
        metadata = os.fstat(stream.fileno())
        if metadata.st_uid != os.getuid() or metadata.st_mode & 0o077:
            raise ValueError("The fixture web receipt must be private and owned by this user")
        receipt = json.load(stream)
    if (
        receipt.get("schema") != SCHEMA or receipt.get("checkout") != str(ROOT)
        or not re.fullmatch(r"web-[a-z0-9_]{8}", receipt.get("work", ""))
    ):
        raise ValueError("The fixture web receipt does not belong to this checkout")
    return receipt


def down(receipt: dict) -> dict:
    work = STATE / receipt["work"]
    deadline = time.monotonic() + 15
    asked = False
    while time.monotonic() < deadline:
        current = read_runtime_receipt()
        if current is None or current["token"] != receipt["token"]:
            return {"status": "stopped"}
        try:
            with launcher_lock():
                current = read_runtime_receipt()
                if current is not None and current["token"] == receipt["token"]:
                    validate_private_directory(work, create=False)
                    if work.exists():
                        shutil.rmtree(work)
                    RECEIPT.unlink()
                return {"status": "stopped"}
        except BlockingIOError:
            if not asked and work.exists():
                validate_private_directory(work, create=False)
                try:
                    private_write(work / "stop", receipt["token"])
                except FileNotFoundError:
                    pass  # The launcher removed this directory during shutdown.
                asked = True
            time.sleep(0.1)
    raise RuntimeError("Fixture web shutdown is still pending; retry ./run fixture-web down")


def inspect_runtime(action: str) -> dict:
    receipt = read_runtime_receipt()
    if receipt is None:
        return {"status": "absent"}
    if action == "down":
        return down(receipt)
    if not receipt.get("port"):
        return {"status": "starting", "revision": receipt["revision"]}
    url = f"http://127.0.0.1:{receipt['port']}/adventure"
    try:
        api = request(receipt, READY_PATH, {"X-Buddy-Fixture-Token": receipt["token"]})
        index = request(receipt, "/adventure", {"Accept": "text/html"})
        live = (
            json.loads(api).get("revision") == receipt["revision"]
            and hashlib.sha256(index).hexdigest() == receipt["index_sha256"]
        )
    except (OSError, HTTPException, ValueError, RuntimeError):
        live = False
    try:
        current = clean_revision() == receipt["revision"]
    except ValueError:
        current = False
    return {
        "status": "ready" if live and current else "unverified",
        "url": url, "revision": receipt["revision"], "revision_matches_checkout": current,
        "api_and_frontend_verified": live,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("serve", "status", "down"))
    args = parser.parse_args()
    try:
        if args.action == "serve":
            serve()
        else:
            result = inspect_runtime(args.action)
            print(json.dumps(result, indent=2))
            if args.action == "status" and result["status"] != "ready":
                raise SystemExit(1)
    except KeyboardInterrupt:
        raise SystemExit(130) from None
    except (OSError, RuntimeError, ValueError, KeyError, subprocess.SubprocessError) as error:
        parser.exit(1, f"Fixture web {args.action} failed: {error}\n")


if __name__ == "__main__":
    main()
