"""Prepare plans for review from installed prerequisites. Never dispatch."""

from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from .releases import prepare

ARMS = ("control", "candidate")


def environment(folder):
    # No live credentials or database connections in a build process.
    env = {
        key: os.environ[key]
        for key in (
            "HOME",
            "PATH",
            "LANG",
            "LC_ALL",
            "DUNGEON_RESEARCH_ROOT",
            "DMB_BENCHMARK_CHROMIUM",
        )
        if key in os.environ
    }
    env.update(
        DMB_BENCHMARK_NODE=str(Path(shutil.which("node") or "").resolve(strict=True)),
        DMB_BENCHMARK_PLAYWRIGHT=str(
            folder / "apps/live-control-ui/node_modules/playwright"
        ),
        PYTHONPATH="src:.",
        PYTHONDONTWRITEBYTECODE="1",
        TMPDIR=str(folder.parent),
        DMB_AGENT_GRAPH_AUTH_MODE="local_operator",
        DMB_AGENT_GRAPH_AUTH_ENVIRONMENT="local",
        DMB_DEPLOYMENT_ENVIRONMENT="local",
        DMB_AUTH_MODE="local_operator",
    )
    return env


def interpreter(arm):
    if arm not in (*ARMS,"supplemental"):
        raise ValueError("Unknown arm")
    return os.environ["DMB_SLICE_FIVE_PYTHON"] if arm=="control" else sys.executable


def build(lab, arm):
    folder = lab / (arm + "-src")
    env = environment(folder)
    if arm in ARMS:
        from evals.twm_slices import SLICE_FIVE

        catalog = json.loads(
            (
                Path(env["DUNGEON_RESEARCH_ROOT"]) / "Research/preflight/catalog.json"
            ).read_bytes()
        )
        env["DMB_LOCAL_UI_DIGEST"] = catalog["buddy-think-slices-" + SLICE_FIVE[1]][
            "freeze"
        ]["products"]["candidate"]["bundle"]
    with (lab / (arm + ".log")).open("x") as log:
        for app in ("pi-worker", "live-control-ui"):
            subprocess.run(
                [
                    "npm",
                    "ci",
                    "--ignore-scripts",
                    "--offline",
                    "--no-audit",
                    "--no-fund",
                ],
                cwd=folder / "apps" / app,
                env=env,
                stdout=log,
                stderr=subprocess.STDOUT,
                check=True,
            )
        if arm == "supplemental":
            subprocess.run(
                ["npm", "run", "build"],
                cwd=folder / "apps/pi-worker",
                env=env,
                stdout=log,
                stderr=subprocess.STDOUT,
                check=True,
            )
            return
        subprocess.run(
            [
                interpreter(arm),
                "-m",
                "evals.twm_slice_build",
                str(lab / arm),
                "--registered-reads",
                "--single-loop",
                "--max-reviews",
                "2",
            ],
            cwd=folder,
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
        )


def invoke(lab, arm, mode):
    if mode not in ("prepare", "check") or arm not in (*ARMS, "supplemental"):
        raise ValueError("Unknown offline operation")
    folder = lab / (arm + "-src")
    plan = lab / arm / "plan.json"
    if arm == "supplemental":
        bundle = json.loads((lab / "candidate/build.json").read_bytes())[
            "browser_capture"
        ]["bundle"]
        cmd = [
            "evals.think_with_me.supplemental_run",
            mode,
            "--series",
            "static",
            "--plan",
            str(plan),
            "--bundle",
            bundle,
        ]
    else:
        cmd = ["evals.twm_slices", str(lab / "pair.json"), arm, str(plan)]
        if mode == "prepare":
            cmd.append("--prepare")
        elif mode == "check":
            cmd.extend(["--bind-build", str(lab / arm)])

    subprocess.run(
        [interpreter(arm), "-m", *cmd], env=environment(folder), cwd=folder, check=True
    )


def plans(root, lab, *, baseline, candidate, harness):
    from evals.twm_slices import BASE, SIX_REPORT
    from evals.think_with_me.supplemental_run import PRODUCT, PRIOR

    if (baseline, candidate) != (PRIOR["revision"], PRODUCT["revision"]):
        raise ValueError("No supplemental contract for these releases")
    lab = lab.resolve()
    pins = prepare(root, lab, baseline, candidate, harness, reference=BASE)
    arms = (*ARMS, "supplemental")
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(lambda a: build(lab, a), arms))
        spec = {
            arm: json.loads((lab / arm / "release.json").read_bytes()) for arm in ARMS
        }
        spec["evidence"] = SIX_REPORT
        with (lab / "pair.json").open("x") as out:
            json.dump(spec, out, sort_keys=True)
        (lab / "supplemental").mkdir(mode=0o700)
        list(pool.map(lambda a: invoke(lab, a, "prepare"), arms))
    return pins
