"""Verify both World hosts for the integrated page and result assessment."""

import argparse
from contextlib import ExitStack
import socket
from importlib.metadata import distribution
import json
from pathlib import Path
import platform

from evals.think_with_me import admission as a, c3
from evals.twm_integrated import check_schemas

FAMILY = "buddy-think-world-page-result"
BASELINE = "world-page-result-6ec4ee73-v1"
EVIDENCE = a.ROOT / "evals/think_with_me/release-integration-2026-12-20.md"
PRODUCTS = {
    "control": dict(
        revision="6ec4ee737049acbb6e83b6c38b1fe7f940b3cd62",
        apps="9f5ac78df7d8791c4eb4696f9f878c051f62f409",
        server="cc580c86b784184c7a00a8aefb12ecb9b28d71c4",
    ),
    "candidate": dict(
        revision="e90762616019e17f367d716ac0b0f95401c72ed6",
        apps="1d29003056792e5e53c503f53a56447c3e64692e",
        server="74f48da632323d636a34961cfca394e10fac7339",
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
        "world_projection",
    )
)
SERVER = "apps/live_control_server"
ACTIVATION = SERVER + "/services/plan_jev_dispatch.py"
PAGE = SERVER + "/services/agent_turn_service.py"
UI = "apps/live-control-ui"


class WorldPair(c3.LocalPair):
    """Use the World entry and verify the integrated activation after delivery."""

    family = FAMILY
    both_world = True

    def construct(self):
        counts = super().construct()
        clone = json.loads((self.current[2] / "clone.json").read_bytes())
        check_schemas(dict(self.spec, app=clone))
        if not self.current[1][0].both_world:
            raise ValueError("Missing World host")
        return dict(counts, matched_schemas=1, both_world=1)

    def after_group(self, directory, turns):
        from evals.think_with_me.world_projection import retain

        retain(directory, turns, self.arm, self.record)

    def check_after_wait(self, gate, verified):
        if (
            dict(self.current_pins(gate), matched=c3.matched(self.spec))
            != self.spec["pins"]
            or inspect(gate, self.arm) != (verified["actual"], verified["frozen"])
            or gate.load(self.plan) != verified["plan"]
            or gate.digest(EVIDENCE) != verified["plan"]["evidence_sha256"]
        ):
            raise ValueError("Paired World capture drift")


def check_delta(paths, old, new):
    activation = '                fields["result_format"] = "chat_or_action"\n'
    blank = "        return WorldQuestionIntentV1(**common,\n"
    page = "        return WorldQuestionIntentV1(**common, page_key=request.page_key,\n"
    if (
        paths != [PAGE, ACTIVATION]
        or new[ACTIVATION].count(activation) != 1
        or new[ACTIVATION].replace(activation, "") != old[ACTIVATION]
        or new[PAGE].count(page) != 1
        or new[PAGE].replace(page, blank) != old[PAGE]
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
        *(
            {path: a.git("show", rev + ":" + path) for path in (PAGE, ACTIVATION)}
            for rev in (left, right)
        ),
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
                why="Activate page identity and the fresh World result contract together",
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
        question="Does activation preserve collaboration while honoring explicit actions and reads?",
        prior_work="Keep #8158 and #8166 held. Preserve every earlier exposure independently.",
        decision="Evaluate the integrated activation only. No separate attribution to page identity, routing or writing.",
        success="Ten unassisted arc passes including reload, five intact pairs, no hard failures, losses, unknowns or delivery veto.",
        repeat_reason="Fresh reviewed activation pair, identical World host, isolated clones and original schedule.",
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
            worker = WorldPair(
                args.arm, args.plan, Path(recipe), Path(out), stack, channel
            )
        execute(args.arm, args.plan, worker)


if __name__ == "__main__":
    main()
