"""One-shot local full conversation benchmark, with no-login workers."""

from time import monotonic_ns, sleep
from .entry_clock import START
import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from evals import twm_slices
from . import assembly, measurement, full_report
from .lanes import load
from .readers import save
from .releases import git
from evals.think_with_me import score, journey_replay

HOME = Path.home()
SOURCE = Path(__file__).resolve().parents[2]
OM = "4980fc60796e7e7513f1a985b557369fa14cabed"
EVALUATOR = "9c8398ea2dd8bbd1d746586911f828658a856d75"  # reviewed #8386 before B05


def clean():
    root = Path(os.environ["DUNGEON_RESEARCH_ROOT"]).resolve()
    if (
        git(root, "rev-parse", "HEAD") != OM
        or git(root, "status", "--porcelain", "--", "Research/preflight")
        or git(SOURCE, "status", "--porcelain")
    ):
        raise ValueError("Unexpected registration or dirty lab source")
    return git(SOURCE, "rev-parse", "HEAD")


def prepare(root):
    lab = root / "lab"
    base, candidate = twm_slices.SLICE_FIVE
    pins = assembly.plans(
        SOURCE, lab, baseline=base, candidate=candidate, harness=EVALUATOR
    )
    with ThreadPoolExecutor(3) as pool:
        list(
            pool.map(
                lambda arm: assembly.invoke(lab, arm, "check"),
                (*assembly.ARMS, "supplemental"),
            )
        )
    return pins


def child(root, name, args, stack):
    log = stack.enter_context((root / (name + ".log")).open("x"))
    env = assembly.environment(SOURCE)
    env["TMPDIR"] = str(root)
    return subprocess.Popen(
        [
            sys.executable,
            "-m",
            "evals.conversation_first.lanes",
            str(root),
            name,
            str(args.seed.resolve()),
            str(args.migrations.resolve()),
            str(args.settings.resolve()),
        ],
        stdout=log,
        stderr=subprocess.STDOUT,
        env=env,
        cwd=SOURCE,
    )


def closed(folder, cases, *, journey=False):
    try:
        if journey:
            fixture = load(folder / "fixture.json")
            if not all(
                load(folder / (k + "-removed.json")) == fixture[k]
                for k in ("app", "core")
            ):
                return False
        elif load(folder / "removed.json") != load(folder / "clone.json"):
            return False
        rows = load(folder / "delivery.json")
        return [r["case"] for r in rows] == cases and all(
            r["turn_id"] and r["evidence"] for r in rows
        )
    except (FileNotFoundError, json.JSONDecodeError):
        return False


def collect(root, children):
    lab = root / "lab"
    jobs = []

    def release(name):
        if children[name].poll() is not None:
            raise RuntimeError("Inactive lane " + name)
        (root / (name + ".release")).touch(exist_ok=False)

    def completed(name):
        code = children[name].wait()
        if code or not (root / (name + ".closed")).exists():
            raise RuntimeError("Stopped " + name)

    with ThreadPoolExecutor(1) as short, ThreadPoolExecutor(3) as pool:
        release("pair")
        full_report.pair_review.order(root, list(score.messages())[10:], False)
        for block in range(11):
            cases = [k for k, _ in full_report.admission.schedule()[block]]
            while True:
                stopped = children["pair"].poll() is not None
                if all(
                    closed(lab / a / "run" / f"group-{block:02}", cases)
                    for a in assembly.ARMS
                ):
                    break
                if stopped:
                    raise RuntimeError("Pair stopped before group closure")
                sleep(0.08)
            queue = short if block < 10 else pool
            jobs.append(queue.submit(full_report.pair_batch, root, block, False))
            print("Closed paired group", block, flush=True)
        completed("pair")
        for arm in assembly.ARMS:
            full_report.receipt(lab, arm)
        release("journey")
        groups, _ = journey_replay.supplemental_worlds.schedule("node")
        iterator = enumerate(groups.values())
        for start, end in full_report.BOUNDS:
            batch = []
            count = start
            while count < end:
                index, group = next(iterator)
                batch.append((index, group))
                count += len(group)
            if count != end:
                raise ValueError("Split conversation")
            while True:
                stopped = children["journey"].poll() is not None
                if all(
                    closed(
                        lab / "supplemental/run" / f"group-{i:02}",
                        [t["id"] for t in steps],
                        journey=True,
                    )
                    for i, steps in reversed(batch)
                ):
                    break
                if stopped:
                    raise RuntimeError("Incomplete journey")
                sleep(0.08)
            jobs.append(pool.submit(full_report.early_recall, root, start, batch))
            print("Closed recall positions", end, flush=True)
        completed("journey")
        full_report.receipt(lab, "supplemental")
        _, rows = journey_replay.replay(lab / "supplemental/run")
        print("Closed 99 positions, completing blind review", flush=True)
        jobs.append(pool.submit(full_report.journey_batch, root, rows, True, False))
        for job in jobs:
            job.result()


def verify(root):
    data = full_report.report(root)
    timing = load(root / "timing.json")
    if (
        data["inputs"]["start"] != timing["start"]
        or load(root / "report.json") != data
        or (root / "report.md").read_text() != full_report.summary(data)
        or score.binding(data) != timing["report"]
        or measurement.breakdown(
            timing["start"],
            timing["end"],
            [measurement.Interval(**r) for r in data["intervals"]],
        )
        != timing["elapsed"]
    ):
        raise ValueError("Report or clock changed")
    return timing


def run(root, args):
    head = clean()
    children = {}
    with ExitStack() as stack:
        try:
            for name in ("pair", "journey"):
                children[name] = child(root, name, args, stack)
            pins = prepare(root)
            for name, p in children.items():
                while not (root / (name + ".ready")).exists():
                    if p.poll() is not None:
                        raise RuntimeError("Construction failed: " + name)
                    sleep(0.1)
            if clean() != head:
                raise ValueError("Harness changed")
            save(
                root / "inputs.json",
                dict(head=head, evaluator=EVALUATOR, gate=OM, pins=pins, start=START),
            )
            print("Ready", round((monotonic_ns() - START) / 1e9, 2), flush=True)
            if args.check:
                return
            collect(root, children)
        finally:
            if any(p.poll() is None for p in children.values()):
                (root / "abort").touch()
            for p in children.values():
                p.wait()
    data = full_report.report(root)
    digest = full_report.seal(root, data)
    end = monotonic_ns()
    elapsed = measurement.breakdown(
        START, end, [measurement.Interval(**r) for r in data["intervals"]]
    )
    save(
        root / "timing.json", dict(start=START, end=end, report=digest, elapsed=elapsed)
    )
    print(full_report.summary(data), elapsed, flush=True)
    if not elapsed["under_minute"]:
        raise RuntimeError("Exceeded orchestration target")


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--run", action="store_true")
    mode.add_argument("--verify", type=Path)
    parser.add_argument(
        "--seed",
        type=Path,
        default=HOME / "Projects/.codex/buddy-check.IJ3t6t/tmp3t13ku51",
    )
    parser.add_argument(
        "--migrations",
        type=Path,
        default=HOME / "Projects/.cache/uv/git-v0/checkouts/7e0a70350d1986f8/a27f6e7",
    )
    parser.add_argument(
        "--settings",
        type=Path,
        default=HOME / "Projects/DungeonOverMind/DungeonMindBuddy/.env",
    )
    args = parser.parse_args()
    if "DUNGEON_RESEARCH_ROOT" not in os.environ:
        os.environ["DUNGEON_RESEARCH_ROOT"] = str(SOURCE.parent / "DungeonOverMind")
    os.environ.setdefault(
        "DMB_BENCHMARK_CHROMIUM",
        str(
            HOME
            / ".cache/ms-playwright/chromium_headless_shell-1243/chrome-headless-shell-linux64/chrome-headless-shell"
        ),
    )
    if args.verify:
        print(verify(args.verify.resolve()))
        return
    root = Path(tempfile.mkdtemp(prefix="conversation-full-")).resolve()
    print(root, flush=True)
    try:
        run(root, args)
    except BaseException:
        if not (root / "timing.json").exists():
            save(
                root / "interrupted.json",
                dict(
                    start=START,
                    stop=monotonic_ns(),
                    attempted=[
                        str(p.relative_to(root))
                        for p in root.glob("lab/*/run/group-*/*/request.json")
                    ],
                    retry=False,
                ),
            )
        raise


if __name__ == "__main__":
    main()
