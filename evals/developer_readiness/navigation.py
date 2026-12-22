"""Collect read-only Codex navigation trials under the shared research gate."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from typing import Any

from evals.developer_readiness.snapshot import git


ROOT = Path(__file__).resolve().parent
CASES = ROOT / "navigation-v1.json"
SCHEMA = ROOT / "navigation-answer-v1.json"
RUBRIC = ROOT / "navigation-review-v1.md"
EVIDENCE = ROOT / "baseline-inventory-v1.json"
FAMILY = "buddy-developer-navigation-v1"
TIMEOUT_SECONDS = 180
TASK_SCOPE = (
    "Use only tracked repository files from your working checkout. "
    "Keep the checkout read-only, use no external services, and cite relative paths "
    "and line numbers in your answer. Do not run application workflows for this task."
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def checkout_revision(path: Path) -> str:
    root = Path(os.fsdecode(git(path, "rev-parse", "--show-toplevel")).rstrip("\n"))
    if root.resolve() != path.resolve():
        raise ValueError("Use the root of an isolated Buddy checkout")
    index_entries = git(path, "ls-files", "-v", "-z").split(b"\0")
    if any(entry.startswith(b"S ") or entry[:1].islower() for entry in index_entries):
        raise ValueError("Use a full checkout without sparse or assume-unchanged paths")
    if git(path, "status", "--porcelain=v1", "--untracked-files=all", "--ignored=matching"):
        raise ValueError("Use a fresh checkout without changes, generated files or local data")
    return git(path, "rev-parse", "HEAD").decode("ascii").strip()


def summarize_events(path: Path) -> dict[str, Any]:
    """Summarize one fresh agent turn. The separate evaluator scores correctness."""
    answer = None
    usage = None
    command_count = 0
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            event = json.loads(line)
            if event["type"] == "item.completed":
                item = event["item"]
                if item["type"] == "agent_message":
                    answer = item["text"]
                elif item["type"] == "command_execution":
                    command_count += 1
            if event["type"] == "turn.completed":
                if usage is not None:
                    raise ValueError("Expected one fresh agent turn in a trial")
                usage = event["usage"]

    if answer is None or usage is None:
        raise ValueError("Agent event stream contains no completed turn and answer")
    result = json.loads(answer)
    if not isinstance(result, dict) or not result.get("answer") or not result.get("references"):
        raise ValueError("Agent answer is missing reference evidence")

    counters = {name: usage[name] for name in ("input_tokens", "cached_input_tokens", "output_tokens")}
    if any(type(value) is not int or value < 0 for value in counters.values()):
        raise ValueError("Invalid Codex token counts")
    return {"answer": result, "usage": counters, "commands_completed": command_count}


def run_case(
    command: list[str], case: dict[str, str], checkout: Path, output: Path,
) -> dict[str, Any]:
    events = output / f"{case['id']}.jsonl"
    errors = output / f"{case['id']}.stderr"
    started = time.monotonic()
    try:
        with events.open("xb") as stdout, errors.open("xb") as stderr:
            result = subprocess.run(
                [*command, f"{TASK_SCOPE}\n\n{case['prompt']}"],
                cwd=checkout,
                stdout=stdout,
                stderr=stderr,
                timeout=TIMEOUT_SECONDS,
                check=False,
            )
        if result.returncode:
            raise ValueError(f"Codex exited {result.returncode}; see {errors.name}")
        outcome = {"status": "completed", **summarize_events(events)}
    except subprocess.TimeoutExpired:
        outcome = {"status": "failed", "error": f"Codex exceeded {TIMEOUT_SECONDS} seconds"}
    except (KeyError, ValueError) as exc:
        outcome = {"status": "failed", "error": str(exc)}
    return {
        "case": case["id"],
        "elapsed_seconds": round(time.monotonic() - started, 3),
        **outcome,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, required=True)
    parser.add_argument("--plan", type=Path, help="Shared preflight plan")
    parser.add_argument("--model", required=True)
    parser.add_argument("--reasoning", choices=("low", "medium", "high", "xhigh"), required=True)
    parser.add_argument("--out", type=Path, help="New private receipt directory")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="Validate admission without running agents")
    mode.add_argument("--describe", action="store_true", help="Print the observed pins for registration")
    args = parser.parse_args()

    checkout = args.checkout.resolve()
    try:
        codex = shutil.which("codex")
        if codex is None:
            raise ValueError("Install the Codex CLI and put it on PATH")
        revision = checkout_revision(checkout)
        version = subprocess.check_output([codex, "--version"], text=True).strip()
        command = [
            codex, "--ask-for-approval", "never", "-c", f'model_reasoning_effort="{args.reasoning}"',
            "exec", "--sandbox", "read-only", "--ignore-user-config", "--ephemeral", "--json",
            "--model", args.model, "--output-schema", str(SCHEMA),
        ]
        frozen = {
            "tasks": sha256(CASES), "answer_schema": sha256(SCHEMA), "rubric": sha256(RUBRIC),
            "launcher": sha256(Path(__file__)), "git_inventory": sha256(ROOT / "snapshot.py"),
            "baseline": sha256(EVIDENCE),
        }
        actual = {
            "revision": revision, "requested_model": args.model,
            "requested_reasoning": args.reasoning, "codex": version,
        }
        observation = {"family": FAMILY, "actual": actual, "freeze": frozen}
        if args.describe:
            print(json.dumps(observation, indent=2))
            return
        if args.plan is None or args.out is None:
            raise ValueError("--plan and --out are required for admission and execution")
        output = args.out.resolve()
        if output.is_relative_to(checkout) or output.exists():
            raise ValueError("Receipt directory must be new and outside the trial checkout")
        gates = os.environ.get("DUNGEON_RESEARCH_ROOT")
        if not gates or not (Path(gates) / "Research/preflight/gate.py").is_file():
            raise ValueError("Set DUNGEON_RESEARCH_ROOT to the trusted OverMind research checkout")
        sys.path.insert(0, str(Path(gates).resolve()))
        from Research.preflight.gate import experiment

        cases = json.loads(CASES.read_text(encoding="utf-8"))["cases"]

        def construct() -> dict[str, int]:
            if checkout_revision(checkout) != revision:
                raise ValueError("Trial checkout changed before agent dispatch")
            return {
                "clean_exact_checkout": 1,
                "read_only_agent_configuration": int(command[command.index("--sandbox") + 1] == "read-only"),
            }

        with experiment(
            FAMILY, args.plan, EVIDENCE, actual, frozen, check=args.check, construct=construct,
        ) as gate_receipt:
            if args.check:
                print(json.dumps({"status": "admitted-check-only", **observation}, indent=2))
                return
            output.mkdir(parents=True, mode=0o700)
            metadata = {
                **observation,
                "gate_receipt": str(gate_receipt), "timeout_seconds": TIMEOUT_SECONDS,
                "case_order": [case["id"] for case in cases],
            }
            (output / "run.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
            with (output / "results.jsonl").open("x", encoding="utf-8") as results:
                for case in cases:
                    if checkout_revision(checkout) != revision:
                        raise ValueError("Trial checkout changed during the run")
                    outcome = run_case(command, case, checkout, output)
                    results.write(json.dumps(outcome) + "\n")
                    results.flush()
            if checkout_revision(checkout) != revision:
                raise ValueError("Trial checkout changed during the run")

    except (KeyError, OSError, ValueError, subprocess.SubprocessError) as exc:
        parser.exit(1, f"Developer navigation trial failed: {exc}\n")


if __name__ == "__main__":
    main()
