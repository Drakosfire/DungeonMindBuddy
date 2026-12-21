"""Pinned single-product Creative Partner assessment. See home.md."""

import argparse
import asyncio
from contextlib import ExitStack, contextmanager
from importlib import import_module
import os
from pathlib import Path
import shutil
import sys
from unittest.mock import patch

from evals.buddy_benchmark import workflow
from evals.buddy_benchmark.artifacts import immutable_save as save
from evals.think_with_me import admission as a, pi_capture, worker
from evals.think_with_me.reload_evidence import load
from evals.think_with_me.supplemental_run import LOCAL, inventory, ledger, unused
from . import home, home_lab, home_wire, suite

FAMILY = "buddy-partner-home-674202b"
PRODUCT = "674202bd304d548134841920d44e0b625ca7c412"
SCHEDULER = "77ffb980388149eff00b730d914dacd824cbbb393c7a461eb3354a0f4b2f160d"
EVIDENCE = suite.ROOT / "baseline-2026-12-21.md"


def identity(gate, bundle):
    workflow.verify_capture_environment(LOCAL)
    node = Path(os.environ["DMB_BENCHMARK_NODE"]).resolve()
    actual, frozen = a.inspect(gate)
    if (
        Path.cwd().resolve() != a.ROOT.resolve()
        or a.git("status", "--porcelain", "--untracked-files=all")
        or a.git("show", "-s", "--format=%P", "HEAD") != PRODUCT
        or any(
            not p.startswith("evals/")
            for p in a.git("diff", "--name-only", PRODUCT, "HEAD").splitlines()
        )
        or gate.digest(a.ROOT / "apps/pi-worker/dist/worker.mjs") != SCHEDULER
        or node != Path(shutil.which("node") or "").resolve()
        or (actual["controller"], actual["writer"]) != ("jev-1.14.0", "gpt-6-luna")
    ):
        raise ValueError("Unbound Buddy product or dependencies")
    actual.update(
        surface="mounted-empty-Home",
        history="18-independent-threads",
        retrieval="empty-world-readonly-core",
    )
    driver = Path(os.environ["DMB_BENCHMARK_PLAYWRIGHT"]).resolve()
    frozen.update(
        product=PRODUCT,
        overlay=a.git("rev-parse", "HEAD^{tree}"),
        evals=a.git("rev-parse", "HEAD:evals"),
        gate=gate.digest(gate.ROOT / "gate.py"),
        python=gate.digest(sys.executable),
        dependencies={
            name: inventory(Path(import_module(name).__file__).resolve().parent)
            for name in (
                "generationengine",
                "openai",
                "httpx",
                "httpx2",
                "dungeonmind",
                "worldkeeper",
            )
        },
        node=gate.digest(node),
        chromium=gate.digest(os.environ["DMB_BENCHMARK_CHROMIUM"]),
        playwright=inventory(driver),
        driver=inventory(driver.parent / "playwright-core"),
        scheduler=SCHEDULER,
        bundle=inventory(bundle),
        local=LOCAL,
        schedule=suite.binding(home.schedule()),
        cases=suite.CASES_SHA256,
        sends=28,
        max_requests_per_send=home_wire.LIMIT,
    )
    return actual, frozen


def registration(gate, actual, frozen):
    reference = dict(
        writer="gpt-6-luna",
        apps="absent",
        src="absent",
        controller="absent",
        surface="absent",
        history="supplied_role_history",
        retrieval="absent",
    )
    metrics = dict(
        writer=["writer_ready"],
        apps=["scheduler_roundtrip", "monitored_tables"],
        src=["app_clone"],
        controller=["controller_ready"],
        surface=["browser_ready"],
        history=["empty_thread", "groups", "sends"],
        retrieval=["readonly_core"],
    )
    why = dict(
        apps="Measure the ordinary Buddy World host and Pi worker.",
        src="Require shipped persistence, permissions and evidence handling.",
        controller="Use production intent selection before writing.",
        surface="Observe the actual Home composer, reply and reload.",
        history="Use persisted original turns, including the two continuous stories.",
        retrieval="Leave normal reads available in a fresh empty World.",
    )
    common = dict(
        baseline="creative-partner-v1-supplied-context",
        evidence_sha256=gate.digest(EVIDENCE),
        freeze=frozen,
    )
    entry = dict(
        common,
        capabilities=reference,
        known=[],
        construction={
            k: {
                v: [] if v == "absent" else metrics[k]
                for v in sorted({reference[k], actual[k]})
            }
            for k in actual
        },
    )
    plan = dict(
        common,
        mode="ablation",
        inherit=["writer"],
        changes={k: dict(to=actual[k], why=v) for k, v in why.items()},
        question="Can a GM use the 28 contributions through Buddy Home with the original synthetic backgrounds?",
        prior_work="The supplied-context writer earned 20 Keep, 5 Edit, 3 Replace and three intact contrasts. It bypassed product delivery and retrieval.",
        decision="Identify first repairs and delivery failures separately. No promotion, hosted claim or causal attribution.",
        success="Preserve 28 positions, eight intact-pair decisions, two endings, control incidents and visible/durable evidence. Require 24 matching original usability ratings to interpret.",
        repeat_reason="First Home measurement of the open v1 inputs. One original attempt per reachable position.",
    )
    return entry, plan


def capture(session, root, group, wire):
    mounted = session[0]
    journal = mounted.journal.capture

    @contextmanager
    def bounded(path):
        with journal(path):
            if path.name == "final-reload":
                yield
            else:
                with wire.turn(path.name):
                    yield

        if path.name != "final-reload":
            bind(path)

    requests = []

    def bind(path):
        key = path.name
        source = load(path, "request")
        if source != load(path, "browser")["submission"]:
            raise ValueError("Submission mismatch")
        calls = load(path, "provider-calls")
        proof = home_wire.verify(
            load(wire.folder / key, "requests"),
            calls,
            load(path, "context-trace")["body"]["attempts"][0]["observations"],
        )
        save(path, "provider-binding", proof)
        requests.append(source)

    with patch.object(mounted.journal, "capture", bounded):
        sent = home.record(session, root, group)
    ledger(root, mounted.record, sent)
    return load(root, "final-history"), load(root, "delivery"), requests


def execute(args):
    gate = a.policy()
    actual, frozen = identity(gate, args.bundle)
    entry, plan = registration(gate, actual, frozen)
    if args.mode == "prepare":
        save(args.plan.parent, "registration", entry)
        save(args.plan.parent, args.plan.stem, plan)
        return
    if (
        gate.load(args.plan) != plan
        or gate.load(gate.ROOT / "catalog.json")[FAMILY] != entry
    ):
        raise ValueError("Unreviewed registration or plan")
    if args.mode == "check":
        with gate.experiment(FAMILY, args.plan, EVIDENCE, actual, frozen, check=True):
            return
    if args.mode != "run" or not args.output or not args.templates:
        raise ValueError("Expected private output and templates")
    groups = home.schedule()
    folder = gate.ROOT / "receipts" / gate.fingerprint(FAMILY, actual, frozen)
    unused(folder, gate)
    pins = gate.load(args.templates)
    seen = set()
    wire = home_wire.Wire(args.output / "wire")
    captures = []
    with ExitStack() as stack:
        stack.enter_context(wire.observe())
        stack.enter_context(pi_capture.bind_workers(expected_scheduler=SCHEDULER))
        first = ExitStack()
        stack.enter_context(first)

        def open_one(i, local):
            path = args.output / f"group-{i:02}"
            return local.enter_context(
                home_lab.open_group(pins, args.bundle, path, groups[i], seen)
            ), path

        def construct():
            statuses = [gate.load(p)["status"] for p in folder.glob("*.json")]
            if statuses.count("started") != 1 or set(statuses) - {"started", "blocked"}:
                raise ValueError("Duplicate schedule")
            args.output.mkdir(mode=0o700, exist_ok=False)
            counts = asyncio.run(worker.clients())
            session, path = open_one(0, first)
            ready.append((session, path))
            return dict(
                counts,
                monitored_tables=len(session[0].journal.tables),
                groups=len(groups),
                sends=sum(map(len, groups)),
                app_clone=1,
                readonly_core=1,
                browser_ready=1,
                empty_thread=1,
            )

        ready = []
        with gate.experiment(
            FAMILY, args.plan, EVIDENCE, actual, frozen, construct=construct
        ) as receipt:
            verified = gate.load(receipt)
            if (
                verified["status"] != "verified"
                or verified["family"] != FAMILY
                or verified["actual"] != actual
                or verified["frozen"] != frozen
                or verified["plan"] != plan
                or identity(gate, args.bundle) != (actual, frozen)
            ):
                raise ValueError("Unverified worker")
            save(args.output, "verified", dict(id=receipt.stem, receipt=verified))
            for i, group in enumerate(groups):
                with first if i == 0 else ExitStack() as local:
                    session, path = ready.pop() if i == 0 else open_one(i, local)
                    captures.append(capture(session, path, group, wire))
                print("Closed", i, flush=True)
            records, vetoes = home.project(captures)
            save(args.output, "records", records)
            save(args.output, "delivery-vetoes", vetoes)
            stack.close()


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("prepare", "check", "run"))
    for key in ("bundle", "plan", "templates", "output"):
        parser.add_argument("--" + key, type=Path, required=key in ("bundle", "plan"))
    execute(parser.parse_args())
