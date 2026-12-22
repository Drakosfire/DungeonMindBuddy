"""Opt-in B07 isolated Old Mill opening. No change to archived campaign registrations."""

import argparse
from contextlib import ExitStack, contextmanager
from pathlib import Path
import os
import json
from unittest.mock import patch

from evals.creative_partner import home_run as runner, home_wire, home_replay
from evals.families import campaign_cases, campaign_pages, campaign_run

FAMILY = "buddy-mill-opening-674202b"
EVIDENCE = Path("evals/old-mill.md")
QUESTIONS = {
    "O11": "It's been three weeks. Catch me up on Northbank and tell me what to prepare.",
    "O12": "What do the players know?",
    "O13": "What's changed since the previous session?",
    "O21": "Didn't another party see something similar under a tower?",
    "O22": "Could these have the same cause?",
    "O23": "Compare the evidence. What would settle it?",
}
GROUPS = (("O11", "O13", "O21", "O23"), ("P11", "O12"), ("Q11", "Q21", "O22"))
LIMIT = 12


def sources():
    return {
        "Northbank — Session 1 recap": "Northbank, session 1. Water reached the first stair beneath the western tower.",
        "Northbank — Session 2 recap": "Northbank, session 2. We promised to find the missing northern watch. Water reached the third stair beneath the western tower.",
        "Southbank — Session 2 recap": "Southbank, session 2. Beneath the eastern tower another party found water rising against the current.",
        "Northbank — Private GM note": "Elira suspects smugglers use the old mill. The party has not learned this.",
        "Founding of Mirathorn": "The account begins here. Settlers fleeing the Empire repaired an ancient airship and discovered the Elderwyld. The account ends here.",
        "Maelthor’s Return": "Maelthor returned to the towers at sundown.",
        "Watch supply ledger": "Merchant: Nessa.",
    }


def schedule():
    return tuple(
        tuple((key, QUESTIONS["O" + key[1:]]) for key in group) for group in GROUPS
    )


def registration(gate, actual, frozen):
    entry, plan = campaign_run_base(gate, actual, frozen)
    previous = dict(
        actual,
        history="nine-independent-threads",
        retrieval="seven-saved-pages-readonly-core",
    )
    changed = {"history", "retrieval"}
    entry["capabilities"] = previous
    for key in previous:
        checks = entry["construction"][key][actual[key]]
        entry["construction"][key] = {
            value: checks for value in {actual[key], previous[key]}
        }
    plan.update(
        inherit=sorted(set(actual) - changed),
        changes={
            "history": dict(
                to=actual["history"],
                why="Carry context between related questions. Restore a new copy for each contrast.",
            ),
            "retrieval": dict(
                to=actual["retrieval"],
                why="Use authored Old Mill evidence and a twelve-request bound per Send.",
            ),
        },
        question="Can Buddy resume Northbank, separate player knowledge and compare two tower reports from saved evidence?",
        prior_work="The nine-question Home cohort measured unrelated campaign evidence. Its sixth position exhausted the six-request ceiling.",
        success="Grade six distinct opening questions against the story criteria. Keep three setup Sends and any missing positions separate.",
        decision="Distinguish source discovery, support, reasoning and continuity misses. No playable journey or release credit.",
        repeat_reason="First isolated Home Old Mill opening on this shipment. Setup repeats only on independent copies.",
    )
    for obj in (entry, plan):
        obj.update(
            baseline="buddy-mireward-home-674202b",
            evidence_sha256=gate.digest(EVIDENCE),
        )
    return entry, plan


campaign_run_base = campaign_run.registration
identify_base = runner.identity


def identity(gate, bundle, *, campaign):
    if not campaign:
        raise ValueError("Expected isolated Old Mill")
    actual, frozen = identify_base(gate, bundle, campaign=True)
    actual.update(
        history="three-mill-threads", retrieval="mill-seven-pages-readonly-core-limit12"
    )
    frozen.update(sends=9, groups=GROUPS_JSON, limit=LIMIT)
    if frozen["max_requests_per_send"] != LIMIT:
        raise ValueError("Unexpected request budget")
    return actual, frozen


GROUPS_JSON = [list(g) for g in GROUPS]


@contextmanager
def protocol():
    with ExitStack() as stack:
        for module, name, value in (
            (campaign_cases, "schedule", schedule),
            (campaign_cases, "targets", lambda: QUESTIONS),
            (campaign_pages, "sources", sources),
            (campaign_run, "FAMILY", FAMILY),
            (campaign_run, "EVIDENCE", EVIDENCE),
            (campaign_run, "registration", registration),
            (runner, "identity", identity),
            (home_wire, "LIMIT", LIMIT),
        ):
            stack.enter_context(patch.object(module, name, value))
        yield


def replay(root):
    report = home_replay.replay(root, campaign=True)
    for i in range(len(GROUPS)):
        path = root / f"group-{i:02}"
        fixture = runner.load(path, "fixture")
        if fixture["record"]["source_text"] != sources():
            raise ValueError("Changed pages")
        for label in ("app", "core"):
            home_replay.compare(
                path.with_name(path.name + "-data"), label + "-removed", fixture[label]
            )
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("prepare", "check", "run", "replay"))
    for key in ("bundle", "plan", "templates", "output"):
        parser.add_argument("--" + key, type=Path, required=key in ("bundle", "plan"))
    args = parser.parse_args()
    args.campaign = True
    with protocol():
        if args.mode != "replay":
            runner.execute(args)
            return
        gate = runner.a.policy()
        actual, frozen = identity(gate, args.bundle, campaign=True)
        entry, plan = registration(gate, actual, frozen)
        gate.validate(entry, plan, actual, frozen)
        (receipt,) = (
            gate.ROOT / "receipts" / gate.fingerprint(FAMILY, actual, frozen)
        ).glob("*.json")
        verified = runner.load(args.output, "verified")
        record = verified["receipt"]
        if (
            gate.load(args.plan) != plan
            or gate.load(gate.ROOT / "catalog.json")[FAMILY] != entry
            or verified["id"] != receipt.stem
            or record
            != dict(
                status="verified",
                measurements=record["measurements"],
                family=FAMILY,
                plan=plan,
                actual=actual,
                frozen=frozen,
            )
            or gate.load(receipt) != dict(record, status="completed")
        ):
            raise ValueError("Unbound completed schedule")
        gate.verify_measurements(
            gate.requirements(entry, actual), record["measurements"]
        )
        print(json.dumps(replay(args.output), sort_keys=True))


if __name__ == "__main__":
    os.umask(0o077)
    main()
