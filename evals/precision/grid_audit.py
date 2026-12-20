"""Frozen automatic H with one independent native-grid lookup. Offline only."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
from statistics import median

from evals.srd_research import policy
from .native_grid_lookup import GridLookup
from .adapter import passages as project
from .support_audit import complete, physical_units, score, validate_supports


def select(snapshot, native, passages, questions, packets, header_first):
    validate_supports(snapshot)
    chunks = snapshot["chunks"]
    rebuilt, _ = project(passages, native["tables"])
    if rebuilt != chunks:
        raise ValueError("Physical projection drift")
    index = GridLookup(native, passages, header_first=header_first)
    if (
        set(index.tables) != {k for k, c in chunks.items() if c["unit_type"] == "table"}
        or len(index.tables) != 243
    ):
        raise ValueError("Unexpected table inventory")
    owners = snapshot["owners"]
    unbound = {k for k in index.tables if not owners.get(k)}
    probes = sum(k in index.lookup(passages[k]["text"]) for k in unbound)
    selected = {}
    traces = 0
    for q, packet in zip(questions, packets, strict=True):
        key = q["id"]
        ids = packet["ids"]
        if (
            key != packet["id"]
            or key in selected
            or not ids
            or not set(ids) <= chunks.keys()
        ):
            raise ValueError("Unaligned selection")
        trace = complete(ids, owners, snapshot["supports"])
        hits = index.lookup(q["question"])
        for unit, hit in hits.items():
            if chunks[unit]["pages"] != [hit["page"]] or not (
                hit["cells"] or hit["title"]
            ):
                raise ValueError("Untraceable table")
            for cell in hit["cells"]:
                if index.cells[cell][:2] != (unit, hit["page"]):
                    raise ValueError("Untraceable cell")
            traces += 1
        selected[key] = (ids, trace, hits)
    additions = sum(len(t) for _, t, _ in selected.values())
    if additions != 12234 or len(selected) != 113:
        raise ValueError("Support drift")
    metrics = dict(
        ordered_packets=len(selected),
        bound_owners=sum(bool(v) for v in owners.values()),
        original_ids=sum(len(ids) for ids, _, _ in selected.values()),
        extra_passages=additions,
        support_trace=sum(
            anchor in ids
            and claim in owners[anchor]
            and unit in snapshot["supports"][claim]
            for ids, t, _ in selected.values()
            for unit, (anchor, claim) in t.items()
        ),
        physical_grids=len(index.tables),
        verified_cells=len(index.cells),
        header_cells=sum(bool(c[-1]) for c in index.cells.values()),
        unbound_probes=probes,
        query_hits=sum(len(h) for _, _, h in selected.values()),
        trace_checks=traces,
    )
    if header_first:
        metrics.update(
            abstentions=sum(not hits for _, _, hits in selected.values()),
            matched_headers=sum(
                index.cells[c][-1]
                for _, _, hits in selected.values()
                for hit in hits.values()
                for c in hit["cells"]
            ),
        )
    return metrics, selected, unbound


def evaluate(selected, unbound, chunks, units, questions, grade, baseline, encoder):
    if selected.keys() != grade.keys() or selected.keys() != baseline.keys():
        raise ValueError("Case drift")
    rows = {}
    base = []
    trial = []
    lengths = []
    required = set()
    direct = set()
    for q in questions:
        key = q["id"]
        ids, extra, hits = selected[key]
        if q["question"] != grade[key]["question"]:
            raise ValueError("Query drift")
        groups = grade[key]["groups"]
        if score(groups, units, set(ids)) != baseline[key]["score"]:
            raise ValueError("Automatic control drift")
        before = set(ids) | extra.keys()
        after = before | hits.keys()
        left = score(groups, units, before)
        right = score(groups, units, after)
        base.append(left)
        trial.append(right)
        targets = {
            u
            for group in groups
            for option in group
            for name in option
            for u in units[name]
        } & unbound
        required.update(targets)
        direct.update(targets & hits.keys())
        bodies = [
            f"[PDF p. {chunks[k]['pages'][0]}] " + chunks[k]["content"]
            for k in dict.fromkeys([*ids, *extra, *hits])
        ]
        lengths.append(len(encoder.encode("\n\n".join(bodies), disallowed_special=())))
        rows[key] = dict(
            before=left,
            after=right,
            hits=hits,
            added=sorted(after - before),
            unbound_targets=sorted(targets),
            direct_unbound=sorted(targets & hits.keys()),
        )
    if (
        sum(map(sum, base)),
        sum(map(all, base)),
        sum(map(len, base)),
        len(required),
    ) != (379, 76, 440, 2):
        raise ValueError("Support baseline or unbound inventory drift")
    delta = [
        (a, b)
        for x, y in zip(base, trial, strict=True)
        for a, b in zip(x, y, strict=True)
    ]
    summary = dict(
        groups=sum(map(sum, trial)),
        complete=sum(map(all, trial)),
        gains=delta.count((False, True)),
        losses=delta.count((True, False)),
        median_tokens=median(lengths),
        required_unbound=len(required),
        direct_unbound=len(direct),
        target_occurrences=sum(len(r["unbound_targets"]) for r in rows.values()),
        direct_occurrences=sum(len(r["direct_unbound"]) for r in rows.values()),
        added=sum(len(r["added"]) for r in rows.values()),
    )
    return summary, rows


def run(plan, archive, output, header_first):
    import tiktoken

    gate = policy()
    b = archive / "3B-full-srd"
    d = archive / "3D-precision"
    evidence = d / "H/packets.jsonl"
    paths = dict(
        snapshot=d / "H/snapshot/inputs.json",
        paired=d / "H.paired.json",
        evaluation=b / "benchmark/evaluation.json",
        queries=b / "benchmark/queries.json",
        passages=b / "passages.json",
        native=b / "native.json",
        crosswalk=b / "map.json",
    )
    raw = {k: p.read_bytes() for k, p in paths.items()}
    frozen = {k: sha256(data).hexdigest() for k, data in raw.items()}
    frozen["writer"] = "off"
    state = {}

    def construct():
        data = evidence.read_bytes()
        if sha256(data).hexdigest() != gate.load(plan)["evidence_sha256"]:
            raise ValueError("Packet drift")
        snapshot = json.loads(raw["snapshot"])
        passages = json.loads(raw["passages"])
        questions = json.loads(raw["queries"])
        metrics, selected, unbound = select(
            snapshot,
            json.loads(raw["native"]),
            passages,
            questions,
            [json.loads(row) for row in data.splitlines()],
            header_first,
        )
        state.update(
            selected=selected,
            unbound=unbound,
            chunks=snapshot["chunks"],
            unit=physical_units(passages),
            questions=questions,
        )
        return metrics

    actual = dict(
        selection="automatic-h",
        assembly="single-support-pass",
        lookup="header-first" if header_first else "direct-grid",
    )
    with gate.experiment(
        "precision-grids", plan, evidence, actual, frozen, construct=construct
    ) as receipt:
        unit = state.pop("unit")
        units = {
            name: {unit[ref] for ref in refs}
            for name, refs in json.loads(raw["crosswalk"]).items()
            if refs
        }
        summary, rows = evaluate(
            **state,
            units=units,
            grade=json.loads(raw["evaluation"]),
            baseline=json.loads(raw["paired"]),
            encoder=tiktoken.get_encoding("o200k_base"),
        )
        with output.open("x") as f:
            json.dump(dict(receipt=receipt.name, summary=summary, rows=rows), f)
        print(receipt.name, summary)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("plan", "archive", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--header-first", action="store_true")
    run(**vars(parser.parse_args()))
