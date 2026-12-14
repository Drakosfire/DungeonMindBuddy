"""Full-dialogue Jev routing probe. No action execution or authoring capability."""

import argparse
import asyncio
from collections import Counter, defaultdict
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from random import Random
from statistics import median
from time import monotonic

from application_state.agent_conversation.build_intentional_response import (
    semantic_routing_state,
)
from application_state.agent_conversation.dialogue_projection import project_dialogue
from evals.right_action_intent.run import configure_jev
from evals.utterance_intent.proof import sdk_request, selection

ROOT = Path(__file__).resolve().parents[2]
MODEL = "jev-1.14.0"
CHOICES = {
    "resolve_from_conversation": "Prior messages identify the referent and the intended next step. "
    "A reasoning model can interpret the follow-up from those messages.",
    "ask_user": "A material choice is missing, or two or more plausible referents imply different next steps.",
    "acknowledge": "The user confirms an answer or declines optional work. No further task is pending.",
}
QUESTION = (
    "How should Buddy handle the final user message given the complete conversation?"
)


def fixtures():
    manifest = json.loads(
        Path(__file__).with_name("hill-climb-selection.json").read_bytes()
    )
    groups = {}
    for name, digest in manifest["shared_54_pins"].items():
        raw = (ROOT / name).read_bytes()
        if sha256(raw).hexdigest() != digest:
            raise ValueError(f"Changed fixture: {name}")
        groups[Path(name).stem] = json.loads(raw)["cases"]
    cases, keys = {}, {}
    for group, size in (("draft", 18), ("expanded", 36)):
        rows = groups[group + "-cases"]
        gold = groups[group + "-evaluator-key"]
        if len(rows) != size or len(gold) != size:
            raise ValueError("Incomplete follow-up cohort")
        cases.update({r["id"]: r["messages"] for r in rows})
        keys.update({r["id"]: r["decision"] for r in gold})
    if (
        len(cases) != 54
        or cases.keys() != keys.keys()
        or not set(keys.values()) <= CHOICES.keys()
    ):
        raise ValueError("Invalid case and key pairing")
    return cases, keys


def state_for(messages):
    # Three excerpts start halfway through an exchange. Retain the opening
    # assistant message without synthesizing a user turn for it.
    start = int(messages[0]["role"] == "assistant")
    pairs = messages[start:-1]
    history = [
        {"user": user["text"], "assistant": assistant["text"]}
        for user, assistant in zip(pairs[::2], pairs[1::2], strict=True)
    ]
    state = semantic_routing_state(
        messages[-1]["text"],
        {
            "current_page": {"title": "Current Build page"},
            "history": project_dialogue(history),
            "page_target": None,
            "working_draft": None,
            "allowed_operations": ["answer_from_sources", "propose_build_insertion"],
        },
        None,
    )
    projected = state["interaction"]["history"]
    if start:
        projected.insert(0, {"assistant": messages[0]["text"]})
    restored = [
        {"role": role, "text": row[role]}
        for row in projected
        for role in ("user", "assistant")
        if role in row
    ]
    restored.append({"role": "user", "text": state["user_question"]})
    if restored != messages:
        raise ValueError("Follow-up dialogue lost, changed or reordered")
    return state


def ballot(messages):
    return {
        "model": MODEL,
        "state": state_for(messages),
        "questions": {
            "route": {
                "type": "choice",
                "instructions": QUESTION,
                "criteria": CHOICES,
            },
        },
    }


async def capture(messages, path, *, transport=None, api_key=None):
    from generationengine import GenerationClient
    from generationengine.decision_dispatch import DecisionDispatchGate
    from generationengine.providers.typesafe_decision import TypeSafeDecisionProvider

    packet = ballot(messages)

    async def authorize(request):
        body = json.loads(request.body)
        if body != packet or list(body["questions"]["route"]["criteria"]) != list(
            CHOICES
        ):
            raise ValueError("Unexpected provider projection")
        with path.open("xb") as handle:
            handle.write(request.body)
        return True

    async def record(event):
        with path.with_suffix(".events").open("a") as handle:
            handle.write(event.outcome + "\n")
        return True

    client = GenerationClient(
        decision_providers={
            "typesafe": TypeSafeDecisionProvider(
                dispatch_gate=DecisionDispatchGate(authorize, record),
                transport=transport,
                api_key=api_key,
            )
        }
    )
    started = monotonic()
    try:
        response = (await client.decide(sdk_request(deepcopy(packet)))).model_dump(
            mode="json"
        )
    except Exception as exc:
        return {"choice": "error", "error": type(exc).__name__}
    finally:
        await client.aclose()
    if not path.is_file() or response["observation"]["response_model"] != MODEL:
        raise ValueError("Missing wire or unexpected provider model")
    try:
        choice = selection(response, "route")
    except (KeyError, TypeError, ValueError):
        choice = "invalid"
    return {
        "choice": choice,
        "elapsed_ms": round(1000 * (monotonic() - started), 2),
        "response": response,
        "wire_sha256": sha256(path.read_bytes()).hexdigest(),
    }


def grade(cases, keys, rows):
    def score(ids):
        return [sum(rows.get(i, {}).get("choice") == keys[i] for i in ids), len(ids)]

    endings = defaultdict(list)
    counts = Counter()
    lengths = [len(m) for m in cases.values()]
    for i, messages in cases.items():
        endings[messages[-1]["text"]].append(i)
        counts[keys[i], rows.get(i, {}).get("choice", "missing")] += 1
    contrasts = [ids for ids in endings.values() if len({keys[i] for i in ids}) > 1]
    return {
        "all": score(cases),
        "draft": score([i for i in cases if i.startswith("SF-")]),
        "expanded": score([i for i in cases if i.startswith("SFX-")]),
        "recall": {k: score([i for i in cases if keys[i] == k]) for k in CHOICES},
        "confusion": {
            k: dict((b, n) for (a, b), n in counts.items() if k == a) for k in CHOICES
        },
        "contrasts": [
            sum(score(ids)[0] == len(ids) for ids in contrasts),
            len(contrasts),
        ],
        "literal": {k: score(endings[k]) for k in ("Yes", "No", "?")},
        "length": {
            n: score([i for i in cases if len(cases[i]) == n])
            for n in {min(lengths), max(lengths)}
        },
        "misses": [i for i in cases if rows.get(i, {}).get("choice") != keys[i]],
    }


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--credential-file", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=5963)
    args = parser.parse_args()
    cases, keys = fixtures()
    order = list(cases)
    Random(args.seed).shuffle(order)
    configure_jev(args.credential_file)
    args.output.mkdir(mode=0o700)
    slots = asyncio.Semaphore(4)

    async def run(i):
        async with slots:
            row = await capture(cases[i], args.output / f"{i}.json")
            (args.output / f"{i}.result").write_text(json.dumps(row))
            return row

    smoke = await capture(cases[order[0]], args.output / "smoke.json")
    (args.output / "smoke.result").write_text(json.dumps(smoke))
    if smoke["choice"] not in CHOICES:
        raise SystemExit("Failed preflight, no cohort dispatch")
    rows = dict(zip(order, await asyncio.gather(*(run(i) for i in order)), strict=True))
    report = grade(cases, keys, rows)
    times = [r["elapsed_ms"] for r in rows.values() if "elapsed_ms" in r]
    report.update(
        seed=args.seed,
        order=order,
        model=MODEL,
        median_ms=median(times) if times else None,
    )
    (args.output / "report.json").write_text(json.dumps(report, indent=2))
    print(report["all"])
    if any("error" in r for r in rows.values()):
        raise SystemExit("Incomplete provider cohort")


if __name__ == "__main__":
    asyncio.run(main())
