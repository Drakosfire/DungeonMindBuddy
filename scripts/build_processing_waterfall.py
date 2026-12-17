"""Summarize explicit, same-host synthetic browser replays. Units are ms."""

import json
from pathlib import Path
from statistics import median
import sys


def covered(intervals):
    elapsed = 0
    right = 0
    for start, end in sorted(intervals):
        if not 0 <= start <= end:
            raise ValueError("Invalid monotonic interval")
        elapsed += max(0, end - max(start, right))
        right = max(right, end)
    return elapsed


def summarize(sample):
    start = sample["click"]
    visible = sample["seen"]
    confirmed = sample.get("confirmed")
    visible = [
        (label, t)
        for label, t in visible
        if confirmed is not None and t >= confirmed - 1
    ]
    active = {
        "Queued",
        "Processing…",
        "Reading…",
        "Confirming changes…",
        "Confirming status…",
    }
    accepted = next(
        (
            t
            for label, t in visible
            if label in active or label.startswith(("Processed", "Needs review"))
        ),
        None,
    )
    final = next(
        (t for label, t in visible if label.startswith(("Processed", "Needs review"))),
        None,
    )
    (reservation,) = [
        (a - start, b - start)
        for name, a, b in sample["command"]
        if name == "document-processing"
    ]
    spans = sample["events"]
    worker = [e for e in spans if e["stage"] == "worker"]

    def total(stage):
        return (
            covered((e["start_ns"], e["end_ns"]) for e in spans if e["stage"] == stage)
            / 1e6
        )

    result = dict(
        bytes=sample["bytes"],
        accepted=accepted,
        first_finding=sample.get("first_finding"),
        pre_request=reservation[0],
        request=reservation[1] - reservation[0],
        final=final,
        reopen=sample["reopened"],
    )
    if not worker:
        return result
    (attempt,) = worker
    if any(e["attempt"] != attempt["attempt"] for e in spans):
        raise ValueError("Separate attempts before summarizing a replay")
    offset = attempt["epoch_ns"] / 1e6 - start
    pickup = offset + attempt["start_ns"] / 1e6
    done = offset + attempt["end_ns"] / 1e6
    result.update(
        worker_start=pickup,
        worker=total("worker"),
        reader=total("reader"),
        publication=total("publication"),
        worker_end=done,
        display_after_worker=final - done if final is not None else None,
    )
    return result


if __name__ == "__main__":
    rows = []
    for arg in sys.argv[1:]:
        row = summarize(json.loads(Path(arg).read_text()))
        print(
            Path(arg).stem,
            {k: round(v, 1) if v is not None else None for k, v in row.items()},
        )
        rows.append(row)
    complete = [r["final"] for r in rows if r["final"] is not None]
    if complete:
        print("Observed", len(complete), "of", len(rows), "median", median(complete))
