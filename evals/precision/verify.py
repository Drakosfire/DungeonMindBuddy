"""Local evaluator only. Require the full archived trace before substitution."""

import argparse
import hashlib
import json
from pathlib import Path
from statistics import median

from .__main__ import CONTROL

TIMES = {"elapsed_ms", "scorer_ms"}


def pinned(path, digest):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Changed input {path.name}")
    return json.loads(data)


def compare(queries, evaluation, archive, packets):
    keys = [q["id"] for q in queries]
    if len(set(keys)) != len(keys) or set(keys) != set(evaluation):
        raise ValueError("Invalid query manifest")
    cases = [evaluation[k]["id"] for k in keys]
    if len(set(cases)) != len(keys) or cases != [r["case"] for r in archive]:
        raise ValueError("Invalid archive alignment")
    if keys != [r["id"] for r in packets]:
        raise ValueError("Missing, duplicate or reordered packets")
    for q, ref, actual in zip(queries, archive, packets):
        case = evaluation[q["id"]]
        if q["question"] != case["question"]:
            raise ValueError("Prompt mismatch")
        expected = dict(ref, id=q["id"])
        del expected["case"]
        if set(expected) != set(actual):
            raise ValueError("Trace schema mismatch")
        differences = sorted(
            k
            for k in expected.keys() - TIMES
            if json.dumps(expected[k], sort_keys=True, allow_nan=False)
            != json.dumps(actual[k], sort_keys=True, allow_nan=False)
        )
        if differences:
            raise ValueError(f"{case['id']} changed {differences}")
        ids = set(actual["ids"])
        yield [any(set(a) <= ids for a in group) for group in case["groups"]]


def _checked_rows(run, benchmark, evidence):
    plan = json.loads(Path(__file__).with_name("reproduction.json").read_bytes())
    archive = pinned(evidence, plan["evidence_sha256"])["rows"]
    queries = pinned(benchmark / "benchmark/queries.json", plan["freeze"]["benchmark"])
    evaluation = pinned(
        benchmark / "benchmark/evaluation.json", plan["freeze"]["evaluation"]
    )
    raw = (run / "packets.jsonl").read_bytes()
    rows = [json.loads(line) for line in raw.splitlines()]
    scores = list(compare(queries, evaluation, archive, rows))
    counts = (
        len(scores),
        sum(map(sum, scores)),
        sum(map(len, scores)),
        sum(map(all, scores)),
    )
    if counts != (113, 436, 440, 110):
        raise ValueError(f"Unexpected scores {counts}")
    return raw, rows, counts


def require_parent(summary, arm):
    expected = "A" if arm == "B" else "B"
    if (
        summary.get("arm", "A") != expected
        or summary.get("count") != 113
        or summary.get("writer_calls") != 0
    ):
        raise ValueError(f"Expected completed control {expected}")


def check_control(run, benchmark, evidence, arm):
    require_parent(json.loads((run / "summary.json").read_bytes()), arm)
    raw, _, _ = _checked_rows(run, benchmark, evidence)
    report = json.loads((run / "parity.json").read_bytes())
    if (
        report["packets_sha256"] != hashlib.sha256(raw).hexdigest()
        or report["median_tokens"] != 16839
    ):
        raise ValueError("Changed control")


def verify_run(fixture, benchmark, evidence, run):
    import tiktoken

    raw, rows, counts = _checked_rows(run, benchmark, evidence)
    chunks = pinned(fixture / "inputs.json", CONTROL["inputs.json"])["chunks"]
    enc = tiktoken.get_encoding("o200k_base")
    lengths = []
    for row in rows:
        packet = "\n\n".join(
            "[PDF p. "
            + ",".join(map(str, chunks[i]["pages"]))
            + "] "
            + chunks[i]["content"]
            for i in row["ids"]
        )
        lengths.append(len(enc.encode(packet, disallowed_special=())))
    if median(lengths) != 16839:
        raise ValueError("Packet serialization changed")
    return dict(
        packets_sha256=hashlib.sha256(raw).hexdigest(),
        matched=counts[0],
        hits=counts[1],
        groups=counts[2],
        complete=counts[3],
        median_tokens=median(lengths),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("fixture", "benchmark", "evidence", "run"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    result = verify_run(**vars(args))
    with (args.run / "parity.json").open("x") as out:
        print(json.dumps(result), file=out)
    print(result)
