"""External, hash-bound #7808 entry launcher. Run from either clean product root."""

import argparse
from contextlib import ExitStack
from importlib.metadata import distribution
import json
from pathlib import Path
import platform
import socket

from evals.think_with_me import admission as a, c3, fixture
from evals.buddy_benchmark.cohort_capture import APP_DSN, CORE_DSN, readonly

FAMILY = "buddy-think-receipt-repeat"
ARMS = {
    "control": "e617941ee30569d41e68acd93e2142e0d8e538fb",
    "candidate": "4d94003784bb9694671b0d69ea08f47bc597c1d0",
}
CAPTURE = "evals/think_with_me/c3_capture.py"
CAPTURE_BLOB = "4d8733ee0fe84eb70e9a9b6a9ce1106600ce2f9f"
EVIDENCE = c3.EVIDENCE
SCHEMAS = {"app": "20261220_0293", "core": "0029_deletion_decision"}


def inspect(gate, arm):
    if (
        Path.cwd().resolve() != a.ROOT.resolve()
        or a.git("show", "-s", "--format=%P", "HEAD") != ARMS[arm]
        or a.git("diff", "--name-only", "--no-renames", ARMS[arm], "HEAD") != CAPTURE
        or a.git("rev-parse", "HEAD:" + CAPTURE) != CAPTURE_BLOB
        or a.git("status", "--porcelain", "--untracked-files=all")
    ):
        raise ValueError("Require exact clean product and matching imports")
    actual, frozen = a.inspect(gate)
    for name in c3.FILES:
        path = "evals/think_with_me/" + name
        frozen["files"][path] = gate.digest(a.ROOT / path)
    for path in (
        "ci/test-classification.json",
        "tests/test_twm_c3.py",
        "evals/plan-authoring-benchmark.md",
    ):
        frozen["files"][path] = gate.digest(a.ROOT / path)
    for name in ("turns.tsv", "score.py", "fixture.py", "native.py"):
        suffix = ":evals/think_with_me/" + name
        if a.git("rev-parse", "HEAD" + suffix) != a.git(
            "rev-parse", c3.ORIGINAL + suffix
        ):
            raise ValueError("Historical inputs changed")
    versions = {
        name: json.loads(distribution(name).read_text("direct_url.json"))["vcs_info"][
            "commit_id"
        ]
        for name in ("dungeonmind", "worldkeeper", "generationengine")
    }
    frozen.update(
        arms=ARMS,
        capture_blob=CAPTURE_BLOB,
        launcher=gate.digest(Path(__file__)),
        python=platform.python_version(),
        dependencies=versions,
        schemas=SCHEMAS,
        adapter=a.git("rev-parse", "HEAD:evals/think_with_me"),
        harness=a.git("rev-parse", "HEAD:evals/buddy_benchmark"),
        server=a.git("rev-parse", "HEAD:apps/live_control_server"),
        original_assessment=a.git(
            "rev-parse", c3.ORIGINAL + ":evals/think_with_me/assessment.md"
        ),
    )
    return actual, frozen


def plan_for(gate, arm):
    actual, frozen = inspect(gate, arm)
    changes = (
        {
            "apps": {
                "to": actual["apps"],
                "why": "Ordinary World host on the same shared opening",
            }
        }
        if arm == "candidate"
        else {}
    )
    return dict(
        baseline="shared-opening-e617941-v2",
        evidence_sha256=gate.digest(EVIDENCE),
        mode="comparison" if changes else "reproduction",
        freeze=frozen,
        inherit=sorted(set(actual) - changes.keys()),
        changes=changes,
        question="Where does host delivery first lose the GM's next step, control or continuity?",
        prior_work="Preserve rejected E1 and the stopped shared-opening B01 control hard failure. Candidate unreached.",
        decision="Evaluate host delivery only. Preserve domain failures separately and in original scores. No routing or release claim.",
        success="Ten unassisted arc passes including reload, five intact pairs and no hard failures or unknowns.",
        repeat_reason="Both receipts failed before reload after control B01. Clones removed. Full fresh paired schedule with corrected evaluator and prior B01 exposure disclosed.",
    )


def check_schemas(spec):
    for name, key, table in (
        ("app", APP_DSN, "application_state.schema_migrations"),
        ("core", CORE_DSN, "dungeonmind.alembic_version"),
    ):
        with readonly(fixture._database(spec[name], key)) as conn:
            rows = conn.execute("SELECT version_num FROM " + table).fetchall()
            if rows != [{"version_num": SCHEMAS[name]}]:
                raise ValueError("Unexpected disposable schema: " + name)


class LocalPair(c3.LocalPair):
    family = FAMILY

    def construct(self):
        counts = super().construct()
        clone = json.loads((self.current[2] / "clone.json").read_bytes())
        check_schemas(dict(self.spec, app=clone))
        return dict(counts, matched_schemas=1)

    def check_after_wait(self, gate, verified):
        if (
            dict(self.current_pins(gate), matched=c3.matched(self.spec))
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
        raise ValueError("Prior shared opening attempt requires coordinated review")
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
