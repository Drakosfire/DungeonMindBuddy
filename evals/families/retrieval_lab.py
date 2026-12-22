"""Isolate the restored B03 snapshot from background work during capture."""

from contextlib import contextmanager, ExitStack
import json
import os
import secrets
from unittest.mock import patch
from urllib.parse import urlsplit

from evals.buddy_benchmark.artifacts import immutable_save
from evals.buddy_benchmark.cohort_capture import (
    APP_DSN,
    CORE_DSN,
    readonly,
    require_read_only_core,
)
from evals.buddy_benchmark.disposable_database import disposable_benchmark_database
from evals.think_with_me import journal

from .retrieval_capture import loopback
from .retrieval_inputs import documents, graph

BACKGROUND = (
    "apps.live_control_server.services.automatic_markdown_reader.run_markdown_import_reader",
    "apps.live_control_server.services.automatic_visual_reader.run_visual_reader",
    "application_state.ingest.document_work.reconcile_document_work_on_startup",
    "apps.live_control_server.services.document_support_reconciliation.reconcile_document_support_until_stopped",
)

ONCE = {
    "command_receipt/insert",
    "conversation/insert",
    "conversation_identity/insert",
    "turn/insert",
    "turn_client_identity/insert",
    "turn_context_trace/insert",
    "world_state/update",
}
ALLOWED = (
    ONCE
    | {
        "conversation/update",
        "conversation_evidence_file/insert",
        "turn/update",
        "turn_context_trace/update",
        "turn_reference/insert",
        "turn_rules_execution/insert",
        "turn_rules_execution/update",
    }
    | {
        f"plan_execution_{table}/{op}"
        for table in ("checkpoint", "event")
        for op in ("insert", "update", "delete")
    }
)


def effects(changes):
    if any(changes.get("agent." + key) != 1 for key in ONCE) or any(
        not k.startswith("agent.")
        or k[6:] not in ALLOWED
        or type(v) is not int
        or v <= 0
        for k, v in changes.items()
    ):
        raise ValueError("Unexpected B03 database effects")


def audit():
    with readonly(os.environ[APP_DSN]) as conn:
        documents(conn)
    with readonly(os.environ[CORE_DSN]) as conn:
        graph(conn)


@contextmanager
def closing_check(check):
    try:
        yield
    except BaseException as original:
        try:
            check()
        except Exception as failure:
            original.add_note(f"B03 {check.__name__} failed: {type(failure).__name__}")
        raise
    else:
        check()


@contextmanager
def application(directory, admin, pin, core):
    """One fresh clone. Caller installs the network boundary before entering."""
    from fastapi.testclient import TestClient

    for url in (admin, core):
        loopback(url)
    owner = urlsplit(admin)
    if (
        set(pin) != {"host", "port", "database", "oid", "system_identifier"}
        or type(pin["port"]) is not int
        or owner.path != "/postgres"
        or owner.query
        or owner.fragment
        or not owner.port
        or (owner.hostname, owner.port)
        != (urlsplit(core).hostname, urlsplit(core).port)
        or urlsplit(core).query
        or urlsplit(core).fragment
        or pin["database"] != "benchmark_b03_app"
        or urlsplit(core).path != "/benchmark_wave3"
    ):
        raise ValueError("Wrong B03 lab")
    require_read_only_core(core)
    directory.mkdir(mode=0o700, exist_ok=False)
    token = secrets.token_urlsafe(32)
    settings = dict(
        DMB_DEPLOYMENT_ENVIRONMENT="local",
        DMB_AUTH_MODE="local_operator",
        DMB_AGENT_GRAPH_AUTH_MODE="local_operator",
        DMB_AGENT_GRAPH_AUTH_ENVIRONMENT="local",
        DMB_AGENT_GRAPH_LOCAL_OPERATOR_TOKEN=token,
        DMB_AGENT_GRAPH_SESSION_STORE=str(directory / "session.json"),
    )
    for key in (
        "DMB_MANAGED_WORLD_DATA_ROOT",
        "DMB_ARTIFACT_DATA_ROOT",
        "DUNGEONMIND_LIVE_SESSION_DIR",
        "DUNGEONMIND_WORLD_GRAPH_ROOT",
    ):
        (directory / key).mkdir(mode=0o700)
        settings[key] = str(directory / key)
    with ExitStack() as stack:
        clone = stack.enter_context(
            disposable_benchmark_database(
                admin,
                pin,
                on_removed=lambda removed: immutable_save(
                    directory, "removed", removed
                ),
            )
        )
        settings[APP_DSN] = owner._replace(path="/" + clone["database"]).geturl()
        settings[CORE_DSN] = core
        stack.enter_context(patch.dict(os.environ, settings))
        from apps.live_control_server import main

        audit()
        probe = journal.install(clone)
        immutable_save(directory, "clone", clone)
        for name in BACKGROUND:
            stack.enter_context(patch(name, return_value=None))

        def classify():
            effects(json.loads((directory / "db-effects.json").read_text())["changes"])

        def drain():
            if probe.read() != probe.last:
                raise ValueError("Late B03 database effects")

        stack.enter_context(closing_check(drain))
        stack.enter_context(closing_check(classify))
        with probe.capture(directory), closing_check(audit):
            with TestClient(
                main.create_app(),
                client=("127.0.0.1", 43021),
                headers={"Authorization": "Bearer " + token},
                raise_server_exceptions=False,
            ) as client:
                client.get("/health/ready").raise_for_status()
                yield client, len(probe.tables)
