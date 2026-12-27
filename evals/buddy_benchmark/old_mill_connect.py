"""Opt-in local Graph browser run with real providers and a synthetic test owner."""

import json
import os
import multiprocessing
import socket
import subprocess
import threading
import time
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from secrets import token_urlsafe
from tempfile import mkdtemp
from unittest.mock import patch
from urllib.parse import urlsplit
from uuid import uuid4

import psycopg
from psycopg import sql

from evals.buddy_benchmark.cohort_capture import APP_DSN, CORE_DSN


@contextmanager
def empty_database(admin_key):
    """Create only a new lab database. Never open a supplied application database."""
    u = urlsplit(os.environ[admin_key])
    if (
        u.scheme != "postgresql"
        or u.hostname != "127.0.0.1"
        or not u.port
        or u.path != "/postgres"
        or u.query
        or u.fragment
        or os.environ.get("PGHOSTADDR")
        or os.environ.get("PGSERVICE")
    ):
        raise ValueError("Expected an explicit loopback postgres admin URL")
    name = "benchmark_om03_" + uuid4().hex

    def url(n):
        return u._replace(path="/" + n).geturl()

    with psycopg.connect(url("postgres"), autocommit=True) as c:
        c.execute(
            sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(
                sql.Identifier(name)
            )
        )
        try:
            yield url(name)
        finally:
            c.execute(
                sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name))
            )
            assert not c.execute(
                "SELECT 1 FROM pg_database WHERE datname=%s", (name,)
            ).fetchone()
            print("verified dropped", name)


def setup_world(out):
    for k in [
        "DMB_MANAGED_WORLD_DATA_ROOT",
        "DUNGEONMIND_LIVE_SESSION_DIR",
        "DUNGEONMIND_WORLD_GRAPH_ROOT",
        "DMB_BENCHMARK_BROWSER_TMPDIR",
        "DMB_ARTIFACT_DATA_ROOT",
    ]:
        (out / k).mkdir()
        os.environ[k] = str(out / k)
    token = token_urlsafe(32)
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    host = f"127.0.0.1:{sock.getsockname()[1]}"
    origin = "http://" + host
    os.environ.update(
        DMB_DEPLOYMENT_ENVIRONMENT="local",
        DMB_AUTH_MODE="local_operator",
        DMB_AGENT_GRAPH_AUTH_MODE="local_operator",
        DMB_AGENT_GRAPH_AUTH_ENVIRONMENT="local",
        DMB_AGENT_GRAPH_LOCAL_UI_ORIGIN=origin,
        DMB_AGENT_GRAPH_LOCAL_API_HOST=host,
        DMB_AGENT_GRAPH_LOCAL_OPERATOR_TOKEN=token,
        DMB_AGENT_GRAPH_SESSION_STORE=str(out / "sessions"),
        DUNGEONMIND_DATABASE_URL=os.environ[CORE_DSN],
    )
    from alembic import command
    from alembic.config import Config

    cc = Config()
    cc.set_main_option(
        "script_location",
        str(Path(os.environ["DMB_NATIVE_RECAP_TEST_CORE_ROOT"]) / "migrations"),
    )
    command.upgrade(cc, "head")
    from application_state.cli import upgrade_to_head

    upgrade_to_head(dsn=os.environ[APP_DSN])
    from dungeonmind.application.vnext import initialize_empty_knowledge_space
    from dungeonmind.infrastructure.postgres import PostgresDatabase
    from dungeonmind.infrastructure.postgres.record_initialization import PostgresRecordGenesisRepository

    from application_state.world_catalog.service import (
        NativeGraphBindingRecord,
        create_world,
        save_world,
    )
    from graph_memory.vnext.domain_runtime import (
        dungeonbuddy_dnd5e_custom_predicate_profile,
        dungeonbuddy_world_domain_contract,
    )

    row = create_world(name="[TEST] Old Mill " + uuid4().hex[:10])
    record = row.record
    world = record.world_id
    space = record.native_graph_binding.native_world_id
    init = initialize_empty_knowledge_space(
        repository=PostgresRecordGenesisRepository(PostgresDatabase(os.environ[CORE_DSN])),
        space_id=space,
        initialization_id="test:init",
        created_at=datetime.now(UTC),
        domain_contract=dungeonbuddy_world_domain_contract(),
        semantic_profile=dungeonbuddy_dnd5e_custom_predicate_profile(),
    )
    b = NativeGraphBindingRecord(
        native_world_id=space,
        status="active",
        binding_version=1,
        validated_at=record.created_at,
        validated_head_revision_id=init.published_revision_id,
    )
    save_world(
        record.model_copy(update=dict(native_graph_binding=b)),
        expected_revision=row.revision,
    )
    return sock, origin, token, world, space


MILL_OBJECTS = (("Elira Vale", "person"), ("Northern Watch", "location"), ("Old Mill", "location"))


def seed_graph(world, space, names):
    from apps.live_control_server.services import native_graph_explorer as g
    from apps.live_control_server.models import native_graph_explorer as m

    principal = g.NativeGraphPrincipal("local_operator", "gm", "local_operator")
    for name, kind in names:
        graph = g.graph(
            m.NativeGraphExplorerGraphRequest(managed_world_id=world), principal
        )["graph"]
        op = dict(managed_world_id=world, operation_id=str(uuid4()))
        p = g.prepare(
            m.NativeGraphExplorerCreateRequest(
                **op,
                kind="create_object",
                object_kind=kind,
                name=name,
                native_world_id=space,
                binding_version=1,
                expected_revision_id=graph["revision_id"],
            ),
            principal,
        )
        assert p["status"] == "prepared"
        assert (
            g.confirm(m.NativeGraphExplorerOperationRequest(**op), principal)["status"]
            == "committed"
        )
    return principal


def exercise(out, bundle, case):
    sock, origin, token, world, space = setup_world(out)
    from application_state.content.service import (
        commit_plan,
        create_world_plan,
        current_committed_revision,
    )
    principal = seed_graph(world, space, MILL_OBJECTS)
    plan = create_world_plan(title="[TEST] Orchard Picnic", world_id=world)
    pid = str(plan.work_object_id)
    plan, rev = commit_plan(
        pid,
        "At noon the bakers serve apple pie beneath the orchard trees.",
        expected_revision=plan.object_revision,
        expected_world_id=world,
    )
    initial = current_committed_revision(pid)
    assert (
        initial.work_object == plan
        and initial.work_revision == rev
        and not initial.has_divergent_working_copy
    )
    with psycopg.connect(os.environ[APP_DSN]) as conn:
        operations = "SELECT operation_id::text,status FROM application_state.native_graph_explorer_operations WHERE managed_world_id=%s"
        before = dict(conn.execute(operations, (world,)).fetchall())
        assert len(before) == 3
    joined = case == "J03"
    restart = joined or case in {"OM04-restart", "OM04-3"}
    args = bundle, sock, world, principal
    browser = out, origin, token, world, pid, case
    if restart:
        with worker(*args, crash=True) as first, drive(*browser) as client:
            checkpoint = restart_point(first, client, world, before, operations, joined)
            with worker(*args, crash=False):
                assert client.wait(timeout=500 if joined else 200) == 0
    else:
        with mount(*args), drive(*browser) as client:
            assert client.wait(timeout=280) == 0
    assert current_committed_revision(pid) == initial
    result = json.loads((out / "result.json").read_text())
    assert result["verified"] == case
    with psycopg.connect(os.environ[APP_DSN]) as conn:
        after = dict(conn.execute(operations, (world,)).fetchall())
        prior = []
        if joined:
            assert result["composition"]["verified"] == case
            lead = next(o["operation_id"] for o in result["trace"]["attempts"][0]["observations"]
                        if o["kind"] == "pi_action")
            assert lead not in before
            before[lead] = "committed"
            prior = [result[key]["saved_turn"] for key in ("write", "lookup")]
            result = result["composition"]
            prior.append(result["concurrent"]["saved_turn"])
            assert len({turn["conversation_id"] for turn in prior + [
                result["write"]["saved_turn"], result["lookup"]["saved_turn"]]}) == 5
            # Bracket the unmodified lease with the independent answer and takeover.
            resumed = datetime.fromisoformat(result["trace"]["attempts"][1]["started_at"])
            assert resumed >= checkpoint["expiry"]
            assert conn.execute(
                "SELECT completed_at < %s FROM agent.turn WHERE turn_id=%s",
                (checkpoint["expiry"], prior[-1]["turn_id"]),
            ).fetchone() == (True,)
        if restart:
            actions = [
                [o for o in a["observations"] if o["kind"] == "pi_action"]
                for a in result["trace"]["attempts"]
            ]
            first, second = actions
            assert all(
                o["tool"] == "graph_create_and_connect" for o in [*first, second[0]]
            )
            assert [o["stage"] for o in first] == ["selected", "invoked"]
            assert {o["operation_id"] for o in first} == checkpoint["operations"] - before.keys()
            assert second[0]["stage"] == "recovered"
            assert second[0]["operation_id"] == first[0]["operation_id"]
            assert result["write"]["saved_turn"]["turn_id"] == checkpoint["turn"]
            proof = result["write"]["saved_turn"]["graph_write_receipt"]
            assert second[0]["node_id"] == proof["node_id"]
            assert second[0]["assertion_id"] == proof["assertion_id"]
            providers = [
                [o for o in attempt["observations"] if o["kind"] == "provider_call"]
                for attempt in result["trace"]["attempts"]
            ]
            assert len(providers[0]) == 1 and providers[0][0]["provider"] == "typesafe"
            if joined or case == "OM04-3":
                assert all(o["tool"] == "graph_connect" for o in second[1:])
                assert {o["operation_id"] for o in second[1:]} == {
                    second[-1]["operation_id"]
                }
                assert second[-1]["operation_id"] != first[0]["operation_id"]
                assert second[-1]["assertion_id"] == proof["additional_assertion_id"]
                assert not providers[1]
            else:
                assert not providers[1]
            expected_steps = 2 if joined or case == "OM04-3" else 1
            assert len(set(after) - set(before)) == expected_steps
            assert after == {
                **before,
                **{o["operation_id"]: "committed" for o in second},
            }
            assert [o["stage"] for o in second[1:]] == (
                ["selected", "invoked", "committed"] if expected_steps == 2 else []
            )
        elif case in ("OM04-2", "OM04-if"):
            assert after == before
        else:
            operation = next(
                o["operation_id"]
                for o in result["trace"]["attempts"][0]["observations"]
                if o["kind"] == "pi_action"
            )
            assert operation not in before and after == {
                **before,
                operation: "committed",
            }
        turns = conn.execute(
            "SELECT conversation_id::text,turn_id::text,status,attempt FROM agent.turn"
        ).fetchall()
        expected = [(t["conversation_id"], t["turn_id"], "completed", 1) for t in prior]
        required = {
            "J03": ("write", "followup", "lookup"),
            "OM04-3": ("write", "followup", "lookup"),
            "OM03-3": ("write", "lookup"),
        }
        for key in required.get(case, ("write",)):
            saved = result[key]["saved_turn"]
            expected.append(
                (
                    saved["conversation_id"],
                    saved["turn_id"],
                    "completed",
                    2 if restart and key == "write" else 1,
                )
            )
        assert sorted(turns) == sorted(expected)


@contextmanager
def mount(bundle, sock, world, principal):
    import uvicorn
    from fastapi import FastAPI
    from starlette.responses import FileResponse
    from starlette.staticfiles import StaticFiles

    from apps.live_control_server.main import create_app
    from apps.live_control_server.services import native_graph_explorer as g

    api = create_app()
    from apps.live_control_server.services import hosted_native_graph_access as access

    local_turn = access.conversation_graph_principal
    local_access = access.require_explorer_access
    actor = g.NativeGraphPrincipal("local_operator", "gm", "hosted_owner")

    def test_actor(request, world_id, *, authorize_local):
        p = local_turn(request, world_id, authorize_local=authorize_local)
        assert p.role == "gm" and world_id == world
        return actor

    def test_access(p, w):
        assert w == world
        return local_access(principal if p == actor else p, w)

    app = FastAPI()

    app.mount("/assets", StaticFiles(directory=bundle / "assets"))

    @app.get("/{path:path}")
    def index(path: str):
        return FileResponse(bundle / "index.html")

    def serve(scope, receive, send):
        return (
            app
            if scope.get("path", "").startswith(
                ("/adventure", "/plan", "/graph", "/assets/", "/build", "/play")
            )
            else api
        )(scope, receive, send)

    server = uvicorn.Server(
        uvicorn.Config(
            serve,
            interface="asgi3",
            log_level="warning",
            access_log=False,
            timeout_graceful_shutdown=10,
        )
    )
    thread = threading.Thread(
        target=server.run, kwargs={"sockets": [sock]}, daemon=True
    )
    # Substitute only the test principal after authenticating the local request.
    # Never install this fixture in the shipped server or accept another World.
    with (
        patch.object(access, "conversation_graph_principal", test_actor),
        patch.object(access, "require_explorer_access", test_access),
    ):
        thread.start()
        try:
            for _ in range(200):
                if server.started:
                    break
                time.sleep(0.05)
            assert server.started
            yield
        finally:
            server.should_exit = True
            thread.join(15)
            assert not thread.is_alive()


def server_process(bundle, sock, world, principal, ready, stop, crash):
    from apps.live_control_server.services import native_graph_explorer as graph

    confirm = graph.confirm

    def interrupt(*args, **kwargs):
        result = confirm(*args, **kwargs)
        if result["status"] == "committed" and result.get("created_node_id"):
            # Exit the disposable HTTP worker before its caller can use the
            # receipt. The browser and the two databases outlive the process.
            os._exit(86)
        return result

    if crash:
        graph.confirm = interrupt
    with mount(bundle, sock, world, principal):
        ready.set()
        if crash:
            # A process which exits abruptly must not leave an event waiter.
            time.sleep(600)
        else:
            stop.wait(600)


@contextmanager
def worker(bundle, sock, world, principal, *, crash):
    """Replace the server on the same loopback socket. Never submit a turn here."""
    ctx = multiprocessing.get_context("spawn")
    stop, ready = ctx.Event(), ctx.Event()
    process = ctx.Process(
        target=server_process, args=(bundle, sock, world, principal, ready, stop, crash)
    )
    process.start()
    try:
        assert ready.wait(30)
        yield process
    finally:
        if not crash:
            stop.set()
            process.join(20)
        if process.is_alive():
            process.kill()
            process.join()
        process.close()


def restart_point(first, client, world, before, operations, joined):
    deadline = time.monotonic() + (380 if joined else 100)
    while first.is_alive() and client.poll() is None and time.monotonic() < deadline:
        first.join(0.1)
    assert first.exitcode == 86, "No committed operation observed before interruption"
    with psycopg.connect(os.environ[APP_DSN]) as conn:
        after = dict(conn.execute(operations, (world,)).fetchall())
        new = set(after) - set(before)
        assert len(new) == (2 if joined else 1)
        assert after == {**before, **dict.fromkeys(new, "committed")}
        if joined:
            ((turn, expiry),) = conn.execute(
                "SELECT turn_id::text,claim_expires_at FROM agent.turn "
                "WHERE world_id=%s AND status='running' AND claim_expires_at>clock_timestamp()",
                (world,),
            ).fetchall()
        else:
            # Advance only the dead worker's lease in the short controls.
            ((turn, expiry),) = conn.execute(
                "UPDATE agent.turn SET claim_expires_at=clock_timestamp()-interval '1 second' "
                "WHERE world_id=%s AND status='running' RETURNING turn_id::text,claim_expires_at",
                (world,),
            ).fetchall()
    return dict(operations=new, turn=turn, expiry=expiry)


@contextmanager
def drive(out, origin, token, world, pid, case, *, access=None):
    env = dict(
        PATH=os.environ["PATH"],
        HOME=os.environ["HOME"],
        TMPDIR=str(out),
        DMB_BENCHMARK_CASE=case,
        DMB_BENCHMARK_BROWSER_ORIGIN=origin,
        DMB_BENCHMARK_BROWSER_TOKEN=token,
        DMB_BENCHMARK_WORLD=world,
        DMB_BENCHMARK_DOCUMENT_ID=pid,
        DMB_BENCHMARK_PLAYWRIGHT=str(
            Path("apps/live-control-ui/node_modules/playwright").resolve()
        ),
        DMB_BENCHMARK_CHROMIUM=os.environ["DMB_BENCHMARK_CHROMIUM"],
        DMB_BENCHMARK_BROWSER_RESULT=str(out / "result.json"),
    )
    if access:
        env["DMB_ACCESS"] = json.dumps(access)
    with subprocess.Popen(
        ["node", "evals/buddy_benchmark/old_mill_connect.cjs"], env=env
    ) as client:
        try:
            yield client
        finally:
            if client.poll() is None:
                client.kill()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--live-providers", action="store_true", required=True)
    parser.add_argument(
        "--case",
        choices=(
            "OM03-3",
            "OM03-access",
            "OM03-decisions",
            "J03",
            "OM04-add",
            "OM04-1",
            "OM04-2",
            "OM04-if",
            "OM04-restart",
            "OM04-3",
        ),
        default="OM03-3",
    )
    from evals.buddy_benchmark import old_mill_access, old_mill_decisions

    parser.add_argument("--surface", choices=("prep", "saved", "blank", "world"))
    parser.add_argument("--variant", choices=tuple(old_mill_access.CASES))
    args = parser.parse_args()
    if args.case in {"OM03-access", "OM03-decisions"}:
        if args.case == "OM03-decisions" and args.variant not in old_mill_decisions.CASES:
            parser.error("OM03-decisions requires a registered Connect variant")
        if not args.surface or not args.variant:
            parser.error(f"{args.case} requires --surface and --variant")
    elif args.surface or args.variant:
        parser.error("--surface and --variant require OM03-access or OM03-decisions")
    if not __debug__ or not (args.bundle / "index.html").is_file():
        raise RuntimeError("Requires assertions and a built UI")
    out = Path(mkdtemp(prefix="old-mill-"))
    print(out, flush=True)
    with (
        empty_database("DMB_OM_APP_ADMIN") as app,
        empty_database("DMB_OM_CORE_ADMIN") as core,
    ):
        os.environ.update({APP_DSN: app, CORE_DSN: core})
        if args.case == "OM03-decisions":
            old_mill_decisions.exercise(out, args.bundle, args.surface, args.variant,
                                        old_mill_decisions.CASES[args.variant])
        elif args.case == "OM03-access":
            old_mill_access.exercise(out, args.bundle, args.surface, args.variant)
        else:
            exercise(out, args.bundle, args.case)
    print(args.case, "mechanical checks passed, both databases removed")
