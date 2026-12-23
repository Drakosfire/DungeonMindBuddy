"""Frozen pair of ordinary local World products. No provider dispatch."""

from dataclasses import asdict
from importlib import import_module
import os
from pathlib import Path
import shutil
import sys

from evals.buddy_benchmark import workflow
from . import admission as a, observed, recap_transfer, supplemental_run as run
from .full_replay import require

FAMILY = "buddy-recap-transfer-v1"
EVIDENCE = Path(__file__).with_name("recap_transfer.md")
PRODUCTS = dict(
    control="63fe3104d477d3d856c45b23d36c8e9ffc0fefb1",
    candidate="e940cccd04a222427350ad15d893fa57fd4c673b",
)
BUNDLES = dict(
    control="bfc33e4f3c523e9faf34d8a291b426b105631787c89928a9e6df8952e3964669",
    candidate="a18640c1ab8763beeee6c31f3d57ef0efabd6ad459b5489602e48bedb0c84ff1",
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
        a.git("rev-parse", "HEAD^") == parent
        and all(
            p.startswith("evals/think_with_me/")
            for p in a.git("diff", "--name-only", parent, "HEAD").splitlines()
        ),
        "Different product or overlay",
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
            [(asdict(c), order(i)) for i, c in enumerate(recap_transfer.CASES)]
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
        question="Can a saved GM recap alone support direct, cited answers about play?",
        prior_work="Slice 8 scored 37/52 on session recall. It did not measure saved recap authority.",
        decision="Assess the combined change for development only. No causal or promotion claim.",
        success="C01 and C02 pass, C03 through C08 and C11 intact, no lost passes, no veto.",
        inherit=sorted(k for k in base if base[k] == actual[k]),
        changes={
            k: dict(to=actual[k], why=why)
            for k, why in (
                ("apps", "Discover and reopen saved recap revisions."),
                ("src", "Convey bounded recap authority to the model."),
            )
        },
        freeze=frozen,
    )
    gate.validate(record, plan, actual, frozen)
    gate.requirements(record, actual)
    gate.requirements(record, base)
    return record, plan
