#!/usr/bin/env python3
"""Summarize one isolated PostgreSQL 16/19 benchmark result directory."""

from __future__ import annotations

import argparse
import csv
import json
import statistics
from pathlib import Path

ENGINES = ("16", "19")
MODES = ("read-only", "mixed")
CLIENTS = (1, 8, 32)
REPEATS = {"1", "2", "3"}
OPERATIONS = ("list", "get", "update")


def _rows(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def _objects(path: Path) -> list[dict]:
    if not path.exists():
        return []
    result = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            value = json.loads(line)
        except json.JSONDecodeError as exc:
            raise SystemExit(f"{path}:{line_number}: invalid JSON: {exc}") from exc
        if not isinstance(value, dict):
            raise SystemExit(f"{path}:{line_number}: expected a JSON object")
        result.append(value)
    return result


def _json_log(path: Path) -> dict | None:
    if not path.exists():
        return None
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            value = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict) and value.get("event") == "prepared":
            return value
    return None


def _number(value: object) -> float | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text or text.upper() == "NA":
        return None
    try:
        return float(text.split()[0])
    except (ValueError, IndexError):
        return None


def _median(values: list[float | None]) -> float | None:
    usable = [value for value in values if value is not None]
    return statistics.median(usable) if usable else None


def _fmt(value: float | None, digits: int = 2) -> str:
    return "NA" if value is None else f"{value:.{digits}f}"


def _delta(before: float | None, after: float | None) -> str:
    if before is None or after is None or before == 0:
        return "NA"
    return f"{(after / before - 1) * 100:+.1f}%"


def _median_rows(rows: list[dict[str, str]], field: str) -> float | None:
    return _median([_number(row.get(field)) for row in rows])


def _engine_rows(
    rows: list[dict[str, str]], *, engine: str, mode: str, clients: int
) -> list[dict[str, str]]:
    return [
        row
        for row in rows
        if row.get("engine") == engine
        and row.get("mode") == mode
        and row.get("clients") == str(clients)
        and row.get("repeat") in REPEATS
    ]


def _full_pgbench_matrix(rows: list[dict[str, str]]) -> bool:
    return all(
        len(group := _engine_rows(rows, engine=engine, mode=mode, clients=clients)) == 3
        and {row.get("repeat") for row in group} == REPEATS
        for engine in ENGINES
        for mode in MODES
        for clients in CLIENTS
    )


def _app_runs(objects: list[dict], *, engine: str, clients: int) -> list[dict]:
    return [
        value
        for value in objects
        if value.get("event") == "service_benchmark"
        and str(value.get("server_version", "")).split(".", maxsplit=1)[0] == engine
        and value.get("clients") == clients
        and str(value.get("repeat")) in REPEATS
    ]


def _full_app_matrix(objects: list[dict]) -> bool:
    return all(
        len(runs := _app_runs(objects, engine=engine, clients=clients)) == 3
        and {str(run.get("repeat")) for run in runs} == REPEATS
        for engine in ENGINES
        for clients in CLIENTS
    )


def _conversation_runs(objects: list[dict], *, engine: str, clients: int) -> list[dict]:
    return [value for value in objects if value.get("event") == "conversation_benchmark"
            and str(value.get("server_version", "")).split(".", maxsplit=1)[0] == engine
            and value.get("clients") == clients and str(value.get("repeat")) in REPEATS]


def _full_conversation_matrix(objects: list[dict]) -> bool:
    operations = ("read", "accept", "claim", "trace_start", "trace_incomplete", "interrupt")
    return all(
        len(runs := _conversation_runs(objects, engine=engine, clients=clients)) == 3
        and {str(run.get("repeat")) for run in runs} == REPEATS
        and all(not run.get("errors") and run.get("lifecycles") == clients * 10
                and run.get("iterations_per_client") == 10
                and all(run.get("operations", {}).get(name, {}).get("count") == clients * 10
                        and _number(run.get("operations", {}).get(name, {}).get("p95_ms")) is not None
                        for name in operations) for run in runs)
        for engine in ENGINES for clients in CLIENTS
    )


def _contention_runs(objects: list[dict], *, engine: str) -> list[dict]:
    return [value for value in objects if value.get("event") == "contention_benchmark"
            and str(value.get("server_version", "")).split(".", maxsplit=1)[0] == engine
            and str(value.get("repeat")) in REPEATS]


def _full_contention_matrix(objects: list[dict]) -> bool:
    return all(
        len(runs := _contention_runs(objects, engine=engine)) == 3
        and {str(run.get("repeat")) for run in runs} == REPEATS
        and all(not run.get("errors") and run.get("clients") == 2 and run.get("rounds") == 10
                and run.get("successes") == 10 and run.get("expected_conflicts") == 10
                and all(run.get("operations", {}).get(name, {}).get("count") == 10
                        and _number(run.get("operations", {}).get(name, {}).get("p95_ms")) is not None
                        for name in ("success", "conflict")) for run in runs)
        for engine in ENGINES
    )


def _summarize(directory: Path) -> str:
    metadata_path = directory / "run-metadata.json"
    if not metadata_path.exists():
        raise SystemExit(f"missing benchmark metadata: {metadata_path}")
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    pgbench = _rows(directory / "pgbench-results.tsv")
    app_results = _objects(directory / "app-results.jsonl")
    conversation_results = _objects(directory / "conversation-results.jsonl")
    contention_results = _objects(directory / "contention-results.jsonl")
    transfers = _rows(directory / "transfer-timings.tsv")
    parities = _rows(directory / "restore-parity.tsv")
    migration16 = _json_log(directory / "app-prepare-16.log")
    migration19 = _json_log(directory / "app-prepare-19.log")
    run_status_path = directory / "run-status"
    run_status = run_status_path.read_text(encoding="utf-8").strip() if run_status_path.exists() else "INCOMPLETE"

    failures = sum(int(row.get("failed_transactions", "0")) for row in pgbench)
    app_errors = sum(len(value.get("errors", [])) for value in app_results if value.get("event") == "service_benchmark")
    failed_app_runs = sum(value.get("event") == "service_benchmark_failed" for value in app_results)
    pgbench_complete = _full_pgbench_matrix(pgbench)
    app_complete = _full_app_matrix(app_results) if app_results else False
    expected_parities = {
        ("pgbench", "16", "19"),
        ("pgbench", "19", "16"),
    }
    if not metadata.get("engine_only"):
        expected_parities |= {
            ("app_state", "16", "19"),
            ("app_state", "19", "16"),
        }
    observed_parities: dict[tuple[str, str, str], list[str]] = {}
    for row in parities:
        key = (row.get("dataset", ""), row.get("source_major", ""), row.get("target_major", ""))
        observed_parities.setdefault(key, []).append(row.get("result", ""))
    parity_complete = all(observed_parities.get(key) == ["PASS"] for key in expected_parities)

    lines = [
        "# PostgreSQL 16 to 19 synthetic benchmark summary",
        "",
        f"- Result directory: `{directory}`",
        f"- PG16 image: `{metadata.get('pg16_image', 'unknown')}`",
        f"- PG19 image: `{metadata.get('pg19_image', 'unknown')}`",
        f"- Buddy image ID: `{metadata.get('buddy_image_id', 'not-run')}`",
        f"- Harness checkout revision / dirty worktree: `{metadata.get('buddy_git_revision', 'unknown')}` / {metadata.get('buddy_source_dirty', 'unknown')}",
        f"- Image application-state package matched checkout revision: {metadata.get('app_package_source_verified', 'unknown')}",
        f"- Dockerfile.production SHA-256: `{metadata.get('production_dockerfile_sha256', 'unknown')}`",
        f"- Benchmark script SHA-256: `{metadata.get('benchmark_script_sha256', 'unknown')}`",
        f"- APP-STATE driver SHA-256: `{metadata.get('app_driver_sha256', 'unknown')}`",
        f"- Summary script SHA-256: `{metadata.get('summary_script_sha256', 'unknown')}`",
        f"- Synthetic restore adapter SHA-256: `{metadata.get('restore_adapter_sha256', 'unknown')}`",
        f"- pgbench scale / app rows / per-server tmpfs cap: {metadata.get('pgbench_scale')} / {metadata.get('app_rows')} / {metadata.get('tmpfs_size')}",
        f"- Run mode: {'smoke' if metadata.get('smoke') else 'full'}{' engine-only' if metadata.get('engine_only') else ''}",
        f"- Run status after cleanup: {run_status}",
        f"- Raw pgbench matrix complete (3 repeats at 1/8/32 clients): {'yes' if pgbench_complete else 'no'}",
        f"- APP-STATE service matrix complete (3 repeats at 1/8/32 clients): {'yes' if app_complete else 'no'}",
        f"- Conversation lifecycle matrix complete (3 repeats at 1/8/32 clients): {'yes' if _full_conversation_matrix(conversation_results) else 'no'}",
        f"- Shared-World contention matrix complete (3 repeats per engine): {'yes' if _full_contention_matrix(contention_results) else 'no'}",
        f"- Synthetic fixture restore parity complete: {'yes' if parity_complete else 'no'}",
        f"- Recorded raw failed transactions: {failures}; recorded app-service errors: {app_errors}; failed app runs: {failed_app_runs}. Incomplete runs can have additional unrecorded failures; inspect their logs.",
        "- Performance acceptance: this report applies no pass/fail threshold to latency or throughput deltas; evaluate the agreed gate against an appropriate workload separately.",
        "",
        "## Raw pgbench",
        "",
        "Median of measured repeats. Latency percentiles are the median of each repeat's sampled transaction percentiles.",
        "",
        "| Workload | Clients | PG16 TPS | PG19 TPS | TPS change | PG16 p50 ms | PG19 p50 ms | PG16 p95 ms | PG19 p95 ms |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for mode in MODES:
        for clients in CLIENTS:
            old = _engine_rows(pgbench, engine="16", mode=mode, clients=clients)
            new = _engine_rows(pgbench, engine="19", mode=mode, clients=clients)
            old_tps, new_tps = _median_rows(old, "tps"), _median_rows(new, "tps")
            old_p50, new_p50 = _median_rows(old, "p50_ms"), _median_rows(new, "p50_ms")
            old_p95, new_p95 = _median_rows(old, "p95_ms"), _median_rows(new, "p95_ms")
            lines.append(
                f"| {mode} | {clients} | {_fmt(old_tps)} | {_fmt(new_tps)} | {_delta(old_tps, new_tps)} | {_fmt(old_p50)} | {_fmt(new_p50)} | {_fmt(old_p95)} | {_fmt(new_p95)} |"
            )

    sustained = [row for row in pgbench if row.get("repeat") == "sustained"]
    if sustained:
        lines.extend(
            [
                "",
                "Five-minute sustained mixed c8 sample:",
                "",
                "| Engine | TPS | Avg latency | Sampled p95 ms | Failed transactions |",
                "|---|---:|---:|---:|---:|",
            ]
        )
        for engine in ENGINES:
            rows = [row for row in sustained if row.get("engine") == engine]
            if rows:
                row = rows[-1]
                lines.append(
                    f"| PG{engine} | {_fmt(_number(row.get('tps')))} | {row.get('avg_latency', 'NA')} | {_fmt(_number(row.get('p95_ms')))} | {row.get('failed_transactions', 'NA')} |"
                )

    lines.extend(["", "## Buddy APP-STATE service path", ""])
    if app_results:
        lines.extend(
            [
                "Median of measured repeats by operation. The synthetic workload is 60% list, 30% get, and 10% metadata update by iteration schedule.",
                "",
                "| Clients | Operation | PG16 ops/s | PG19 ops/s | Ops/s change | PG16 p95 ms | PG19 p95 ms | p95 change |",
                "|---:|---|---:|---:|---:|---:|---:|---:|",
            ]
        )
        for clients in CLIENTS:
            for operation in ("total", *OPERATIONS):
                by_engine = {}
                for engine in ENGINES:
                    runs = _app_runs(app_results, engine=engine, clients=clients)
                    if operation == "total":
                        by_engine[engine] = (
                            _median([_number(run.get("total_operations_per_second")) for run in runs]),
                            _median([_number(run.get("total_p95_ms")) for run in runs]),
                        )
                    else:
                        by_engine[engine] = (
                            _median([_number(run.get("operations", {}).get(operation, {}).get("operations_per_second")) for run in runs]),
                            _median([_number(run.get("operations", {}).get(operation, {}).get("p95_ms")) for run in runs]),
                        )
                old_rate, old_p95 = by_engine["16"]
                new_rate, new_p95 = by_engine["19"]
                lines.append(
                    f"| {clients} | {operation} | {_fmt(old_rate)} | {_fmt(new_rate)} | {_delta(old_rate, new_rate)} | {_fmt(old_p95)} | {_fmt(new_p95)} | {_delta(old_p95, new_p95)} |"
                )
    else:
        lines.append("No APP-STATE service-path measurements were recorded.")

    lines.extend(["", "## Synthetic conversation and trace lifecycle", ""])
    if conversation_results:
        lines.extend([
            "Fixed lifecycles per client on separate Worlds, restored before each sample. Each accepts and claims a turn, starts and marks a trace incomplete, then interrupts the turn. The fixture starts with empty turn history; this is not an end-to-end reply or a production traffic mix. Full runs have only 10 per-operation samples at one client, making that p95 noisy and unsuitable alone for an acceptance decision.",
            "", "| Clients | PG16 lifecycles/s | PG19 lifecycles/s | Change | PG16 accept p95 ms | PG19 accept p95 ms |",
            "|---:|---:|---:|---:|---:|---:|",
        ])
        for clients in CLIENTS:
            old = _conversation_runs(conversation_results, engine="16", clients=clients)
            new = _conversation_runs(conversation_results, engine="19", clients=clients)
            old_rate = _median([_number(run.get("lifecycles_per_second")) for run in old])
            new_rate = _median([_number(run.get("lifecycles_per_second")) for run in new])
            old_p95 = _median([_number(run.get("operations", {}).get("accept", {}).get("p95_ms")) for run in old])
            new_p95 = _median([_number(run.get("operations", {}).get("accept", {}).get("p95_ms")) for run in new])
            lines.append(f"| {clients} | {_fmt(old_rate)} | {_fmt(new_rate)} | {_delta(old_rate, new_rate)} | {_fmt(old_p95)} | {_fmt(new_p95)} |")
        lines.append("Per-operation p50/p95 and errors are retained in `conversation-results.jsonl`.")
    else:
        lines.append("No conversation lifecycle measurements were recorded.")

    lines.extend(["", "## Shared-World command contention", ""])
    if contention_results:
        lines.extend([
            "Two new-conversation commands race on one World pointer. Each round requires one success and one expected conflict; timing includes the service calls, not a direct lock-wait measurement. Full-run p95 has only ten observations per repeat.",
            "", "| Outcome | PG16 median p95 ms | PG19 median p95 ms | Change |",
            "|---|---:|---:|---:|",
        ])
        for outcome in ("success", "conflict"):
            old = _contention_runs(contention_results, engine="16")
            new = _contention_runs(contention_results, engine="19")
            old_p95 = _median([_number(run.get("operations", {}).get(outcome, {}).get("p95_ms")) for run in old])
            new_p95 = _median([_number(run.get("operations", {}).get(outcome, {}).get("p95_ms")) for run in new])
            lines.append(f"| {outcome} | {_fmt(old_p95)} | {_fmt(new_p95)} | {_delta(old_p95, new_p95)} |")
        lines.append("Per-run aggregates and expected-conflict counts are retained in `contention-results.jsonl`.")
    else:
        lines.append("No shared-World contention measurements were recorded.")

    lines.extend(["", "## Fresh schema migration", "", "| Engine | Seconds | Schema revision | Database bytes after seed |", "|---|---:|---|---:|"])
    for engine, value in (("16", migration16), ("19", migration19)):
        if value:
            lines.append(
                f"| PG{engine} | {_fmt(_number(value.get('migration_seconds')), 3)} | {value.get('schema_revision', 'NA')} | {value.get('database_bytes', 'NA')} |"
            )
        else:
            lines.append(f"| PG{engine} | NA | NA | NA |")

    lines.extend(["", "## Logical dump and restore timings", "", "| Dataset/direction | Dump ms | Restore ms | Dump bytes | SHA-256 |", "|---|---:|---:|---:|---|"])
    for row in transfers:
        lines.append(
            f"| {row.get('event', 'NA')} | {row.get('dump_ms', 'NA')} | {row.get('restore_ms', 'NA')} | {row.get('dump_bytes', 'NA')} | `{row.get('dump_sha256', 'NA')}` |"
        )

    lines.extend(["", "## Synthetic fixture restore parity", "", "The pgbench result is an aggregate identity check, not a row-by-row fingerprint; inspect the originating harness for the tables it covered. APP-STATE uses a separate synthetic Plan fingerprint.", "", "| Dataset | Source | Target | Result | Fingerprint |", "|---|---:|---:|---|---|"])
    for row in parities:
        lines.append(
            f"| {row.get('dataset', 'NA')} | PG{row.get('source_major', 'NA')} | PG{row.get('target_major', 'NA')} | {row.get('result', 'NA')} | `{row.get('fingerprint', 'NA')}` |"
        )
    lines.extend(
        [
            "",
            "Raw per-run logs, latency samples, host/container resource samples, dumps, checksums, and image metadata remain beside this report. Do not treat the synthetic default run as production-sized evidence.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("result_directory", type=Path)
    args = parser.parse_args()
    directory = args.result_directory.resolve()
    if not directory.is_dir():
        parser.error("result directory does not exist")
    summary = _summarize(directory)
    destination = directory / "summary.md"
    destination.write_text(summary, encoding="utf-8")
    print(summary)
    print(f"\nsummary_file={destination}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
