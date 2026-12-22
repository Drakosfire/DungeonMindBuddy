"""Offline evidence coverage for B03. Run after capture in a separate process."""

from collections import defaultdict
from hashlib import sha256
import json

from .retrieval_inputs import ORACLE, CASES, digest
from .retrieval_readback import historical
from .retrieval_routes import ROUTES


def _index(rows):
    spans = defaultdict(list)
    for row in rows:
        for proof in row["proofs"]:
            source = tuple(proof[k] for k in ("artifact", "revision", "body_sha256"))
            spans[source].append((proof["start"], proof["end"]))
    return {key: sorted(ranges) for key, ranges in spans.items()}


def _contains(spans, witness):
    cursor = witness["start"]
    for low, high in spans.get(tuple(witness["source"]), ()):
        if low > cursor:
            break
        cursor = max(cursor, high)
        if cursor >= witness["end"]:
            return True
    return False


def _covered(spans, item):
    return all(
        any(
            bundle and all(_contains(spans, w) for w in bundle)
            for bundle in alternatives
        )
        for alternatives in item["groups"].values()
    )


def _direct(row, witnesses):
    # A single proof must span a whole interval. Do not union for this diagnostic.
    return any(
        tuple(w["source"]) == (p["artifact"], p["revision"], p["body_sha256"])
        and p["start"] <= w["start"]
        and p["end"] >= w["end"]
        for p in row["proofs"]
        for w in witnesses
    )


def _case(items, rows):
    spans = _index(rows)
    passages = [r for r in rows if r["kind"] == "passage"]
    passage_spans = _index(passages)
    witnesses = [
        w
        for item in items
        for group in item["groups"].values()
        for bundle in group
        for w in bundle
    ]
    covered = [item for item in items if _covered(spans, item)]
    return dict(
        required=len(items),
        covered=len(covered),
        missing=[i["id"] for i in items if i not in covered],
        graph_added=[i["id"] for i in covered if not _covered(passage_spans, i)],
        reopened=len(rows),
        direct=sum(_direct(row, witnesses) for row in rows),
        passages=len(passages),
        whole=sum(row["whole"] for row in passages),
    )


def _groups(oracle, cases):
    raw = oracle.read_bytes()
    if sha256(raw).hexdigest() != ORACLE or digest(cases) != CASES:
        raise ValueError("Changed B03 questions or witnesses")
    groups = {c["id"]: [] for c in cases}
    for item in json.loads(raw):
        groups[item["case"]].append(item)
    return groups


def _matrix(oracle, cases, packets):
    groups = _groups(oracle, cases)
    if set(packets) != set(groups) or len(
        {p["turn_id"] for p in packets.values()}
    ) != len(groups):
        raise ValueError("Incomplete or reused B03 packet")
    scores = {key: _case(items, packets[key]["rows"]) for key, items in groups.items()}
    totals = {
        metric: sum(row[metric] for row in scores.values())
        for metric in ("required", "covered", "reopened", "direct", "passages", "whole")
    }
    return dict(totals=totals, cases=scores)


def replay(route, folder, cases, oracle):
    """Regression only. No credit towards current product measurements."""
    if route not in ROUTES:
        raise ValueError("Unknown route")
    packets = historical(route, folder, cases)
    return dict(evidence="historical", route=route, **_matrix(oracle, cases, packets))


def score_position(
    oracle, cases, position, history, observed, ready, prepared, terminal
):
    """Score one verified packet. Admission, failures and run identity belong to the runner."""
    from .retrieval_readback import reopen

    binding = position.verify(cases, history, observed, ready, prepared, terminal)
    proof = reopen(ready, prepared, terminal)
    if (
        proof["turn_id"] != binding["turn_id"]
        or proof["body"] != prepared["body_sha256"]
        or proof["frame"] != ready["frame_sha256"]
    ):
        raise ValueError("B03 readback changed packet")
    groups = _groups(oracle, cases)
    return dict(
        binding=binding,
        frame=proof["frame"],
        body=proof["body"],
        evidence_coverage=_case(groups[position.case], proof["rows"]),
    )
