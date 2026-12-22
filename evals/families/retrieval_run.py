"""One registered, retrieval-only assessment of the pinned Buddy shipment."""

import argparse
import asyncio
from contextlib import ExitStack
from importlib import import_module
import os
from pathlib import Path
import shutil
import sys

from evals.buddy_benchmark import workflow
from evals.buddy_benchmark.artifacts import immutable_save as save, row_inventory
from evals.buddy_benchmark.cohort_capture import APP_DSN, CORE_DSN, readonly
from evals.think_with_me import admission as a, pi_capture, worker
from evals.think_with_me.reload_evidence import load
from evals.think_with_me.supplemental_run import LOCAL, inventory, unused
from . import (
    retrieval_capture as capture,
    retrieval_inputs as inputs,
    retrieval_lab as lab,
    retrieval_wire as wire,
)
from .retrieval_readback import reopen
from .retrieval_routes import ROUTES

FAMILY = "buddy-elderwyld-packets-674202b"
PRODUCT = "674202bd304d548134841920d44e0b625ca7c412"
SCHEDULER = "77ffb980388149eff00b730d914dacd824cbbb393c7a461eb3354a0f4b2f160d"
APP = "0460c3e88b0da4da462791542202e3c08b5d2becd167f9086c76c2e8a7b8a92d"
REFERENCE = a.ROOT / "Docs/Reports/REPORT-shared-retrieval-qualification.md"


def schedule(cases):
    if inputs.digest(cases) != inputs.CASES:
        raise ValueError("B03 questions changed")
    return [[route, c["id"]] for route in ROUTES for c in cases]


def identity(gate, bundle, cases):
    workflow.verify_capture_environment(LOCAL)
    node = Path(os.environ["DMB_BENCHMARK_NODE"]).resolve()
    actual, frozen = a.inspect(gate)
    if (
        Path.cwd().resolve() != a.ROOT.resolve()
        or a.git("status", "--porcelain", "--untracked-files=all")
        or a.git("show", "-s", "--format=%P", "HEAD") != PRODUCT
        or any(
            not p.startswith("evals/families/retrieval_")
            for p in a.git("diff", "--name-only", PRODUCT, "HEAD").splitlines()
        )
        or gate.digest(a.ROOT / "apps/pi-worker/dist/worker.mjs") != SCHEDULER
        or node != Path(shutil.which("node") or "").resolve()
        or (actual["controller"], actual["writer"]) != (wire.JEV, wire.LUNA)
    ):
        raise ValueError("B03 product drift")
    actual.update(
        surface="four-world-api-origins",
        retrieval="readonly-epoch-1441",
        history="fresh-app-per-question",
    )
    frozen.update(
        product=PRODUCT,
        overlay=a.git("rev-parse", "HEAD^{tree}"),
        evals=a.git("rev-parse", "HEAD:evals"),
        gate=gate.digest(gate.ROOT / "gate.py"),
        python=gate.digest(sys.executable),
        node=gate.digest(node),
        dependencies={
            k: inventory(Path(import_module(k).__file__).resolve().parent)
            for k in (
                "generationengine",
                "openai",
                "httpx",
                "httpx2",
                "dungeonmind",
                "worldkeeper",
            )
        },
        bundle=inventory(bundle),
        scheduler=SCHEDULER,
        local=LOCAL,
        app=APP,
        core=inputs.MIGRATED,
        oracle=inputs.ORACLE,
        cases=inputs.CASES,
        schedule=schedule(cases),
        limits=wire.LIMITS,
        writer_sink=True,
        attempts=1,
    )
    return actual, frozen


def registration(gate, actual, frozen):
    previous = dict(
        actual,
        apps="shared-retrieval-qualification",
        src="shared-retrieval-qualification",
        surface="original-build-and-prep",
    )
    why = dict(
        apps="Measure current host and Pi scheduler.",
        src="Measure current source admission and context construction.",
        surface="Use current World API with the original four origin conditions.",
    )
    metrics = dict(
        apps=["scheduler_roundtrip", "monitored_tables"],
        src=["app_rows"],
        controller=["controller_ready"],
        writer=["writer_ready"],
        surface=["app_ready", "routes"],
        history=["positions"],
        retrieval=["core_rows", "readonly_core", "recap_extents"],
    )
    common = dict(
        baseline="shared-retrieval-qualification",
        evidence_sha256=gate.digest(REFERENCE),
        freeze=frozen,
    )
    entry = dict(
        common,
        capabilities=previous,
        known=[],
        construction={
            k: {v: metrics[k] for v in sorted({previous[k], actual[k]})} for k in actual
        },
    )
    plan = dict(
        common,
        mode="ablation",
        inherit=sorted(set(actual) - why.keys()),
        changes={k: dict(to=actual[k], why=v) for k, v in why.items()},
        question="Which of the 72 witnesses reach the writer after each World entry on Buddy 674202b?",
        prior_work="All four historical routes reached 71/72 and missed Q06. The current World delivery and read loop have changed.",
        decision="Locate missing reads or evidence transfer failures. Whole shipment diagnostic only, no causal or promotion claim.",
        success="Per route 15/15 ready, 72/72 witnesses, exact reopening, no unjustified whole bodies or recap violations. Median dispatch at most 500ms and ready at most 6540ms. Preserve unknowns and stop on verification failure.",
        repeat_reason="First measurement of these four conditions together on the pinned World API. No retries.",
    )
    return entry, plan


def snapshot(variable, expected):
    data = row_inventory(
        os.environ[variable], readonly=readonly, project_in_database=True
    )
    if inputs.digest(data) != expected:
        raise ValueError("B03 fixture drift")
    return sum(map(len, data.values()))


def traversal():
    from apps.live_control_server.integrations.dungeonmind import (
        native_registry_source as native,
    )
    from apps.live_control_server.integrations.dungeonmind.native_corpus_source import (
        NativeRecapTransferBudget,
    )
    from .retrieval_routes import WORLD

    _, access, _, _ = native.read_context(
        native.read_repository(), WORLD, inputs.HEAD, None, scope_mode="world"
    )
    extents = NativeRecapTransferBudget(lambda: access)._extents
    if (
        access.source_view.epoch != 1441
        or len(extents) != 48
        or not all(extents.values())
    ):
        raise ValueError("B03 published source traversal failed")
    return len(extents)


def open_one(stack, path, pin):
    path.mkdir(mode=0o700)
    boundary = wire.PacketWire(path / "wire")
    stack.enter_context(boundary.guard())
    client, tables = stack.enter_context(
        lab.application(
            path / "lab",
            os.environ["B03_TEST_OWNER"],
            pin,
            os.environ["B03_LOCAL_READER"],
        )
    )
    return client, boundary, tables, snapshot(APP_DSN, APP)


def observations(trace, ready):
    (attempt,) = trace["attempts"]
    if (
        any(trace[k] != ready[k] for k in ("world_id", "turn_id"))
        or any(
            attempt[k] != ready[k]
            for k in ("world_id", "turn_id", "conversation_id", "attempt")
        )
        or type(attempt["attempt"]) is not int
        or attempt["attempt"] != 1
        or attempt["capture_status"] != "complete"
        or attempt["capture_failure_code"] is not None
        or attempt["terminal_status"] != "interrupted"
        or not attempt["closed_at"]
    ):
        raise ValueError("Incomplete or mismatched B03 attempt")
    return attempt["observations"]


def packet(path, session, cases, route, case):
    client, boundary, _, _ = session
    directory = path / "capture"
    result = capture._capture(
        client, directory, cases, route, case, boundary, simulation=False
    )
    ready, prepared, terminal = [
        load(directory, name)
        for name in ("context-ready", "context-request", "context-stop")
    ]
    events = observations(load(directory, "context-trace")["body"], ready)
    proof = wire.verify(load(path / "wire", "provider-rows"), events, ready, prepared)
    save(path, "calls", proof)
    save(path, "reopened", reopen(ready, prepared, terminal))
    return result


def run(gate, args, actual, frozen, plan, cases):
    folder = gate.ROOT / "receipts" / gate.fingerprint(FAMILY, actual, frozen)
    unused(folder, gate)
    pin = gate.load(args.template)
    positions = schedule(cases)
    with ExitStack() as stack:
        stack.enter_context(pi_capture.bind_workers(expected_scheduler=SCHEDULER))
        first = stack.enter_context(ExitStack())
        initial = []

        def construct():
            states = [gate.load(p)["status"] for p in folder.glob("*.json")]
            if states.count("started") != 1 or set(states) - {"started", "blocked"}:
                raise ValueError("B03 schedule already used")
            args.output.mkdir(mode=0o700, exist_ok=False)
            session = open_one(first, args.output / "01", pin)
            initial.append(session)
            return dict(
                asyncio.run(worker.clients()),
                monitored_tables=session[2],
                app_rows=session[3],
                app_ready=1,
                readonly_core=1,
                recap_extents=traversal(),
                core_rows=snapshot(CORE_DSN, inputs.MIGRATED),
                routes=len(ROUTES),
                positions=len(positions),
            )

        with gate.experiment(
            FAMILY, args.plan, REFERENCE, actual, frozen, construct=construct
        ) as receipt:
            record = gate.load(receipt)
            if (
                record["status"] != "verified"
                or record["family"] != FAMILY
                or record["actual"] != actual
                or record["frozen"] != frozen
                or record["plan"] != plan
                or identity(gate, args.bundle, cases) != (actual, frozen)
            ):
                raise ValueError("Unverified B03 construction")
            save(args.output, "verified", dict(id=receipt.stem, receipt=record))
            closed = []
            for n, (route, case) in enumerate(positions, 1):
                path = args.output / f"{n:02}"
                with first if n == 1 else ExitStack() as local:
                    session = initial.pop() if n == 1 else open_one(local, path, pin)
                    result = packet(path, session, cases, route, case)
                    if n == len(positions):
                        snapshot(CORE_DSN, inputs.MIGRATED)
                if (
                    not (path / "lab" / "removed.json").is_file()
                    or load(path / "lab", "removed") != load(path / "lab", "clone")
                    or any(r["turn_id"] == result["turn_id"] for r in closed)
                ):
                    raise ValueError("B03 cleanup or identity failure")
                save(path, "closed", result)
                closed.append(result)
                print("Closed", n, route, case, flush=True)
            stack.close()
            save(args.output, "positions", closed)


def execute(args):
    gate = a.policy()
    cases = inputs.questions(args.manifest)
    actual, frozen = identity(gate, args.bundle, cases)
    entry, plan = registration(gate, actual, frozen)
    if args.mode == "prepare":
        save(args.plan.parent, "registration", entry)
        save(args.plan.parent, args.plan.stem, plan)
        return
    if (
        gate.load(args.plan) != plan
        or gate.load(gate.ROOT / "catalog.json")[FAMILY] != entry
    ):
        raise ValueError("Unreviewed B03 registration")
    if args.mode == "check":
        with gate.experiment(FAMILY, args.plan, REFERENCE, actual, frozen, check=True):
            return
    if args.mode != "run" or not args.output or not args.template:
        raise ValueError("Missing private launch inputs")
    run(gate, args, actual, frozen, plan, cases)


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("prepare", "check", "run"))
    for name in ("manifest", "bundle", "plan", "template", "output"):
        parser.add_argument(
            "--" + name, type=Path, required=name in ("manifest", "bundle", "plan")
        )
    execute(parser.parse_args())
