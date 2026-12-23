"""Paired local World transfer. Each product is a separate interpreter."""

import asyncio
from contextlib import ExitStack, contextmanager, redirect_stdout
import json
import os
from pathlib import Path
import subprocess
import sys

from evals.buddy_benchmark.artifacts import immutable_save as save
from evals.conversation_first.synthetic import templates
from . import (
    admission,
    journey_replay,
    journal,
    mount,
    observed,
    pi_capture,
    recap_lab as lab,
    recap_replay,
)
from . import supplemental_run as run
from .full_replay import require, verify_group
from .recap_identity import (
    CASES,
    FAMILY,
    EVIDENCE,
    PRODUCTS,
    identity,
    order,
    pair,
    registration,
)
from .reload_evidence import load


def fixture_digest(data, shared, arm, case):
    seed = shared["record"]
    record = data["record"]
    pin = seed["build"]
    source = data.get("source") or {}
    require(
        shared.get("template")
        and seed["variant"] == case.key
        and seed["world"]
        and data["arm"] == arm
        and data["steps"] == lab.steps(case)
        and set(record)
        == set(seed) | {"sources", "source_text", "expected_recap_by_title"}
        and all(record[k] == v for k, v in seed.items()),
        "Different shared fixture",
    )
    require(
        source.get("state") == "admitted"
        and source.get("world_id") == seed["world"]
        and source.get("document_id") == pin["document_id"]
        and type(source.get("loaded_revision")) is int
        and source["loaded_revision"] == pin["revision"]
        and source.get("body_sha256") == pin["sha256"]
        and source.get("evidence_ref_id"),
        "Missing or changed source admission",
    )
    recap_replay.inventory(case, arm, record)
    return run.digest([data, shared])


def replay_group(directory, case, arm):
    data = load(directory, "fixture")
    record = data["record"]
    (step,) = lab.steps(case)
    require(
        data["steps"] == [step]
        and data["arm"] == arm
        and all(
            data[key] == load(directory, key + "-removed") for key in ("app", "core")
        ),
        "Different clone or schedule",
    )
    group = [(case.key, case.message)]
    # Both hosts use the World capture path. Product identity is verified separately.
    verify_group(directory, group, "candidate", run.OPTIONS)
    path = directory / case.key
    route = lab.RecapJourney(record, [step])
    route.step = step
    before = load(path, "history-before")
    require(not before["turns"], "Nonempty conversation")
    route.validate(load(path, "request"), before, case.message, b"return=saved-turn")
    # The Combat Tracker encounter is not an ended session.
    sessions = dict(record)
    if case.origin == "Combat Tracker":
        sessions.pop("other")
    lab.verify_preparation(case, sessions, load(path, "session-ledger")["events"])
    evidence, row = journey_replay.observe(path, sessions, step, lab.session_fixture(case))
    require(
        evidence["review"]["stayedOnPage"] and row["effectok"] and not row["assisted"],
        "Effect or journey violation",
    )
    check = """const {checkTurn,verifySources}=require('./world.cjs');
    const e=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
    checkTurn(e.capture, undefined, true);
    verifySources(e.capture.saved,e.opened,e.pins);"""
    subprocess.run(
        [os.environ["DMB_BENCHMARK_NODE"], "-e", check],
        input=json.dumps(evidence),
        text=True,
        cwd=Path(__file__).parent,
        check=True,
    )
    row["pages"] = recap_replay.audit(
        path, case, arm, record, evidence["capture"]["saved"]
    )
    if case.key in ("D01", "D04"):
        row["account_reopened"] = recap_replay.account_reopened(case, row["pages"])
    return json.loads(json.dumps(row, allow_nan=False))


def claim(gate, path, arm, index, pins):
    actual, frozen = pair(pins)
    parent = gate.ROOT / "receipts" / gate.fingerprint(FAMILY, actual, frozen)
    require(
        path.parent == parent and path.suffix == ".json" and not path.is_symlink(),
        "Foreign receipt",
    )
    receipt = gate.load(path)
    record, plan = registration(gate, pins)
    require(
        gate.load(gate.ROOT / "catalog.json")[FAMILY] == record
        and receipt["family"] == FAMILY
        and receipt["actual"] == actual
        and receipt["frozen"] == frozen
        and receipt["plan"] == plan
        and receipt["status"] == "verified"
        and (parent / "running").is_dir(),
        "Unverified study",
    )
    gate.verify_measurements(gate.requirements(record, actual), receipt["measurements"])
    require(0 <= index < len(CASES), "Unregistered case")
    rank = 2 * index + order(index).index(arm)
    marks = parent / "originals"
    marks.mkdir(exist_ok=True)
    require(
        {f.name for f in marks.iterdir()} == {str(i) + ".closed" for i in range(rank)},
        "Repeated or out of order",
    )
    marker = marks / str(rank)
    marker.touch(exist_ok=False)
    return marker


def worker(arm, bundle, folder, send):
    gate = admission.policy()
    here = identity(gate, arm, bundle)
    send(here)
    setup = json.loads(input())
    if setup == "replay":
        replay_arm(folder.parent, arm)
        return
    if setup is None:
        return
    pins = setup["pins"]
    require(pins[arm] == here, "Unexpected arm")
    pair(pins)
    with pi_capture.bind_workers(expected_scheduler=observed.SCHEDULER):
        counts = asyncio.run(run.worker.clients())
        for i, case in enumerate(CASES):
            shared = json.loads(input())
            directory = folder / f"group-{i:02}"
            steps = lab.steps(case)
            with lab.isolated_arm(
                setup["empty"],
                shared["template"],
                shared["record"],
                case,
                arm,
                folder / f"world-{i:02}",
            ) as (app, core, record, source):
                with mount.browser(
                    bundle,
                    record,
                    directory,
                    arm="candidate",
                    journey=lab.RecapJourney(record, steps),
                    experiment={"version": "world_experiment_v1"},
                ) as session:
                    require(
                        session[0].observations.profile == observed.PROFILE,
                        "Changed profile",
                    )
                    session[0].pi_options = run.OPTIONS
                    session[0].journal = journal.install(app)
                    save(
                        directory,
                        "fixture",
                        dict(
                            arm=arm,
                            record=record,
                            source=source,
                            steps=steps,
                            app=app,
                            core=core,
                        ),
                    )
                    digest = fixture_digest(
                        load(directory, "fixture"), shared, arm, case
                    )
                    send(
                        dict(
                            counts,
                            app_clone=1,
                            readonly_core=1,
                            source_reopened=1,
                            browser_ready=1,
                            monitored_tables=len(session[0].journal.tables),
                        )
                    )
                    command = json.loads(input())
                    if command is None:
                        return
                    require(identity(gate, arm, bundle) == here, "Worker drift")
                    marker = claim(gate, Path(command), arm, i, pins)
                    run.observe_group(
                        session, [(case.key, case.message)], directory, record, steps, recap=True
                    )
            # isolated_arm verifies the original App and both removals before returning.
            save(directory, "app-removed", app)
            save(directory, "core-removed", core)
            row = replay_group(directory, case, arm)
            save(directory, "assessment", row)
            tips = observed.audit(folder, i + 1)
            marker.rename(marker.with_suffix(".closed"))
            send(dict(tips=tips, assessment=run.digest(row), fixture=digest))


def put(stream, value):
    print(json.dumps(value, allow_nan=False), file=stream, flush=True)


def receive(process):
    line = process.stdout.readline()
    if not line:
        raise RuntimeError(f"Isolated worker exited: {process.wait()}")
    return json.loads(line)


@contextmanager
def child(root, arm, bundle, folder):
    root = root.resolve(strict=True)
    env = dict(
        os.environ,
        PYTHONPATH=os.pathsep.join([str(root / "src"), str(root)]),
        DMB_BENCHMARK_PLAYWRIGHT=str(
            root / "apps/live-control-ui/node_modules/playwright"
        ),
    )
    with subprocess.Popen(
        [
            sys.executable,
            "-m",
            "evals.think_with_me.recap_run",
            "worker",
            arm,
            str(bundle),
            str(folder),
        ],
        env=env,
        cwd=root,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    ) as process:
        try:
            yield process
        finally:
            process.stdin.close()
        require(process.wait() == 0, "Worker exit failure")


def start_pair(stack, empty, i, children, output):
    case = CASES[i]
    template, record = stack.enter_context(lab.matched(empty, case))
    shared = dict(template=template, record=record)
    save(output, case.key, shared)
    metrics = {}
    for arm, process in children.items():
        put(process.stdin, shared)
        counts = receive(process)
        metrics.update({arm + "_" + k: v for k, v in counts.items()})
    return metrics


def verify_pair(output, i):
    case = CASES[i]
    shared = load(output, case.key)
    checks = {}
    clones = [shared["template"]]
    for arm in PRODUCTS:
        data = load(output / arm / f"group-{i:02}", "fixture")
        checks[arm] = fixture_digest(data, shared, arm, case)
        for key in ("app", "core"):
            for previous in clones:
                run.distinct(previous, data[key])
            clones.append(data[key])
    return checks


def replay_arm(output, arm):
    folder = output / arm
    cases = CASES
    tips = observed.audit(folder, len(cases))
    for i, case in enumerate(cases):
        directory = folder / f"group-{i:02}"
        checks = verify_pair(output, i)
        row = replay_group(directory, case, arm)
        proof = load(output, case.key + "-" + arm)
        client = load(directory / case.key, "request")["turn_id"]
        require(
            row == load(directory, "assessment")
            and proof["fixture"] == checks[arm]
            and proof["assessment"] == run.digest(row)
            and proof["tips"][client] == tips[client],
            "Changed retained assessment",
        )


def launch(mode, roots, bundles, output, core):
    gate = admission.policy()
    require(mode in ("prepare", "check", "run", "replay"), "Unexpected mode")
    require(
        admission.ROOT == roots["control"].resolve(), "Start in the control overlay"
    )
    if mode != "replay":
        output.mkdir(mode=0o700)
    with ExitStack() as stack:
        empty = None
        if mode in ("check", "run"):
            empty = stack.enter_context(templates(core, output / "empty", paired=False))
            save(output, "empty-template", empty)
        children = {}
        for arm in PRODUCTS:
            folder = output / arm
            if mode != "replay":
                folder.mkdir(mode=0o700)
            children[arm] = stack.enter_context(
                child(roots[arm], arm, bundles[arm], folder)
            )
        pins = {k: receive(p) for k, p in children.items()}
        require(
            identity(gate, "control", bundles["control"]) == pins["control"],
            "Unmatched launcher",
        )
        actual, frozen = pair(pins)
        record, plan = registration(gate, pins)
        if mode == "replay":
            require(
                load(output, "pins") == pins and load(output, "plan") == plan,
                "Different replay inputs",
            )
            receipt = load(output, "completed")
            history = gate.ROOT / "receipts" / gate.fingerprint(FAMILY, actual, frozen)
            original = history / load(output, "receipt-id")
            require(
                original.parent == history
                and original.suffix == ".json"
                and not original.is_symlink()
                and gate.load(original) == receipt
                and gate.load(gate.ROOT / "catalog.json")[FAMILY] == record,
                "Missing original gate evidence",
            )
            gate.verify_measurements(
                gate.requirements(record, actual), receipt["measurements"]
            )
            require(
                receipt == dict(load(output, "verified"), status="completed")
                and receipt["family"] == FAMILY
                and receipt["actual"] == actual
                and receipt["frozen"] == frozen
                and receipt["plan"] == plan,
                "Different completed receipt",
            )
            for process in children.values():
                put(process.stdin, "replay")
            return
        save(output, "pins", pins)
        save(output, "record", record)
        save(output, "plan", plan)
        if mode == "prepare":
            for process in children.values():
                put(process.stdin, None)
            return
        require(
            gate.load(gate.ROOT / "catalog.json")[FAMILY] == record,
            "Unregistered comparison",
        )

        def construct():
            for process in children.values():
                put(process.stdin, dict(empty=empty, pins=pins))
            return start_pair(active, empty, 0, children, output)

        active = stack.enter_context(ExitStack())
        if mode == "check":
            with gate.experiment(
                FAMILY, output / "plan.json", EVIDENCE, actual, frozen, check=True
            ):
                measurements = construct()
                verify_pair(output, 0)
                gate.verify_measurements(
                    gate.requirements(record, actual), measurements
                )
                save(output, "construction", measurements)
                for process in children.values():
                    put(process.stdin, None)
                for process in children.values():
                    require(process.wait() == 0, "Construction cleanup")
            return
        history = gate.ROOT / "receipts" / gate.fingerprint(FAMILY, actual, frozen)
        run.unused(history, gate)
        with gate.experiment(
            FAMILY, output / "plan.json", EVIDENCE, actual, frozen, construct=construct
        ) as receipt:
            save(output, "receipt-id", receipt.name)
            save(output, "verified", gate.load(receipt))
            for i, case in enumerate(CASES):
                if i:
                    active = stack.enter_context(ExitStack())
                    start_pair(active, empty, i, children, output)
                checks = verify_pair(output, i)
                for arm in order(i):
                    process = children[arm]
                    put(process.stdin, str(receipt))
                    proof = receive(process)
                    require(proof["fixture"] == checks[arm], "Changed worker fixture")
                    save(output, case.key + "-" + arm, proof)
                    print("Closed", case.key, arm, flush=True)
                active.close()
            stack.close()
        save(output, "completed", gate.load(receipt))


def main():
    os.umask(0o077)
    mode, *args = sys.argv[1:]
    if mode == "worker":
        arm, bundle, folder = args
        with redirect_stdout(sys.stderr):
            worker(arm, Path(bundle), Path(folder), lambda v: put(sys.__stdout__, v))
        return
    candidate, left, right, output, core = [Path(arg).resolve() for arg in args]
    launch(
        mode,
        dict(control=Path.cwd(), candidate=candidate),
        dict(control=left, candidate=right),
        output,
        core,
    )


if __name__ == "__main__":
    main()
