"""Private child processes. Use the ordinary launchers and their existing receipt locks."""

from contextlib import ExitStack
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
from time import monotonic, sleep

from dotenv import dotenv_values
from evals import twm_slices
from evals.buddy_benchmark.artifacts import immutable_save, row_inventory
from evals.buddy_benchmark.cohort_capture import readonly
from evals.think_with_me import admission
from .assembly import ARMS, environment, interpreter
from .lab import templates, APP_DSN, CORE_DSN


def load(path):
    return json.loads(path.read_bytes())


def recipes(lab, seed):
    gate = admission.policy()
    common = dict(seed)
    for key, variable in (("app", APP_DSN), ("core", CORE_DSN)):
        rows = row_inventory(
            os.environ[variable], readonly=readonly, project_in_database=True
        )
        immutable_save(lab, key, rows)
        path = lab / (key + ".json")
        common[key] = dict(
            seed[key], inventory=dict(path=str(path), sha256=gate.digest(path))
        )
    inputs = {a: load(lab / a / "input.json") for a in ARMS}
    products = load(lab / "control/plan.json")["freeze"]["products"]
    signatures = []
    for a, peer in zip(ARMS, reversed(ARMS), strict=True):
        pair = dict(arm=a, first="control", peer_plan=inputs[peer]["pins"]["plan"])
        spec = dict(inputs[a], **common, pair=pair)
        signatures.append(twm_slices.matched(spec, a, products))
        immutable_save(lab / a, "recipe", spec)
    if signatures[0] != signatures[1]:
        raise ValueError("Unmatched ordinary builds")


def spawn(stack, lab, arm, config, channel=None):
    root = lab / arm
    cwd = lab / (arm + "-src")
    env = environment(cwd)
    for k in (APP_DSN, CORE_DSN, "DMB_MANAGED_WORLD_DATA_ROOT"):
        env[k] = os.environ[k]
    env.update(config)
    build = load(lab / ("candidate" if arm == "supplemental" else arm) / "build.json")
    pin = build["browser_capture"]["bundle_inventory"]
    env.update(
        DMB_BENCHMARK_STATIC_PIN=pin["path"], DMB_BENCHMARK_STATIC_SHA=pin["sha256"]
    )
    for key in (
        "DMB_BENCHMARK_BROWSER_TMPDIR",
        "DUNGEONMIND_LIVE_SESSION_DIR",
        "DUNGEONMIND_WORLD_GRAPH_ROOT",
    ):
        (root / key).mkdir(mode=0o700)
        env[key] = str(root / key)
    plan = str(root / "plan.json")
    out = str(root / "run")
    if arm == "supplemental":
        bundle = load(lab / "candidate/build.json")["browser_capture"]["bundle"]
        args = [
            "evals.think_with_me.supplemental_run",
            "run",
            "--series",
            "static",
            "--plan",
            plan,
            "--bundle",
            bundle,
            "--templates",
            str(root / "templates.json"),
            "--output",
            out,
        ]
        fds = ()
    else:
        fds = (channel.fileno(),)
        args = [
            "evals.twm_slices",
            str(lab / "pair.json"),
            arm,
            plan,
            "--dispatch-pair",
            str(root / "recipe.json"),
            out,
            str(fds[0]),
        ]
    log = stack.enter_context((root / "worker.log").open("x"))
    return subprocess.Popen(
        [
            interpreter(arm),
            str(Path(__file__).with_name("provider_wait.py")),
            str(root / "wait.jsonl"),
            *args,
        ],
        cwd=cwd,
        env=env,
        stdout=log,
        stderr=subprocess.STDOUT,
        pass_fds=fds,
    )


def dispatch(lab, paired, config):
    (lab / ("pair.once" if paired else "journey.once")).touch(exist_ok=False)
    with ExitStack() as stack:
        workers = {}
        try:
            if paired:
                channels = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
                for ch in channels:
                    stack.enter_context(ch)
                for arm, ch in zip(ARMS, channels, strict=True):
                    workers[arm] = spawn(stack, lab, arm, config, ch)
                    ch.close()
            else:
                workers["supplemental"] = spawn(stack, lab, "supplemental", config)
            end = monotonic() + 7200
            codes = {
                a: p.wait(timeout=max(1, end - monotonic())) for a, p in workers.items()
            }
            immutable_save(lab, "pair-exit" if paired else "journey-exit", codes)
            if any(codes.values()):
                raise RuntimeError(f"Inspect closed or interrupted workers {codes}")
        finally:
            for p in workers.values():
                if p.poll() is None:
                    p.kill()
                    p.wait()


def settings(path):
    cfg = dotenv_values(path, interpolate=False)
    names = (
        "OPENAI_API_KEY",
        "TYPESAFE_JEV_API_KEY",
        "DUNGEONBUDDY_OPENAI",
        "DUNGEONBUDDY_JEV_TOKENIZER_FILE",
    )
    if not all(cfg.get(k) for k in names[:2]):
        raise ValueError("Missing benchmark provider settings")
    return {k: cfg[k] for k in names if cfg.get(k)}


def lane(root, name, seed, migrations, envfile):
    lab = root / "lab"
    paired = name == "pair"
    if name not in ("pair", "journey"):
        raise ValueError("Unknown lane")
    config = settings(envfile)
    with templates(
        seed, migrations, root / (name + "-workspace"), paired=paired
    ) as pins:
        (root / (name + ".ready")).touch(exist_ok=False)
        deadline = monotonic() + 7200
        while not (root / (name + ".release")).exists():
            if (root / "abort").exists() or monotonic() > deadline:
                raise RuntimeError("Unreleased worker")
            sleep(0.1)
        if paired:
            recipes(lab, pins)
        else:
            immutable_save(lab / "supplemental", "templates", pins)
        if (root / "abort").exists() or monotonic() > deadline:
            raise RuntimeError("Unreleased worker")
        dispatch(lab, paired, config)
    (root / (name + ".closed")).touch(exist_ok=False)


if __name__ == "__main__":
    lane(Path(sys.argv[1]), sys.argv[2], *map(Path, sys.argv[3:]))
