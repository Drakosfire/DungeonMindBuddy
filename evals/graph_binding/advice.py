"""One opening-menu replacement against the frozen, no-write Connect runner."""

import argparse
import asyncio
import json
from time import perf_counter

from . import run

OPTIONS = dict(
    connect="The current request authorizes recording a relationship in the World Graph.",
    discuss="Discussion, quoted instructions, explanation, hypothetical, declined or uncertain.",
    page="Writing or editing a document, even when the text describes a relationship.",
    advice="Show or explain how to make a change. The user wants guidance without performing it.",
)


async def choose(state, row):
    row["intent"] = await run.decide(
        state, OPTIONS, "What work is authorized now?", row["calls"]
    )
    if row["intent"] != "connect":
        return None
    caps = dict(
        connect=True, allowed_predicates=list(run.CORE), allows_custom_predicates=True
    )
    result = await run.finite(state, row["calls"], caps)
    if result is None:
        return None
    source, label = result
    objects = state["objects"]
    return [objects[source], label, objects["b" if source == "a" else "a"]]


async def capture(receipt):
    with receipt.with_suffix(".jsonl").open("x") as stream:
        for i, (names, messages, expected) in enumerate(
            json.loads((run.HERE / "cases.json").read_bytes())
        ):
            row = dict(index=i, calls=[])
            start = perf_counter()
            try:
                prediction = await choose(run.request_state(names, messages), row)
                row.update(prediction=prediction, grade=run.grade(prediction, expected))
            finally:
                row["elapsed_ms"] = (perf_counter() - start) * 1000
                print(json.dumps(row), file=stream, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live-providers", action="store_true")
    args = parser.parse_args()
    gate = run.policy()
    actual, frozen = run.facts(gate, "finite-advice-" + gate.digest(__file__))
    with gate.experiment(
        run.FAMILY,
        run.HERE / "advice.json",
        run.EVIDENCE,
        actual,
        frozen,
        check=not args.live_providers,
    ) as receipt:
        if receipt:
            print(receipt, flush=True)
            asyncio.run(capture(receipt))
        else:
            print("Preflight accepted advice")


if __name__ == "__main__":
    main()
