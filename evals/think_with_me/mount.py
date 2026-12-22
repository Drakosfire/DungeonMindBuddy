"""A persistent loopback Adventure page for ordinary multi-turn capture."""

from contextlib import contextmanager
import json
import os
from pathlib import Path
import secrets
import select
import socket
import subprocess
from threading import Thread
from time import sleep
from unittest.mock import patch
from uuid import uuid4

import httpx
from starlette.responses import FileResponse, PlainTextResponse
import uvicorn

from evals.buddy_benchmark import workflow
from evals.buddy_benchmark.artifacts import immutable_save
from evals.buddy_benchmark.browser_capture import validate_plan_browser_placement
from evals.buddy_benchmark.turn_inventory import (
    capture_turn_inventory,
    plan_source_readers,
)
from .fixture import BODY


def require_static(expected):
    import hashlib
    if os.environ.get("DMB_BENCHMARK_STATIC_SHA") != expected or hashlib.sha256(
        Path(os.environ["DMB_BENCHMARK_STATIC_PIN"]).read_bytes()
    ).hexdigest() != expected:
        raise ValueError("Static route is not bound to the registered bundle")


class Mounted:
    journey = None
    arm = None
    both_world = False
    pi_options = None
    pending = None

    def __init__(self, app, bundle, record):
        self.app = app
        self.bundle = bundle.resolve()
        self.record = record

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        path = scope["path"]
        if self.arm and scope["method"] == "POST" and path.endswith("/conversation/draft-reply"):
            from .c3_capture import capture_draft
            return await capture_draft(self, scope, receive, send)
        if path == "/__benchmark/retained":
            return await PlainTextResponse(
                "yes" if getattr(self, "retained", False) else "no",
                headers={"Cache-Control": "no-store"},
            )(scope, receive, send)
        if scope["method"] == "GET" and not path.startswith(("/api/", "/health/")):
            target = (self.bundle / path.lstrip("/")).resolve()
            if target.is_relative_to(self.bundle) and target.is_file():
                return await FileResponse(target)(scope, receive, send)
            if path == "/adventure" or (self.journey and path in self.journey.routes):
                return await FileResponse(self.bundle / "index.html")(
                    scope, receive, send
                )
            return await PlainTextResponse("Missing asset", 404)(scope, receive, send)
        if (
            scope["method"] == "POST"
            and path.rstrip("/") != "/api/live/agent/turn"
            and path.startswith("/api/live/agent/turn")
        ):
            return await PlainTextResponse("Unexpected turn route", 409)(
                scope, receive, send
            )
        if path.rstrip("/") != "/api/live/agent/turn" or scope["method"] != "POST":
            return await self.app(scope, receive, send)
        pending, self.pending = self.pending, None
        if pending is None:
            return await PlainTextResponse("Unarmed request", 409)(scope, receive, send)
        self.retained = False
        self.drafts = []
        directory, question, history = pending
        frames = []
        while True:
            frame = await receive()
            frames.append(frame)
            if not frame.get("more_body"):
                break
        request = json.loads(b"".join(f["body"] for f in frames))
        immutable_save(directory, "request", request)
        if self.journey:
            self.journey.validate(request, history, question, dict(scope["headers"]).get(b"prefer"))
        elif uses_world(self):
            from .c3_capture import validate_world
            validate_world(request, self.record, question, history, dict(scope["headers"]).get(b"prefer"), page=self.both_world and self.pi_options is None)
        else:
            parsed = validate_plan_browser_placement(
                request,
                world=self.record["world"],
                work=self.record["work"],
                question=question,
                conversation_id=history["active_conversation_id"],
                pointer_revision=history["pointer_revision"],
            )
            capture = parsed.plan_authoring_capture
            if (
                parsed.client_work_state != "saved_clean"
                or capture.draft_sha256 != self.record["work"]["expected_content_sha256"]
                or request.get("playable_target", {}).get("id") != "scene:crossing"
                or (request.get("conversation_baseline") or {}).get(
                    "expected_active_conversation_id"
                )
                != history["active_conversation_id"]
                or (request.get("plan_context_policy") or {}).get("policy")
                != "auto_plan_world"
                or parsed.authored_references
                or parsed.selected_knowledge
                or parsed.graph_selection
                or parsed.plan_requested_operation
                or parsed.retry_of
                or getattr(capture, "selection_witness_text", None)
                or getattr(capture, "selected_text", None)
            ):
                raise ValueError(
                    "Unexpected selection, attachment, operation or dirty card"
                )

        async def replay():
            return frames.pop(0) if frames else await receive()

        wire = bytearray()
        metadata = {}

        async def retain(frame):
            if frame["type"] == "http.response.start":
                metadata.update(
                    status=frame["status"],
                    content_type=dict(frame["headers"])
                    .get(b"content-type", b"")
                    .decode(),
                )
            elif frame["type"] == "http.response.body":
                wire.extend(frame["body"])
                metadata["complete"] = not frame.get("more_body")
            await send(frame)

        try:
            with capture_turn_inventory(
                directory, request["turn_id"], readers=plan_source_readers()
            ):
                if self.pi_options is not None:
                    from . import pi_capture

                    with pi_capture.observe(directory, request, **self.pi_options):
                        return await self.app(scope, replay, retain)
                return await self.app(scope, replay, retain)
        finally:
            immutable_save(
                directory, "plan-wire-response", dict(metadata, raw_body_hex=wire.hex())
            )
            self.retained = True


def uses_world(mount):
    """Keep the historical candidate-only path for older registrations."""
    return getattr(mount, "both_world", False) or getattr(mount, "arm", None) == "candidate"


def exchange(process, command):
    process.stdin.write(json.dumps(command) + "\n")
    process.stdin.flush()
    if not select.select([process.stdout], [], [], 360)[0]:
        raise TimeoutError("Browser command timed out")
    result = json.loads(process.stdout.readline())
    if "error" in result:
        raise ValueError(result)
    return result


@contextmanager
def browser(bundle, record, directory, *, arm=None, both_world=False, journey=None, experiment=None):
    from apps.live_control_server import main
    from apps.live_control_server.hosted_worker import with_startup_gc

    token = secrets.token_urlsafe(32)
    directory.mkdir(mode=0o700, parents=True, exist_ok=False)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        host = f"127.0.0.1:{sock.getsockname()[1]}"
        origin = "http://" + host
        world = record["world"]
        route = f"/api/live/agent/worlds/{world}/conversation"
        env = dict(
            DMB_AGENT_GRAPH_LOCAL_UI_ORIGIN=origin,
            DMB_AGENT_GRAPH_LOCAL_API_HOST=host,
            DMB_AGENT_GRAPH_LOCAL_OPERATOR_TOKEN=token,
            DMB_AGENT_GRAPH_SESSION_STORE=str(directory / "session.json"),
            DMB_ARTIFACT_DATA_ROOT=str(directory / "artifacts"),
        )
        (directory / "artifacts").mkdir(mode=0o700)
        with (
            patch.dict(os.environ, env),
            patch(
                "apps.live_control_server.services.automatic_markdown_reader.run_markdown_import_reader"
            ),
        ):
            app = main.create_app()
            if experiment is not None:
                from .observation import Journal

                journal = Journal(directory / "observations", app, world, experiment)
            mount = Mounted(app, bundle, record)
            if experiment is not None:
                mount.observations = journal
            mount.arm = arm
            mount.journey = journey
            mount.both_world = both_world
            server = uvicorn.Server(
                uvicorn.Config(
                    with_startup_gc(mount),
                    log_level="warning",
                    access_log=False,
                    timeout_graceful_shutdown=10,
                )
            )
            thread = Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
            thread.start()
            try:
                for _ in range(300):
                    if server.started:
                        break
                    sleep(0.05)
                if not server.started:
                    raise RuntimeError("Server did not start")
                with httpx.Client(
                    base_url=origin,
                    headers={"Authorization": "Bearer " + token},
                    timeout=45,
                    trust_env=False,
                ) as client:
                    client.get("/health/ready").raise_for_status()
                    workflow.verify_capture_environment(env)
                    fresh = client.get(route).raise_for_status().json()
                    if fresh["turns"]:
                        raise ValueError("Expected empty fixture")
                    client.post(
                        route + "/new",
                        json={
                            "schema": "dmb_agent_new_conversation_v1",
                            "command_id": str(uuid4()),
                            "expected_pointer_revision": fresh["pointer_revision"],
                            "expected_active_conversation_id": fresh[
                                "active_conversation_id"
                            ],
                        },
                    ).raise_for_status()
                    history = client.get(route).raise_for_status().json()
                    thread_id = history["active_conversation_id"]
                    immutable_save(directory, "thread", history)
                    if not thread_id or history["turns"]:
                        raise ValueError("Missing empty thread")
                    client.put(
                        route + "s/" + thread_id + "/name",
                        json=dict(title="[TEST] Think with me", expected_revision=0),
                    ).raise_for_status()
                    node_env = {
                        k: os.environ[k]
                        for k in (
                            "PATH",
                            "HOME",
                            "TMPDIR",
                            "DMB_BENCHMARK_PLAYWRIGHT",
                            "DMB_BENCHMARK_CHROMIUM",
                        )
                    }
                    static = {}
                    if os.environ.get("DMB_BENCHMARK_STATIC_PIN"):
                        import hashlib
                        path = Path(os.environ["DMB_BENCHMARK_STATIC_PIN"])
                        data = path.read_bytes()
                        if hashlib.sha256(data).hexdigest() != os.environ["DMB_BENCHMARK_STATIC_SHA"]:
                            raise ValueError("Unbound static inventory")
                        static = dict(staticInventory=json.loads(data), staticFolder=str(mount.bundle))
                    with subprocess.Popen(
                        [
                            os.environ["DMB_BENCHMARK_NODE"],
                            str(Path(__file__).with_name("page.cjs")),
                            "candidate" if uses_world(mount) else arm or "legacy",
                        ],
                        stdin=subprocess.PIPE,
                        stdout=subprocess.PIPE,
                        text=True,
                        env=node_env,
                    ) as process:
                        try:
                            opened = exchange(
                                process,
                                dict(
                                    open=dict(
                                        origin=origin,
                                        token=token,
                                        **static,
                                        world=world,
                                        **(dict(target=journey.initial) if journey else dict(documentId=record["work"]["object_id"])),
                                    ),
                                    body=BODY,
                                ),
                            )
                            immutable_save(directory, "opened", opened)
                            if opened["turns"] or opened["path"] != (journey.initial["path"] if journey else "/adventure"):
                                raise ValueError("Wrong starting page")
                            yield mount, client, route, process
                        finally:
                            process.stdin.close()
                            try:
                                process.wait(timeout=10)
                            except subprocess.TimeoutExpired:
                                process.kill()
            finally:
                server.should_exit = True
                thread.join(timeout=20)
                if experiment is not None:
                    immutable_save(directory, "observer-tips", journal.seal())
                if thread.is_alive():
                    raise RuntimeError("Browser server did not stop")
