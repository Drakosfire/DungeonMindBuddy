"""One registered local B05 diagnostic. No retry, resume, hosted or sealed path."""

import argparse
import asyncio
from contextlib import contextmanager, ExitStack
from multiprocessing import get_context
import os
import signal
from pathlib import Path
from time import monotonic

from evals.buddy_benchmark.artifacts import immutable_save as save
from evals.creative_partner import home_run, suite
from evals.think_with_me import admission, pi_capture, worker
from evals.think_with_me.reload_evidence import load
from evals.think_with_me.supplemental_run import unused
from . import authoring_cohort as lab, authoring_turn as turn

READY_SECONDS = 300
FINISH_SECONDS = 900
FAMILY = "buddy-block-editor-674202b"
EVIDENCE = admission.ROOT / "evals/families/agency-2026-12-21.md"
BASE = dict(
    apps="89ae9603746bb3abcb1da39a12c5120ce9bec29e",
    src="649d20ef127db73bccee30fe57922a88cf9fcf45",
    controller="jev-1.14.0",
    writer="gpt-6-luna",
    history="seven-serial-executions",
    surface="world-build-adventure",
    retrieval="fresh-world-readonly-core",
)
METRICS = dict(
    apps=["scheduler_roundtrip", "monitored_tables"],
    src=["app_clone"],
    controller=["controller_ready"],
    writer=["writer_ready"],
    history=["empty_thread", "sends"],
    surface=["browser_ready", "starters"],
    retrieval=["readonly_core"],
)


def identity(gate, bundle):
    actual, frozen = home_run.identity(gate, bundle)
    from evals.think_with_me import mount

    mount.require_static(frozen["bundle"])
    jobs = lab.schedule()
    budgets = []
    for job in jobs:
        with turn._scope(job["position"]):
            budgets.append(home_run.home_wire.LIMIT)
    if budgets != [27] * 54:
        raise ValueError("Unexpected B05 budget")
    actual.update(
        history="54-independent-editor-copies",
        surface="world-unmarked-editor",
        retrieval="fresh-world-readonly-core",
    )
    frozen.update(
        cases=suite.binding(lab.matrix()),
        schedule=suite.binding(jobs),
        sends=len(jobs),
        max_requests_per_send=budgets,
        max_reviews=2,
        readiness_seconds=READY_SECONDS,
        finish_seconds=FINISH_SECONDS,
        app_schema="20261220_0293",
        core_schema="0029_deletion_decision",
    )
    return actual, frozen


def registration(gate, actual, frozen):
    common = dict(
        baseline="B04-World-674202b",
        evidence_sha256=gate.digest(EVIDENCE),
        freeze=frozen,
    )
    changes = dict(
        history="Three fresh repetitions per eligible editor choice with independent Save and Dismiss copies.",
        surface="Exercise the Arrival fixture on unmarked Build and Adventure editors including caret and selection.",
    )
    entry = dict(
        common,
        capabilities=BASE,
        known=[],
        construction={
            k: {v: METRICS[k] for v in sorted({BASE[k], actual[k]})} for k in BASE
        },
    )
    plan = dict(
        common,
        mode="ablation",
        inherit=["apps", "src", "controller", "writer", "retrieval"],
        changes={k: dict(to=actual[k], why=v) for k, v in changes.items()},
        question="Does the World editor offer the requested block, save and reopen it safely and leave originals intact on dismissal or discussion?",
        prior_work="B04 verified Build recovery and observed a missing Adventure offer. Its fixtures never tested the block matrix.",
        decision="Identify intent, owner, placement, persistence, disclosure and delivery failures independently. No promotion or causal claim.",
        success="Retain 54 original attempts across ten of eighteen combinations or the exact stopped prefix. Keep unavailable routes and human judgments explicit.",
        repeat_reason="First pinned application study of these editor fixtures. No replays.",
    )
    return entry, plan


def admitted(gate, plan, bundle):
    actual, frozen = identity(gate, bundle)
    entry, expected = registration(gate, actual, frozen)
    if (
        gate.load(plan) != expected
        or gate.load(gate.ROOT / "catalog.json")[FAMILY] != entry
    ):
        raise ValueError("Unreviewed B05 plan or catalog")
    return dict(family=FAMILY, actual=actual, frozen=frozen, plan=expected)


def require_receipt(gate, receipt, expected, counts):
    folder = (
        gate.ROOT
        / "receipts"
        / gate.fingerprint(FAMILY, expected["actual"], expected["frozen"])
    )
    if (
        receipt.parent != folder
        or receipt.suffix != ".json"
        or not (folder / "running").is_dir()
        or gate.load(receipt) != dict(expected, status="verified", measurements=counts)
    ):
        raise ValueError("Missing or changed verified B05 receipt")


def _child(channel, args, position, expected):
    os.umask(0o077)
    gate = admission.policy()
    job = lab.schedule()[position]
    root = args.output / f"member-{position}"
    with channel, pi_capture.bind_workers(expected_scheduler=home_run.SCHEDULER):
        if admitted(gate, args.plan, args.bundle) != expected:
            raise ValueError("Changed worker identity")
        counts = asyncio.run(worker.clients())
        with turn.member(args.templates, args.bundle, root, job["position"]) as active:
            session, journey, wire = active
            history = load(root / "sample", "thread")
            counts.update(
                monitored_tables=len(session[0].journal.tables),
                sends=len(lab.schedule()),
                readonly_core=1,
                app_clone=1,
                browser_ready=int(session[3].poll() is None),
                empty_thread=int(not history["turns"]),
                starters=int(bool(load(root, "fixture")["work"]["object_id"])),
            )
            channel.send((counts, history["active_conversation_id"]))
            receipt = channel.recv()
            _release(gate, receipt, expected, counts, args, position, session[3], wire)
            (root / "released").touch(exist_ok=False)
            lab.record(session, journey, wire, root, job)
        save(root, "verified-member", lab.audit(root, job))


def _release(gate, receipt, expected, counts, args, position, browser, wire):
    if receipt is None:
        raise ValueError("Unreleased worker")
    if admitted(gate, args.plan, args.bundle) != expected:
        raise ValueError("B05 inputs changed before dispatch")
    require_receipt(gate, receipt, expected, counts)
    if position:
        previous = [args.output / f"member-{i}" for i in range(position)]
        prior = lab.audit_batch(previous)
        if len(prior) != position or lab.stopped(prior[-1]):
            raise ValueError("Missing previous B05 evidence")
    seen = set()
    for i in range(position + 1):
        root = args.output / f"member-{i}"
        fixture = load(root, "fixture")
        ids = (
            fixture["work"]["object_id"],
            fixture["app"]["database"],
            fixture["core"]["database"],
            load(root / "sample", "thread")["active_conversation_id"],
        )
        for identity in ids:
            if not identity or identity in seen:
                raise ValueError("Reused B05 fixture before Send")
            seen.add(identity)
    if wire.used or wire.active is not None or wire.refused:
        raise ValueError("Provider attempt before release")
    require_receipt(gate, receipt, expected, counts)
    if browser.poll() is not None:
        raise ValueError("Closed browser before release")


def _finish(process, seconds):
    process.join(seconds)
    if not process.is_alive():
        return
    # Interrupt only this spawned child. Allow its browser and clone contexts to unwind.
    try:
        os.kill(process.pid, signal.SIGINT)
    except ProcessLookupError:
        pass
    process.join(60)
    if process.is_alive():
        process.terminate()
        process.join(10)
    if process.is_alive():
        process.kill()
        process.join(10)
    raise TimeoutError(
        "B05 worker exceeded deadline. Verify cleanup and preserve the attempt."
    )


@contextmanager
def ready(args, position, expected, seen):
    ctx = get_context("spawn")
    parent, child = ctx.Pipe()
    process = ctx.Process(target=_child, args=(child, args, position, expected))
    process.start()
    child.close()
    wait = 10
    try:
        if not parent.poll(READY_SECONDS):
            raise TimeoutError("B05 readiness deadline exceeded")
        counts, thread = parent.recv()
        if not thread or thread in seen:
            raise ValueError("Reused B05 conversation")
        seen.add(thread)
        wait = FINISH_SECONDS
        yield parent, counts
    finally:
        parent.close()
        _finish(process, wait)
    if process.exitcode:
        raise ValueError(f"B05 member {position} failed")


def execute(args):
    gate = admission.policy()
    actual, frozen = identity(gate, args.bundle)
    if args.mode == "prepare":
        entry, plan = registration(gate, actual, frozen)
        save(args.plan.parent, "registration", entry)
        save(args.plan.parent, args.plan.stem, plan)
        return
    expected = admitted(gate, args.plan, args.bundle)
    if (actual, frozen) != (expected["actual"], expected["frozen"]):
        raise ValueError("Unstable B05 inputs")
    params = FAMILY, args.plan, EVIDENCE, actual, frozen
    if args.mode == "check":
        with gate.experiment(*params, check=True):
            return
    if args.mode != "run" or not args.output or not args.templates:
        raise ValueError("Missing private output or template pins")
    folder = gate.ROOT / "receipts" / gate.fingerprint(FAMILY, actual, frozen)
    unused(folder, gate)
    args = argparse.Namespace(**vars(args))
    args.templates = gate.load(args.templates)
    seen = set()
    roots = []
    with ExitStack() as first:
        workers = []

        def construct():
            statuses = [gate.load(f)["status"] for f in folder.glob("*.json")]
            if statuses.count("started") != 1 or set(statuses) - {"started", "blocked"}:
                raise ValueError("Duplicate B05 run")
            args.output.mkdir(mode=0o700, exist_ok=False)
            workers.append(first.enter_context(ready(args, 0, expected, seen)))
            return workers[0][1]

        with gate.experiment(*params, construct=construct) as receipt:
            counts = workers[0][1]
            require_receipt(gate, receipt, expected, counts)
            save(
                args.output,
                "verified",
                dict(id=receipt.stem, receipt=gate.load(receipt)),
            )
            for i, job in enumerate(lab.schedule()):
                start = monotonic()
                with first if i == 0 else ExitStack() as stack:
                    channel, measured = (
                        workers.pop()
                        if i == 0
                        else stack.enter_context(ready(args, i, expected, seen))
                    )
                    if measured != counts:
                        raise ValueError("Changed B05 readiness")
                    channel.send(receipt)
                roots.append(args.output / f"member-{i}")
                latest = lab.audit_batch(roots)[-1]
                save(
                    roots[-1],
                    "closure",
                    dict(
                        seconds_since_release_or_setup=monotonic() - start,
                        job=job,
                        status=latest["decision"]["status"],
                    ),
                )
                print(
                    "Closed",
                    i,
                    job["position"]["id"],
                    latest["decision"]["status"],
                    flush=True,
                )
                if lab.stopped(latest):
                    raise ValueError("B05 original changed before review")


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("prepare", "check", "run"))
    for name in ("bundle", "plan", "output", "templates"):
        parser.add_argument("--" + name, type=Path, required=name in {"bundle", "plan"})
    execute(parser.parse_args())
