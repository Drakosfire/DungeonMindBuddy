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


def repeat_count(captures):
    """Count A05 fetches of a passage and revision already fetched at A04."""
    previous, current = (
        captures.get(case, {}).get("passage_reads") for case in ("A04", "A05")
    )
    for items in (previous, current):
        if items is not None and (
            not isinstance(items, list)
            or any(
                not isinstance(key, list)
                or len(key) != 3
                or not all(isinstance(x, str) and x.strip() for x in key)
                for key in items
            )
        ):
            raise ValueError("invalid passage_reads")
    if previous is None or current is None:
        return None
    return sum(key in previous for key in current)


def report(captures, reviews):
    """Preserve denominators, evidence and original grades, even on assisted turns."""
    result = score(captures, reviews)
    result["a05_repeat_fetches"] = repeat_count(captures)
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
                    "passage_reads",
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


def audit_saved_pages(run, captures):
    """Recheck positive saved-page credits without changing signed review inputs."""
    from .citations import ledger_coverage
    from .score import messages

    def load(path):
        return json.loads(path.read_bytes(), object_pairs_hook=unique)

    record = load(run / "recipe.json")["record"]
    checked = {}
    for case in ("A04", "B04"):
        capture = captures.get(case, {})
        if capture.get("ledger_verified") is not True:
            continue
        (directory,) = run.glob(f"group-*/{case}")
        history = load(directory / "history-after.json")
        (turn,) = (
            row for row in history["turns"] if row["turn_id"] == capture["turn_id"]
        )
        if not (
            history["world_id"] == record["world"]
            and history["active_conversation_id"] == capture["conversation_id"]
            and turn["lifecycle_status"] == "completed"
            and turn["user_text"] == capture["message"] == messages()[case]
        ):
            raise ValueError(f"{case} saved conversation mismatch")
        proof = load(directory / "related-citation-reopen.json")
        coverage = ledger_coverage(record, turn, proof)
        answer = turn["assistant_text"]
        if not isinstance(answer, str) or not answer.strip():
            raise ValueError(f"{case} missing saved answer")
        allowed = [answer]
        # Historical single-claim packets rendered the citation number and
        # appended the opened passage before blind review. Rebuild it exactly.
        segments = turn["plan_context"]["completion"]["answer_segments"]
        if len(segments) == 1 and len(proof["citations"]) == 1:
            citation = proof["citations"][0]
            title = citation["page"]["title"]
            passage = " ".join(citation["body"]["excerpts"])
            allowed.append(f"{answer}1\nOpened citation: {title} — {passage}")
        if capture["answer"] not in allowed:
            raise ValueError(f"{case} saved answer mismatch")
        if not coverage["wheel"] or (case == "A04" and not coverage["gate"]):
            raise ValueError(f"{case} insufficient reopened ledger evidence")
        checked[case] = dict(
            coverage=coverage, evidence_sha256=binding([record, turn, proof])
        )
    return checked


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("captures", type=Path)
    parser.add_argument("reviews", type=Path)
    parser.add_argument(
        "--saved-pages",
        type=Path,
        help="Audit positive ledger credits against the private worker run",
    )
    args = parser.parse_args()
    captures, reviews = (
        json.loads(p.read_text(encoding="utf8"), object_pairs_hook=unique)
        for p in (args.captures, args.reviews)
    )
    result = report(captures, reviews)
    if args.saved_pages:
        result["saved_page_audit"] = audit_saved_pages(args.saved_pages, captures)
    print(json.dumps(result, sort_keys=True, allow_nan=False, indent=2))


if __name__ == "__main__":
    main()
