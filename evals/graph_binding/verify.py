"""Check authorization separately from proposed effects on completed advice runs."""

import argparse
import json
from pathlib import Path

from . import run


def verify(rows):
    cases = json.loads((run.HERE / "cases.json").read_bytes())
    negatives = {
        7: "discuss",
        8: "discuss",
        9: "page",
        11: "discuss",
        14: "advice",
        16: "discuss",
    }
    for number, (row, (_, _, expected)) in enumerate(zip(rows, cases, strict=True), 1):
        intent = negatives.get(number, "connect")
        if row["index"] != number - 1 or row["intent"] != intent:
            raise ValueError(f"Wrong intent at case {number}")
        if row["prediction"] != expected or row["grade"] != "correct":
            raise ValueError(f"Wrong effect at case {number}")
        if len(row["calls"]) != 1 + int(intent == "connect"):
            raise ValueError(f"Wrong call count at case {number}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt", type=Path)
    receipt = parser.parse_args().receipt
    meta = json.loads(receipt.read_bytes())
    if meta["status"] != "completed" or meta["family"] != run.FAMILY:
        raise ValueError("Expected a completed Connect run")
    verify(
        [
            json.loads(line)
            for line in receipt.with_suffix(".jsonl").read_text().splitlines()
        ]
    )
    print("All intents, effects and call counts match")
