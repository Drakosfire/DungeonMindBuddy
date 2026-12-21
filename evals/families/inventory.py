"""List ownership and evidence without loading fixtures or starting benchmark jobs."""

import argparse
import csv
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
EVALS = ROOT.parent
HISTORY = "e9b48efe926054300507e8d7658af357d7d26262"
PINS = {
    "cases": "f4c0c176694ef85255affb6fed06564fdb9ec1f5a489952daf291b429d1c446c",
    "controls": "1ff830096ddf75edd843f2f976b2b98e1b0694c861c107c6496073a8243b8f8a",
}


def require(value, reason):
    if not value:
        raise ValueError(reason)


def families():
    rows = {}
    for code, title, owner, related, question, grade in csv.reader(
        (ROOT / "families.psv").read_text().splitlines(), delimiter="|"
    ):
        require(
            code not in rows and title and owner and question and grade,
            "Incomplete family",
        )
        rows[code] = dict(
            name=title,
            owner=owner,
            related=related.split(),
            question=question,
            grade=grade,
        )
    require(list(rows) == [f"B0{i}" for i in range(1, 10)], "Expected nine families")
    for k, v in rows.items():
        require(set(v["related"]) <= rows.keys() - {k}, "Invalid cross-reference")
    return rows


def index(kind):
    path = EVALS / f"pre-pi-{kind}.tsv"
    data = path.read_bytes()
    require(sha256(data).hexdigest() == PINS[kind], "Historical index drift")
    groups = {}
    for row in csv.DictReader(data.decode().splitlines(), delimiter="\t"):
        label = row.get("suite") or row["source"] + "#" + row["arm"]
        ids = row.pop("case_ids").split(" | ")
        row["count"] = int(row["count"])
        require(
            label not in groups and len(ids) == len(set(ids)) == row["count"],
            "Duplicate or missing position",
        )
        groups[label] = dict(row, ids=ids)
    return groups


def historical():
    groups = index("cases")
    controls = index("controls")
    mapping = {}
    for family, series, state, names in csv.reader(
        (ROOT / "routes.psv").read_text().splitlines(), delimiter="|"
    ):
        require(
            state in {"adapt", "archive", "restricted", "diagnostic", "regression"},
            "Invalid state",
        )
        for name in names.split():
            require(name not in mapping, "Multiple primary owners")
            mapping[name] = (family, series, state)
    require(mapping.keys() == groups.keys(), "Unmapped historical group")
    for label, r in groups.items():
        parent = r["subset_of"]
        if parent:
            require(
                set(r["ids"]) <= set(groups[parent]["ids"])
                and mapping[parent][0] == mapping[label][0],
                "Invalid subset",
            )
    mpnet = [groups[k] for k, v in mapping.items() if v[1] == "mpnet"]
    require(
        len(mpnet) == 6
        and len({(r["source"], r["sha256"], tuple(r["ids"])) for r in mpnet}) == 1,
        "Changed retrieval variants",
    )
    for label, r in controls.items():
        source = r["source"]
        if source in {
            "tests/test_plan_jev_harness.py",
            "tests/test_graph_worker_loss.py",
        }:
            mapping[label] = ("B09", "worker-loss", "regression")
        elif source == "evals/right-action-baseline.md":
            mapping[label] = ("B04", "mounted", "archive")
        elif "holdout" in source:
            mapping[label] = ("B04", "surface", "restricted")
        else:
            mapping[label] = ("B04", "route-controls", "diagnostic")
    rows = []
    for label, row in (groups | controls).items():
        family, series, state = mapping[label]
        rows.append(
            dict(
                id=label,
                family=family,
                series=series,
                state=state,
                count=row["count"],
                subset_of=row.get("subset_of") or None,
                source=row["source"],
                sha256=row["sha256"],
                source_revision=HISTORY,
                protocol_revision="6efa6ee169ca0770b883f70aba6718f69e2738de",
                protocol="evals/pre-pi-inventory.md",
                baseline="Current release unmeasured",
                index="cases" if label in groups else "controls",
            )
        )
    return rows


def report(family=None):
    owners = families()
    rows = historical()
    require(all(r["family"] in owners for r in rows), "Unknown family")
    if family is not None:
        require(family in owners, "Unknown selection")
        return dict(
            family=family,
            **owners[family],
            entries=[r for r in rows if r["family"] == family],
        )
    return {
        k: dict(**v, index_rows=Counter(r["index"] for r in rows if r["family"] == k))
        for k, v in owners.items()
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("family", nargs="?", choices=families())
    print(json.dumps(report(parser.parse_args().family), indent=2))
