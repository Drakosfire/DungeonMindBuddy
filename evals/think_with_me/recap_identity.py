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

FAMILY = "buddy-campaign-comparison-v1"
EVIDENCE = Path(__file__).with_name("campaign_comparison.md")
PRODUCTS = dict(
    control="933ca1ead883c77b8b661fbaf4363ca967cb9c47",
    candidate="60f54f9dd7d22649d64e01cc218b32d461dd37b7",
)
BUNDLES = dict(
    control="62503074386f07c2c7e217166d49a22b5be07f3dea77e7bfe2d1c23aec4aedd7",
    candidate="7a2edc7e4326a46405e9b139adce3c6f36eaed29a3a018d3aeb780f4324d9638",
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
    # Bind unrelated evaluation changes from #8510 to the reviewed candidate.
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
        changed == {"apps", "src"} and left["actual"].keys() == right["actual"].keys(),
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
        question="Does comparing intent, preparation and play improve supported answers across campaigns and sessions?",
        prior_work="First transfer 12/13 missed campaign scope. Slice 8 recall 37/52 included 0/10 reuse. Both products now recognize recaps.",
        decision="Assess the combined change for development only. No causal or promotion claim.",
        success="Net gain, D02 D03 D09 D10 pass, no new unsupported events, delivery failures, access violations or unintended effects.",
        inherit=sorted(k for k in base if base[k] == actual[k]),
        changes={
            k: dict(to=actual[k], why=why)
            for k, why in (
                ("apps", "Supply record groups to the writer. Include intervening Build changes in the shipment."),
                ("src", "Compare complementary session sources and distinguish campaign scope."),
            )
        },
        freeze=frozen,
    )
    gate.validate(record, plan, actual, frozen)
    gate.requirements(record, actual)
    gate.requirements(record, base)
    return record, plan
