"""One live candidate per historical menu. Controls stay offline."""
import asyncio
import json
from pathlib import Path
import sys

from . import opening_decision as old
from . import opening_transfer as transfer

FAMILY = "buddy-campaign-evidence-need"
PROFILE = "need_v1"
REFERENCE = "83034c3ff1253b8a56bb38859b96f495348bf258b475f09539013df4beeeea5b"
PRIOR = "4c08c080fbc659826f64dbcc8999b6da50130b2449d42644a4ac7f8fd4f53f0a"
RETAINED = ("build", "plan", "play", "A04", "card", "B03", "B04", "B09", "B10", "I01", "I02", "I03")


def check_change(before, after):
    expected = json.loads(before)
    left = expected["questions"]["source_scope"]
    right = json.loads(after)["questions"]["source_scope"]
    old.require(left["type"] == right["type"] == "choice")
    for name in ("include", "exclude"):
        old.require(left["criteria"][name] != right["criteria"][name])
        left["criteria"][name] = right["criteria"][name]
    old.require(left["instructions"] != right["instructions"])
    left["instructions"] = right["instructions"]
    old.require(transfer._encode(expected) == after)


def construct_job(parent, baseline):
    old.require(parent.presentation is None)
    def build(**options):
        variant = old.c.NativeRetrievalDecisionInputV2.model_validate({
            **parent.model_dump(by_alias=True),
            "presentation": dict(focus_scope="document_v1", **options),
        })
        decision = old.c.prepare_decision(variant)
        return variant, decision, transfer._wire(decision)

    control = build()[2]
    old.require(old.digest(control) == baseline)
    job = build(scope_question=PROFILE)
    check_change(control, job[2])
    return job


def prepare(gate, recall, paired, temporal, prior):
    archive, previous = old.prepare(gate, recall, paired, temporal)
    receipt = prior / "14ca74171852f94c43970005.json"
    old.require(gate.digest(receipt) == PRIOR)
    record = gate.load(receipt)
    held = record["frozen"]
    old.require(record["status"] == "completed" and record["family"] == "buddy-campaign-focused-record"
                and held["archive"]["rows"] == archive["rows"] and held["order"] == list(RETAINED))
    jobs, wires, controls = {}, {}, {}
    seen = set(held["wires"].values())
    for key, (prior_parent, _, _) in zip(old.ORDER, previous, strict=True):
        parent = prior_parent.model_copy(update={"presentation": None})
        row = archive["rows"][key]
        seen.update([row["control"], row["candidate"]])
        if "temporal" in row:
            seen.add(row["temporal"]["wire"])
        old.require(bool(parent.saved_origin) == (key in RETAINED))
        baseline = row["control"]
        if key in RETAINED:
            baseline = held["wires"][key]
            folder = prior / "run" / key
            old.require(gate.digest(folder / "request.json") == baseline
                        and gate.load(folder / "events.json") == ["sending", "response_received"]
                        and gate.load(folder / "http.json")["status"] == 200
                        and gate.load(folder / "response.raw")["answers"] == gate.load(folder / "selection.json")["votes"])
            controls[key] = {name: gate.digest(folder / name) for name in ("response.raw", "selection.json")}
        jobs[key] = construct_job(parent, baseline)
        wires[key] = old.digest(jobs[key][2])
    old.require(len(set(wires.values())) == len(jobs) == 17 and seen.isdisjoint(wires.values()))
    return dict(archive=archive, receipt=PRIOR, controls=controls, profile=PROFILE,
                wires=wires, order=list(jobs)), jobs


def main(mode, recall, paired, temporal, prior, reference, manifest=None, out=None):
    gate = old.admission.policy()
    inputs = gate, recall, paired, temporal, prior
    frozen, jobs = prepare(*inputs)
    old.require(gate.digest(reference) == REFERENCE)
    actual = dict(model=old.twm_wire.MODEL, scope="opening_only", scope_question=PROFILE)
    plan = dict(
        baseline="campaign-focused-receipt-and-original",
        evidence_sha256=gate.digest(reference),
        mode="comparison",
        question="Does asking about evidence need separate attribution from creative discussion?",
        prior_work="Focused descriptions missed the creative permission check and left the workspace attribution miss unresolved. Keep focused descriptions fixed.",
        decision="Descriptive historical comparison only. Any miss holds the change. No promotion or delivery credit.",
        success="World discovery only for workspace, build, plan, play, A04, B04, T01, T04 and I03. Card alone for card. Discussion without lookup for B03, B09, T02, T03, I01 and I02. Proposal only on B10. No drafts or previews.",
        inherit=["model", "scope"],
        changes=dict(scope_question=dict(to=PROFILE, why="Change only the optional evidence question wording.")),
        freeze=frozen,
    )
    if mode == "plan":
        print(json.dumps(plan, indent=2))
        return
    live = mode == "dispatch"
    old.require(mode in ("check", "dispatch") and gate.load(manifest) == plan)
    old.require(not live or out is not None and not out.exists())

    def construct():
        old.require(prepare(*inputs)[0] == frozen)
        for job in jobs.values():
            asyncio.run(old.decide(job))
        return dict(wires=len(jobs), retained=len(RETAINED), reconstructed=len(old.ORDER))

    with gate.experiment(FAMILY, manifest, reference, actual, frozen,
                         check=not live, construct=construct) as receipt:
        if not live:
            metrics = construct()
            record = gate.load(gate.ROOT / "catalog.json")[FAMILY]
            gate.verify_measurements(gate.requirements(record, actual), metrics)
            print(metrics)
            return
        record = gate.load(receipt)
        old.require(record["status"] == "verified" and record["family"] == FAMILY
                    and record["actual"] == actual and record["plan"] == plan
                    and record["frozen"] == frozen)
        old.require(all(p == receipt or gate.load(p)["status"] == "blocked"
                        for p in receipt.parent.glob("*.json")))
        (receipt.parent / "opening.started").touch(mode=0o600, exist_ok=False)
        out.mkdir(mode=0o700)
        (out / "receipt.json").write_text(json.dumps(dict(path=str(receipt))))
        for key, job in jobs.items():
            folder = out / key
            folder.mkdir(mode=0o700)
            result = asyncio.run(old.decide(job, folder))
            (folder / "selection.json").write_text(json.dumps(result))


if __name__ == "__main__":
    main(sys.argv[1], *map(Path, sys.argv[2:]))
