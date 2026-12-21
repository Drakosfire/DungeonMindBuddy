"""Check a proposed dual World registration. No live runner or receipt creation."""

import argparse
from importlib.metadata import distribution
import json
from pathlib import Path
import platform

from evals.think_with_me import admission as a, c3

FAMILY = "buddy-think-world-result"
BASELINE = "world-result-321c6319-v1"
EVIDENCE = a.ROOT / "evals/think_with_me/release-integration-2026-12-20.md"
PRODUCTS = {
    "control": dict(
        revision="321c6319fa9558dcb46929e405dd98a8f19ec504",
        apps="96348076ec68ff9d39557e73bb6a420e5d809008",
        server="1df8de1d5e47ff17c44ccf1421f4dade33d40a11",
    ),
    "candidate": dict(
        revision="5194918b98bc2c4e40824c58e93cb68bf951e7d5",
        apps="d8a91fad2498b593f6e1da419fbb66af02b83b84",
        server="a962ffa763a14259770f495b1099b1e9a11ddc6d",
    ),
}
OVERLAY = sorted(
    "evals/think_with_me/" + name + ".py"
    for name in (
        "c3",
        "c3_capture",
        "interrupted",
        "mount",
        "reload_evidence",
        "scorecard",
        "turns",
        "worker",
    )
)
SERVER = "apps/live_control_server"
ACTIVATION = SERVER + "/services/plan_jev_dispatch.py"
UI = "apps/live-control-ui"


class WorldPair(c3.LocalPair):
    """Both arms use the World entry. This preparation cannot run a schedule."""

    family = FAMILY
    both_world = True

    def run(self, receipt, turns):
        raise RuntimeError("Check-only admission")


def check_delta(paths, old, new):
    product = [p for p in paths if not p.startswith("tests/")]
    activation = '                fields["result_format"] = "chat_or_action"\n'
    if (
        product != [ACTIVATION]
        or new.count(activation) != 1
        or new.replace(activation, "") != old
    ):
        raise ValueError("Unexpected product delta")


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
    check_delta(
        a.git("diff", "--name-only", "--no-renames", left, right).splitlines(),
        a.git("show", left + ":" + ACTIVATION),
        a.git("show", right + ":" + ACTIVATION),
    )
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
            apps=dict(to=actual["apps"], why="Activate the fresh World result contract")
        )
    )
    return dict(
        baseline=BASELINE,
        evidence_sha256=gate.digest(EVIDENCE),
        mode="comparison" if changes else "reproduction",
        freeze=frozen,
        inherit=sorted(actual.keys() - changes.keys()),
        changes=changes,
        question="Does activation preserve collaboration while honoring explicit actions and reads?",
        prior_work="Keep #8158 and #8166 held. Preserve every earlier exposure independently.",
        decision="Evaluate the integrated activation only. No separate attribution to routing or writing.",
        success="Ten unassisted arc passes including reload, five intact pairs, no hard failures, losses, unknowns or delivery veto.",
        repeat_reason="Fresh reviewed activation pair, identical World host, isolated clones and original schedule.",
    )


def check(gate, arm, path):
    actual, frozen = inspect(gate, arm)
    if gate.load(path) != plan(gate, arm, actual, frozen):
        raise ValueError("Changed plan")
    with gate.experiment(FAMILY, path, EVIDENCE, actual, frozen, check=True):
        return actual["apps"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arm", choices=PRODUCTS)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--prepare", action="store_true")
    args = parser.parse_args()
    gate = a.policy()
    if args.prepare:
        prepared = plan(gate, args.arm, *inspect(gate, args.arm))
        with args.manifest.open("x") as f:
            json.dump(prepared, f, indent=2)
    else:
        print(check(gate, args.arm, args.manifest))
