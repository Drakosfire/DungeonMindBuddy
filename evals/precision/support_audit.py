"""Offline reachability from final automatic H packets. No new retrieval."""

import argparse
import hashlib
import json
from pathlib import Path
from statistics import median

from evals.srd_research import policy


def complete(ids, owners, supports):
    """A trace for each additional unit. Never recurse or claim semantic links."""
    seen = set(ids)
    if len(seen) != len(ids):
        raise ValueError("Repeated source")
    trace = {}
    for anchor in ids:
        for key in owners.get(anchor, ()):
            links = supports[key]
            if anchor not in links:
                raise ValueError("Unbound owner")
            for target in links:
                if key not in owners.get(target, ()):
                    raise ValueError("Nonreciprocal support")
                if target not in seen:
                    trace.setdefault(target, (anchor, key))
    return trace


def score(groups, units, packet):
    return [
        any(all(units[k] <= packet for k in option) for option in group)
        for group in groups
    ]


def validate_supports(snapshot):
    claims = {}
    chunks = snapshot["chunks"]
    for claim in snapshot["source"]["claims"]:
        k = claim["node"]["id"]
        ids = {item["evidence_id"] for item in claim["support"]}
        if (
            k in claims
            or not ids
            or not ids <= chunks.keys()
            or ids != set(snapshot["supports"][k])
        ):
            raise ValueError("Invalid source claim")
        claims[k] = ids
    for unit, owners in snapshot["owners"].items():
        if any(unit not in claims.get(k, set()) for k in owners):
            raise ValueError("Invalid source owner")


def physical_units(passages):
    unit = {}
    for k, row in passages.items():
        for ref in row["refs"]:
            if ref in unit:
                raise ValueError("Duplicate physical anchor")
            unit[ref] = k
    return unit


def paired(selected, baseline, evaluation, passages, crosswalk, chunks, encoder):
    if selected.keys() != baseline.keys() or selected.keys() != evaluation.keys():
        raise ValueError("Question inventory mismatch")
    unit = physical_units(passages)
    units = {k: {unit[r] for r in refs} for k, refs in crosswalk.items() if refs}
    before = []
    after = []
    lengths = []
    added = []
    for q, (ids, trace) in selected.items():
        groups = evaluation[q]["groups"]
        flags = score(groups, units, set(ids))
        if flags != baseline[q]["score"]:
            raise ValueError("H control disagreement")
        before.append(flags)
        after.append(score(groups, units, set(ids) | trace.keys()))
        added.append(len(trace))
        bodies = [
            "[PDF p. "
            + ",".join(map(str, chunks[k]["pages"]))
            + "] "
            + chunks[k]["content"]
            for k in (*ids, *trace)
        ]
        lengths.append(
            len(encoder.encode("\\n\\n".join(bodies), disallowed_special=()))
        )
    changes = [
        (x, y)
        for b, a in zip(before, after, strict=True)
        for x, y in zip(b, a, strict=True)
    ]
    if sum(map(sum, before)) != 366 or sum(map(all, before)) != 70:
        raise ValueError("Unexpected control")
    return dict(
        groups=sum(map(sum, after)),
        complete=sum(map(all, after)),
        gains=changes.count((False, True)),
        losses=changes.count((True, False)),
        newly_complete=sum(
            all(a) and not all(b) for b, a in zip(before, after, strict=True)
        ),
        median_tokens=median(lengths),
        max_tokens=max(lengths),
        median_added=median(added),
        added=sum(added),
    )


def run(plan, archive, output):
    import tiktoken

    gate = policy()
    d = archive / "3D-precision"
    b = archive / "3B-full-srd"
    evidence = d / "H/packets.jsonl"
    paths = dict(
        snapshot=d / "H/snapshot/inputs.json",
        paired=d / "H.paired.json",
        evaluation=b / "benchmark/evaluation.json",
        passages=b / "passages.json",
        crosswalk=b / "map.json",
    )
    raw = {k: p.read_bytes() for k, p in paths.items()}
    frozen = {k: hashlib.sha256(v).hexdigest() for k, v in raw.items()}
    frozen["writer"] = "off"
    selected = {}
    chunks = {}

    def construct():
        data = evidence.read_bytes()
        if hashlib.sha256(data).hexdigest() != gate.load(plan)["evidence_sha256"]:
            raise ValueError("H drift")
        snapshot = json.loads(raw["snapshot"])
        validate_supports(snapshot)
        chunks.update(snapshot["chunks"])
        owners = snapshot["owners"]
        supports = snapshot["supports"]
        for row in map(json.loads, data.splitlines()):
            ids = row["ids"]
            if row["id"] in selected or not ids or not set(ids) <= chunks.keys():
                raise ValueError("Duplicate or empty selection")
            trace = complete(ids, owners, supports)
            selected[row["id"]] = (ids, trace)
        return dict(
            ordered_packets=len(selected),
            bound_owners=sum(bool(v) for v in owners.values()),
            original_ids=sum(len(ids) for ids, _ in selected.values()),
            extra_passages=sum(len(t) for _, t in selected.values()),
            support_trace=sum(
                anchor in ids and k in owners[anchor] and target in supports[k]
                for ids, t in selected.values()
                for target, (anchor, k) in t.items()
            ),
        )

    actual = dict(selection="automatic-h", assembly="single-support-pass")
    with gate.experiment(
        "precision-support", plan, evidence, actual, frozen, construct=construct
    ) as receipt:
        report = paired(
            selected,
            json.loads(raw["paired"]),
            json.loads(raw["evaluation"]),
            json.loads(raw["passages"]),
            json.loads(raw["crosswalk"]),
            chunks,
            tiktoken.get_encoding("o200k_base"),
        )
        output.mkdir()
        (output / "trace.json").write_text(
            json.dumps({k: t for k, (_, t) in selected.items()})
        )
        (output / "summary.json").write_text(
            json.dumps(dict(receipt=receipt.name, **report), indent=2)
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("plan", "archive", "output"):
        parser.add_argument(name, type=Path)
    run(**vars(parser.parse_args()))
