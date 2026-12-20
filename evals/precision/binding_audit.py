"""Evaluation only. Audit saved H omissions without constructing graph edges."""

import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import io
import json
from pathlib import Path

from evals.srd_research import policy

PROFILE = {"archive": "automatic-h", "inspection": "proposal-context"}
FIELDS = ("conditions", "exceptions", "timing", "references", "object")


def literal(value):
    return " ".join(value.casefold().split())


def scope_status(left, right):
    a, b = literal(left["scope"]), literal(right["scope"])
    if not a or not b:
        return "unknown"
    return "same" if a == b else "different"


class Context:
    def __init__(self, snapshot, records):
        self.owners = snapshot["owners"]
        self.records = records
        self.nodes = {c["node"]["id"]: c["node"] for c in snapshot["source"]["claims"]}
        self.subjects = defaultdict(set)
        for key in self.nodes:
            r = records[key]
            if r["rejection"] or not r["binding"] or not snapshot["supports"][key]:
                raise ValueError("Unbound H proposal")
            subject = literal(r["subject"])
            if subject:
                self.subjects[subject].add(key)

        for unit, keys in self.owners.items():
            if any(
                k not in self.nodes or unit not in snapshot["supports"][k] for k in keys
            ):
                raise ValueError("Mismatched owner")

    def probe(self):
        # Require both equal and contrasting explicit scopes for one real subject.
        for keys in self.subjects.values():
            rows = [self.records[k] for k in keys if literal(self.records[k]["scope"])]
            for i, left in enumerate(rows):
                if {scope_status(left, r) for j, r in enumerate(rows) if j != i} == {
                    "same",
                    "different",
                }:
                    return 1
        return 0

    def inspect(self, packet, unit):
        keys = self.owners.get(unit, [])
        if not keys:
            return {"unbound"}
        flags = {"bound"}
        for target in keys:
            row = self.records[target]
            subject = literal(row["subject"])
            if target in packet:
                flags.add("already_supported")
            for other in (self.subjects.get(subject, set()) & packet) - {target}:
                status = scope_status(self.records[other], row)
                flags.add("subject_" + status)
            scope = literal(row["scope"])
            if scope:
                flags.add("explicit_scope")
                if scope not in literal(self.nodes[target]["claim"]):
                    flags.add("scope_not_literal_in_claim")
            for name in FIELDS:
                if row[name].strip():
                    flags.add("has_" + name)
        return flags


def join(questions, packets, ledger, chunks):
    if len(packets) != len(questions) or {p["id"] for p in packets} != set(questions):
        raise ValueError("Packet inventory mismatch")
    cases = {questions[p["id"]]["id"]: set(p["ids"]) for p in packets}
    expected = {
        (q["id"], str(i + 1))
        for q in questions.values()
        for i in range(len(q["groups"]))
    }
    if len(cases) != len(questions):
        raise ValueError("Duplicate case")
    for row in ledger:
        key = row["case"], row["group"]
        if key not in expected:
            raise ValueError("Unexpected group")
        expected.remove(key)
        missing = set(row["missing"].split())
        if (not missing) != (row["automatic_boundary"] == "hit"):
            raise ValueError("Inconsistent ledger")
        if not missing <= chunks.keys() or missing & cases[key[0]]:
            raise ValueError("Invalid missing unit")
    if expected:
        raise ValueError("Incomplete group ledger")
    return cases


def inspect_ledger(context, cases, ledger):
    counts = defaultdict(Counter)
    for row in ledger:
        units = row["missing"].split()
        if not units:
            continue
        owners = {k for p in cases[row["case"]] for k in context.owners.get(p, ())}
        flags = [context.inspect(owners, unit) for unit in units]
        for category in ("all", row["automatic_boundary"]):
            counts[category]["groups"] += 1
            counts[category]["unit_occurrences"] += len(units)
            counts[category].update(set.intersection(*flags))
    return counts


def run(plan, archive, output):
    gate = policy()
    d = archive / "3D-precision"
    b = archive / "3B-full-srd"
    ledger_path = d / "ledger.csv"
    paths = dict(
        packets=d / "H/packets.jsonl",
        snapshot=d / "H/snapshot/inputs.json",
        proposals=b / "assembled.json",
        evaluation=b / "benchmark/evaluation.json",
    )
    raw = {k: p.read_bytes() for k, p in paths.items()}
    frozen = {k: hashlib.sha256(v).hexdigest() for k, v in raw.items()}
    frozen["writer"] = "off"
    state = {}

    def construct():
        data = ledger_path.read_bytes()
        if hashlib.sha256(data).hexdigest() != gate.load(plan)["evidence_sha256"]:
            raise ValueError("Ledger changed")
        ledger = list(csv.DictReader(io.StringIO(data.decode())))
        snap = json.loads(raw["snapshot"])
        context = Context(snap, json.loads(raw["proposals"])["records"])
        cases = join(
            json.loads(raw["evaluation"]),
            [json.loads(x) for x in raw["packets"].splitlines()],
            ledger,
            snap["chunks"],
        )
        state.update(context=context, cases=cases, ledger=ledger)
        linked = sum(bool(keys) for keys in context.owners.values())
        return dict(
            joined_questions=len(cases),
            linked_units=linked,
            scored_groups=len(ledger),
            bound_subjects=len(context.subjects),
            scope_probe=context.probe(),
        )

    with gate.experiment(
        "precision-binding-audit",
        plan,
        ledger_path,
        PROFILE,
        frozen,
        construct=construct,
    ) as receipt:
        counts = inspect_ledger(**state)
        with output.open("x") as f:
            json.dump(dict(receipt=receipt.name, counts=counts), f, indent=2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("plan", "archive", "output"):
        parser.add_argument(name, type=Path)
    run(**vars(parser.parse_args()))
