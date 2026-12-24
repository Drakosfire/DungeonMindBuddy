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
SLICE_SIX = (SLICE_FIVE[1], "66fdc2a74b6eae2561039824da913b2470e83674")
SIX_REPORT = ROOT + "slice-six-admission.md"
SIX_UI = "931a717db1635e5b7eef2e3edd89030c4973bd440b0592407bbfa4282b0da20f"
SIX_WORKERS = ("c215ad13ec3afd25a847f45657784b8e6d1f966825fd4e9c2b69edc2b98019b9",
               "3674cf2a402d6b29c9000e1619c4540578712d9bed10ca1679f314d0a674e87a")
ENGINES = ("bd4abcdcb0271d2932ddcd9f6faec2e7533f468e","acafeb0afd7d89aa27c13bf0793d132bf011da9b")
INVENTORIES = ("c9d7f452802eb988813ac379d68f07743dd964a0056423f40d351e20a5a8e42c",
               "0149f618555b86d43e0036c7346220b69a0ce83ae4470bc22251cab43e52b39e")
MANIFESTS = {
    "uv.lock": ("e7146a2835aa2149aa56f49d2de3b960d78c10790710af23ad515492286575ae",
                "bcc0d1ee485846f010e55bab73cd747c26b48bf57e1a5a5391700471b762491c"),
    "pyproject.toml": ("0d269a5740d6dfe734772d9ca1f4b2c3b88820531f70b10a7596fed4e7d922e0",
                       "67ca2be4d38075bdec17b802e0892a4660dc8a452363ce6f39a328bae86cd7c9"),
}


SLICE_SEVEN = (SLICE_SIX[1], "d3408baead2326ab8c679ceef0c7877db7bf9fbd")
SEVEN_REPORT = ROOT + "slice-seven-admission.md"
SEVEN_UI = (SIX_UI, "787705843ac77e78dc76bec6bc1232cd1857fde1d2eddb21b79c72b840209ff4")
SEVEN_WORKERS = (SIX_WORKERS[1], "ad4d1d0975585296bce67c276c60966ad1eb58c0650c6154e192418510a94db5")
SEVEN_INVENTORIES = (INVENTORIES[1], "55bdcf8abe9446a6e4606e4fcfb6259898df6cd83ccbe6d1017c899597386fbc")


DOMAIN_PAIR = ("7dad6cd9908a74f17cd3e6f944fd59f18af53ca7", "75936e3f0a1ec73c8379949af6516ddfd88786b2")
DOMAIN_UI = ("874d1dd720835e611c7f693377bf5abf348cfc5087df0d3f5d0e53de8f7ee74e",
             "a0f00c7ce60018776cab7253af808efdd225b53c902026df32114221df276657")
DOMAIN_WORKERS = (SEVEN_WORKERS[1], pi_capture.domain_capture.SCHEDULER)
DOMAIN_ENGINE = "cfe0d204b628fa8c2057133589709bd6599624d375dff5000eb74d19b0151ead"
DOMAIN_REPORT = ROOT + "domain-admission.md"


def engine_binding(arm, evidence=SIX_REPORT):
    if evidence == DOMAIN_REPORT:
        return dict(commit="d7e1b9d7ca8bed8fde7ca4f9df6a0a3a574fb129", inventory=DOMAIN_ENGINE, manifests={
            "uv.lock":"365b59558fe585257ae5e9058b8c1b446f9eadc75ff2176a7372d5eb228d547d",
            "pyproject.toml":"7a10b679b3b88f9870b8e7993a2133af30b800bb5b8e36d39939836c12b4348f"})
    idx = ARMS.index(arm)
    if evidence == SEVEN_REPORT:
        if arm == "control":
            return engine_binding("candidate")
        return dict(
            commit="0b37528eb774f8ed410b68fc55c76023339ddffd",
            inventory=SEVEN_INVENTORIES[idx],
            manifests={
                "uv.lock": "90a9c7455175d9bdfc758028a0361791310a3c21444bab842434b8800bdba1b0",
                "pyproject.toml": "b3584a6dcdbe8159e6de62c0b354cd5e3966bc3e281980caaa76587b88dd3286",
            },
        )
    return dict(commit=ENGINES[idx], inventory=INVENTORIES[idx],
                manifests={k:v[idx] for k,v in MANIFESTS.items()})


def check_engine(arm, files, evidence=SIX_REPORT):
    vcs = json.loads(distribution("generationengine").read_text("direct_url.json"))
    expected = engine_binding(arm, evidence)
    if (vcs["url"] != "https://github.com/Drakosfire/GenerationEngine.git"
            or vcs["vcs_info"]["commit_id"] != expected["commit"]
            or vcs["vcs_info"]["requested_revision"] != expected["commit"]
            or any(files[k] != v for k,v in expected["manifests"].items())):
        raise ValueError("Wrong release dependencies")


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
    if releases == DOMAIN_PAIR:
        if (extra != ("evals/buddy_benchmark/workflow.py",)
                or a.git("rev-parse", "HEAD:" + extra[0]) != "79f0a59483dfa6a4b447c0c3f963aec609420104"
                or a.git("diff","--name-only",*releases,"--","evals")):
            raise ValueError("Unexpected serving evaluator difference")
        return
    if releases in (SLICE_SIX, SLICE_SEVEN) and arm == "control":
        expected = a.git("diff","--name-only","--no-renames",*releases,"--","evals").splitlines()
        allowed = tuple(x for x in expected if not x.endswith(".md") and not x.startswith((ROOT,"evals/twm")))
        if extra != allowed or a.git("diff","--name-only",releases[1],"HEAD","--",*extra):
            raise ValueError("Unbound Slice 6 evaluation files")
        return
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
    if product.get("revision") in SLICE_SEVEN + DOMAIN_PAIR:
        loop["native_calls"] = True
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
    six = tuple(spec[k]["revision"] for k in ARMS) == SLICE_SIX
    if six != (spec.get("evidence") == SIX_REPORT):
        raise ValueError("Wrong Slice 6 evidence")
    seven = tuple(spec[k]["revision"] for k in ARMS) == SLICE_SEVEN
    if seven != (spec.get("evidence") == SEVEN_REPORT):
        raise ValueError("Wrong Slice 7 evidence")
    domain = tuple(spec[k]["revision"] for k in ARMS) == DOMAIN_PAIR
    if domain != (spec.get("evidence") == DOMAIN_REPORT):
        raise ValueError("Wrong Domain evidence")
    if domain:
        for arm in ARMS:
            row = spec[arm]
            if (row["bundle"] != DOMAIN_UI[ARMS.index(arm)] or row["scheduler"] != DOMAIN_WORKERS[ARMS.index(arm)]
                    or loop_contract(row) != dict(single_loop=True, max_reviews=2)):
                raise ValueError("Unexpected Domain build or loop")
    if six or seven:
        workers = SEVEN_WORKERS if seven else SIX_WORKERS
        for arm, scheduler in zip(ARMS, workers, strict=True):
            bundle = SEVEN_UI[ARMS.index(arm)] if seven else SIX_UI
            row = spec[arm]
            if (row.get("bundle") != bundle or row.get("scheduler") != scheduler
                    or row.get("registered_reads") is not True or not same_record(
                        loop_contract(row), dict(single_loop=True, max_reviews=2))):
                raise ValueError("Wrong Slice 7 build or observer" if seven else "Wrong Slice 6 build or observer")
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
            if spec["evidence"] in (SIX_REPORT, SEVEN_REPORT, DOMAIN_REPORT) and path in MANIFESTS:
                continue
            if spec["evidence"] == DOMAIN_REPORT and path in (ROOT+"quality.py", ROOT+"quality.md", ROOT+"assessment.md"):
                # Serving omits the axes and has an earlier assessment document.
                # Both overlays must use the exact frozen benchmark editions.
                if a.git("rev-parse", "HEAD:"+path) != a.git("rev-parse", BASE+":"+path):
                    raise ValueError("Wrong assessment edition")
                continue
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
    if spec["evidence"] in (SIX_REPORT, SEVEN_REPORT, DOMAIN_REPORT):
        check_engine(arm, freeze["files"], spec["evidence"])
        if deps["generationengine"] != engine_binding(arm, spec["evidence"])["commit"]:
            raise ValueError("Wrong engine")
        # Keep both ordered pins in the common freeze after checking this arm.
        freeze["arm_dependencies"] = {k:engine_binding(k, spec["evidence"]) for k in ARMS}
        for name in MANIFESTS:
            freeze["files"][name] = freeze["arm_dependencies"]["control"]["manifests"][name]
        deps["generationengine"] = freeze["arm_dependencies"]["control"]["commit"]
    if spec["evidence"] == DOMAIN_REPORT:
        reference = dict(reference, dependencies=dict(reference["dependencies"], generationengine=engine_binding(arm,DOMAIN_REPORT)["commit"]))
        from evals.think_with_me.observed import PROFILE, PAIRED
        freeze.update(profile=PROFILE, paired_fixture=PAIRED)
    if spec["evidence"] == SEVEN_REPORT:
        # The historical reference predates both engines. Only its engine moves.
        reference = dict(reference, dependencies=dict(reference["dependencies"], generationengine=ENGINES[1]))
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


STATIC_REPORT = ROOT + "automation-interruption.md"
FULL_REPORT = ROOT + "pi-composition-diagnostic-2026-12-21.md"


def family(pair, freeze=None):
    if freeze and freeze.get("evidence") == DOMAIN_REPORT:
        return PREFIX + "domain-reader-" + pair["candidate"]["revision"]
    if freeze and freeze.get("evidence")==STATIC_REPORT:
        return PREFIX+"static-"+pair["candidate"]["revision"]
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
        result.update(question="Can verified static delivery and cached build verification meet the full automation target?",
          prior_work="The first automation attempt stopped on a deferred asset failure at B03 after seven replies. Earlier interrupted and split runs remain separate.",
          success="Verify all 99 new originals and measure under 60 seconds overhead. No promotion.",
          repeat_reason="Independent transport and orchestration experiment with a new browser and build contract. No prior receipt reused.")
    if freeze.get("evidence") == DOMAIN_REPORT:
        result.update(
            question="Does Domain then Action improve delivered help over the serving Jev opening?",
            prior_work="Right Action full menu 92/103 vs 93/103. Development classification alone cannot prove delivered help.",
            repeat_reason="Original control B01 stopped before SQL projection with the controller-only reader. The disposed clone cannot supply the missing execution. Repeat B01 once with the native reader in a fresh pair, no pooled credit.",
        )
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
    releases = tuple(pair[k].get("revision") for k in ARMS)
    if releases in (SLICE_SIX, SLICE_SEVEN, DOMAIN_PAIR):
        inventories = SEVEN_INVENTORIES if releases == SLICE_SEVEN else INVENTORIES
        if releases == DOMAIN_PAIR:
            inventories = (DOMAIN_ENGINE,)*2
        deps = dict(spec["runtime"]["dependencies"])
        if deps["generationengine"]["sha256"] != inventories[ARMS.index(arm)]:
            raise ValueError("Wrong installed engine inventory")
        deps["generationengine"] = dict(sha256=inventories)
        spec = dict(spec, runtime=dict(spec["runtime"], dependencies=deps))
    return c3.matched(dict(spec, pins=dict(pins, scheduler=pair)))


class ReleasePair(c3.LocalPair):
    both_world = True

    def __init__(self, spec, freeze, arm, *args):
        super().__init__(arm, *args)
        self.release_spec = spec
        self.products = freeze["products"]
        self.family = family(self.products, freeze)
        self.options = options(self.products[arm])
        if spec["evidence"] == DOMAIN_REPORT and arm == "candidate":
            self.experiment = {"version": "world_experiment_v1"}

    def verify_browser_entry(self, recipe):
        if self.release_spec["evidence"] not in (STATIC_REPORT, SIX_REPORT, SEVEN_REPORT, DOMAIN_REPORT):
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
        if self.release_spec["evidence"] == DOMAIN_REPORT:
            from evals.think_with_me.observed import PAIRED
            if gate.load(self.recipe)["logical_sha256"] != PAIRED:
                raise ValueError("Wrong synthetic template")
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
