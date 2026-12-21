"""Verify a paired World Pi projection comparison under the shared research gate."""

import argparse
from contextlib import ExitStack
import socket
from importlib.metadata import distribution
import json
from pathlib import Path
import platform

from evals.think_with_me import admission as a, c3
from evals.twm_integrated import check_schemas

from evals.think_with_me.pi_pair import FAMILY, PRODUCTS, SRC, matched, options

BASELINE = "pi-writer-4d01fd37-v1"
EVIDENCE = a.ROOT / "evals/think_with_me/screen-action-pair-2026-12-20.md"
OVERLAY = [
    "evals/think_with_me/c3_capture.py",
    "evals/think_with_me/mount.py",
    "evals/think_with_me/pi_capture.py",
    "evals/think_with_me/pi_pair.py",
    "evals/think_with_me/scorecard.py",
    "evals/think_with_me/world_projection.py",
]
SERVER = "apps/live_control_server"
UI = "apps/live-control-ui"


class WorldPair(c3.LocalPair):
    """Use the World entry and verify both Pi schedulers before admission."""

    family = FAMILY
    both_world = True

    def current_pins(self, gate):
        pins = super().current_pins(gate)
        if pins["scheduler"] != PRODUCTS[self.arm]["scheduler"]:
            raise ValueError("Scheduler drift")
        return pins

    def open_group(self, index):
        group = super().open_group(index)
        group[1][0].pi_options = options(self.arm)
        return group

    def construct(self):
        counts = super().construct()
        clone = json.loads((self.current[2] / "clone.json").read_bytes())
        check_schemas(dict(self.spec, app=clone))
        if not self.current[1][0].both_world:
            raise ValueError("Missing World host")
        self.spec["pins"]["matched"] = matched(self.spec, self.arm)
        return dict(counts, matched_schemas=1, both_world=1, pi_scheduler_bound=1)

    def after_group(self, directory, turns):
        from evals.think_with_me.world_projection import retain

        retain(directory, turns, self.arm, self.record, pi=True)

    def check_after_wait(self, gate, verified):
        if (
            dict(self.current_pins(gate), matched=matched(self.spec, self.arm))
            != self.spec["pins"]
            or inspect(gate, self.arm) != (verified["actual"], verified["frozen"])
            or gate.load(self.plan) != verified["plan"]
            or gate.digest(EVIDENCE) != verified["plan"]["evidence_sha256"]
        ):
            raise ValueError("Paired World capture drift")


def verify_products(arm):
    parent = PRODUCTS[arm]["revision"]
    if (
        a.ROOT.resolve() != Path.cwd().resolve()
        or a.git("show", "-s", "--format=%P", "HEAD") != parent
        or a.git("status", "--porcelain", "--untracked-files=all")
        or a.git("diff", "--name-only", "--no-renames", parent, "HEAD").splitlines()
        != OVERLAY
    ):
        raise ValueError("Unbound product or verifier files")
    left, right = [p["revision"] for p in PRODUCTS.values()]
    if a.git("rev-parse", right + "^") != left or a.git("rev-parse", "HEAD:src") != SRC:
        raise ValueError("Unexpected product lineage")
    if a.git("rev-parse", left + ":evals") != a.git("rev-parse", right + ":evals"):
        raise ValueError("Different evaluation inputs")
    for p in PRODUCTS.values():
        if p["apps"] != a.git("rev-parse", p["revision"] + ":apps") or p[
            "server"
        ] != a.git("rev-parse", p["revision"] + ":" + SERVER):
            raise ValueError("Wrong application or server")
    for name in ("assessment.md", "turns.tsv", "score.py", "fixture.py", "native.py"):
        suffix = ":evals/think_with_me/" + name
        baseline = (
            "fc8928e533821996445529e584d71b8c8508b840"
            if name == "assessment.md"
            else c3.ORIGINAL
        )
        if a.git("rev-parse", "HEAD" + suffix) != a.git("rev-parse", baseline + suffix):
            raise ValueError("Historical input changed: " + name)


def inspect(gate, arm):
    verify_products(arm)
    if (
        gate.digest(a.ROOT / "apps/pi-worker/dist/worker.mjs")
        != PRODUCTS[arm]["scheduler"]
    ):
        raise ValueError("Unexpected Pi binary")
    actual, frozen = a.inspect(gate)
    prior = gate.load(gate.ROOT / "catalog.json")["buddy-think-release-integration"]
    for name in ("controller", "writer", "retrieval", "surface", "history"):
        if actual[name] != prior["capabilities"][name]:
            raise ValueError("Capability drift: " + name)
    for name in (*c3.FILES, "interrupted.py", "reload_evidence.py"):
        path = "evals/think_with_me/" + name
        frozen["files"][path] = gate.digest(a.ROOT / path)
    versions = {
        name: json.loads(distribution(name).read_text("direct_url.json"))["vcs_info"][
            "commit_id"
        ]
        for name in ("dungeonmind", "worldkeeper", "generationengine")
    }
    frozen.update(
        products=PRODUCTS,
        launcher=gate.digest(Path(__file__)),
        gate=gate.digest(gate.ROOT / "gate.py"),
        overlay={path: a.git("rev-parse", "HEAD:" + path) for path in OVERLAY},
        python=platform.python_version(),
        dependencies=versions,
        schemas=prior["freeze"]["schemas"],
        schema_check=gate.digest(a.ROOT / "evals/twm_integrated.py"),
        adapter=a.git("rev-parse", "HEAD:evals/think_with_me"),
        harness=a.git("rev-parse", "HEAD:evals/buddy_benchmark"),
        ui=a.git("rev-parse", "HEAD:" + UI),
        product_evals=a.git("rev-parse", PRODUCTS[arm]["revision"] + ":evals"),
        original_assessment=a.git(
            "rev-parse", c3.ORIGINAL + ":evals/think_with_me/assessment.md"
        ),
    )
    for name in ("dependencies", "python", "roles", "provider_policy"):
        if frozen[name] != prior["freeze"][name]:
            raise ValueError("Environment drift: " + name)
    return actual, frozen


def plan(gate, arm, actual, frozen):
    changes = (
        {}
        if arm == "control"
        else dict(
            apps=dict(
                to=actual["apps"],
                why="Move World writer input projection into Pi",
            )
        )
    )
    return dict(
        baseline=BASELINE,
        evidence_sha256=gate.digest(EVIDENCE),
        mode="comparison" if changes else "reproduction",
        freeze=frozen,
        inherit=sorted(actual.keys() - changes.keys()),
        changes=changes,
        question="Does Pi writer projection preserve GM collaboration, context, actions and evidence?",
        prior_work="Keep #8158, #8187 and #8220 held. Retain all prior exposures and original failures independently.",
        decision="Evaluate Slice 2 as a whole. No standalone attribution or automatic promotion.",
        success="Ten unassisted arc passes including reload, five intact pairs, no hard failures, losses, unknowns or delivery veto.",
        repeat_reason="Fresh reviewed Pi projection pair, identical World host, isolated clones and original schedule.",
    )


def execute(arm, path, worker=None):
    gate = a.policy()
    actual, frozen = inspect(gate, arm)
    expected = plan(gate, arm, actual, frozen)
    if gate.load(path) != expected:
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
            verified["plan"] != expected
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
    parser.add_argument("arm", choices=PRODUCTS)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--prepare", action="store_true")
    parser.add_argument("--dispatch-pair", nargs=3, metavar=("RECIPE", "OUTPUT", "FD"))
    args = parser.parse_args()
    if args.prepare:
        if args.dispatch_pair:
            parser.error("Preparation cannot dispatch")
        gate = a.policy()
        prepared = plan(gate, args.arm, *inspect(gate, args.arm))
        with args.plan.open("x") as f:
            json.dump(prepared, f, indent=2)
        return
    with ExitStack() as stack:
        worker = None
        if args.dispatch_pair:
            recipe, out, fd = args.dispatch_pair
            channel = stack.enter_context(socket.socket(fileno=int(fd)))
            channel.set_inheritable(False)
            from evals.think_with_me import pi_capture

            stack.enter_context(
                pi_capture.bind_workers(
                    expected_scheduler=PRODUCTS[args.arm]["scheduler"]
                )
            )
            worker = WorldPair(
                args.arm, args.plan, Path(recipe), Path(out), stack, channel
            )
        execute(args.arm, args.plan, worker)


if __name__ == "__main__":
    main()
