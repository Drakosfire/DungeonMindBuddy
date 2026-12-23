"""Isolated World opening diagnostic on previously verified attribution histories."""

import asyncio
from copy import deepcopy
import json
from pathlib import Path
import sys

from . import opening_decision as old
from . import opening_transfer as transfer
from .session_continuity import inspect_group

FAMILY = "buddy-campaign-cited-dialogue"
PROFILE = "source_type"
REFERENCE = Path(__file__).with_name("campaign-ground-advice.md")
RUNS = ("recall-main", "options-main", "ground-advice")
LABEL = "Session note cited in this reply. The original note is not included in this conversation excerpt."


def variant(parent, original, position):
    old.require(
        parent.presentation is None
        and parent.history_format == "completed_pairs"
        and parent.source_scope == "optional_v1"
    )
    decision = old.c.prepare_decision(parent)
    wire = transfer._wire(decision)
    old.require(old.digest(wire) == original)
    expected = json.loads(wire)
    state = deepcopy(decision.state)
    pairs = state["completed_exchanges"]
    old.require(
        type(position) is int
        and 0 <= position < len(pairs)
        and set(pairs[position]) == {"earlier_request", "earlier_reply"}
    )
    pairs[position]["cited_source"] = LABEL
    updated = decision.model_copy(update={"state": state})
    candidate = transfer._wire(updated)
    restored = json.loads(candidate)
    old.require(
        restored["state"]["completed_exchanges"][position].pop("cited_source") == LABEL
        and transfer._encode(restored) == wire
        and restored == expected
    )
    return parent, updated, candidate


def prepare(gate, root):
    old.require(
        not old.admission.git(
            "status",
            "--porcelain",
            "--untracked-files=all",
            "--",
            "src",
            "apps",
            "evals",
            "uv.lock",
        )
    )
    files = {
        k: old.admission.git("rev-parse", "HEAD:" + k)
        for k in ("apps", "src", "evals", "uv.lock")
    }
    packages = {}
    for module in (old.generationengine, old.typesafe_sdk, old.httpx2):
        folder = Path(module.__file__).parent
        packages[module.__name__] = old.digest(
            json.dumps(
                {
                    str(f.relative_to(folder)): gate.digest(f)
                    for f in folder.rglob("*.py")
                },
                sort_keys=True,
            ).encode()
        )
    rows, jobs, unique, origins = {}, {}, {}, set()
    for run in RUNS:
        directory = root / run / "run/group-22"
        evidence = inspect_group(directory)
        old.require(
            evidence["T01"]["cited"] == 1
            and all(evidence[k]["cited"] == 0 for k in ("T02", "T03", "T04"))
        )
        source = directory / "T01"
        opened = gate.load(source / "session-sources.json")
        old.require(
            len({v["data"]["read_id"] for v in opened.values()}) == 1
            and all(v["data"]["source"] == "scene_note" for v in opened.values())
        )
        first = gate.load(source / "history-after.json")["turns"][-1]
        for key in ("T02", "T03", "T04"):
            path = directory / key
            parent, row = old.rebuild(key, path, gate)
            old.require(
                parent.dialogue[0].content == first["user_text"]
                and parent.dialogue[1].content == first["assistant_text"]
            )
            origins.add(row["original"])
            job = variant(parent, row["original"], 0)
            digest = old.digest(job[2])
            name = f"{run}-{key}"
            representative = unique.setdefault(digest, name)
            old.require(representative.endswith(key))
            jobs.setdefault(representative, job)
            rows[name] = dict(
                row,
                candidate=digest,
                representative=representative,
                prior=[
                    gate.digest(source / (file + ".json"))
                    for file in ("history-after", "session-ledger", "session-sources")
                ],
            )
    old.require(
        len(jobs) == len(unique) == len(origins) == 8 and origins.isdisjoint(unique)
    )
    return dict(
        files=files,
        packages=packages,
        rows=rows,
        order=list(jobs),
        wires={k: old.digest(job[2]) for k, job in jobs.items()},
    ), jobs


def main(mode, root, manifest=None, out=None):
    gate = old.admission.policy()
    inputs = gate, root
    frozen, jobs = prepare(*inputs)
    actual = dict(model=old.twm_wire.MODEL, scope="opening_only", attribution=PROFILE)
    plan = dict(
        baseline="verified-original-attribution-menus",
        evidence_sha256=gate.digest(REFERENCE),
        mode="comparison",
        question="Does marking a cited earlier reply recover the independent record request without activating research for creative or correction turns?",
        prior_work="All three original T04 openings missed discovery. The held evidence-question change also missed T04. Compare only with each archived original, preserving its other settings.",
        decision="Any miss holds the change. Historical diagnostic only. No qualification, promotion or writer credit.",
        success="T04 World discovery only. T02 and T03 discussion without an optional offer. No draft, focused read, preview or action. Count distinct inputs only.",
        inherit=["model", "scope"],
        changes=dict(
            attribution=dict(
                to=PROFILE,
                why="Add the verified source type and absence of the original passage only to the cited earlier reply.",
            )
        ),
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
        return dict(
            wires=len(jobs), retained=len(frozen["rows"]), reconstructed=len(jobs)
        )

    with gate.experiment(
        FAMILY, manifest, REFERENCE, actual, frozen, check=not live, construct=construct
    ) as receipt:
        if not live:
            metrics = construct()
            record = gate.load(gate.ROOT / "catalog.json")[FAMILY]
            gate.verify_measurements(gate.requirements(record, actual), metrics)
            print(metrics)
            return
        record = gate.load(receipt)
        old.require(
            record["status"] == "verified"
            and record["family"] == FAMILY
            and record["actual"] == actual
            and record["plan"] == plan
            and record["frozen"] == frozen
        )
        old.require(
            all(
                p == receipt or gate.load(p)["status"] == "blocked"
                for p in receipt.parent.glob("*.json")
            )
        )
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
