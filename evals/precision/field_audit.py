"""Post-run diagnostics only. Use the original paired evaluator for scores."""

from collections import Counter, defaultdict
import json
from pathlib import Path
import sys


def read(path):
    return json.loads(path.read_bytes())


def expand(ids, edges, owners, supports):
    frontier = {n for i in ids for n in owners.get(i, ())}
    reached = set(ids)
    for _ in range(2):
        frontier = {target for node in frontier for target in edges.get(node, ())}
        reached.update(i for n in frontier for i in supports[n])
        yield reached.copy()


def audit(folder, prior, benchmark):
    snapshot = read(folder / "snapshot/inputs.json")
    routes = snapshot["field_routes"]
    if snapshot.get("index_fields") is True:
        del snapshot["index_fields"]
    else:
        del snapshot["field_routes"]
    before = read(prior / "snapshot/inputs.json")
    if snapshot != before:
        raise ValueError("Unrelated knowledge change")
    questions = read(benchmark / "benchmark/evaluation.json")
    mapping = read(benchmark / "map.json")
    unit = {
        r: k
        for k, row in read(benchmark / "passages.json").items()
        for r in row["refs"]
    }
    owners, supports = snapshot["owners"], snapshot["supports"]
    edges = defaultdict(set)
    for r in snapshot.get("walk_source", snapshot["source"])["relations"]:
        e = r["edge"]
        edges[e["subject"]].add(e["object"])
    previous = {
        r["id"]: set(r["ids"])
        for r in map(json.loads, (prior / "packets.jsonl").read_text().splitlines())
    }
    counts = Counter()
    ledger = []
    for row in map(json.loads, (folder / "packets.jsonl").read_text().splitlines()):
        key = row["id"]
        ids = set(row["ids"])
        old = previous.pop(key)
        early = row["field_trace"]
        later = [t for t in row["routes"] if t.get("kind", "").startswith("field ")]
        added = {p for t in early + later for p in t["added_ids"]}
        counts.update(
            dict(
                questions=1,
                walk_questions=bool(early),
                index_questions=bool(later),
                walks=len(early),
                indexed=len(later),
                second_hops=sum(t["depth"] == 2 for t in early + later),
                changed=old != ids,
                route_additions=len(added),
                new_route_passages=len(added - old),
            )
        )
        frontiers = [
            *expand(ids, routes, owners, supports),
            *expand(ids, edges, owners, supports),
            *expand(ids, snapshot["adjacent"], owners, supports),
        ]
        for j, group in enumerate(questions[key]["groups"], 1):
            if any(not mapping[i] for opt in group for i in opt):
                raise ValueError("Unmapped required passage")
            options = [{unit[r] for i in opt for r in mapping[i]} for opt in group]
            if any(opt <= ids for opt in options):
                counts["hits"] += 1
                continue
            missing = [opt - ids for opt in options]
            stage = "outside"
            if any(m <= set(row["shortlist"]) for m in missing):
                stage = "shortlist"
            elif all(any(not owners.get(t) for t in m) for m in missing):
                stage = "missing binding"
            else:
                for name, pool in zip(
                    (
                        "field1",
                        "field2",
                        "all1",
                        "all2",
                        "either1",
                        "either2",
                    ),
                    frontiers,
                    strict=True,
                ):
                    if any(m <= pool for m in missing):
                        stage = name
                        break
            ledger.append(
                dict(
                    case=key,
                    group=j,
                    boundary=stage,
                    alternatives=[sorted(m) for m in missing],
                )
            )
    if previous or counts["questions"] != len(questions):
        raise ValueError("Incomplete packet comparison")
    (folder / "field-misses.json").write_text(json.dumps(ledger, indent=2))
    print(dict(counts), Counter(v["boundary"] for v in ledger))


if __name__ == "__main__":
    audit(*(Path(arg) for arg in sys.argv[1:]))
