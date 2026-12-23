"""Frozen pair of ordinary local World products. No provider dispatch."""

from dataclasses import asdict
from importlib import import_module
import os
from pathlib import Path
import shutil
import sys

from evals.buddy_benchmark import workflow
from . import admission as a, observed, supplemental_run as run
from .campaign_comparison import CASES
from .full_replay import require

FAMILY = "buddy-campaign-page-authority-v1"
EVIDENCE = Path(__file__).with_name("campaign_page_authority.md")
PRODUCTS = dict(
    control="2dc65bd4b73757825e6d9356b14a78e2347b20da",
    candidate="dd68560ea85731c441059a48e5f21582f63d3b93",
)
BUNDLES = dict.fromkeys(
    PRODUCTS, "64e03309f264249d78a7fe49d04d72a868f569f4be9e61a941bc03c5ed073187"
)


def order(index):
    return tuple(PRODUCTS) if index % 2 == 0 else tuple(reversed(PRODUCTS))


def identity(gate, arm, bundle):
    workflow.verify_capture_environment(run.LOCAL)
    node = Path(os.environ["DMB_BENCHMARK_NODE"])
    require(node.resolve() == Path(shutil.which("node")).resolve(), "Different Node")
    require(
        Path.cwd().resolve() == a.ROOT
        and not a.git("status", "--porcelain", "--untracked-files=all"),
        "Unexpected worker checkout",
    )
    parent = PRODUCTS[arm]
    require(
        a.git("rev-list", "--parents", "-n", "1", "HEAD").split()[1:] == [parent]
        and all(
            p.startswith("evals/")
            for p in a.git("diff", "--name-only", parent, "HEAD").splitlines()
        ),
        "Different product or overlay",
    )
    # Only the documented action catalog differs outside this study.
    require(
        a.git("diff", "--name-only", *PRODUCTS.values(), "--", "evals")
        == "evals/plan-authoring-benchmark.md",
        "Unreviewed evaluator delta",
    )
    require(
        not a.git("diff", "--name-only", PRODUCTS["candidate"], "HEAD", "--",
                  "evals", ":(exclude)evals/think_with_me/**"),
        "Unexpected external evaluator change",
    )
    actual, frozen = a.inspect(gate)
    actual.update(
        surface="ordinary-world-navigation", history="one-fresh-send-per-clone"
    )
    binary = gate.digest(a.ROOT / "apps/pi-worker/dist/worker.mjs")
    ui = run.inventory(bundle)
    require(binary == observed.SCHEDULER and ui == BUNDLES[arm], "Worker or UI drift")
    driver = Path(os.environ["DMB_BENCHMARK_PLAYWRIGHT"]).resolve()
    deps = {
        name: run.inventory(Path(import_module(name).__file__).resolve().parent)
        for name in ("generationengine", "openai", "dungeonmind", "worldkeeper")
    }
    frozen.update(
        evals=a.git("rev-parse", "HEAD:evals"),
        scheduler=binary,
        profile=observed.PROFILE,
        python=gate.digest(sys.executable),
        dependencies=deps,
        node=gate.digest(node),
        chromium=gate.digest(os.environ["DMB_BENCHMARK_CHROMIUM"]),
        playwright=run.inventory(driver),
        driver=run.inventory(driver.parent / "playwright-core"),
        local=run.LOCAL,
        schedule=run.digest(
            [(asdict(c), order(i)) for i, c in enumerate(CASES)]
        ),
        gate=gate.digest(gate.ROOT / "gate.py"),
        empty=observed.EMPTY,
    )
    return dict(
        actual=actual,
        frozen=frozen,
        product=parent,
        bundle=ui,
        overlay=a.git("rev-parse", "HEAD"),
    )


def pair(pins):
    left, right = (pins[k] for k in PRODUCTS)
    require(
        set(pins) == set(PRODUCTS) and left["frozen"] == right["frozen"],
        "Evaluator or environment drift",
    )
    require(
        {k: v["product"] for k, v in pins.items()} == PRODUCTS
        and {k: v["bundle"] for k, v in pins.items()} == BUNDLES,
        "Different arms",
    )
    changed = {k for k, v in left["actual"].items() if right["actual"][k] != v}
    require(
        changed == {"src"} and left["actual"].keys() == right["actual"].keys(),
        "Unmatched comparison",
    )
    return right["actual"], dict(
        right["frozen"],
        arms={
            k: {f: v[f] for f in ("actual", "product", "overlay", "bundle")}
            for k, v in pins.items()
        },
    )


def registration(gate, pins):
    actual, frozen = pair(pins)
    base = pins["control"]["actual"]
    metrics = {
        "controller": ["controller_ready"],
        "writer": ["writer_ready"],
        "retrieval": ["readonly_core", "source_reopened"],
        "surface": ["browser_ready"],
        "history": ["app_clone", "monitored_tables"],
        "src": ["scheduler_roundtrip"],
        "apps": ["browser_ready", "scheduler_roundtrip"],
    }
    contract = {
        k: {
            value: [arm + "_" + m for arm in PRODUCTS for m in metrics[k]]
            for value in (base[k], v)
        }
        for k, v in actual.items()
    }
    record = dict(
        baseline=PRODUCTS["control"],
        evidence_sha256=gate.digest(EVIDENCE),
        capabilities=base,
        construction=contract,
        freeze=frozen,
        known=[],
    )
    plan = dict(
        baseline=record["baseline"],
        evidence_sha256=record["evidence_sha256"],
        mode="ablation",
        question="Does explicit page attribution prevent inferring a verified recap from a page title?",
        prior_work="Original D comparison 10/12 vs 9/12. Scoped uncertainty 9/12 each, both missed D04. Preserve historical scores.",
        repeat_reason="Matched current control is needed for a new D04 instruction and corrected blind labels. Prior candidate did not expose D04 to that instruction.",
        decision="Assess ordinary-page attribution for development only. No promotion claim.",
        success="Net gain, D04 improves, D01 D02 D03 D09 D10 pass, no new unsupported events, delivery failures, access violations or unintended effects.",
        inherit=sorted(k for k in base if base[k] == actual[k]),
        changes={
            "src": dict(
                to=actual["src"],
                why="Add ordinary page attribution to World answers with non-recap page guidance.",
            )
        },
        freeze=frozen,
    )
    gate.validate(record, plan, actual, frozen)
    gate.requirements(record, actual)
    gate.requirements(record, base)
    return record, plan
