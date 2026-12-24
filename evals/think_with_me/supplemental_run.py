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
    pi_capture,
    supplemental_worlds as worlds,
    turns,
    worker,
    world_projection,
)
from .reload_evidence import load

STATIC = Path(__file__).with_name("domain-admission.md")
FAMILIES = {"static": "buddy-domain-reader-supplement","supplemental": "buddy-pi-composition-supplemental",
            "automation": "buddy-pi-composition-automation"}
AUTOMATION = Path(__file__).with_name("pi-composition-diagnostic-2026-12-21.md")


def evidence(series):
    if series=="static":return STATIC
    return AUTOMATION if series=="automation" else EVIDENCE


EVIDENCE = Path(__file__).with_name("pi-single-loop-2026-12-21.md")
LOCAL = dict(
    DMB_DEPLOYMENT_ENVIRONMENT="local",
    DMB_AUTH_MODE="local_operator",
    DMB_AGENT_GRAPH_AUTH_MODE="local_operator",
    DMB_AGENT_GRAPH_AUTH_ENVIRONMENT="local",
)
LEGACY = dict(
    revision="b0b2e1b54f1e465be990412acfc134ea1a187a40",
    apps="d6518407d95b88a2bbe0850ea4726e0865b38456",
    src="649d20ef127db73bccee30fe57922a88cf9fcf45",
    scheduler="c215ad13ec3afd25a847f45657784b8e6d1f966825fd4e9c2b69edc2b98019b9",
)
PRIOR = dict(
    revision="7dad6cd9908a74f17cd3e6f944fd59f18af53ca7",
    apps="a15d68d099d2a8fdd437ec09cec72b13e52ca1f5",
    src="23424c0c4bb2bdddbb0f24585c870ca9ade30c4e",
    scheduler="ad4d1d0975585296bce67c276c60966ad1eb58c0650c6154e192418510a94db5",
)
PRODUCT = dict(
    revision="75936e3f0a1ec73c8379949af6516ddfd88786b2",
    apps="7738eb087ac3a0b7133d010278aa63e2cb4c576f",
    src="c22d7b1764c9b57717bf9a0b5a3e1dc9d2340ab9",
    scheduler="4a708aec5a4ca243aa236261f52d50c0e83cc9f8ed2de688fd8993a932d69714",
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
        or a.git("rev-parse", "HEAD:evals/buddy_benchmark/workflow.py") != "79f0a59483dfa6a4b447c0c3f963aec609420104"
        or any(
            f != "evals/buddy_benchmark/workflow.py" and not f.startswith("evals/think_with_me/")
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
    from .observed import PROFILE, EMPTY
    frozen.update(
        profile=PROFILE, empty_fixture=EMPTY,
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
                    "apps": "Shipped host, UI and Pi worker including unrelated release changes.",
                    "src": "Shipped evidence, scheduler and writer validation plus unrelated domain changes.",
                }[k],
            )
            for k in sorted(changed)
        },
        question="How does the shipped composition release perform against retained Slice 4 on the unchanged cross-page schedule?",
        prior_work="Slice 4 delivered 59 supplemental replies with 30/52 recall, 1/4 attribution and 3/3 bridge. Four display discrepancies.",
        decision="Report every development result independently. No promotion or hosted identity claim.",
        success="Observe 52 recall, four attribution and three bridge replies once with reload and effect evidence. Apply original rubrics and preserve failures.",
        repeat_reason="First unchanged 59 on shipped Slice 5. Whole product only. No rerun of Slice 4.",
    )
    if frozen["series"]=="automation":
        plan.update(
            question="Can the single command verify all 59 mounted supplemental Sends?",
            prior_work="All 59 were previously measured with separate preparation, dispatch and private offline grading.",
            repeat_reason="First fresh measurement of full automation overhead. Preserve original exposures and holds.",
        )
    if frozen["series"]=="static":
        plan.update(question="How does the Domain candidate perform on 52 recall, four attribution and three implicit creative turns?",
            prior_work="Prior 99-Send suites predate Domain. Report candidate supplement separately.",
            repeat_reason="First Domain release assessment, original 59, no paired claim on this supplement.")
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
                journey=journey.Journey(record, steps, quote_only=True),
                experiment={"version":"world_experiment_v1"},
            )
        )
        immutable_save(
            directory,
            "fixture",
            dict(record=record, source=source, steps=steps, app=app, core=core),
        )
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
        for i in range(len(self.groups)):
            stack, session, directory, app, record, steps = (
                self.open(i) if i else self.first
            )
            group = [(s["id"], s["message"]) for s in steps]
            observe_group(session, group, directory, record, steps)
            worlds.verify(app, record)
            stack.close()
            print("Closed", i, len(group), flush=True)


def unused(folder, gate):
    if any(gate.load(p)["status"] != "blocked" for p in folder.glob("*.json")):
        raise ValueError("Previously dispatched or ambiguous schedule")


def finish(run, receipt, stack):
    run.execute(receipt)
    # Scheduler validation and cleanup must finish before the gate marks completion.
    stack.close()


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
