"""Opt-in local Graph browser run with real providers and a synthetic test owner."""

import json
import os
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


def exercise(out, bundle, case):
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

    from application_state.content.service import (
        commit_plan,
        create_world_plan,
        current_committed_revision,
    )
    from application_state.world_catalog.service import (
        NativeGraphBindingRecord,
        create_world,
        save_world,
    )
    from apps.live_control_server.services import native_graph_explorer as g
    from graph_memory.vnext.domain_runtime import (
        dungeonbuddy_dnd5e_custom_predicate_profile,
        dungeonbuddy_world_domain_contract,
    )

    row = create_world(name="[TEST] Old Mill " + uuid4().hex[:10])
    record = row.record
    world = record.world_id
    space = record.native_graph_binding.native_world_id
    init = initialize_empty_knowledge_space(
        repository=g.native.repository(),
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
    from apps.live_control_server.models import native_graph_explorer as m

    principal = g.NativeGraphPrincipal("local_operator", "gm", "local_operator")
    for name, kind in [
        ("Elira Vale", "person"),
        ("Northern Watch", "location"),
        ("Old Mill", "location"),
    ]:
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
    mount(out, bundle, sock, origin, token, world, pid, principal, case)
    assert current_committed_revision(pid) == initial
    result = json.loads((out / "result.json").read_text())
    assert result["verified"] == case
    with psycopg.connect(os.environ[APP_DSN]) as conn:
        after = dict(conn.execute(operations, (world,)).fetchall())
        if case in ("OM04-2", "OM04-if"):
            assert after == before
        else:
            operation = next(
                o["operation_id"]
                for o in result["trace"]["attempts"][0]["observations"]
                if o["kind"] == "pi_action"
            )
            assert operation not in before and after == {**before, operation: "committed"}
        turns = conn.execute(
            "SELECT conversation_id::text,turn_id::text,status,attempt FROM agent.turn"
        ).fetchall()
        expected = []
        for key in (("write", "lookup") if case == "OM03-3" else ("write",)):
            saved = result[key]["saved_turn"]
            expected.append(
                (saved["conversation_id"], saved["turn_id"], "completed", 1)
            )
        assert sorted(turns) == sorted(expected)


def mount(out, bundle, sock, origin, token, world, pid, principal, case):
    import uvicorn
    from fastapi import FastAPI
    from starlette.responses import FileResponse
    from starlette.staticfiles import StaticFiles

    from apps.live_control_server.main import create_app
    from apps.live_control_server.services import native_graph_explorer as g

    api = create_app()
    from apps.live_control_server.routes import agent
    from apps.live_control_server.services import hosted_native_graph_access as access

    local_turn = agent._chat_turn_principal
    local_access = access.require_explorer_access
    actor = g.NativeGraphPrincipal("local_operator", "gm", "hosted_owner")

    def test_actor(body, request):
        p = local_turn(body, request)
        assert p.role == "gm" and body.owner_scope.world_id == world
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
                ("/adventure", "/plan", "/graph", "/assets/")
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
        patch.object(agent, "_chat_turn_principal", test_actor),
        patch.object(access, "require_explorer_access", test_access),
    ):
        drive(thread, server, out, origin, token, world, pid, case)


def drive(thread, server, out, origin, token, world, pid, case):
    thread.start()
    try:
        for i in range(200):
            if server.started:
                break
            time.sleep(0.05)
        assert server.started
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
        subprocess.run(
            ["node", "evals/buddy_benchmark/old_mill_connect.cjs"],
            env=env,
            check=True,
            timeout=280,
        )

    finally:
        server.should_exit = True
        thread.join(15)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--live-providers", action="store_true", required=True)
    parser.add_argument("--case", choices=("OM03-3", "OM04-add", "OM04-1", "OM04-2", "OM04-if"), default="OM03-3")
    args = parser.parse_args()
    if not __debug__ or not (args.bundle / "index.html").is_file():
        raise RuntimeError("Requires assertions and a built UI")
    out = Path(mkdtemp(prefix="old-mill-"))
    print(out, flush=True)
    with (
        empty_database("DMB_OM_APP_ADMIN") as app,
        empty_database("DMB_OM_CORE_ADMIN") as core,
    ):
        os.environ.update({APP_DSN: app, CORE_DSN: core})
        exercise(out, args.bundle, args.case)
    print(args.case, "mechanical checks passed, both databases removed")
