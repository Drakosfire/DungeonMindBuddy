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

FAMILY = "buddy-think-release-integration"
ARMS = {
    "control": "cb09613931e876e43a1d717afc23191b38bedd94",
    "candidate": "fc8928e533821996445529e584d71b8c8508b840",
}
OVERLAY = {
    "evals/think_with_me/c3.cjs": "b382afc2043ea96bfe5902365a296d4d9eca0f2a",
    "evals/think_with_me/c3_capture.py": "7e1c344d7b11dcf85f4c37b254c3b080e86c4dbb",
    "evals/think_with_me/interrupted.py": "0028406f594f345603f4b0a3e04dbb9e51f2832d",
    "evals/think_with_me/page.cjs": "432c88bfe73458a5212b1976075e6cc716ca28f0",
    "evals/think_with_me/reload_evidence.py": "25483ee7af4032493ad03a0a7391cca45863cd6c",
    "evals/think_with_me/scorecard.py": "805063e275b801414d49b4dd06e1223b5d42dc4a",
    "evals/think_with_me/turns.py": "b2e670780576a76bf875d499bb4ed5016ef46c5c",
}
EVIDENCE = c3.EVIDENCE
SCHEMAS = {"app": "20261220_0293", "core": "0029_deletion_decision"}


def inspect(gate, arm):
    if (
        Path.cwd().resolve() != a.ROOT.resolve()
        or a.git("show", "-s", "--format=%P", "HEAD") != ARMS[arm]
        or a.git("diff", "--name-only", "--no-renames", ARMS[arm], "HEAD").splitlines()
        != sorted(OVERLAY)
        or any(
            a.git("rev-parse", "HEAD:" + path) != blob for path, blob in OVERLAY.items()
        )
        or a.git("status", "--porcelain", "--untracked-files=all")
    ):
        raise ValueError("Require exact clean product and matching imports")
    actual, frozen = a.inspect(gate)
    for name in (*c3.FILES, "reload_evidence.py", "interrupted.py"):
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
        overlay=OVERLAY,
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
        baseline="release-integration-cb096139-v1",
        evidence_sha256=gate.digest(EVIDENCE),
        mode="comparison" if changes else "reproduction",
        freeze=frozen,
        inherit=sorted(set(actual) - changes.keys()),
        changes=changes,
        question="Where does host delivery first lose the GM's next step, control or continuity?",
        prior_work="Preserve rejected E1, two prior B01 control failures and failed #163 and #164 comparisons. Each latter run exposed control B01–06 and candidate B01–04. No combined credit.",
        decision="Evaluate host delivery only. Preserve domain failures separately and in original scores. No routing or release claim.",
        success="Ten unassisted arc passes including reload, five intact pairs, no hard failures or unknowns and no failed delivery audit.",
        repeat_reason="New release inputs on both arms include updated World transactions, erasure and Combat. Compare only integrated host delivery. Fresh full schedule on independent clones. Do not resume earlier pairs.",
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
