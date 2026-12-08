#!/usr/bin/env python3
"""Synthetic PostgreSQL 16/19 benchmark for Buddy's APP-STATE Plan service."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlparse
from datetime import UTC, datetime
from uuid import UUID, uuid4, uuid5

import psycopg

from application_state.cli import _alembic_head, upgrade_to_head
from application_state.config import load_runtime_dsn
from application_state.content.service import create_plan, get_plan, list_plans, update_plan_metadata
from application_state.naming import database_name_from_dsn
from application_state.errors import ApplicationStateConflictError
from application_state.authority import redact_secrets
from application_state.agent_conversation import AgentConversationService
from application_state.agent_conversation.types import (
    ConversationCommand, HistoricalReference, SubmittedGraphRequestIntentV1,
    SubmittedTurnIntentV1, TurnFailure, TurnProvenance, TurnSubmission,
)

DATABASE_NAME = "buddy_pg_major_benchmark"
DATABASE_USER = "bench"
DATABASE_PASSWORD = "benchmark-only"
ALLOWED_HOSTS = {"pg16", "pg19"}
WRITE_GUARD_ENV = "DMB_PG_MAJOR_BENCHMARK_WRITE_OK"
RUN_ID_ENV = "DMB_PG_MAJOR_BENCHMARK_RUN_ID"
MARKER_SCHEMA = "codex_pg_major_benchmark"
CAMPAIGN_PREFIX = "codex-pg-major-"
MAX_ROWS = 50_000
CONVERSATION_CLIENTS = 32


def _dsn() -> tuple[str, str]:
    dsn = load_runtime_dsn()
    parsed = urlparse(dsn)
    if (
        database_name_from_dsn(dsn) != DATABASE_NAME
        or parsed.hostname not in ALLOWED_HOSTS
        or parsed.username != DATABASE_USER
        or parsed.password != DATABASE_PASSWORD
        or parsed.port not in {None, 5432}
        or parsed.query
        or parsed.fragment
        or any(name.startswith("PG") for name in os.environ)
    ):
        raise SystemExit(
            "Refusing APP-STATE benchmark DSN; use the isolated pg16/pg19 bench database"
        )
    if os.environ.get(WRITE_GUARD_ENV) != "1":
        raise SystemExit(f"Set {WRITE_GUARD_ENV}=1 only for disposable benchmark databases")
    run_id = os.environ.get(RUN_ID_ENV, "")
    try:
        UUID(run_id)
    except ValueError as exc:
        raise SystemExit(f"{RUN_ID_ENV} must be a UUID") from exc
    return dsn, run_id


def _campaign(run_id: str) -> str:
    return f"{CAMPAIGN_PREFIX}{run_id}"


def _world(run_id: str, client_id: int) -> str:
    return f"{CAMPAIGN_PREFIX}{run_id}-world-{client_id:02d}"


def _server_info(dsn: str) -> tuple[str, str, int]:
    with psycopg.connect(dsn) as connection:
        version = connection.execute("SELECT current_setting('server_version')").fetchone()[0]
        current = connection.execute(
            "SELECT version_num FROM application_state.schema_migrations"
        ).fetchone()[0]
        database_bytes = connection.execute(
            "SELECT pg_database_size(current_database())"
        ).fetchone()[0]
    major = int(version.split(".", maxsplit=1)[0])
    if major not in {16, 19}:
        raise SystemExit(f"Refusing PostgreSQL {version}; expected major 16 or 19")
    head = _alembic_head()
    if current != head:
        raise SystemExit(f"APP-STATE schema is at {current}; expected {head}")
    return version, current, int(database_bytes)


def _marker(dsn: str, run_id: str) -> tuple[int, str]:
    with psycopg.connect(dsn) as connection:
        marker = connection.execute(
            f"SELECT row_count, schema_revision FROM {MARKER_SCHEMA}.run_marker WHERE run_id = %s",
            (run_id,),
        ).fetchone()
    if marker is None:
        raise SystemExit("Synthetic APP-STATE benchmark marker is missing")
    return int(marker[0]), str(marker[1])


def _fingerprint(dsn: str, run_id: str) -> tuple[int, str]:
    with psycopg.connect(dsn) as connection:
        rows = connection.execute(
            """
            SELECT work_object_id::text, kind, campaign_id, world_id, title,
                   target_session, target_relpath, status, current_revision_id::text,
                   object_revision, created_at, updated_at
            FROM content.work_object
            WHERE campaign_id = %s
            ORDER BY work_object_id
            """,
            (_campaign(run_id),),
        ).fetchall()
        worlds = [_world(run_id, i) for i in range(CONVERSATION_CLIENTS)]
        conversation_rows = {}
        for table, ordering in (
            ("world_state", "world_id"),
            ("conversation", "world_id, conversation_id"),
            ("command_receipt", "world_id, command_id"),
            ("turn", "world_id, turn_id"),
        ):
            conversation_rows[table] = connection.execute(
                f"SELECT to_jsonb(t) FROM agent.{table} t WHERE world_id = ANY(%s) ORDER BY {ordering}",
                (worlds,),
            ).fetchall()
        conversation_rows["turn_context_trace"] = connection.execute(
            """SELECT to_jsonb(x) FROM agent.turn_context_trace x
               JOIN agent.turn t ON t.turn_id=x.turn_id
               WHERE t.world_id=ANY(%s) ORDER BY x.turn_id,x.attempt""", (worlds,)
        ).fetchall()
    encoded = json.dumps({"plans": rows, "conversations": conversation_rows}, separators=(",", ":"), default=str).encode("utf-8")
    return len(rows), hashlib.sha256(encoded).hexdigest()


def _prepare(dsn: str, run_id: str, row_count: int) -> None:
    with psycopg.connect(dsn) as connection:
        database, user, version_num = connection.execute(
            "SELECT current_database(), current_user, current_setting('server_version_num')::integer"
        ).fetchone()
        if database != DATABASE_NAME or user != DATABASE_USER or version_num // 10000 not in {16, 19}:
            raise SystemExit("Refusing benchmark preparation on an unexpected database, role, or server major")
        occupied = connection.execute(
            """
            SELECT EXISTS (
                SELECT 1 FROM pg_namespace n
                WHERE n.nspname NOT LIKE 'pg\\_%' ESCAPE '\\'
                  AND n.nspname NOT IN ('information_schema', 'public')
            ) OR EXISTS (
                SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE n.nspname = 'public'
            ) OR EXISTS (
                SELECT 1 FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
                WHERE n.nspname = 'public'
            ) OR EXISTS (
                SELECT 1 FROM pg_type t JOIN pg_namespace n ON n.oid = t.typnamespace
                WHERE n.nspname = 'public'
            )
            """
        ).fetchone()[0]
    if occupied:
        raise SystemExit("Benchmark database is not empty; refusing to reuse it")

    start = time.perf_counter()
    revision, head = upgrade_to_head(dsn=dsn)
    migration_seconds = time.perf_counter() - start
    namespace = UUID(run_id)
    campaign_id = _campaign(run_id)
    for index in range(row_count):
        document_id = str(uuid5(namespace, f"plan-{index}"))
        create_plan(
            title=f"Benchmark Plan {index:05d} v0",
            campaign_id=campaign_id,
            document_id=document_id,
        )

    conversation_service = AgentConversationService()
    for index in range(CONVERSATION_CLIENTS):
        world = _world(run_id, index)
        pointer = conversation_service.get_world_pointer(world)
        conversation_service.new_conversation(ConversationCommand(
            world_id=world,
            command_id=uuid5(namespace, f"conversation-{index}"),
            expected_pointer_revision=pointer.revision,
            expected_active_conversation_id=pointer.active_conversation_id,
        ))

    with psycopg.connect(dsn) as connection:
        connection.execute("ANALYZE content.work_object")
        connection.execute(f"CREATE SCHEMA {MARKER_SCHEMA}")
        connection.execute(
            f"CREATE TABLE {MARKER_SCHEMA}.run_marker "
            "(run_id uuid PRIMARY KEY, row_count integer NOT NULL, schema_revision text NOT NULL)"
        )
        connection.execute(
            f"INSERT INTO {MARKER_SCHEMA}.run_marker VALUES (%s, %s, %s)",
            (run_id, row_count, revision),
        )
    seeded, fingerprint = _fingerprint(dsn, run_id)
    if seeded != row_count:
        raise SystemExit(f"Seeded {seeded} synthetic Plans; expected {row_count}")
    server_version, current, database_bytes = _server_info(dsn)
    print(
        json.dumps(
            {
                "event": "prepared",
                "database": DATABASE_NAME,
                "server_version": server_version,
                "schema_revision": current,
                "rows": seeded,
                "database_bytes": database_bytes,
                "fingerprint": fingerprint,
                "migration_seconds": round(migration_seconds, 3),
                "run_id": run_id,
            },
            sort_keys=True,
        )
    )
    assert revision == head


def _percentile(values: list[float], fraction: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    return ordered[math.ceil(fraction * len(ordered)) - 1]


def _socket_observation() -> dict[str, int | str]:
    states: dict[str, int | str] = {"established": 0, "time_wait": 0}
    for path in (Path("/proc/net/tcp"), Path("/proc/net/tcp6")):
        for line in path.read_text(encoding="utf-8").splitlines()[1:]:
            state = line.split()[3]
            if state == "01":
                states["established"] += 1
            elif state == "06":
                states["time_wait"] += 1
    states["tcp_tw_reuse"] = Path("/proc/sys/net/ipv4/tcp_tw_reuse").read_text(encoding="utf-8").strip()
    return states


def _conversation_run(dsn: str, run_id: str, clients: int, iterations: int) -> int:
    """Measure fixed synthetic turn/trace lifecycles, with one World per client."""
    _, marker_revision = _marker(dsn, run_id)
    server_version, schema_revision, database_bytes = _server_info(dsn)
    if marker_revision != schema_revision:
        raise SystemExit("Synthetic benchmark marker revision does not match APP-STATE head")
    worlds = [_world(run_id, index) for index in range(clients)]
    with psycopg.connect(dsn) as connection:
        rows = connection.execute(
            "SELECT world_id, active_conversation_id FROM agent.world_state WHERE world_id=ANY(%s) ORDER BY world_id",
            (worlds,),
        ).fetchall()
        existing = connection.execute(
            "SELECT count(*) FROM agent.turn WHERE world_id=ANY(%s)", (worlds,)
        ).fetchone()[0]
    if [row[0] for row in rows] != worlds or any(row[1] is None for row in rows) or existing:
        raise SystemExit("Conversation benchmark requires its untouched synthetic starting fixture")

    started = [0.0]
    start = threading.Barrier(clients + 1, action=lambda: started.__setitem__(0, time.perf_counter()), timeout=60)
    operation_names = ("read", "accept", "claim", "trace_start", "trace_incomplete", "interrupt")

    def worker(index: int, conversation_id: UUID) -> tuple[dict[str, list[float]], list[dict[str, str]]]:
        timings = {name: [] for name in operation_names}
        errors = []
        service = AgentConversationService()
        world = worlds[index]
        intent = SubmittedTurnIntentV1(
            world_id=world, client_thread_id="benchmark", message="synthetic question",
            surface_id="index", surface_instance_id="index-home", client_work_state="none",
            primary_work=None, graph_request=SubmittedGraphRequestIntentV1(mode="none"),
            graph_selection=None,
        )
        provenance = TurnProvenance(
            world_id=world, surface_resolution="resolved", surface_id="index",
            primary_work=HistoricalReference(resolution="absent"),
            selected_object=HistoricalReference(resolution="absent"),
        )

        def timed(name: str, fn):
            before = time.perf_counter()
            value = fn()
            timings[name].append((time.perf_counter() - before) * 1000)
            return value

        start.wait()
        try:
            for _ in range(iterations):
                conversation = timed("read", lambda: service.get_conversation(world, conversation_id))
                turn = timed("accept", lambda: service.accept_turn(TurnSubmission(
                    world_id=world, conversation_id=conversation_id, idempotency_key=uuid4(),
                    expected_conversation_revision=conversation.revision, user_text=intent.message,
                    submitted_intent_v1=intent, provenance=provenance,
                )))
                turn = timed("claim", lambda: service.begin_turn(
                    world, conversation_id, turn.turn_id, expected_revision=turn.revision,
                ))
                identity = dict(world_id=world, conversation_id=conversation_id, turn_id=turn.turn_id,
                                expected_revision=turn.revision, attempt=turn.attempt, trace_id=uuid4())
                timed("trace_start", lambda: service.start_context_trace(**identity, started_at=datetime.now(UTC)))
                timed("trace_incomplete", lambda: service.mark_context_trace_incomplete(
                    **identity, failure_code="synthetic_benchmark"))
                timed("interrupt", lambda: service.fail_turn(TurnFailure(
                    world_id=world, conversation_id=conversation_id, turn_id=turn.turn_id,
                    expected_revision=turn.revision, failure_code="synthetic_benchmark",
                ), interrupted=True))
        except Exception as exc:
            errors.append({"client": str(index), "type": type(exc).__name__, "message": str(exc)[:500]})
        return timings, errors

    with ThreadPoolExecutor(max_workers=clients) as executor:
        futures = [executor.submit(worker, index, row[1]) for index, row in enumerate(rows)]
        start.wait()
        results = [future.result() for future in futures]
        elapsed = time.perf_counter() - started[0]
    combined = {name: [] for name in operation_names}
    errors = []
    for timings, worker_errors in results:
        errors.extend(worker_errors)
        for name in operation_names:
            combined[name].extend(timings[name])
    expected = clients * iterations
    if elapsed <= 0 or any(len(values) != expected for values in combined.values()):
        errors.append({"client": "all", "type": "IncompleteWorkload", "message": "missing completed operations"})
    with psycopg.connect(dsn) as connection:
        turns, traces = connection.execute(
            """SELECT (SELECT count(*) FROM agent.turn WHERE world_id=ANY(%s) AND status='interrupted'),
                      (SELECT count(*) FROM agent.turn_context_trace x JOIN agent.turn t ON t.turn_id=x.turn_id
                       WHERE t.world_id=ANY(%s))""", (worlds, worlds),
        ).fetchone()
    if (turns, traces) != (expected, expected):
        errors.append({"client": "all", "type": "PersistenceMismatch", "message": f"turns={turns}, traces={traces}, expected={expected}"})
    print(json.dumps({
        "event": "conversation_benchmark", "server_version": server_version,
        "schema_revision": schema_revision, "database_bytes_before": database_bytes,
        "clients": clients, "iterations_per_client": iterations, "elapsed_seconds": round(elapsed, 3),
        "lifecycles": turns, "lifecycles_per_second": round(turns / elapsed, 3) if elapsed > 0 else None,
        "operations": {name: {"count": len(values), "p50_ms": _percentile(values, .5),
                              "p95_ms": _percentile(values, .95)} for name, values in combined.items()},
        "errors": errors,
    }, sort_keys=True))
    return 1 if errors else 0


def _contention_run(dsn: str, run_id: str, rounds: int) -> int:
    """Race two new-conversation commands against one synthetic World pointer."""
    _, marker_revision = _marker(dsn, run_id)
    server_version, schema_revision, _ = _server_info(dsn)
    if marker_revision != schema_revision:
        raise SystemExit("Synthetic benchmark marker revision does not match APP-STATE head")
    world = _world(run_id, 0)
    with psycopg.connect(dsn) as connection:
        initial = connection.execute(
            "SELECT pointer_revision, active_conversation_id FROM agent.world_state WHERE world_id=%s", (world,)
        ).fetchone()
        counts = connection.execute(
            "SELECT (SELECT count(*) FROM agent.conversation WHERE world_id=%s), "
            "(SELECT count(*) FROM agent.command_receipt WHERE world_id=%s), "
            "(SELECT count(*) FROM agent.turn WHERE world_id=%s)", (world, world, world)
        ).fetchone()
    if initial is None or initial[0] != 1 or initial[1] is None or counts != (1, 1, 0):
        raise SystemExit("Contention benchmark requires its untouched synthetic starting fixture")

    service = AgentConversationService()
    latencies = {"success": [], "conflict": []}
    errors = []
    for round_number in range(rounds):
        pointer = service.get_world_pointer(world)
        requests = [ConversationCommand(
            world_id=world, command_id=uuid4(), expected_pointer_revision=pointer.revision,
            expected_active_conversation_id=pointer.active_conversation_id,
        ) for _ in range(2)]
        start = threading.Barrier(2, timeout=60)

        def contender(command):
            start.wait()
            began = time.perf_counter()
            try:
                receipt = service.new_conversation(command)
                return "success", (time.perf_counter() - began) * 1000, receipt
            except ApplicationStateConflictError:
                return "conflict", (time.perf_counter() - began) * 1000, None
            except Exception:
                return "error", (time.perf_counter() - began) * 1000, redact_secrets(traceback.format_exc(), dsn)

        with ThreadPoolExecutor(max_workers=2) as executor:
            outcomes = list(executor.map(contender, requests))
        if sorted(outcome[0] for outcome in outcomes) != ["conflict", "success"]:
            details = [value for kind, _, value in outcomes if kind == "error"]
            errors.append({"round": str(round_number), "type": "UnexpectedRaceOutcome",
                           "message": f"outcomes={[kind for kind, _, _ in outcomes]}\n" + "\n".join(details)})
            break
        for kind, elapsed, _ in outcomes:
            latencies[kind].append(elapsed)
        winner = next(value for kind, _, value in outcomes if kind == "success")
        after = service.get_world_pointer(world)
        if after.revision != pointer.revision + 1 or after.active_conversation_id != winner.conversation_id:
            errors.append({"round": str(round_number), "type": "PointerMismatch", "message": "winner did not become the single active conversation"})
            break
    with psycopg.connect(dsn) as connection:
        counts = connection.execute(
            "SELECT (SELECT count(*) FROM agent.conversation WHERE world_id=%s), "
            "(SELECT count(*) FROM agent.command_receipt WHERE world_id=%s)", (world, world)
        ).fetchone()
    if counts != (rounds + 1, rounds + 1):
        errors.append({"round": "all", "type": "PersistenceMismatch", "message": f"conversations={counts[0]}, receipts={counts[1]}, expected={rounds + 1}"})
    print(json.dumps({
        "event": "contention_benchmark", "server_version": server_version,
        "schema_revision": schema_revision, "clients": 2, "rounds": rounds,
        "successes": len(latencies["success"]), "expected_conflicts": len(latencies["conflict"]),
        "operations": {kind: {"count": len(values), "p50_ms": _percentile(values, .5),
                              "p95_ms": _percentile(values, .95)} for kind, values in latencies.items()},
        "errors": errors,
    }, sort_keys=True))
    return 1 if errors else 0


def _phase(
    *,
    clients: int,
    duration_seconds: int,
    plans: list,
    campaign_id: str,
    measured: bool,
) -> tuple[dict[str, list[float]], int, list[dict[str, str]], float]:
    start_event = threading.Event()
    stop_event = threading.Event()
    deadline = [0.0]

    def worker(client_id: int) -> tuple[dict[str, list[float]], int, list[dict[str, str]]]:
        timings = {"list": [], "get": [], "update": []}
        successes = 0
        errors: list[dict[str, str]] = []
        record_id = str(plans[client_id].work_object_id)
        revision = plans[client_id].object_revision
        counter = client_id
        start_event.wait()
        while time.perf_counter() < deadline[0] and not stop_event.is_set():
            slot = counter % 10
            operation = "list" if slot < 6 else "get" if slot < 9 else "update"
            selected_id = str(plans[(client_id + counter * 17) % len(plans)].work_object_id)
            started = time.perf_counter()
            try:
                if operation == "list":
                    result = list_plans(campaign_id=campaign_id, limit=50)
                    if not result:
                        raise RuntimeError("synthetic Plan listing returned no rows")
                elif operation == "get":
                    get_plan(selected_id)
                else:
                    updated = update_plan_metadata(
                        record_id,
                        title=f"Benchmark Plan {client_id:05d} v{(revision + 1) % 2}",
                        expected_revision=revision,
                    )
                    revision = updated.object_revision
                elapsed_ms = (time.perf_counter() - started) * 1000
                if measured:
                    timings[operation].append(elapsed_ms)
                successes += 1
                counter += 1
            except Exception as exc:  # retain the first benchmark failure and stop cleanly
                errors.append(
                    {
                        "client": str(client_id),
                        "operation": operation,
                        "type": type(exc).__name__,
                        "message": str(exc)[:500],
                    }
                )
                stop_event.set()
                break
        return timings, successes, errors

    with ThreadPoolExecutor(max_workers=clients) as executor:
        futures = [executor.submit(worker, client_id) for client_id in range(clients)]
        began = time.perf_counter()
        deadline[0] = began + duration_seconds
        start_event.set()
        for future in futures:
            future.result()
        elapsed_seconds = time.perf_counter() - began
    combined = {"list": [], "get": [], "update": []}
    total = 0
    errors = []
    for future in futures:
        timings, successes, worker_errors = future.result()
        total += successes
        errors.extend(worker_errors)
        for operation, values in timings.items():
            combined[operation].extend(values)
    return combined, total, errors, elapsed_seconds


def _run(
    dsn: str,
    run_id: str,
    clients: int,
    duration_seconds: int,
) -> int:
    row_count, marker_revision = _marker(dsn, run_id)
    server_version, schema_revision, database_bytes = _server_info(dsn)
    if marker_revision != schema_revision:
        raise SystemExit("Synthetic benchmark marker revision does not match APP-STATE head")
    plans = list_plans(campaign_id=_campaign(run_id), limit=row_count)
    if len(plans) != row_count or clients > len(plans):
        raise SystemExit(
            f"Expected at least {clients} unique synthetic Plans; found {len(plans)}"
        )
    sockets_before = _socket_observation()
    timings, successes, errors, elapsed_seconds = _phase(
        clients=clients,
        duration_seconds=duration_seconds,
        plans=plans,
        campaign_id=_campaign(run_id),
        measured=True,
    )
    if elapsed_seconds <= 0:
        print(
            json.dumps(
                {
                    "event": "service_benchmark_failed",
                    "type": "InvalidMeasuredDuration",
                    "message": "the measured phase had no positive elapsed duration",
                },
                sort_keys=True,
            )
        )
        return 1
    if successes == 0:
        errors.append(
            {
                "client": "all",
                "operation": "benchmark",
                "type": "NoMeasuredOperations",
                "message": "the measured phase completed without a successful operation",
            }
        )
    for operation, values in timings.items():
        if not values:
            errors.append(
                {
                    "client": "all",
                    "operation": operation,
                    "type": "NoLatencySamples",
                    "message": "the measured phase recorded no successful operation of this type",
                }
            )
    try:
        with psycopg.connect(dsn) as connection:
            database_bytes_after = int(
                connection.execute("SELECT pg_database_size(current_database())").fetchone()[0]
            )
    except psycopg.Error as exc:
        database_bytes_after = None
        errors.append({"client": "all", "operation": "database_size", "type": type(exc).__name__, "message": str(exc)[:500]})
    all_timings = [value for values in timings.values() for value in values]
    result = {
        "event": "service_benchmark",
        "database": DATABASE_NAME,
        "server_version": server_version,
        "schema_revision": schema_revision,
        "clients": clients,
        "requested_seconds": duration_seconds,
        "elapsed_seconds": round(elapsed_seconds, 3),
        "synthetic_plan_rows": row_count,
        "database_bytes_before": database_bytes,
        "database_bytes_after": database_bytes_after,
        "client_sockets_before": sockets_before,
        "client_sockets_after": _socket_observation(),
        "operations": {
            operation: {
                "count": len(values),
                "operations_per_second": round(len(values) / elapsed_seconds, 3),
                "p50_ms": round(_percentile(values, 0.50), 4) if values else None,
                "p95_ms": round(_percentile(values, 0.95), 4) if values else None,
            }
            for operation, values in timings.items()
        },
        "total_operations": successes,
        "total_operations_per_second": round(successes / elapsed_seconds, 3),
        "total_p50_ms": round(_percentile(all_timings, 0.50), 4) if all_timings else None,
        "total_p95_ms": round(_percentile(all_timings, 0.95), 4) if all_timings else None,
        "errors": errors,
    }
    print(json.dumps(result, sort_keys=True))
    return 1 if errors else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    prepare = subparsers.add_parser("prepare", help="migrate and seed an empty synthetic DB")
    prepare.add_argument("--rows", type=int, default=1_000)
    verify = subparsers.add_parser("verify", help="verify a restored synthetic database")
    run = subparsers.add_parser("run", help="measure the Plan service workload")
    run.add_argument("--clients", type=int, choices=(1, 8, 32), required=True)
    run.add_argument("--duration-seconds", type=int, default=30)
    run.add_argument("--warmup-seconds", type=int, default=0)
    conversation = subparsers.add_parser("conversation", help="measure fixed synthetic turn/trace lifecycles")
    conversation.add_argument("--clients", type=int, choices=(1, 8, 32), required=True)
    conversation.add_argument("--iterations", type=int, default=10)
    contention = subparsers.add_parser("contention", help="race two commands on one synthetic World")
    contention.add_argument("--rounds", type=int, default=10)
    args = parser.parse_args()
    if args.command == "prepare" and not 32 <= args.rows <= MAX_ROWS:
        parser.error(f"--rows must be between 32 and {MAX_ROWS}")
    if args.command == "run" and (args.duration_seconds < 1 or args.warmup_seconds != 0):
        parser.error("duration must be positive; warmup must use a separate resettable fixture")
    if args.command == "conversation" and not 1 <= args.iterations <= 100:
        parser.error("conversation iterations must be between 1 and 100 per client")
    if args.command == "contention" and not 1 <= args.rounds <= 100:
        parser.error("contention rounds must be between 1 and 100")
    dsn, run_id = _dsn()
    if args.command == "prepare":
        _prepare(dsn, run_id, args.rows)
        return 0
    if args.command == "verify":
        expected_rows, marker_revision = _marker(dsn, run_id)
        server_version, schema_revision, database_bytes = _server_info(dsn)
        row_count, fingerprint = _fingerprint(dsn, run_id)
        if marker_revision != schema_revision or row_count != expected_rows:
            raise SystemExit("Restored APP-STATE synthetic fixture did not match its marker")
        print(
            json.dumps(
                {
                    "event": "verified",
                    "database": DATABASE_NAME,
                    "server_version": server_version,
                    "schema_revision": schema_revision,
                    "rows": row_count,
                    "database_bytes": database_bytes,
                    "fingerprint": fingerprint,
                    "run_id": run_id,
                },
                sort_keys=True,
            )
        )
        return 0
    if args.command == "conversation":
        return _conversation_run(dsn, run_id, args.clients, args.iterations)
    if args.command == "contention":
        return _contention_run(dsn, run_id, args.rounds)
    return _run(
        dsn,
        run_id,
        args.clients,
        args.duration_seconds,
    )


if __name__ == "__main__":
    sys.exit(main())
