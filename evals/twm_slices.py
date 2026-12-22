"""Compare two reviewed Buddy releases with one World evaluator. See twm-slices.md."""

import argparse
from hashlib import sha256
from contextlib import ExitStack
from importlib.metadata import distribution
from inspect import signature
import json
from pathlib import Path
import platform
import re
import socket

from evals.think_with_me import admission as a, c3, pi_capture
from evals.twm_integrated import SCHEMAS, check_schemas
from evals.think_with_me.paired import UNREACHED, FIRST_UNUSED

ARMS = ("control", "candidate")
PREFIX = "buddy-think-slices-"
REFERENCE = "buddy-think-pi-writer-pair"
BASE = "c3f7d6c1166dd76ac23ab920d4111567ee7e85e9"
ROOT = "evals/think_with_me/"
LOCKS = (
    "uv.lock",
    "pyproject.toml",
    "MODEL_POLICY.json",
    "apps/live-control-ui/package-lock.json",
    "apps/pi-worker/package-lock.json",
)
FROZEN = (
    "assessment.md",
    "turns.tsv",
    "score.py",
    "fixture.py",
    "native.py",
    "quality.py",
    "quality.md",
    "blind.py",
)


SLICE_FOUR = (
    "ecf284fcc4514c92b9f5cee334446b5efd54706c",
    "b0b2e1b54f1e465be990412acfc134ea1a187a40",
)
SLICE_FOUR_FILES = (
    "evals/buddy_benchmark/old_mill_decisions.py",
    "evals/creative_partner/baseline.py",
    "evals/creative_partner/grade.py",
    "evals/creative_partner/home.py",
    "evals/creative_partner/suite.py",
    "evals/creative_partner/v1/Review.csv",
    "evals/creative_partner/v1/cases.jsonl",
    "evals/families/families.psv",
    "evals/families/inventory.py",
    "evals/families/meat-mind-v1.jsonl",
    "evals/families/registrations.psv",
    "evals/families/registrations.py",
    "evals/families/routes.psv",
    "evals/families/scorecard.py",
    "evals/families/suites.psv",
)


SLICE_FIVE = (SLICE_FOUR[1], "9b47f646517c4a0d7d51e23a19e0df1e04693ff2")
SLICE_FIVE_FILES = (
    "evals/creative_partner/home.py",
    "evals/creative_partner/home_lab.py",
    "evals/creative_partner/home_replay.py",
    "evals/creative_partner/home_run.py",
    "evals/creative_partner/home_wire.py",
    "evals/families/agency_browser.cjs",
    "evals/families/agency_browser.py",
    "evals/families/agency_cases.py",
    "evals/families/agency_chat.py",
    "evals/families/campaign_cases.py",
    "evals/families/campaign_pages.py",
    "evals/families/campaign_run.py",
    "evals/families/mireward_stop.py",
    "evals/families/retrieval_capture.py",
    "evals/families/retrieval_inputs.py",
    "evals/families/retrieval_lab.py",
    "evals/families/retrieval_readback.py",
    "evals/families/retrieval_replay.py",
    "evals/families/retrieval_routes.py",
    "evals/families/retrieval_run.py",
    "evals/families/retrieval_score.py",
    "evals/families/retrieval_wire.py",
)


def check_overlay(releases, arm, paths):
    extra = tuple(p for p in paths if not p.startswith((ROOT, "evals/twm")))
    if releases == SLICE_FIVE and arm == "control":
        if extra != SLICE_FIVE_FILES or a.git("diff", "--name-only", releases[1], "HEAD", "--", *extra):
            raise ValueError("Unbound Slice 5 evaluation files")
        return
    if releases != SLICE_FOUR or arm != "control":
        if extra:
            raise ValueError("Unrelated evaluator change")
        return
    if extra != SLICE_FOUR_FILES or a.git(
        "diff", "--name-only", SLICE_FOUR[1], "HEAD", "--", *extra
    ):
        raise ValueError("Unbound Slice 4 evaluation files")


def same_record(left, right):
    # JSON flags and integer ceilings must not compare equal to 1 or 1.0.
    return json.dumps(left, sort_keys=True) == json.dumps(right, sort_keys=True)


def loop_contract(product):
    if not {"single_loop", "max_reviews"}.intersection(product):
        return {}
    if (
        product.get("single_loop") is not True
        or product.get("registered_reads") is not True
        or type(product.get("max_reviews")) is not int
        or product["max_reviews"] < 0
    ):
        raise ValueError("Invalid single-loop contract")
    return dict(single_loop=True, max_reviews=product["max_reviews"])


def options(product):
    loop = loop_contract(product)
    result = dict(expected_scheduler=product["scheduler"], projection=True)
    if product["registered_reads"]:
        for fn in (pi_capture.observe, pi_capture.verify):
            if "registered_reads" not in signature(fn).parameters:
                raise ValueError("Registered read observer required")
            if not loop.keys() <= signature(fn).parameters.keys():
                raise ValueError("Single-loop observer required")
        result["registered_reads"] = True
        result.update(loop)
    return result


def check_release_options(spec):
    if tuple(spec[k]["revision"] for k in ARMS) == SLICE_FIVE:
        for arm in ARMS:
            if spec[arm].get("registered_reads") is not True or not same_record(
                loop_contract(spec[arm]), {"single_loop": True, "max_reviews": 2}
            ):
                raise ValueError("Unexpected Slice 5 observer contract")
    if tuple(spec[k]["revision"] for k in ARMS) == SLICE_FOUR:
        for arm in ARMS:
            expected = (
                {"single_loop": True, "max_reviews": 2} if arm == "candidate" else {}
            )
            if spec[arm].get("registered_reads") is not True or not same_record(
                loop_contract(spec[arm]), expected
            ):
                raise ValueError("Unexpected Slice 4 observer contract")


def products(spec):
    """Reconstruct the complete pair from Git, never from the active branch name."""
    if set(spec) != {*ARMS, "evidence"} or not re.fullmatch(
        r"evals/think_with_me/[a-z0-9_-]+\.md", spec["evidence"]
    ):
        raise ValueError("Invalid slice manifest")
    if spec["evidence"] in (DIAGNOSTIC_REPORT, FULL_REPORT, STATIC_REPORT) and tuple(
        spec[arm]["revision"] for arm in ARMS
    ) != SLICE_FIVE:
        raise ValueError("Mismatched prior report products")
    check_release_options(spec)
    result = {}
    for arm in ARMS:
        row = spec[arm]
        if (
            set(row)
            != {"revision", "scheduler", "bundle", "registered_reads"}
            | set(loop_contract(row))
            or type(row["registered_reads"]) is not bool
            or not re.fullmatch("[a-f0-9]{40}", row["revision"])
            or not all(
                re.fullmatch("[a-f0-9]{64}", row[k]) for k in ("scheduler", "bundle")
            )
        ):
            raise ValueError("Invalid release pin")
        rev = row["revision"]

        def tree(path):
            return a.git("rev-parse", rev + ":" + path)

        if a.git("cat-file", "-t", rev) != "commit":
            raise ValueError("Expected release commit")
        for path in (*LOCKS, *(ROOT + n for n in FROZEN)):
            if tree(path) != a.git("rev-parse", BASE + ":" + path) or tree(
                path
            ) != a.git("rev-parse", "HEAD:" + path):
                raise ValueError("Changed frozen input: " + path)
        paths = a.git(
            "diff", "--no-renames", "--name-only", rev, "HEAD", "--", "evals"
        ).splitlines()
        # Only derive the shared overlay here. inspect_pair separately
        # requires the entire local parent diff to equal this exact list.
        paths = [
            p
            for p in paths
            if not p.endswith(".md") or p.startswith((ROOT, "evals/twm"))
        ]
        check_overlay(tuple(spec[k]["revision"] for k in ARMS), arm, paths)
        result[arm] = dict(
            row,
            apps=tree("apps"),
            src=tree("src"),
            server=tree("apps/live_control_server"),
            ui=tree("apps/live-control-ui"),
            original_evals=tree("evals"),
            overlay=paths,
        )
    left, right = (result[k]["revision"] for k in ARMS)
    if left == right or a.git("merge-base", left, right) != left:
        raise ValueError("Expected distinct ancestor and shipped release")
    if all(result["control"][k] == result["candidate"][k] for k in ("apps", "src")):
        raise ValueError("No measured product change")
    return result


def capabilities(actual, product):
    rest = dict(actual)
    if (rest.pop("apps"), rest.pop("src")) != (product["apps"], product["src"]):
        raise ValueError("Release tree mismatch")
    return actual


def evaluator_digest():
    # Release notes for other suites may diverge. Bind all executable files
    # and data plus every document in the reviewed Think With Me tree.
    rows = a.git("ls-tree", "-r", "HEAD", "--", "evals").splitlines()
    return sha256(
        "\n".join(
            row for row in rows if not row.endswith(".md") or "\t" + ROOT in row
        ).encode()
    ).hexdigest()


def inspect_pair(gate, spec, arm):
    pair = products(spec)
    product = pair[arm]
    if (
        Path.cwd().resolve() != a.ROOT.resolve()
        or a.git("status", "--porcelain", "--untracked-files=all")
        or a.git("show", "-s", "--format=%P", "HEAD") != product["revision"]
        or a.git("diff", "--name-only", "--no-renames", "HEAD^", "HEAD").splitlines()
        != product["overlay"]
        or gate.digest(a.ROOT / "apps/pi-worker/dist/worker.mjs")
        != product["scheduler"]
    ):
        raise ValueError("Dirty or mismatched release overlay or scheduler")
    options(product)
    actual, freeze = a.inspect(gate)
    baseline = gate.load(gate.ROOT / "catalog.json")[REFERENCE]
    reference = baseline["freeze"]
    deps = {
        n: json.loads(distribution(n).read_text("direct_url.json"))["vcs_info"][
            "commit_id"
        ]
        for n in reference["dependencies"]
    }
    freeze.update(dependencies=deps, python=platform.python_version(), schemas=SCHEMAS)
    for name in ("dependencies", "python", "schemas", "roles", "provider_policy"):
        if freeze[name] != reference[name]:
            raise ValueError("Environment drift: " + name)
    for k, v in baseline["capabilities"].items():
        if k not in ("apps", "src") and actual[k] != v:
            raise ValueError("Capability drift: " + k)
    freeze.update(
        products=pair,
        evals=evaluator_digest(),
        launcher=gate.digest(Path(__file__)),
        gate=gate.digest(gate.ROOT / "gate.py"),
        evidence=spec["evidence"],
        observer=gate.digest(Path(pi_capture.__file__)),
    )
    if spec["evidence"] == DIAGNOSTIC_REPORT:
        if tuple(pair[k]["revision"] for k in ARMS) != SLICE_FIVE:
            raise ValueError("Diagnostic product drift")
        freeze["unused_only"] = diagnostic_evidence(gate)
    return capabilities(actual, product), freeze


DIAGNOSTIC_REPORT = ROOT + "pi-composition-2026-12-21.md"
FAILED = {
    "control": ("d01ed92794944b93b8a0d91def2180046313d9be52284ec0e88eaeaa5f01898c/25f6b03e554cd8fef31649e0.json",
                "f5893152f03e65c0d3ec9bb4937935b36868d0b3b5566f983f1e044e61b74245"),
    "candidate": ("5d9b8d3ba5f18128ad4ae6a9c9b4cbd4b6fbe4f725aa6d955cd92d40c4feb539/d37687e93668e1cb9b29472f.json",
                  "729f698b8d830e63f382b8f35a355b0e9568f13797d339b3a085df6e1304c917"),
}


def diagnostic_evidence(gate):
    for name, digest in FAILED.values():
        path = gate.ROOT / "receipts" / name
        if gate.digest(path) != digest or gate.load(path)["status"] != "failed":
            raise ValueError("Original failed receipt changed")
    return dict(first=FIRST_UNUSED, failed={k: v[1] for k, v in FAILED.items()},
                audit="6f0d1aaa9bc730e48168aac396f65eddad7c34ed0e32bf333df803178b79de00")


STATIC_REPORT = ROOT + "automation-static-result.md"
FULL_REPORT = ROOT + "pi-composition-diagnostic-2026-12-21.md"


def family(pair, freeze=None):
    if freeze and freeze.get("evidence")==STATIC_REPORT:
        return PREFIX+"queued-"+pair["candidate"]["revision"]
    if freeze and freeze.get("evidence")==FULL_REPORT:
        return PREFIX+"automation-"+pair["candidate"]["revision"]
    if freeze and freeze.get("evidence") == DIAGNOSTIC_REPORT:
        return UNREACHED
    return PREFIX + pair["candidate"]["revision"]


def plan(gate, actual, freeze):
    base = freeze["products"]["control"]["revision"]
    changes = {
        name: dict(
            to=actual[name],
            why="Shipped " + name + " tree including intervening changes",
        )
        for name in ("apps", "src")
        if actual[name] != freeze["products"]["control"][name]
    }
    diagnostic = freeze.get("evidence") == DIAGNOSTIC_REPORT
    result = dict(
        baseline=base,
        evidence_sha256=gate.digest(a.ROOT / freeze["evidence"]),
        mode="ablation" if changes else "reproduction",
        freeze=freeze,
        inherit=sorted(actual.keys() - changes.keys()),
        changes=changes,
        question="Does the shipped release preserve conversation quality and delivery?",
        prior_work="Retain the registered prior report and all previous exposures.",
        success="Capture only the 30 never submitted positions. No qualification or paired score." if diagnostic else
        "Ten continuous passes, five intact pairs, zero unknowns, regressions or vetoes.",
        decision="Development evidence only. No isolated causal or release claim.",
        repeat_reason="Original pair stopped on control B06 reload. GM approved only unused positions." if diagnostic else
        "One fresh matched comparison against a distinct reviewed release.",
    )

    if freeze.get("evidence")==FULL_REPORT:
        result.update(
            question="Can one command deliver the full mounted benchmark and verify its report?",
            prior_work="Prior comparison stopped at B06. Separate unused-position diagnostic and supplemental captures are retained.",
            success="Verify all 99 new original positions with under 60 seconds orchestration overhead. Preserve quality failures.",
            repeat_reason="First fresh one-command automation measurement. Prior split runs lack end-to-end timing. No qualification credit.",
        )
    if freeze.get("evidence")==STATIC_REPORT:
        result.update(question="Does bounded short-case review followed by wider arc and recall scheduling reduce wall time and bring overhead below one minute?",
          prior_work="Static transport closed all 99 but took 108.09s overhead and 621.11s wall. Preserve all exposures.",
          success="Verify all 99 new originals and measure under 60 seconds overhead. No promotion.",
          repeat_reason="New queue policy under identical UI and product contracts. Record total wall against 621.11s as well as overhead. No prior receipt reused.")
    return result


def check_receipt(gate, receipt, arm):
    record = gate.load(gate.ROOT / "catalog.json")[receipt["family"]]
    pair = record["freeze"]["products"]
    actual = dict(record["capabilities"], apps=pair[arm]["apps"], src=pair[arm]["src"])
    if (
        receipt["family"] != family(pair, record["freeze"])
        or receipt["status"] != "verified"
        or receipt["actual"] != actual
        or not same_record(receipt["frozen"], record["freeze"])
        or not same_record(receipt["plan"]["freeze"], record["freeze"])
    ):
        raise ValueError("Unbound shipped release")
    gate.validate(record, receipt["plan"], actual, receipt["frozen"])
    gate.verify_measurements(gate.requirements(record, actual), receipt["measurements"])


def verify_build(data, product):
    if (
        data["pins"]["scheduler"] != product["scheduler"]
        or data["browser_capture"]["bundle_inventory"]["sha256"] != product["bundle"]
    ):
        raise ValueError("Unregistered build")


def matched(spec, arm, pair):
    verify_build(spec, pair[arm])
    pins = spec["pins"]
    if spec["pair"]["first"] != "control" or spec["pair"]["arm"] != arm:
        raise ValueError("Unregistered build or schedule")
    return c3.matched(dict(spec, pins=dict(pins, scheduler=pair)))


class ReleasePair(c3.LocalPair):
    both_world = True

    def __init__(self, spec, freeze, arm, *args):
        super().__init__(arm, *args)
        self.release_spec = spec
        self.products = freeze["products"]
        self.family = family(self.products, freeze)
        self.options = options(self.products[arm])

    def verify_browser_entry(self, recipe):
        if self.release_spec["evidence"] != STATIC_REPORT:
            return super().verify_browser_entry(recipe)
        # Byte-for-byte registered UI on both arms, including all lazy chunks.
        from evals.buddy_benchmark.browser_capture import verified_bundle
        from evals.think_with_me.mount import require_static
        verify_build(recipe,self.products[self.arm])
        spec=recipe["browser_capture"]
        verified_bundle(spec,self.recipe.parent)
        require_static(spec["bundle_inventory"]["sha256"])

    def open_group(self, index):
        group = super().open_group(index)
        group[1][0].pi_options = self.options
        return group

    def construct(self):
        # The gate owns its exclusive lock here. Another worker may have
        # completed between our initial check and acquiring that lock.
        gate = a.policy()
        history = (
            gate.ROOT
            / "receipts"
            / gate.fingerprint(
                self.family, *inspect_pair(gate, self.release_spec, self.arm)
            )
        )
        if [
            gate.load(p)["status"]
            for p in history.glob("*.json")
            if gate.load(p)["status"] != "blocked"
        ] != ["started"]:
            raise ValueError("Release already attempted")
        counts = super().construct()
        clone = json.loads((self.current[2] / "clone.json").read_bytes())
        check_schemas(dict(self.spec, app=clone))
        if not self.current[1][0].both_world:
            raise ValueError("Missing World host")
        self.spec["pins"]["matched"] = matched(self.spec, self.arm, self.products)
        return dict(counts, matched_schemas=1, both_world=1, pi_scheduler_bound=1)

    def after_group(self, directory, turns):
        from evals.think_with_me.world_projection import retain

        retain(
            directory, turns, self.arm, self.record, pi=True, pi_options=self.options
        )

    def check_after_wait(self, gate, verified):
        actual, freeze = inspect_pair(gate, self.release_spec, self.arm)
        check_receipt(gate, verified, self.arm)
        if (
            dict(
                self.current_pins(gate),
                matched=matched(self.spec, self.arm, self.products),
            )
            != self.spec["pins"]
            or (actual, freeze) != (verified["actual"], verified["frozen"])
            or gate.load(self.plan) != verified["plan"]
            or not same_record(verified["plan"], plan(gate, actual, freeze))
        ):
            raise ValueError("Release drift after admission")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("arm", choices=ARMS)
    parser.add_argument("plan", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--prepare", action="store_true")
    mode.add_argument("--bind-build", type=Path, metavar="BUILD_DIR")
    mode.add_argument("--dispatch-pair", nargs=3, metavar=("RECIPE", "OUTPUT", "FD"))
    args = parser.parse_args()
    gate = a.policy()
    spec = gate.load(args.manifest)
    actual, freeze = inspect_pair(gate, spec, args.arm)
    expected = plan(gate, actual, freeze)
    if args.prepare:
        with args.plan.open("x") as out:
            json.dump(expected, out, indent=2)
        return
    name = family(freeze["products"], freeze)
    if not same_record(gate.load(args.plan), expected):
        raise ValueError("Unreviewed release plan")
    evidence = a.ROOT / spec["evidence"]
    with ExitStack() as stack:
        worker = None
        if args.dispatch_pair:
            recipe, out, fd = args.dispatch_pair
            channel = stack.enter_context(socket.socket(fileno=int(fd)))
            channel.set_inheritable(False)
            stack.enter_context(
                pi_capture.bind_workers(expected_scheduler=spec[args.arm]["scheduler"])
            )
            worker = ReleasePair(
                spec,
                freeze,
                args.arm,
                args.plan,
                Path(recipe),
                Path(out),
                stack,
                channel,
            )
            history = gate.ROOT / "receipts" / gate.fingerprint(name, actual, freeze)
            if any(gate.load(p)["status"] != "blocked" for p in history.glob("*.json")):
                raise ValueError("Prior slice attempt requires review")
        with gate.experiment(
            name,
            args.plan,
            evidence,
            actual,
            freeze,
            check=worker is None,
            construct=worker.construct if worker else None,
        ) as receipt:
            if args.bind_build:
                from evals.buddy_benchmark import workflow
                from evals.buddy_benchmark.browser_capture import verified_bundle
                from evals.buddy_benchmark.artifacts import immutable_save

                folder = args.bind_build.resolve()
                data = gate.load(folder / "build.json")
                if not same_record(
                    gate.load(folder / "release.json"), spec[args.arm]
                ) or data["pins"]["revision"] != a.git("rev-parse", "HEAD"):
                    raise ValueError("Unrelated build")
                verify_build(data, spec[args.arm])
                workflow.verify_runtime(data["runtime"], folder)
                verified_bundle(data["browser_capture"], folder)
                data["pins"].update(
                    plan=gate.digest(args.plan),
                    catalog=gate.digest(gate.ROOT / "catalog.json"),
                    gate=gate.digest(gate.ROOT / "gate.py"),
                )
                immutable_save(folder, "input", data)
            if worker:
                worker.check_after_wait(gate, gate.load(receipt))
                worker.run(receipt, a.schedule())


if __name__ == "__main__":
    main()
