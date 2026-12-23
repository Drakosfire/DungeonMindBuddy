"""Isolated supplemental World run. Supply local templates, never a hosted endpoint."""

import argparse
import asyncio
from contextlib import ExitStack
from hashlib import sha256
from importlib import import_module
import json
import os
from pathlib import Path
import shutil
import sys
from unittest.mock import patch
from urllib.parse import urlsplit

from evals.buddy_benchmark import workflow
from evals.buddy_benchmark.artifacts import immutable_save
from evals.buddy_benchmark.cohort_capture import (
    APP_DSN,
    CORE_DSN,
    readonly,
    require_read_only_core,
)
from evals.buddy_benchmark.disposable_database import disposable_benchmark_database
from . import (
    admission as a,
    fixture,
    journey,
    journal,
    mount,
    native,
    observed,
    pi_capture,
    supplemental_worlds as worlds,
    turns,
    worker,
    world_projection,
)
from .reload_evidence import load

STATIC = Path(__file__).with_name("campaign-plan-citation.md")
FAMILIES = {"static": "buddy-campaign-plan-citation-v1"}


def evidence(series):
    if series != "static":
        raise ValueError("Unregistered schedule")
    return STATIC


LOCAL = dict(
    DMB_DEPLOYMENT_ENVIRONMENT="local",
    DMB_AUTH_MODE="local_operator",
    DMB_AGENT_GRAPH_AUTH_MODE="local_operator",
    DMB_AGENT_GRAPH_AUTH_ENVIRONMENT="local",
)
PRIOR = dict(
    revision="7c83d6d8efe614aca2eea7a8b02395de98e2e0e7",
    apps="8b94197a3ffd6167437be7ea7273d25b6b9679e7",
    src="194be61107e05d2387ac02d1735be194d911303a",
    scheduler="ad4d1d0975585296bce67c276c60966ad1eb58c0650c6154e192418510a94db5",
)
PRODUCT = dict(
    revision="5a2fad13381a0680782d36f9cfcd4be970dbc034",
    apps="bfecdf2aae4b3dfb56a09c7914c470d30694976a",
    src="b724c9433304dae31cd0c43928accc2b294e4bad",
    scheduler=PRIOR["scheduler"],
)
OPTIONS = dict(
    native_calls=True,
    expected_scheduler=PRODUCT["scheduler"],
    projection=True,
    registered_reads=True,
    single_loop=True,
    max_reviews=2,
)
ORIGINAL = "97375bb38419cacdc2171b62e0e3da1713f1ed2141b4386880c92f25ba327055"


def digest(value):
    return sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def inventory(root):
    files = {
        str(p.relative_to(root)): sha256(p.read_bytes()).hexdigest()
        for p in root.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"
    }
    if not files:
        raise ValueError("Empty dependency or bundle")
    return digest(files)


def identity(gate, bundle, series):
    workflow.verify_capture_environment(LOCAL)
    node = Path(os.environ["DMB_BENCHMARK_NODE"])
    if node.resolve() != Path(shutil.which("node") or "").resolve():
        raise ValueError("Node differs")
    actual, frozen = a.inspect(gate)
    binary = gate.digest(a.ROOT / "apps/pi-worker/dist/worker.mjs")
    parent = PRODUCT["revision"]
    if (
        a.git("status", "--porcelain", "--untracked-files=all")
        or a.git("rev-parse", "HEAD^") != parent
        or any(
            not f.startswith("evals/think_with_me/")
            for f in a.git("diff", "--name-only", parent, "HEAD").splitlines()
        )
        or actual["apps"] != PRODUCT["apps"]
        or actual["src"] != PRODUCT["src"]
        or binary != PRODUCT["scheduler"]
    ):
        raise ValueError("Unexpected product, observer overlay or scheduler")
    if series != "static":
        raise ValueError("Unregistered schedule")
    groups, fixtures = worlds.schedule(node)
    if digest([list(groups.items()), fixtures]) != ORIGINAL:
        raise ValueError("Supplemental schedule changed")
    actual.update(
        surface="ordinary-world-navigation",
        history="cold-continuous-controls-memory-bridge",
    )
    deps = {
        name: inventory(Path(import_module(name).__file__).resolve().parent)
        for name in ("generationengine", "openai", "dungeonmind", "worldkeeper")
    }
    driver = Path(os.environ["DMB_BENCHMARK_PLAYWRIGHT"]).resolve()
    from .observed import RECORD_PROFILE, EMPTY
    frozen.update(
        profile=RECORD_PROFILE, empty_fixture=EMPTY,
        product=parent,
        series=series,
        evals=a.git("rev-parse", "HEAD:evals"),
        scheduler=binary,
        python=gate.digest(sys.executable),
        dependencies=deps,
        node=gate.digest(node),
        chromium=gate.digest(os.environ["DMB_BENCHMARK_CHROMIUM"]),
        playwright=inventory(driver),
        driver=inventory(driver.parent / "playwright-core"),
        bundle=inventory(bundle),
        local=LOCAL,
        schedule=digest([list(groups.items()), fixtures]),
        gate=gate.digest(gate.ROOT / "gate.py"),
    )
    return actual, frozen, groups, fixtures


def registration(gate, actual, frozen):
    metrics = dict(
        apps=["scheduler_roundtrip", "monitored_tables"],
        src=["app_clone"],
        controller=["controller_ready"],
        writer=["writer_ready"],
        retrieval=["readonly_core", "source_reopened"],
        surface=["browser_ready"],
        history=["groups", "sends"],
    )
    if any(actual[k] != PRODUCT[k] for k in ("apps", "src")):
        raise ValueError("Unexpected campaign product")
    prior = PRIOR
    reference = dict(
        actual,
        apps=prior["apps"],
        src=prior["src"],
        history="cold-continuous-controls-memory-bridge",
    )
    changed = {k for k in actual if actual[k] != reference[k]}
    if frozen["series"] not in FAMILIES or frozen["schedule"] != ORIGINAL:
        raise ValueError("Unregistered supplemental comparison")
    base = dict(
        baseline=prior["revision"],
        evidence_sha256=gate.digest(evidence(frozen["series"])),
        freeze=frozen,
    )
    record = dict(
        base,
        capabilities=reference,
        known=[],
        construction={
            k: {choice: metrics[k] for choice in sorted({v, reference[k]})}
            for k, v in actual.items()
        },
    )
    plan = dict(
        base,
        mode="ablation",
        inherit=sorted(actual.keys() - changed),
        changes={
            k: dict(
                to=actual[k],
                why={
                    "apps": "Add v14 writer dispatch. Intervening Combat and session citation reader changes. Same worker.",
                    "src": "Add verified v14 plan selection and reconstruction. Preserve latest supplied group writer. Add opt-in document_v1 and need_v1. Session citation support and Combat changes intervened.",
                }[k],
            )
            for k in sorted(changed)
        },
        question="Can the opening, chronology and exact plan selector recover both Adventure starts and preserve grounded answers through reuse?",
        prior_work="Strongest retained chronology 7c83d6d 47/52, reuse 8/10, attribution 2/4, bridge 3/3. Mounted routing alone 4e266ea 45/52 and 6/10 but both Adventure starts passed. Combined d5fa653 stopped on attempted Send 17 after a wrong supporting quote. Receipt 9dc9ecb84a5663f7faf89b31 remains failed.",
        decision="Hold for regression in other recall, attribution, bridge, delivery or effects. No promotion, causal claim, pooling or retry.",
        success="Require both Adventure R01 to read session records and pass, >=49/52 and >=9/10 reuse, >=39/42 other, >=2/4 attribution and 3/3 bridge. Verify v14 exposure, selection and exact reopened quote. Verify tied and corrected session answers, source support, effects, gains and losses, latency, calls, tokens and cost availability. Preserve unknowns.",
        repeat_reason="First mounted assessment with explicit plan selection. Existing literal-only writer could not select the exact line. No reuse of partial credit. Retain original comparisons and send no control.",
    )
    return record, plan


def distinct(app, core):
    if (
        any(app[k] != core[k] for k in ("host", "port", "system_identifier"))
        or app["oid"] == core["oid"]
        or app["database"] == core["database"]
    ):
        raise ValueError("Expected two separate templates on one disposable cluster")


def provision(app, core, root, record, reader):
    from apps.live_control_server.services.agent_graph_auth import NativeGraphPrincipal
    from apps.live_control_server.services.world_graph_binding import (
        initialize_empty_world_graph,
    )

    world = record["world"]
    pin = record["build"]

    def allow(scope):
        if scope != world:
            raise ValueError("Foreign graph")

    fixture._database(app)
    fixture._database(core, CORE_DSN)
    status = native.admit_native_world_source(
        root,
        pin["document_id"],
        expected_revision=pin["revision"],
        expected_body_sha256=pin["sha256"],
        expected_campaign_id=None,
    )
    if status.state != "admitted" or status.world_id != world:
        raise ValueError("Source admission failed")
    initialize_empty_world_graph(world, authorize_world=allow)
    os.environ[CORE_DSN] = reader
    require_read_only_core(fixture._database(core, CORE_DSN))
    principal = NativeGraphPrincipal("operator", "gm", "local_operator")
    prepared = native.corpus.prepare_native_source_context(
        managed_world_id=world, principal=principal
    )
    capture = native.corpus.capture_native_sources(
        managed_world_id=world, principal=principal, prepared=prepared
    )
    member = only_source(capture)
    text = native.corpus.read_native_corpus_member(
        authority=prepared.authority,
        member=member,
        principal=principal,
        prepared=prepared,
    )
    if (
        member.evidence_ref_id != status.evidence_ref_id
        or sha256(text.encode()).hexdigest() != pin["sha256"]
    ):
        raise ValueError("Native passage drift")
    title = member.presentation_name
    record.update(sources={title: pin}, source_text={title: text})
    return status.model_dump(mode="json")


def only_source(capture):
    if (
        capture.unavailable_source_count
        or capture.published_recaps
        or capture.published_recaps_incomplete
        or len(capture.members) != 1
    ):
        raise ValueError("Incomplete or unexpected source inventory")
    return capture.members[0]


def ledger(directory, record, group):
    with readonly(os.environ[APP_DSN]) as conn:
        for case, message in group:
            path = directory / case
            history = load(path, "history-after")
            req = load(path, "request")
            if (
                req["message"] != message
                or req["conversation_baseline"]["expected_active_conversation_id"]
                != history["active_conversation_id"]
                or history["turns"][-1]["user_text"] != message
            ):
                raise ValueError("Different original request")
            (row,) = conn.execute(
                """
                SELECT agent.reconstruct_plan_execution(t.turn_id, t.revision, t.attempt, t.graph_context_execution) AS execution
                FROM agent.turn t JOIN agent.turn_client_identity i ON i.turn_id=t.turn_id
                WHERE t.world_id=%s AND t.conversation_id=%s AND t.turn_id=%s AND t.attempt=1 AND i.client_turn_id=%s
            """,
                (
                    record["world"],
                    history["active_conversation_id"],
                    history["turns"][-1]["turn_id"],
                    req["turn_id"],
                ),
            ).fetchall()
            immutable_save(path, "session-ledger", row["execution"])


def observe_group(session, group, directory, record, steps, *, recap=False):
    if recap and (len(group) != 1 or len(steps) != 1):
        raise ValueError("Expected one recap Send")
    try:
        if recap:
            turns.record_group(session, group, directory, supplemental_steps=steps)
            # Close the original attempt before stopping. No null-answer grading.
            (row,) = load(directory, "delivery")
            if "delivery_failure" in row["hard"]:
                raise ValueError("Interrupted recap delivery")
        else:
            turns.record_group(session, group, directory)
        journey.retain(session, directory, steps)
        world_projection.retain(
            directory, group, "candidate", record, pi=True, pi_options=OPTIONS
        )
    except Exception as error:
        for case, message in group:
            if (directory / case / "history-after.json").is_file():
                try:
                    ledger(directory, record, [(case, message)])
                except Exception as cause:
                    error.add_note(
                        f"Ledger unavailable for {case}: {type(cause).__name__}"
                    )
        raise
    ledger(directory, record, group)


def schema(dsn, query, expected):
    with readonly(dsn) as conn:
        if conn.execute(query).fetchall() != [{"version_num": expected}]:
            raise ValueError("Template migration drift")


def require_profile(host):
    if getattr(getattr(host, "observations", None), "profile", None) != observed.RECORD_PROFILE:
        raise ValueError("Wrong installed World profile")


class Run:
    def __init__(self, gate, args, pins, stack):
        self.gate, self.args, self.pins, self.stack = gate, args, pins, stack
        self.actual, self.frozen, self.groups, self.fixtures = pins

    def open(self, i):
        directory = self.args.output / f"group-{i:02}"
        steps = list(self.groups.values())[i]
        stack = self.stack.enter_context(ExitStack())
        admin = self.owner._replace(path="/postgres").geturl()

        def clone(pin, key):
            return stack.enter_context(
                disposable_benchmark_database(
                    admin,
                    pin,
                    on_removed=lambda removed: immutable_save(
                        directory, key + "-removed", removed
                    ),
                )
            )

        app = clone(self.app, "app")
        core = clone(self.core, "core")
        root = self.args.output / f"world-{i:02}"
        root.mkdir(parents=True, mode=0o700)
        stack.enter_context(
            patch.dict(
                os.environ,
                {
                    APP_DSN: self.owner._replace(path="/" + app["database"]).geturl(),
                    CORE_DSN: self.owner._replace(path="/" + core["database"]).geturl(),
                    "DMB_MANAGED_WORLD_DATA_ROOT": str(root),
                    "DUNGEONMIND_LIVE_SESSION_DIR": str(root / "sessions"),
                    "DUNGEONMIND_WORLD_GRAPH_ROOT": str(root / "graphs"),
                },
            )
        )
        record = worlds.seed(app, steps[0]["variant"], self.fixtures)
        source = provision(
            app,
            core,
            root,
            record,
            self.reader._replace(path="/" + core["database"]).geturl(),
        )
        session = stack.enter_context(
            mount.browser(
                self.args.bundle,
                record,
                directory,
                arm="candidate",
                journey=journey.Journey(record, steps),
                experiment=observed.RECORD_MANIFEST,
            )
        )
        immutable_save(
            directory,
            "fixture",
            dict(record=record, source=source, steps=steps, app=app, core=core),
        )
        require_profile(session[0])
        session[0].pi_options = OPTIONS
        session[0].journal = journal.install(app)
        return stack, session, directory, app, record, steps

    def construct(self):
        if self.args.series=="static":
            mount.require_static(os.environ["DMB_BENCHMARK_STATIC_SHA"])
            inventory_pin=json.loads(Path(os.environ["DMB_BENCHMARK_STATIC_PIN"]).read_bytes())
            if digest(inventory_pin)!=self.frozen["bundle"]:
                raise ValueError("Unexpected supplemental inventory")
        private = self.gate.load(self.args.templates)
        from .observed import EMPTY
        if private["logical_sha256"] != EMPTY:
            raise ValueError("Wrong supplemental template")
        self.app, self.core = private["app"], private["core"]
        distinct(self.app, self.core)
        self.owner = urlsplit(fixture._database(self.app))
        self.reader = urlsplit(fixture._database(self.core, CORE_DSN))
        require_read_only_core(self.reader.geturl())
        schema(
            self.reader.geturl(),
            "SELECT version_num FROM dungeonmind.alembic_version",
            "0029_deletion_decision",
        )
        schema(
            self.owner.geturl(),
            "SELECT version_num FROM application_state.schema_migrations",
            "20261220_0293",
        )
        self.args.output.mkdir(mode=0o700, exist_ok=False)
        immutable_save(self.args.output, "templates", private)
        counts = asyncio.run(worker.clients())
        self.first = self.open(0)
        return dict(
            counts,
            app_clone=1,
            readonly_core=1,
            source_reopened=1,
            browser_ready=1,
            monitored_tables=len(self.first[1][0].journal.tables),
            groups=len(self.groups),
            sends=sum(map(len, self.groups.values())),
        )

    def execute(self, path):
        receipt = self.gate.load(path)
        if (
            receipt["status"] != "verified"
            or receipt["family"] != FAMILIES[self.args.series]
            or receipt["actual"] != self.actual
            or receipt["frozen"] != self.frozen
            or identity(self.gate, self.args.bundle, self.args.series) != self.pins
        ):
            raise ValueError("Unverified worker or changed inputs")
        immutable_save(
            self.args.output,
            "verified",
            dict(receipt=receipt, id=path.stem, revision=a.git("rev-parse", "HEAD")),
        )
        self.run_groups()

    def run_groups(self):
        closed = 0
        for i in range(len(self.groups)):
            stack, session, directory, app, record, steps = (
                self.open(i) if i else self.first
            )
            group = [(s["id"], s["message"]) for s in steps]
            observe_group(session, group, directory, record, steps)
            worlds.verify(app, record)
            stack.close()
            closed += len(group)
            observed.audit(self.args.output, closed, record_need=True)
            print("Closed", i, len(group), flush=True)


def unused(folder, gate):
    if any(gate.load(p)["status"] != "blocked" for p in folder.glob("*.json")):
        raise ValueError("Previously dispatched or ambiguous schedule")


def finish(run, receipt, stack):
    run.execute(receipt)
    # Scheduler validation and cleanup must finish before the gate marks completion.
    stack.close()
    from . import journey_replay

    journey_replay.replay(run.args.output)
    observed.audit(run.args.output, 59, record_need=True)


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("prepare", "check", "run"))
    for key in ("bundle", "plan", "templates", "output"):
        parser.add_argument("--" + key, type=Path, required=key in ("bundle", "plan"))
    parser.add_argument("--series", required=True, choices=tuple(FAMILIES))
    args = parser.parse_args()
    family = FAMILIES[args.series]
    gate = a.policy()
    pins = identity(gate, args.bundle, args.series)
    actual, frozen = pins[:2]
    record, plan = registration(gate, actual, frozen)
    if args.mode == "prepare":
        immutable_save(args.plan.parent, "registration", record)
        immutable_save(args.plan.parent, args.plan.stem, plan)
        return
    if (
        gate.load(args.plan) != plan
        or gate.load(gate.ROOT / "catalog.json")[family] != record
    ):
        raise ValueError("Unreviewed plan or registration")
    if args.mode == "check":
        with gate.experiment(family, args.plan, evidence(args.series), actual, frozen, check=True):
            return
    if not args.templates or not args.output:
        parser.error("run requires templates and output")
    folder = gate.ROOT / "receipts" / gate.fingerprint(family, actual, frozen)
    unused(folder, gate)
    with ExitStack() as stack:
        run = Run(gate, args, pins, stack)
        stack.enter_context(
            pi_capture.bind_workers(expected_scheduler=PRODUCT["scheduler"])
        )

        def construct():
            # The gate holds its lock and has created our own started receipt.
            rows = [gate.load(p)["status"] for p in folder.glob("*.json")]
            if rows.count("started") != 1 or set(rows) - {"started", "blocked"}:
                raise ValueError("Concurrent dispatch")
            return run.construct()

        with gate.experiment(
            family, args.plan, evidence(args.series), actual, frozen, construct=construct
        ) as receipt:
            finish(run, receipt, stack)


if __name__ == "__main__":
    main()
