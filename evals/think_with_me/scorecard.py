"""Private offline scorecards for normalized ordinary captures."""

import argparse
import json
import math
from pathlib import Path
from statistics import median

from .score import binding, score

METRICS = (
    "visible_ms",
    "provider_calls",
    "tokens",
    "billed_usd",
    "repeated_reads",
    "gm_corrections",
    "external_transfers",
)


def measurements(capture):
    values = {}
    for name in METRICS:
        value = capture.get(name)
        if value is not None:
            numeric = (int, float) if name in {"visible_ms", "billed_usd"} else (int,)
            if type(value) not in numeric or not math.isfinite(value) or value < 0:
                raise ValueError(f"invalid {name}")
        values[name] = value
    return values


def report(captures, reviews):
    """Preserve denominators, evidence and original grades, even on assisted turns."""
    result = score(captures, reviews)
    result["input_sha256"] = binding([captures, reviews])
    result["first_observed_failure"] = {}
    for case, row in result["turns"].items():
        if row["status"] == "fail":
            result["first_observed_failure"].setdefault(case[0], case)
        if case not in captures:
            continue
        data = captures[case]
        row.update(
            capture_sha256=binding(data),
            review=reviews.get(case),
            measurements=measurements(data),
            observation={
                k: data.get(k)
                for k in (
                    "turn_id",
                    "conversation_id",
                    "destination",
                    "reads",
                    "effects",
                    "assisted",
                    "reloaded",
                    "error",
                    "retry_ids",
                )
            },
        )
    result["metrics"] = {}
    for name in METRICS:
        values = [
            r["measurements"][name]
            for r in result["turns"].values()
            if r.get("measurements", {}).get(name) is not None
        ]
        aggregate = median if name == "visible_ms" else sum
        result["metrics"][name] = dict(
            observed=aggregate(values) if values else None,
            samples=len(values),
            expected=len(result["turns"]),
        )
    return result


def regressions(control, candidate):
    """Diagnostics for two complete development runs. Never authorizes promotion."""
    lost, hard, incomplete = [], {}, []
    for case, old in control["turns"].items():
        new = candidate["turns"][case]
        if old["status"] == "pass" and new["status"] != "pass":
            lost.append(case)
        added = set(new.get("hard", ())) - set(old.get("hard", ()))
        if added:
            hard[case] = sorted(added)
        if any(
            r["status"] in {"unknown", "unreached"} or r.get("gaps") for r in (old, new)
        ):
            incomplete.append(case)
    increases = {}
    for name in ("tokens", "visible_ms"):
        a, b = (arm["metrics"][name] for arm in (control, candidate))
        increases[name] = (
            b["observed"] * 5 > a["observed"] * 6
            if all(x["samples"] == x["expected"] for x in (a, b))
            else None
        )
    return dict(
        lost_passes=lost,
        new_hard=hard,
        incomplete=incomplete,
        over_twenty_percent=increases,
    )


def unique(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("duplicate JSON key")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("captures", type=Path)
    parser.add_argument("reviews", type=Path)
    args = parser.parse_args()
    result = report(
        *(
            json.loads(p.read_text(encoding="utf8"), object_pairs_hook=unique)
            for p in (args.captures, args.reviews)
        )
    )
    print(json.dumps(result, sort_keys=True, allow_nan=False, indent=2))


if __name__ == "__main__":
    main()
