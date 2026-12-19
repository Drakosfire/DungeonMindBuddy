"""Admission for the isolated Adventure conversation. No production imports this."""

import argparse
import json
import subprocess
from pathlib import Path

from evals.srd_research import policy
from .score import messages

ROOT = Path(__file__).resolve().parents[2]
FAMILY = "buddy-think-with-me"
EVIDENCE = ROOT / "evals/right-action-baseline.md"
FILES = (
    "evals/think_with_me/turns.tsv",
    "evals/think_with_me/fixture.py",
    "evals/think_with_me/native.py",
    "evals/think_with_me/assessment.md",
    "evals/think_with_me/blind.py",
    "evals/think_with_me/score.py",
    "evals/think_with_me/scorecard.py",
    "evals/buddy_benchmark/action_assessment.py",
    "MODEL_POLICY.json",
    "pyproject.toml",
    "uv.lock",
)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def schedule():
    """Each outer tuple owns an independent clone and thread."""
    prompts = messages()
    pairs = tuple(((key, prompts[key]),) for key in prompts if key.startswith("B"))
    arc = tuple((key, prompts[key]) for key in prompts if key.startswith("A"))
    return (*pairs, arc)


def inspect(gate):
    from apps.live_control_server.services.plan_jev_dispatch import request_budget

    if git(
        "status", "--porcelain", "--untracked-files=all", "--", "apps", "src", *FILES
    ):
        raise ValueError("Dirty runtime or evaluation inputs")
    budget = dict(request_budget())
    roles = budget.pop("providerRoles")
    frozen = dict(
        files={key: gate.digest(ROOT / key) for key in FILES},
        provider_policy=budget,
        roles=roles,
    )
    actual = dict(
        apps=git("rev-parse", "HEAD:apps"),
        src=git("rev-parse", "HEAD:src"),
        controller=roles["controller"]["model"],
        writer=roles["writer"]["model"],
        retrieval="native-gm-readonly",
        surface="adventure-saved-card",
        history="fresh-pairs-continuous-arc",
    )
    return actual, frozen


def initial_plan(gate):
    actual, frozen = inspect(gate)
    return dict(
        baseline="think-with-me-initial-v1",
        evidence_sha256=gate.digest(EVIDENCE),
        mode="reproduction",
        inherit=sorted(actual),
        changes={},
        freeze=frozen,
        question="Where does the GM first lose a useful creative next step, control or continuity?",
        prior_work="RA-BUILD-PLAN-LOCAL-1 tests four distinct tasks. Living house recorded premature authoring. Meat Mind recorded repeat retrieval. Neither incident scores the adapted prompts.",
        decision="Inspect the first broken boundary before choosing one roadmap experiment. Test transfer first if all pass.",
        success="Ten unassisted arc passes including reload, five intact contrast pairs, zero hard failures. Unknown evidence blocks advancement.",
        repeat_reason="No matched twenty-turn development run exists for the registered initial control.",
    )


def require_fresh_reason(gate, plan, actual, frozen):
    history = gate.ROOT / "receipts" / gate.fingerprint(FAMILY, actual, frozen)
    reason = gate.load(plan).get("repeat_reason", "").strip()
    for path in history.glob("*.json"):
        previous = gate.load(path)
        if previous["status"] in {"verified", "completed", "failed"} and (
            reason == previous["plan"].get("repeat_reason", "").strip()
            or reason == initial_plan(gate)["repeat_reason"]
        ):
            raise ValueError("Review the previous run and supply a new repeat_reason")


def check(plan):
    gate = policy()
    actual, frozen = inspect(gate)
    with gate.experiment(FAMILY, plan, EVIDENCE, actual, frozen, check=True):
        pass
    require_fresh_reason(gate, plan, actual, frozen)
    gate.requirements(gate.load(gate.ROOT / "catalog.json")[FAMILY], actual)


def execute(plan, worker):
    """Only the constructed worker may consume the ordered prompts."""
    gate = policy()
    actual, frozen = inspect(gate)
    turns = schedule()
    revision = git("rev-parse", "HEAD")
    plan_hash = gate.digest(plan)

    def stable():
        if (
            git("rev-parse", "HEAD") != revision
            or inspect(gate) != (actual, frozen)
            or gate.digest(plan) != plan_hash
            or schedule() != turns
            or gate.digest(EVIDENCE) != gate.load(plan)["evidence_sha256"]
        ):
            raise ValueError("Admission inputs changed")

    def construct():
        stable()
        require_fresh_reason(gate, plan, actual, frozen)
        measured = worker.construct()
        stable()
        return dict(
            measured,
            ordered_schedule=int([len(group) for group in turns] == [1] * 10 + [10]),
        )

    with gate.experiment(
        FAMILY, plan, EVIDENCE, actual, frozen, construct=construct
    ) as receipt:
        verified = gate.load(receipt)
        if (
            verified["status"] != "verified"
            or verified["family"] != FAMILY
            or verified["plan"] != gate.load(plan)
            or verified["actual"] != actual
            or verified["frozen"] != frozen
        ):
            raise ValueError("Missing bound verified receipt")
        stable()
        return worker.run(receipt, turns)


def main():
    parser = argparse.ArgumentParser(
        description="Check admission without constructing or running Buddy"
    )
    parser.add_argument("plan", type=Path)
    parser.add_argument(
        "--initial",
        action="store_true",
        help="Write a new initial control plan before checking",
    )
    args = parser.parse_args()
    if args.initial:
        record = initial_plan(policy())
        with args.plan.open("x", encoding="utf8") as stream:
            json.dump(record, stream, indent=2)
    check(args.plan)
    print("Plan validated only. No construction receipt or provider calls.")


if __name__ == "__main__":
    main()
