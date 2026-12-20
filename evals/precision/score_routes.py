"""Offline, evaluation-only paired report for reviewed Precision arm L."""

import argparse
import hashlib
import json
from math import ceil
from pathlib import Path
from statistics import median

from .verify import CONTROL, pinned


def read_packets(path, digest=None):
    raw = path.read_bytes()
    actual = hashlib.sha256(raw).hexdigest()
    if digest and digest != actual:
        raise ValueError("Wrong reference packet digest")
    return [json.loads(line) for line in raw.splitlines()], actual


def paired(queries, evaluation, before, after):
    ids = [q["id"] for q in queries]
    if len(set(ids)) != len(ids) or set(ids) != set(evaluation):
        raise ValueError("Invalid query inventory")
    for q, b, candidate in zip(queries, before, after, strict=True):
        key = q["id"]
        case = evaluation[key]
        if (
            b["id"] != key
            or candidate["id"] != key
            or q["question"] != case["question"]
        ):
            raise ValueError("Misaligned packets")
        if any(b[k] != candidate[k] for k in ("shortlist", "picked")):
            raise ValueError(f"Upstream drift at {key}")
        if set(candidate["structured_additions"]) != {
            "shared_concept",
            "rule_family",
        } or any(
            route.get("source") in {"named rule lookup", "named class ability lookup"}
            for route in candidate["routes"]
        ):
            raise ValueError("Unexpected SRD route")
        scores = []
        for row in (b, candidate):
            packet = set(row["ids"])
            scores.append(
                [any(set(opt) <= packet for opt in g) for g in case["groups"]]
            )
        yield dict(id=key, before=scores[0], after=scores[1])


def summary(rows, lengths, scores):
    times = sorted(r["elapsed_ms"] for r in rows)
    return dict(
        groups=sum(map(sum, scores)),
        complete=sum(map(all, scores)),
        median_tokens=median(lengths),
        p50_ms=median(times),
        p95_ms=times[ceil(0.95 * len(times)) - 1],
    )


def evaluate(fixture, benchmark, evidence, run):
    import tiktoken

    plan = json.loads(Path(__file__).with_name("without-srd-routes.json").read_bytes())
    freeze = plan["freeze"]
    queries = pinned(benchmark / "benchmark/queries.json", freeze["benchmark"])
    evaluation = pinned(benchmark / "benchmark/evaluation.json", freeze["evaluation"])
    chunks = pinned(fixture / "inputs.json", CONTROL["inputs.json"])["chunks"]
    control, reference_hash = read_packets(evidence, plan["evidence_sha256"])
    candidate, candidate_hash = read_packets(run / "packets.jsonl")
    meta = json.loads((run / "summary.json").read_bytes())
    if (meta["arm"], meta["count"], meta["writer_calls"]) != ("L", 113, 0):
        raise ValueError("Expected completed L run")
    pairs = list(paired(queries, evaluation, control, candidate))
    enc = tiktoken.get_encoding("o200k_base")

    def lengths(rows):
        for row in rows:
            packet = "\n\n".join(
                "[PDF p. "
                + ",".join(map(str, chunks[i]["pages"]))
                + "] "
                + chunks[i]["content"]
                for i in row["ids"]
            )
            yield len(enc.encode(packet, disallowed_special=()))

    base = summary(control, list(lengths(control)), [p["before"] for p in pairs])
    arm = summary(candidate, list(lengths(candidate)), [p["after"] for p in pairs])
    if (base["groups"], base["complete"], base["median_tokens"]) != (436, 110, 16839):
        raise ValueError("Control score drift")
    changes = [
        (x, y) for p in pairs for x, y in zip(p["before"], p["after"], strict=True)
    ]
    complete = [(all(p["before"]), all(p["after"])) for p in pairs]
    report = dict(
        B=base,
        L=arm,
        reference_sha256=reference_hash,
        packets_sha256=candidate_hash,
        receipt=meta["receipt"],
        gained=changes.count((False, True)),
        lost=changes.count((True, False)),
        newly_complete=complete.count((False, True)),
        newly_incomplete=complete.count((True, False)),
    )
    with (run / "paired.json").open("x") as out:
        json.dump(dict(report=report, pairs=pairs), out, indent=2)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("fixture", "benchmark", "evidence", "run"):
        parser.add_argument(name, type=Path)
    evaluate(**vars(parser.parse_args()))
