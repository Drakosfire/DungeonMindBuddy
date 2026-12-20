"""Verify a gated reviewed L replay against the immutable 3F archive."""

import argparse
import json
import math
from pathlib import Path

from .score_routes import read_packets
from .verify import TIMES, pinned

L_SHA256 = "92abfed571ea37895c0d329365d88b1552897912dbbaf1aa9ba5a5c198266adf"


def compare_l(queries, evaluation, reference, candidate):
    keys = [q["id"] for q in queries]
    if len(set(keys)) != len(keys) or set(keys) != set(evaluation):
        raise ValueError("Invalid question inventory")
    groups = complete = 0
    for i, (q, expected, row) in enumerate(
        zip(queries, reference, candidate, strict=True)
    ):
        case = evaluation[q["id"]]
        if q["id"] != expected["id"] or q["question"] != case["question"]:
            raise ValueError(f"Question misalignment at index {i}")
        if set(expected) != set(row):
            raise ValueError(f"Trace schema changed at index {i}")
        for key in TIMES:
            value = row.get(key)
            if (
                type(value) not in (int, float)
                or value < 0
                or (type(value) is float and not math.isfinite(value))
            ):
                raise ValueError(f"Packet {i} invalid timing {key}")
        for key in sorted(expected.keys() - TIMES):
            if json.dumps(expected[key], sort_keys=True, allow_nan=False) != json.dumps(
                row[key], sort_keys=True, allow_nan=False
            ):
                raise ValueError(f"Packet {i} changed field {key}")
        ids = set(row["ids"])
        checks = [
            any(set(option) <= ids for option in group) for group in case["groups"]
        ]
        groups += sum(checks)
        complete += all(checks)
    return groups, complete


def verify_l(benchmark, reference, run):
    freeze = json.loads(
        Path(__file__).with_name("without-srd-routes.json").read_bytes()
    )["freeze"]
    queries = pinned(benchmark / "benchmark/queries.json", freeze["benchmark"])
    evaluation = pinned(benchmark / "benchmark/evaluation.json", freeze["evaluation"])
    expected, _ = read_packets(reference, L_SHA256)
    actual, digest = read_packets(run / "packets.jsonl")
    meta = json.loads((run / "summary.json").read_bytes())
    if (meta["arm"], meta["count"], meta["writer_calls"]) != ("L", 113, 0):
        raise ValueError("Expected a completed reviewed L run")
    if compare_l(queries, evaluation, expected, actual) != (429, 104):
        raise ValueError("Frozen L evidence totals changed")
    print(
        json.dumps(
            dict(
                receipt=meta["receipt"],
                packets_sha256=digest,
                packets=113,
                groups=429,
                complete=104,
            )
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("benchmark", "reference", "run"):
        parser.add_argument(name, type=Path)
    verify_l(**vars(parser.parse_args()))
