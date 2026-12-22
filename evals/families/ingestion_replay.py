"""Read only the original B08 completed receipt. Never enter a new experiment."""

import json
from pathlib import Path
import sys

import evals.families

if __name__ == "__main__":
    evals.families.__path__ = [str(Path(__file__).resolve().parent)]
from evals.families import ingestion_run as run  # noqa: E402

RECEIPT = "7494cf42861098d004249451"
INVENTORY = "1dd2ca6e1377403323f9b3935b3cd961c19249b70997af79f65e1f06e60220b1"
SCORE = "26e56d7e70fdb4aa8585120ec0d0d3f5bdee99d83a0a1152a31095249e0db00e"


def verify_files(gate, out):
    path = out / "inventory.json"
    observed = {
        str(p.relative_to(out)): gate.digest(p)
        for p in out.rglob("*")
        if p.is_file() and p != path
    }
    run.control.verify_inventory(gate, path, INVENTORY, observed)
    run.require(
        gate.digest(out / "score.json") == SCORE
        and gate.load(out / "receipt.json") == RECEIPT,
        "B08 receipt or score mismatch",
    )


def verify(folder):
    gate = run.srd_research.policy()
    actual, frozen, entry, plan = run.registration(gate)
    run.require(
        gate.load(gate.ROOT / "catalog.json")[run.FAMILY] == entry
        and gate.load(folder / "entry.json") == entry
        and gate.load(folder / "plan.json") == plan,
        "B08 frozen registration",
    )
    gate.validate(entry, plan, actual, frozen)
    history = gate.ROOT / "receipts" / gate.fingerprint(run.FAMILY, actual, frozen)
    (receipt,) = history.glob("*.json")
    run.require(
        receipt.stem == RECEIPT
        and gate.load(receipt)
        == dict(
            family=run.FAMILY,
            plan=plan,
            actual=actual,
            frozen=frozen,
            measurements=run.COUNTS,
            status="completed",
        ),
        "B08 completed receipt",
    )
    gate.verify_measurements(gate.requirements(entry, actual), run.COUNTS)
    out = folder / "observed"
    verify_files(gate, out)
    scores = [run.read_page(row, out) for row in run.pages.inputs()]
    ids = [c["response_id"] for s in scores for c in s["calls"]]
    run.require(
        len(ids) == len(set(ids)) and scores == gate.load(out / "score.json"),
        "B08 replay drift",
    )
    return dict(
        receipt=RECEIPT,
        score=SCORE,
        calls=len(ids),
        states=[s["state"] for s in scores],
    )


if __name__ == "__main__":
    print(json.dumps(verify(Path(sys.argv[1]))))
