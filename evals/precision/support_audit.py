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


def paired(
    selected,
    baseline,
    evaluation,
    passages,
    crosswalk,
    chunks,
    encoder,
    *,
    details=None,
    separator="\\n\\n",
):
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
        if details is not None:
            details[q] = after[-1]
        added.append(len(trace))
        bodies = [
            "[PDF p. "
            + ",".join(map(str, chunks[k]["pages"]))
            + "] "
            + chunks[k]["content"]
            for k in (*ids, *trace)
        ]
        lengths.append(
            len(encoder.encode(separator.join(bodies), disallowed_special=()))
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


def run(plan, archive, output, mentions=False):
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
    if mentions:
        paths["proposals"] = b / "assembled.json"
    raw = {k: p.read_bytes() for k, p in paths.items()}
    frozen = {k: hashlib.sha256(v).hexdigest() for k, v in raw.items()}
    frozen["writer"] = "off"
    selected = {}
    chunks = {}
    extended = {}
    routes = {}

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
        metrics = dict(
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

        if mentions:
            from .mentions import construct as build_links, extend

            links, probes = build_links(
                snapshot,
                json.loads(raw["proposals"])["records"],
                json.loads(raw["passages"]),
            )
            for q, (ids, trace) in selected.items():
                packet = [*ids, *trace]
                routes[q] = extend(packet, links)
                for target, (unit, *reason) in routes[q].items():
                    if (
                        unit not in packet
                        or target in packet
                        or tuple(reason) != links[unit][target]
                    ):
                        raise ValueError("Unconfirmed route")
                extended[q] = ids, trace | routes[q]
            metrics.update(
                probes,
                directed_additions=sum(map(len, routes.values())),
                confirmed_traces=sum(
                    len(extended[q][1]) - len(t) for q, (_, t) in selected.items()
                ),
            )
        return metrics

    actual = dict(selection="automatic-h", assembly="single-support-pass")
    family = "precision-support"
    if mentions:
        family = "precision-mentions"
        actual["mentions"] = "bound-heading"
    with gate.experiment(
        family, plan, evidence, actual, frozen, construct=construct
    ) as receipt:
        args = (
            json.loads(raw["paired"]),
            json.loads(raw["evaluation"]),
            json.loads(raw["passages"]),
            json.loads(raw["crosswalk"]),
            chunks,
            tiktoken.get_encoding("o200k_base"),
        )
        before, after = {}, {}
        report = paired(selected, *args, details=before)
        if mentions:
            if (
                report["groups"],
                report["complete"],
                report["added"],
                report["median_tokens"],
            ) != (379, 76, 12234, 13208):
                raise ValueError("Support control drift")
            trial = paired(extended, *args, details=after)
            blank = [
                paired(rows, *args, separator="\n\n")["median_tokens"]
                for rows in (selected, extended)
            ]
            delta = [
                (a, b) for q in before for a, b in zip(before[q], after[q], strict=True)
            ]
            report = dict(
                control=report,
                candidate=trial,
                blank_line_medians=blank,
                incremental_gains=delta.count((False, True)),
                incremental_losses=delta.count((True, False)),
                newly_complete=sum(
                    all(after[q]) and not all(before[q]) for q in before
                ),
                directed_additions=sum(map(len, routes.values())),
            )
        output.mkdir()
        if mentions:
            (output / "mentions.json").write_text(
                json.dumps(
                    {
                        q: dict(before=before[q], after=after[q], routes=routes[q])
                        for q in before
                    }
                )
            )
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
    parser.add_argument("--mentions", action="store_true")
    run(**vars(parser.parse_args()))
