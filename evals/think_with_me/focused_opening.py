"""Registered focused-menu comparison. Never dispatch a byte-identical control."""
import asyncio
import json
from pathlib import Path
import sys

from . import opening_decision as old
from . import opening_transfer as transfer

FAMILY = "buddy-campaign-focused-record"
PRIOR = "f9a5e568204574419453d050070b37e0764877ef862386595d84850fdb34280b"
LIVE = ("build", "plan", "play", "A04", "card", "B03", "B04", "B09", "B10", "I01", "I02", "I03")
UNCHANGED = ("workspace", "T01", "T02", "T03", "T04")
PROFILE = "document_v1"


def focused(parent, control):
    if parent.presentation is not None:
        raise ValueError("Modified control")
    baseline = transfer._wire(old.c.prepare_decision(parent))
    if old.digest(baseline) != control:
        raise ValueError("Changed original menu")
    candidate = old.c.NativeRetrievalDecisionInputV2.model_validate({
        **parent.model_dump(by_alias=True),
        "presentation": {"focus_scope": PROFILE},
    })
    decision = old.c.prepare_decision(candidate)
    wire = transfer._wire(decision)
    if not parent.saved_origin:
        if wire != baseline:
            raise ValueError("Unfocused request changed")
        return None
    expected = json.loads(baseline)
    original = expected["questions"]["requested_work"]["criteria"]
    actual = json.loads(wire)["questions"]["requested_work"]["criteria"]
    for name in ("read_saved_work", "read_saved_work_and_source"):
        if original[name] == actual[name]:
            raise ValueError("Missing focus change")
        original[name] = actual[name]
    if wire != transfer._encode(expected):
        raise ValueError("Unexpected additional change")
    return candidate, decision, wire


def prepare(gate, recall, paired, temporal, prior):
    frozen, previous = old.prepare(gate, recall, paired, temporal)
    receipt = Path(gate.load(prior / "receipt.json")["path"])
    old.require(gate.digest(receipt) == PRIOR)
    record = gate.load(receipt)
    old.require(record["status"] == "completed" and record["family"] == old.FAMILY
                and record["frozen"]["rows"] == frozen["rows"])
    wires, jobs, skipped = {}, {}, []
    for key, (prior_parent, _, _) in zip(old.ORDER, previous, strict=True):
        parent = prior_parent.model_copy(update={"presentation": None})
        job = focused(parent, frozen["rows"][key]["control"])
        if job is None:
            skipped.append(key)
        else:
            jobs[key] = job
            wires[key] = old.digest(job[2])
    old.require(tuple(jobs) == LIVE and tuple(skipped) == UNCHANGED
                and len(set(wires.values())) == len(LIVE)
                and not set(wires.values()).intersection(
                    row[field] for row in frozen["rows"].values() for field in ("control", "candidate")
                ))
    return dict(archive=frozen, receipt=PRIOR, profile=PROFILE, wires=wires, order=list(jobs)), jobs


def main(mode, recall, paired, temporal, prior, manifest=None, out=None):
    gate = old.admission.policy()
    inputs = gate, recall, paired, temporal, prior
    frozen, jobs = prepare(*inputs)
    actual = dict(model=old.twm_wire.MODEL, scope="opening_only", focused=PROFILE)
    plan = dict(
        baseline="campaign-opening-original-menus",
        evidence_sha256=gate.digest(old.REFERENCE),
        mode="comparison",
        question="Can focused-work criteria distinguish historical research from a question limited to the current item?",
        prior_work="The original menus missed Prep and Play. Two held read_source variants gained both but failed the creative offer check. The mixed run also missed attribution. Restore the original read_source text.",
        decision="Diagnostic only. Any route miss holds the change. No transfer or promotion credit. T04 remains unresolved.",
        success="World discovery only for build, plan, play, A04, B04 and I03. Card alone for card. Discussion without optional lookup for B03, B09, I01 and I02. Proposal only on B10. No drafts or previews.",
        inherit=["model", "scope"],
        changes=dict(focused=dict(to=PROFILE, why="Change the two focused criteria only. Exclude identical wires.")),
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
        return dict(wires=len(jobs), unchanged=len(UNCHANGED), reconstructed=len(old.ORDER))

    with gate.experiment(FAMILY, manifest, old.REFERENCE, actual, frozen,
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
