"""Offline B03 replay. Only closed positions carry a retrieval score."""

from collections import defaultdict
from hashlib import sha256
import json
import os
import re

from . import retrieval_run as run, retrieval_score as score
from .retrieval_routes import Position, WORLD
from evals.think_with_me.reload_evidence import load


def recap_violations(events, extents):
    from application_state.agent_conversation.native_source_catalog import (
        recap_coverage_limit,
    )

    catalogs = {}
    ranges = defaultdict(list)
    failures = []

    def add(pair, digest, start, end):
        if pair not in extents:
            return
        expected, size, first = extents[pair]
        if digest != expected:
            raise ValueError("Recap revision identity mismatch")
        if not first <= start < end <= size or end - start > recap_coverage_limit(
            size - first
        ):
            failures.append("individual_extent")
        ranges[pair].append((start, end))

    for event in events:
        for catalog in event.get("catalogs", []):
            if "catalog_sha256" in catalog:
                catalogs[catalog["catalog_sha256"]] = catalog
        excerpt = event.get("excerpt")
        if isinstance(excerpt, dict) and "section" in excerpt:
            source = (event.get("catalog") or catalogs[excerpt["catalog_sha256"]])[
                "source"
            ]
            artifact = json.loads(source["artifact_json"])
            revision = json.loads(source["revision_json"])
            section = excerpt["section"]
            add(
                (artifact["source_artifact_id"], revision["source_revision_id"]),
                revision["content_sha256"],
                section["byte_start"],
                section["byte_end"],
            )
        if event["kind"] in {
            "native_plan_assertion_read_observed_v1",
            "native_plan_assertion_read_observed_v2",
        }:
            for read in event["reads"]:
                for s in read.get("spans", []):
                    if "start_byte" in s:
                        add(
                            (s["source_artifact_id"], s["source_revision_id"]),
                            s["body_sha256"],
                            s["start_byte"],
                            s["end_byte"],
                        )
    for pair, spans in ranges.items():
        cursor = total = 0
        for low, high in sorted(spans):
            total += max(0, high - max(low, cursor))
            cursor = max(cursor, high)
        _, size, first = extents[pair]
        if total > recap_coverage_limit(size - first):
            failures.append("substantive_union")
    return dict(ranges=sum(map(len, ranges.values())), failures=failures)


def response(path, name, status):
    obj = load(path, name)
    raw = bytes.fromhex(obj["raw_body_hex"])
    if (
        obj["http_status"] != status
        or sha256(raw).hexdigest() != obj["raw_body_sha256"]
        or json.loads(raw) != obj["body"]
    ):
        raise ValueError("HTTP evidence drift")
    return obj["body"]


def effects(lab, tables):
    clone = load(lab, "clone")
    if clone != load(lab, "removed"):
        raise ValueError("Missing clone cleanup")
    journal = load(lab, "db-effects")
    before, after = journal["before"], journal["after"]
    expected = {
        f"{table}/{op}"
        for table in tables
        for op in ("insert", "update", "delete", "truncate")
    }
    if (
        before.keys() != expected
        or after.keys() != expected
        or any(
            type(n) is not int or n < 0
            for counters in (before, after)
            for n in counters.values()
        )
    ):
        raise ValueError("Missing effect counters")
    delta = {k: after[k] - v for k, v in before.items() if v != after[k]}
    if delta != journal["changes"]:
        raise ValueError("Effect delta drift")
    run.lab.effects(delta)
    return clone["database"]


def bind_history(history, position, request, ready):
    from application_state.agent_conversation.types import world_turn_key

    (turn,) = history["turns"]
    if (
        history["world_id"] != WORLD
        or history["conversation_state"] != "active"
        or history["conversation_id"] != position.conversation
        or history["active_conversation_id"] != position.conversation
        or history["pointer_revision"] != position.pointer
        or history.get("next_before_sequence") is not None
        or turn["idempotency_key"] != str(world_turn_key(WORLD, position.client))
        or turn["turn_id"] != ready["turn_id"]
        or turn["user_text"] != request["message"]
        or turn["sequence"] != 1
        or turn["lifecycle_status"] != "interrupted"
        or turn["assistant_text"] is not None
    ):
        raise ValueError("History drift")


def packet(path, scheduled, cases, items, extents, tables):
    d = path / "capture"
    pos = Position(**load(d, "position"))
    request = load(d, "observed-request")
    ready = load(d, "context-ready")
    prepared = load(d, "context-request")
    terminal = load(d, "context-stop")
    if (
        [pos.route, pos.case] != scheduled
        or request != load(d, "request")
        or request != pos.request(cases)
        or (d / "simulation.json").exists()
        or response(d, "answer-http", 503)["detail"]["code"]
        != f"{pos.surface}_jev_delivery_failure"
    ):
        raise ValueError("Unexpected B03 request or outcome")
    bind_history(response(d, "history-after", 200), pos, request, ready)
    binding = pos.verify(
        cases, load(d, "fresh-history"), request, ready, prepared, terminal
    )
    if binding != load(path, "closed") or binding != load(d, "route-binding"):
        raise ValueError("Wrong route or turn")
    observations = run.observations(response(d, "context-trace", 200), ready)
    rows = load(path / "wire", "provider-rows")
    expected = {
        f"provider-{n}-{suffix}.json"
        for n in range(1, len(rows) + 1)
        for suffix in ("request", "receipt")
    }
    if {p.name for p in (path / "wire").glob("provider-*-*.json")} != expected:
        raise ValueError("Wire attempt inventory drift")
    for n, row in enumerate(rows, 1):
        raw = load(path / "wire", f"provider-{n}-request")
        if row != load(path / "wire", f"provider-{n}-receipt") or raw != {
            k: v for k, v in row.items() if k not in ("status", "ended_ns")
        }:
            raise ValueError("Outbound attempt drift")
    calls = run.wire.verify(rows, observations, ready, prepared)
    if calls != load(path, "calls"):
        raise ValueError("Provider evidence drift")
    proof = run.reopen(ready, prepared, terminal)
    if proof != load(path, "reopened"):
        raise ValueError("Source evidence drift")
    return dict(
        binding=binding,
        clone=effects(path / "lab", tables),
        conversation=pos.conversation,
        client=pos.client,
        calls=calls,
        ready_ms=(ready["ready_monotonic_ns"] - ready["request_started_monotonic_ns"])
        / 1e6,
        recap=recap_violations(
            terminal["turn"]["graph_context_execution"]["events"], extents
        ),
        coverage=score._case(items[pos.case], proof["rows"]),
    )


def closed_prefix(root, status, positions):
    if status not in {"failed", "completed"}:
        raise ValueError("Run is not terminal")
    paths = [root / f"{n:02}" for n in range(1, len(positions) + 1)]
    closed = [p for p in paths if (p / "closed.json").is_file()]
    present = {p for p in root.iterdir() if p.is_dir()}
    if present != set(closed) and not (
        status == "failed" and present == set(paths[: len(closed) + 1])
    ):
        raise ValueError("Unexpected position directory")
    if closed != paths[: len(closed)] or (status == "completed" and closed != paths):
        raise ValueError("Incomplete B03 position ledger")
    return closed


def replay(root, manifest, oracle, bundle):
    from apps.live_control_server.integrations.dungeonmind import (
        native_registry_source as native,
    )
    from apps.live_control_server.integrations.dungeonmind.native_corpus_source import (
        NativeRecapTransferBudget,
    )

    cases = run.inputs.questions(manifest)
    groups = score._groups(oracle, cases)
    positions = run.schedule(cases)
    gate = run.a.policy()
    entry = gate.load(gate.ROOT / "catalog.json")[run.FAMILY]
    verified = load(root, "verified")
    record = verified["receipt"]
    actual, frozen = record["actual"], record["frozen"]
    if (
        not re.fullmatch("[0-9a-f]{24}", verified["id"])
        or (actual, frozen) != run.identity(gate, bundle, cases)
        or record["status"] != "verified"
        or record["family"] != run.FAMILY
        or frozen["schedule"] != positions
        or frozen["product"] != run.PRODUCT
        or frozen["oracle"] != run.inputs.ORACLE
        or frozen["evals"] != run.a.git("rev-parse", "HEAD:evals")
        or frozen["overlay"] != run.a.git("rev-parse", "HEAD^{tree}")
        or (entry, record["plan"]) != run.registration(gate, actual, frozen)
    ):
        raise ValueError("Unbound B03 replay")
    gate.validate(entry, record["plan"], actual, frozen)
    gate.verify_measurements(gate.requirements(entry, actual), record["measurements"])
    folder = gate.ROOT / "receipts" / gate.fingerprint(run.FAMILY, actual, frozen)
    final = load(folder, verified["id"])
    if final != dict(record, status=final["status"]):
        raise ValueError("B03 receipt drift")
    paths = closed_prefix(root, final["status"], positions)
    for name in (run.CORE_DSN, run.APP_DSN):
        run.capture.loopback(os.environ[name])
    run.lab.require_read_only_core(os.environ[run.CORE_DSN])
    run.snapshot(run.APP_DSN, run.APP)
    run.snapshot(run.CORE_DSN, run.inputs.MIGRATED)
    run.lab.audit()
    with run.readonly(os.environ[run.APP_DSN]) as conn:
        tables = {
            f"{r['nspname']}.{r['relname']}"
            for r in conn.execute(run.lab.journal.TABLES)
        }
    if len(tables) != record["measurements"]["monitored_tables"]:
        raise ValueError("Application table drift")
    _, access, _, _ = native.read_context(
        native.read_repository(), WORLD, run.inputs.HEAD, None, scope_mode="world"
    )
    extents = NativeRecapTransferBudget(lambda: access)._extents
    if (
        len(extents) != 48
        or not all(extents.values())
        or access.source_view.epoch != 1441
    ):
        raise ValueError("B03 recap fixture drift")
    results = []
    for path, scheduled in zip(paths, positions):
        results.append(
            packet(
                path,
                scheduled,
                cases,
                groups,
                extents,
                tables,
            )
        )
    if len({p["binding"]["turn_id"] for p in results}) != len(results):
        raise ValueError("Reused B03 turn")
    for field in ("clone", "client", "conversation"):
        if len({p[field] for p in results}) != len(results):
            raise ValueError("Reused B03 identity")
    if final["status"] == "completed" and load(root, "positions") != [
        p["binding"] for p in results
    ]:
        raise ValueError("Schedule drift")
    return dict(
        status=final["status"],
        receipt=verified["id"],
        closed=results,
        unverified=positions[len(paths) :],
    )
