"""Paired local development capture for #7808. Never a hosted sign-in proof."""

import argparse
from contextlib import ExitStack
import fcntl
import json
import os
from pathlib import Path
import socket
import subprocess
from tempfile import TemporaryDirectory

from . import admission as a
from .score import binding
from .worker import Worker
from evals.buddy_benchmark.browser_capture import verified_bundle

FAMILY = "buddy-think-c3-entry"
BASE = "2524419e91daa3a77af5ac57a575c497f894e609"
CANDIDATE = "8db1ba63fb55f52acfb0719a1cabcbacfac806eb"
ORIGINAL = "87d52881b2a41ced6561208dd66eeb0b85dbbf9c"
EVIDENCE = a.ROOT / "evals/think_with_me/results-2026-12-19.md"
ARMS = {"control": BASE, "candidate": CANDIDATE}
FILES = (
    "admission.py",
    "worker.py",
    "paired.py",
    "mount.py",
    "page.cjs",
    "effects.cjs",
    "journal.py",
    "turns.py",
    "world.cjs",
    "c3.py",
    "c3_capture.py",
    "c3.cjs",
)


def inspect(gate, arm):
    actual, frozen = a.inspect(gate)
    # Only the common evaluation patch may differ from the reviewed product.
    base = ARMS[arm]
    if a.git("status", "--porcelain", "--untracked-files=all") or a.git(
        "diff",
        "--name-only",
        base,
        "HEAD",
        "--",
        ".",
        ":!evals/think_with_me",
        ":!tests/test_twm_c3.py",
        ":!ci/test-classification.json",
    ):
        raise ValueError("Not the clean pinned product")
    for name in ("turns.tsv", "score.py", "fixture.py", "native.py"):
        path = "evals/think_with_me/" + name
        if a.git("rev-parse", ORIGINAL + ":" + path) != a.git(
            "rev-parse", "HEAD:" + path
        ):
            raise ValueError("Historical input changed: " + name)
    for name in FILES:
        path = "evals/think_with_me/" + name
        frozen["files"][path] = gate.digest(a.ROOT / path)
    frozen["adapter"] = a.git("rev-parse", "HEAD:evals/think_with_me")
    frozen["harness"] = a.git("rev-parse", "HEAD:evals/buddy_benchmark")
    frozen["arms"] = ARMS
    for path in ("ci/test-classification.json", "tests/test_twm_c3.py"):
        frozen["files"][path] = gate.digest(a.ROOT / path)
    frozen["original_assessment"] = a.git(
        "rev-parse", ORIGINAL + ":evals/think_with_me/assessment.md"
    )
    return actual, frozen


def plan_for(gate, arm):
    actual, frozen = inspect(gate, arm)
    candidate = arm == "candidate"
    return dict(
        baseline="c3-entry-2524419-v1",
        evidence_sha256=gate.digest(EVIDENCE),
        mode="comparison" if candidate else "reproduction",
        freeze=frozen,
        inherit=sorted(set(actual) - ({"apps"} if candidate else set())),
        changes={
            "apps": dict(to=actual["apps"], why="Ordinary shared World entry in #8115")
        }
        if candidate
        else {},
        question="Where does the ordinary entry first lose the GM's next step, authority or continuity?",
        prior_work="Historical baseline and rejected E1 had unsolicited proposals. Local C3 smokes did not compare these twenty turns.",
        decision="Retain both arms and assess first failure, effects, calls and timing. No automatic promotion.",
        success="Ten unassisted arc passes including reload, five intact pairs, no hard failures or unknown evidence.",
        repeat_reason="One coordinated #7808 unsealed paired comparison at the two exact product revisions.",
    )


def matched(spec):
    # Paths and App clone names are machine-specific. Match actual pinned evidence.
    return binding(
        [
            spec["record"],
            spec["receipts"],
            [spec[k]["inventory"]["sha256"] for k in ("app", "core")],
            {k: v["sha256"] for k, v in spec["runtime"]["dependencies"].items()},
            [spec["pins"][k] for k in ("node", "chromium", "scheduler")],
        ]
    )


def verify_entry(arm, spec, base, *, both_world=False):
    ui = a.ROOT / "apps/live-control-ui"
    node = os.environ["DMB_BENCHMARK_NODE"]
    with (
        open(f"/tmp/dungeonmind-frontend-verification-{os.getuid()}.lock", "a") as lock,
        TemporaryDirectory() as tmp,
    ):
        fcntl.flock(lock, fcntl.LOCK_EX)
        if both_world or arm == "candidate":
            result = subprocess.run(
                [node, "tests/buildConversationHost.mjs"],
                cwd=ui,
                env=dict(os.environ, TMPDIR=tmp),
                check=True,
                text=True,
                stdout=subprocess.PIPE,
            )
            bundle = Path(result.stdout.splitlines()[-1]).resolve()
            if not bundle.is_relative_to(tmp):
                raise ValueError("Unexpected build output")
        else:
            bundle = Path(tmp) / "control"
            subprocess.run(
                [
                    node,
                    "node_modules/vite/bin/vite.js",
                    "build",
                    "--logLevel",
                    "error",
                    "--outDir",
                    str(bundle),
                ],
                cwd=ui,
                check=True,
            )
        verified_bundle(dict(spec, bundle=str(bundle)), base)


class LocalPair(Worker):
    family = FAMILY

    def __init__(self, arm, *args):
        super().__init__(*args)
        self.arm = arm

    def verify_browser_entry(self,recipe):
        verify_entry(self.arm, recipe["browser_capture"], self.recipe.parent, both_world=self.both_world)

    def construct(self):
        gate = a.policy()
        recipe = gate.load(self.recipe)
        if self.channel is None or recipe["pair"]["arm"] != self.arm:
            raise ValueError("Both pinned peers required")
        self.verify_browser_entry(recipe)
        if recipe != gate.load(self.recipe):
            raise ValueError("Recipe changed during bundle build")
        counts = super().construct()
        if recipe != {k: v for k, v in self.spec.items() if k != "pins_check"}:
            raise ValueError("Mounted recipe changed")
        self.spec["pins"]["matched"] = matched(self.spec)
        return dict(
            counts,
            ordinary_entry=1,
            ordered_schedule=int([len(g) for g in a.schedule()] == [1] * 10 + [10]),
        )

    def check_after_wait(self, gate, verified):
        if (
            dict(self.current_pins(gate), matched=matched(self.spec))
            != self.spec["pins"]
            or inspect(gate, self.arm) != (verified["actual"], verified["frozen"])
            or gate.load(self.plan) != verified["plan"]
            or gate.digest(EVIDENCE) != verified["plan"]["evidence_sha256"]
        ):
            raise ValueError("Paired capture drift")


def execute(arm, path, worker=None):
    gate = a.policy()
    actual, frozen = inspect(gate, arm)
    plan = plan_for(gate, arm)
    if gate.load(path) != plan:
        raise ValueError("Unreviewed plan")
    history = gate.ROOT / "receipts" / gate.fingerprint(FAMILY, actual, frozen)
    if any(gate.load(p)["status"] != "blocked" for p in history.glob("*.json")):
        raise ValueError("Prior C3 attempt requires coordinated review")
    with gate.experiment(
        FAMILY,
        path,
        EVIDENCE,
        actual,
        frozen,
        check=worker is None,
        construct=worker.construct if worker else None,
    ) as receipt:
        if worker is None:
            return
        verified = gate.load(receipt)
        if (
            verified["plan"] != plan
            or verified["actual"] != actual
            or verified["frozen"] != frozen
            or verified["status"] != "verified"
            or worker.arm != arm
        ):
            raise ValueError("Invalid paired admission")
        worker.check_after_wait(gate, verified)
        worker.run(receipt, a.schedule())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arm", choices=ARMS)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--prepare", action="store_true")
    parser.add_argument("--dispatch-pair", nargs=3, metavar=("RECIPE", "OUTPUT", "FD"))
    args = parser.parse_args()
    if args.prepare:
        if args.dispatch_pair:
            parser.error("Preparation cannot dispatch")
        with args.plan.open("x") as f:
            json.dump(plan_for(a.policy(), args.arm), f, indent=2)
        return
    with ExitStack() as stack:
        worker = None
        if args.dispatch_pair:
            recipe, out, fd = args.dispatch_pair
            channel = stack.enter_context(socket.socket(fileno=int(fd)))
            channel.set_inheritable(False)
            worker = LocalPair(
                args.arm, args.plan, Path(recipe), Path(out), stack, channel
            )
        execute(args.arm, args.plan, worker)


if __name__ == "__main__":
    main()
