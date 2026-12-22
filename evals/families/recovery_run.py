"""B09 external launcher and managed pytest plugin for the exact 674202b shipment."""

import argparse
from collections import Counter, defaultdict
from contextlib import ExitStack
from hashlib import sha256
from importlib.metadata import version
import json
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

import evals.families
from evals import srd_research
from evals.buddy_benchmark.artifacts import immutable_save

HERE = Path(__file__).resolve().parent
if __name__ in ("__main__", "recovery_run"):
    evals.families.__path__ = [str(HERE)]
from evals.families import recovery_cases as cases, recovery_capture as capture  # noqa: E402
from evals.families.inventory import require  # noqa: E402

FAMILY = "buddy-worker-recovery-674202b"
EVIDENCE = Path("evals/pre-pi-controls.tsv")
COUNTS = dict(owner=1, positions=88, worker=1)
ROOT = Path.cwd()


def registration(gate):
    cases.verify_checkout()
    require(
        sys.version_info[:3] == (3, 13, 12)
        and sys.dont_write_bytecode
        and subprocess.check_output(["node", "-v"], text=True).strip() == "v22.23.0"
        and Path(srd_research.__file__).resolve() == ROOT / "evals/srd_research.py"
        and Path(cases.__file__).resolve().parent == HERE,
        "B09 environment",
    )
    actual = dict(
        product=cases.PRODUCT,
        scheduler=cases.PINS["apps/pi-worker/dist/worker.mjs"],
        protocol="current-plus-followup",
    )
    base = dict(
        actual,
        product=cases.HISTORY,
        scheduler="absent",
        protocol="historical-controls",
    )
    frozen = dict(
        pins=cases.PINS,
        files={
            name: gate.digest(HERE / (name + ".py"))
            for name in (
                "recovery_run",
                "recovery_capture",
                "recovery_cases",
                "recovery_followup",
                "inventory",
            )
        },
        lock=gate.digest("uv.lock"),
        python=gate.digest(sys.executable),
        node="22.23.0",
        schema="20261220_0293",
        deps={
            name: version(name)
            for name in ("httpx", "httpx2", "psycopg", "pytest", "pydantic")
        },
        schedule_sha256=sha256(
            json.dumps(cases.schedule(), sort_keys=True).encode()
        ).hexdigest(),
        positions=88,
        followups=12,
        attempts=1,
        paid_calls=0,
    )
    common = dict(
        baseline=cases.HISTORY, evidence_sha256=gate.digest(EVIDENCE), freeze=frozen
    )
    reasons = dict(
        product="Exercise the pinned shipment with the original fixture controls mapped by identity.",
        scheduler="Require the independently built worker in this checkout.",
        protocol="Preserve 41 original positions and separate 47 additions plus 12 next-message probes.",
    )
    entry = dict(
        common,
        capabilities=base,
        known=[],
        construction={
            k: {
                base[k]: [] if base[k] == "absent" else ["historical_inputs"],
                actual[k]: [metric],
            }
            for k, metric in dict(
                product="owner", scheduler="worker", protocol="positions"
            ).items()
        },
    )
    require(
        gate.requirements(entry, base) == {"historical_inputs"}
        and gate.requirements(entry, actual) == set(COUNTS),
        "B09 construction",
    )
    plan = dict(
        common,
        inherit=[],
        mode="ablation",
        changes={k: dict(to=actual[k], why=reasons[k]) for k in actual},
        question="Does worker loss leave one truthful outcome, no repeated operation and a usable next Send?",
        prior_work="The archived controls separate interruption from recovery. The earlier 10/40 delivery stop remains separate.",
        success="Each original assertion holds. After each forced loss a new answer survives in the same thread and preserves prior evidence.",
        decision="Report each surface and extension separately. Flag lost or repeated effects before considering release.",
    )
    return actual, frozen, entry, plan


def score(out):
    def load(name):
        return json.loads((out / (name + ".json")).read_text())

    schedule = cases.schedule()
    require(load("collection") == schedule, "B09 retained order")
    require(
        load("worker") == cases.PINS["apps/pi-worker/dist/worker.mjs"]
        and load("fixture") == json.loads((out.parent / "owner.json").read_text()),
        "B09 execution",
    )
    totals = defaultdict(Counter)
    results = []
    for i, case in enumerate(schedule):
        row = load(f"case-{i:02}")
        grade = capture.grade(case, row)
        for kind, value in grade.items():
            if value is not None:
                totals[case["series"] + "/" + kind][value] += 1
        results.append(dict(node=case["node"], **grade))
    require(
        any(r["original"] != "unknown" for r in results), "B09 no exercised positions"
    )
    return dict(totals={k: dict(v) for k, v in totals.items()}, results=results)


def bound(folder):
    gate = srd_research.policy()
    actual, frozen, entry, plan = registration(gate)
    require(
        gate.load(folder / "plan.json") == plan
        and gate.load(folder / "entry.json") == entry
        and gate.load(gate.ROOT / "catalog.json")[FAMILY] == entry,
        "B09 registration",
    )
    gate.validate(entry, plan, actual, frozen)
    history = gate.ROOT / "receipts" / gate.fingerprint(FAMILY, actual, frozen)
    return gate, dict(actual=actual, frozen=frozen, plan=plan, family=FAMILY), history


def owner():
    from scripts.ci_app_database import existing_assignment, verify_assignment

    assignment = existing_assignment()
    verify_assignment(assignment, idle=True)
    return assignment.locator


def child_environment(folder):
    root = folder / "observed" / "isolated" / "empty"
    root.parent.mkdir(mode=0o700)
    root.mkdir(mode=0o700)
    keys = (
        "PATH",
        "HOME",
        "LANG",
        "TMPDIR",
        "DUNGEON_RESEARCH_ROOT",
        "DMB_CI_APP_OWNER_FILE",
        "DMB_CI_APP_DATABASE_URL",
        "LAB9_DATABASE",
        "LAB9_DOCKER",
    )
    return dict(
        {key: os.environ[key] for key in keys if key in os.environ},
        PYTHONDONTWRITEBYTECODE="1",
        DMB_DOTENV_ROOT=str(root),
        B09_FOLDER=str(folder),
        PYTHONPATH="src:.:" + str(HERE),
        PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
    )


def pytest_configure(config):
    """Only the child process launched inside the verified experiment can enable the plugin."""
    import httpx
    import httpx2

    folder = Path(os.environ["B09_FOLDER"])
    gate, metadata, history = bound(folder)
    (receipt,) = history.glob("*.json")
    out = folder / "observed"
    require(
        os.environ.get("DUNGEONMIND_MANAGED_TEST") == "1"
        and gate.load(receipt) == dict(metadata, status="verified", measurements=COUNTS)
        and gate.load(out / "receipt.json") == receipt.stem
        and gate.load(out / "owner.json") == owner(),
        "B09 verified receipt",
    )
    directory = out / "observations"
    directory.mkdir(mode=0o700)

    def deny(*args, **kwargs):
        (out / "network-denied").touch()
        raise RuntimeError("B09 remote transport prohibited")

    stack = ExitStack()
    config.add_cleanup(stack.close)
    from scripts import ci_app_database as database
    from apps.live_control_server.services import pi_world_loop as loop

    assignment = database.existing_assignment

    def checked():
        actual = assignment()
        require(
            actual.locator == gate.load(out / "owner.json"), "B09 fixture assignment"
        )
        immutable_save(directory, "fixture", actual.locator)
        return actual

    stack.enter_context(patch.object(database, "existing_assignment", checked))
    exchange = loop._Worker.exchange
    bundle = "apps/pi-worker/dist/worker.mjs"

    def observed(worker, *args, **kwargs):
        value = exchange(worker, *args, **kwargs)
        if not (directory / "worker.json").exists():
            require(
                loop._BUNDLE == ROOT / bundle
                and worker.process.args[-1] == str(loop._BUNDLE)
                and gate.digest(loop._BUNDLE) == cases.PINS[bundle],
                "B09 live bundle",
            )
            immutable_save(directory, "worker", cases.PINS[bundle])
        return value

    stack.enter_context(patch.object(loop._Worker, "exchange", observed))
    for mod in (httpx, httpx2):
        stack.enter_context(patch.object(mod.HTTPTransport, "handle_request", deny))
        stack.enter_context(
            patch.object(mod.AsyncHTTPTransport, "handle_async_request", deny)
        )
    config.pluginmanager.register(capture.Capture(directory), "b09-capture")


def inventory(gate, out):
    return {
        str(p.relative_to(out)): gate.digest(p)
        for p in out.rglob("*")
        if p.is_file() and p != out / "inventory.json"
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["prepare", "check", "run", "replay"])
    parser.add_argument("folder", type=Path)
    parser.add_argument("--inventory-sha256")
    args = parser.parse_args()
    folder = args.folder.resolve()
    require(not folder.is_relative_to(ROOT), "B09 private external directory")
    if args.mode == "prepare":
        _, _, entry, plan = registration(srd_research.policy())
        folder.mkdir(mode=0o700)
        immutable_save(folder, "entry", entry)
        immutable_save(folder, "plan", plan)
        return
    gate, metadata, history = bound(folder)
    out = folder / "observed"
    directory = out / "observations"
    if args.mode == "replay":
        (receipt,) = history.glob("*.json")
        require(
            gate.digest(out / "inventory.json") == args.inventory_sha256
            and inventory(gate, out) == gate.load(out / "inventory.json")
            and gate.load(receipt)
            == dict(metadata, status="completed", measurements=COUNTS)
            and gate.load(out / "receipt.json") == receipt.stem
            and score(directory) == gate.load(out / "score.json"),
            "B09 replay",
        )
        print(receipt.stem, gate.digest(out / "score.json"))
        return
    require(not out.exists() and not list(history.glob("*.json")), "B09 spent")
    params = (
        FAMILY,
        folder / "plan.json",
        EVIDENCE,
        metadata["actual"],
        metadata["frozen"],
    )
    with gate.experiment(*params, check=True):
        pass
    if args.mode == "check":
        return

    def construct():
        require(
            len(list(history.glob("*.json"))) == 1
            and bound(folder)[1] == metadata
            and len(cases.schedule()) == 88
            and not os.getenv("PYTEST_ADDOPTS")
            and not os.getenv("PYTEST_PLUGINS"),
            "B09 construction",
        )
        immutable_save(out, "owner", owner())
        return COUNTS.copy()

    with gate.experiment(*params, construct=construct) as receipt:
        require(
            gate.load(receipt)
            == dict(metadata, status="verified", measurements=COUNTS),
            "B09 admission",
        )
        immutable_save(out, "receipt", receipt.stem)
        with (out / "pytest.log").open("xb") as log:
            code = subprocess.run(
                [
                    str(Path.home() / ".local/libexec/run_managed_test.py"),
                    "--",
                    sys.executable,
                    "-m",
                    "pytest",
                    "-p",
                    "recovery_run",
                    "-q",
                    "--tb=short",
                    "--import-mode=importlib",
                    "-p",
                    "no:cacheprovider",
                    cases.WORLD,
                    cases.GRAPH,
                ],
                env=child_environment(folder),
                stdout=log,
                stderr=subprocess.STDOUT,
            ).returncode
        immutable_save(out, "exit", code)
        require(
            code in (0, 1)
            and not (out / "network-denied").exists()
            and owner() == gate.load(out / "owner.json"),
            "B09 managed child",
        )
        scores = score(directory)
        require(
            code
            == int(
                any(
                    p["outcome"] == "failed"
                    for i in range(88)
                    for p in gate.load(directory / f"case-{i:02}.json")[
                        "phases"
                    ].values()
                )
            ),
            "B09 inconsistent exit",
        )
        immutable_save(out, "score", scores)
        immutable_save(out, "inventory", inventory(gate, out))
    print(receipt.stem, gate.digest(out / "inventory.json"))


if __name__ == "__main__":
    main()
