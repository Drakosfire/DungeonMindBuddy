"""Two fresh local discussions. Never import from a product entry point."""

import argparse
import asyncio
from contextlib import ExitStack
from hashlib import sha256
import json
import os
import subprocess
from pathlib import Path
from urllib.parse import urlsplit
from unittest.mock import patch

from apps.live_control_server.services.agent_graph_auth import NativeGraphPrincipal
from apps.live_control_server.services.world_experiment import Profile
from application_state.agent_conversation.response_prompt import VOICE
from evals.buddy_benchmark import workflow
from evals.buddy_benchmark.artifacts import immutable_save
from evals.buddy_benchmark.browser_capture import verified_bundle
from evals.buddy_benchmark.cohort_capture import APP_DSN, CORE_DSN
from evals.buddy_benchmark.disposable_database import disposable_benchmark_database
from evals.think_with_me import admission, journal, native, turns, worker
from evals.think_with_me.mount import browser
from evals.think_with_me.reload_evidence import delivery_rows, load
from evals.twm_slices import SEVEN_WORKERS, SEVEN_UI
from . import synthetic, observation
from .lanes import settings

PRODUCT = "3572142b8e36d07b33661b1ac5e51df72534d1a0"
FAMILY = "buddy-world-voice-eight"
EVIDENCE = Path("Docs/Guides/GUIDE-world-experiment.md")
PROMPT = "Invent a single sound for a magical lantern waking up. Reply in one short sentence in chat."
GROUP = [("voice", PROMPT)]
DEFAULT = {"version": "world_experiment_v1"}
VARIANT = dict(DEFAULT, writer_voice=VOICE.text + "\nUse a playful, rhythmic voice.")
ARMS = {"default": DEFAULT, "variant": VARIANT}
ACTUAL = dict(host="local_operator", writer="voice_pair")
WORKER = SEVEN_WORKERS[1]


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def proof(first, second):
    old, new = (
        json.dumps(s, ensure_ascii=False)[1:-1]
        for s in (VOICE.text, VARIANT["writer_voice"])
    )
    require(first[0] == second[0], "Opening drift")
    require(
        first[1].count(old) == 1
        and VOICE.text in json.loads(first[1])["instructions"]
        and first[1].replace(old, new) == second[1],
        "Expected exactly the voice change",
    )


def validate(root, manifest, world):
    path = root / "voice"
    request = load(path, "request")
    rows = delivery_rows(root, GROUP, "candidate", world_host=True)
    require(
        rows == load(root, "delivery")
        and len(rows) == 1
        and not rows[0]["hard"]
        and load(path, "verified-display")["reloadMismatch"] is False,
        "Delivery veto",
    )
    allowed = {
        "conversation",
        "conversation_evidence_file",
        "plan_execution_checkpoint",
        "plan_execution_event",
        "turn",
        "turn_client_identity",
        "turn_context_trace",
        "turn_reference",
        "turn_rules_execution",
    }
    changes = load(path, "db-effects")["changes"]
    require(
        all(k.split("/")[0] in {"agent." + name for name in allowed} for k in changes)
        and load(path, "browser-effects") == dict(complete=True, events=[])
        and not load(path, "draft-exchanges"),
        "Unexpected effects",
    )
    profile = Profile.model_validate(manifest)
    receipt = load(root, "observer")
    require(
        receipt["manifest"] == manifest
        and receipt["resolved"] == profile.model_dump()
        and receipt["profile"] == profile.digest(),
        "Profile drift",
    )
    groups = observation.replay(
        root / "observations",
        receipt["tips"],
        world=world,
        profile=profile.digest(),
        scheduler=WORKER,
    )
    (events,) = groups.values()
    tid = rows[0]["turn_id"]
    saved = load(path, "reloaded-world")["saved"]
    require(
        events[-1]["data"]["returned"]
        and events[-1]["data"]["unacknowledged"] is None
        and events[0]["client"] == request["turn_id"]
        and request["message"] == PROMPT
        and request["owner_scope"]["world_id"] == world
        and sum(e["kind"] == "start" for e in events) == 1,
        "Unbound Send",
    )
    packet = load(path, "reloaded-world")
    retained = load(path, "reload-evidence")
    measurement = json.loads(
        subprocess.check_output(
            [
                os.environ["DMB_BENCHMARK_NODE"],
                "-e",
                "const p=JSON.parse(require('fs').readFileSync(0));console.log(JSON.stringify(require('./evals/think_with_me/c3.cjs').checkTurn(p)))",
            ],
            input=json.dumps(packet).encode(),
        )
    )
    require(
        measurement == load(path, "verified-display")
        and packet["request"] == request
        and all(packet[k] == retained[k] for k in ("before", "after", "saved")),
        "Display mismatch",
    )
    (attempts,) = load(path, "context-trace")["body"]["attempts"]
    references = [
        r for r in attempts["observations"] if r["kind"] == "prompt_reference"
    ]
    calls = load(path, "provider-calls")
    sent = [e for e in events if e["kind"] in ("opening", "ballot", "writer", "review")]
    require(
        [e["kind"] for e in sent] == ["opening", "writer"] and len(calls) == 2,
        "Expected one decision and direct reply",
    )
    from evals.think_with_me.world_projection import payload

    for event, ref in zip(sent, references, strict=True):
        d = event["data"]
        require(
            ref["provider_attempt_id"] == d["provider_attempt_id"]
            and ref["payload_sha256"] == d["sha256"]
            and payload(root, ref) == json.loads(d["body"]),
            "Unbound provider body",
        )
    for event, model in zip(sent, ("jev-1.14.0", "gpt-6-luna"), strict=True):
        d = event["data"]
        require(
            d["turn"] == tid
            and d["conversation"] == saved["conversation_id"]
            and d["attempt"] == 1
            and calls[d["provider_attempt_id"]]["model"] == model
            and json.loads(d["body"])["model"] == model,
            "Provider mismatch",
        )
    frames = [
        json.loads(e["data"]["wire"])
        for e in events
        if e["kind"] in ("request", "exchange")
    ]
    require(
        frames[-1]["event"] == "complete"
        and frames[-2]["result"]["written"] == saved["assistant_text"]
        and bool(saved["assistant_text"].strip()),
        "Incomplete terminal",
    )
    return [e["data"]["body"] for e in sent]


def replay(root):
    seed = load(root, "seed")
    world = seed["record"]["world"]
    require(
        seed["logical_sha256"] == synthetic.fingerprint(paired=True), "Seed mismatch"
    )
    databases = []
    for kind in ("app", "core"):
        for db in [seed[kind], *(load(root / a, "clones")[kind] for a in ARMS)]:
            require(
                db["system_identifier"] == seed["app"]["system_identifier"],
                "Cluster mismatch",
            )
            databases.append(db)
    require(len({d["oid"] for d in databases}) == 6, "Reused database")
    pair = [validate(root / arm, m, world) for arm, m in ARMS.items()]
    proof(*pair)
    return [[sha256(body.encode()).hexdigest() for body in item] for item in pair]


def inventory(folder, gate):
    build = load(folder, "build")
    require(
        not admission.git("status", "--porcelain", "--untracked-files=all")
        and build["pins"]["revision"] == admission.git("rev-parse", "HEAD")
        and not admission.git(
            "diff",
            "--name-only",
            PRODUCT,
            "HEAD",
            "--",
            "apps",
            "src",
            "pyproject.toml",
            "uv.lock",
        ),
        "Product drift",
    )
    workflow.verify_runtime(build["runtime"], folder)
    verified_bundle(build["browser_capture"], folder)
    pin = build["browser_capture"]["bundle_inventory"]
    require(
        pin["sha256"] == SEVEN_UI[1]
        and gate.digest(Path("apps/pi-worker/dist/worker.mjs")) == WORKER,
        "Asset drift",
    )
    for k in ("node", "chromium"):
        require(
            gate.digest(Path(os.environ["DMB_BENCHMARK_" + k.upper()]))
            == build["pins"][k],
            "Browser tools changed",
        )
    return dict(
        product=PRODUCT,
        evaluator=build["pins"]["revision"],
        worker=WORKER,
        ui=pin["sha256"],
        source=build["runtime"]["source_tree"]["sha256"],
        dependencies={
            k: v["sha256"] for k, v in build["runtime"]["dependencies"].items()
        },
        gate=gate.digest(gate.ROOT / "gate.py"),
        seed=synthetic.fingerprint(paired=True),
        prompt=sha256(PROMPT.encode()).hexdigest(),
        **{k: Profile.model_validate(v).digest() for k, v in ARMS.items()},
    )


def prepare(folder, gate):
    frozen = inventory(folder, gate)
    entry = dict(
        baseline="Slice 8 version-only local World",
        evidence_sha256=gate.digest(EVIDENCE),
        capabilities=dict(host="local_operator", writer="default"),
        known=[],
        freeze=frozen,
        construction=dict(
            host=dict(local_operator=["native", "rollback", "browser"]),
            writer=dict(
                default=["default"],
                voice_pair=["default", "variant", "scheduler_roundtrip"],
            ),
        ),
    )
    plan = dict(
        baseline=entry["baseline"],
        evidence_sha256=entry["evidence_sha256"],
        freeze=frozen,
        mode="comparison",
        question="Can a local manifest change exactly one writer component?",
        prior_work="Synthetic four-origin default parity and Slice 7 delivery did not exercise a live override.",
        decision="Accept independent configuration only on both deliveries and verified wire delta.",
        success="Two first attempts, byte-identical opening, only voice differs, no domain writes, exact reload.",
        inherit=["host"],
        changes=dict(writer=dict(to="voice_pair", why="Test the supported override.")),
    )
    gate.validate(entry, plan, ACTUAL, frozen)
    immutable_save(folder, "voice-plan", plan)
    immutable_save(folder, "voice-registration", {FAMILY: entry})


def mounted(stack, root, seed, folder, name, manifest):
    app, core = seed["app"], seed["core"]
    owner, reader = (urlsplit(os.environ[k]) for k in (APP_DSN, CORE_DSN))

    def clone(template):
        return stack.enter_context(
            disposable_benchmark_database(
                owner._replace(path="/postgres").geturl(), template
            )
        )

    app, core = clone(app), clone(core)
    capture = load(folder, "build")["browser_capture"]
    pins = capture["bundle_inventory"]
    env = {
        APP_DSN: owner._replace(path="/" + app["database"]).geturl(),
        CORE_DSN: reader._replace(path="/" + core["database"]).geturl(),
        "DMB_BENCHMARK_STATIC_PIN": pins["path"],
        "DMB_BENCHMARK_STATIC_SHA": pins["sha256"],
    }
    for k in (
        "DMB_BENCHMARK_BROWSER_TMPDIR",
        "DUNGEONMIND_LIVE_SESSION_DIR",
        "DUNGEONMIND_WORLD_GRAPH_ROOT",
    ):
        d = root / (name + "-" + k)
        d.mkdir()
        env[k] = str(d)
    stack.enter_context(patch.dict(os.environ, env))
    native.verify(
        app,
        core,
        seed["record"],
        seed["receipts"],
        NativeGraphPrincipal("operator", "gm", "local_operator"),
    )
    session = stack.enter_context(
        browser(
            verified_bundle(capture, folder),
            seed["record"],
            root / name,
            arm="candidate",
            experiment=manifest,
        )
    )
    session[0].journal = journal.install(app)
    immutable_save(root / name, "clones", dict(app=app, core=core))
    return session


def execute(args):
    gate = admission.policy()
    folder, root = args.build.resolve(), args.output.resolve()
    if args.mode == "prepare":
        return prepare(folder, gate)
    if args.mode == "replay":
        frozen = inventory(folder, gate)
        plan = load(folder, "voice-plan")
        entry = gate.load(gate.ROOT / "catalog.json")[FAMILY]
        gate.validate(entry, plan, ACTUAL, frozen)
        path = Path(load(root, "receipt")["path"]).resolve()
        expected = gate.ROOT / "receipts" / gate.fingerprint(FAMILY, ACTUAL, frozen)
        require(
            path.parent == expected.resolve() and path.suffix == ".json",
            "Wrong receipt",
        )
        receipt = gate.load(path)
        gate.verify_measurements(
            gate.requirements(entry, ACTUAL), receipt["measurements"]
        )
        require(
            receipt["status"] == "completed"
            and receipt["family"] == FAMILY
            and receipt["plan"] == plan
            and receipt["actual"] == ACTUAL
            and receipt["frozen"] == frozen,
            "Receipt mismatch",
        )
        require(replay(root) == load(root, "verified"), "Replay mismatch")
        print("Verified both Sends offline")
        return
    frozen = inventory(folder, gate)
    plan = folder / "voice-plan.json"
    if args.mode == "check":
        with gate.experiment(FAMILY, plan, EVIDENCE, ACTUAL, frozen, check=True):
            return
    root.mkdir(mode=0o700)
    history = gate.ROOT / "receipts" / gate.fingerprint(FAMILY, ACTUAL, frozen)
    require(not list(history.glob("*.json")), "Prior receipt")
    with ExitStack() as stack:
        profiles = {}
        seed = None

        def construct():
            nonlocal seed
            seed = stack.enter_context(
                synthetic.templates(args.core, root / "workspace", paired=True)
            )
            require(seed["logical_sha256"] == frozen["seed"], "Seed drift")
            immutable_save(root, "seed", seed)
            config = (
                settings(args.settings)
                if args.mode == "run"
                else dict(OPENAI_API_KEY="offline", TYPESAFE_JEV_API_KEY="offline")
            )
            stack.enter_context(patch.dict(os.environ, config))
            metrics = asyncio.run(worker.clients())
            for name, manifest in ARMS.items():
                with ExitStack() as arm:
                    session = mounted(
                        arm, root, seed, folder, "probe-" + name, manifest
                    )
                    profiles[name] = int(
                        session[0].observations.profile == frozen[name]
                    )
            return dict(
                metrics,
                native=len(profiles),
                rollback=1,
                browser=len(profiles),
                **profiles,
            )

        if args.mode == "dry":
            with gate.experiment(FAMILY, plan, EVIDENCE, ACTUAL, frozen, check=True):
                pass
            gate.verify_measurements(
                gate.requirements(
                    gate.load(gate.ROOT / "catalog.json")[FAMILY], ACTUAL
                ),
                construct(),
            )
            return
        with gate.experiment(
            FAMILY, plan, EVIDENCE, ACTUAL, frozen, construct=construct
        ) as receipt:
            require(gate.load(receipt)["status"] == "verified", "Unverified")
            immutable_save(root, "receipt", dict(path=str(receipt)))
            for name in ARMS:
                arm = stack.enter_context(ExitStack())
                session = mounted(arm, root, seed, folder, name, ARMS[name])
                j = session[0].observations
                require(j.profile == frozen[name], "Unregistered profile")
                try:
                    turns.record_group(session, GROUP, root / name)
                finally:
                    arm.close()
                    m = ARMS[name]
                    immutable_save(
                        root / name,
                        "observer",
                        dict(
                            manifest=m,
                            resolved=Profile.model_validate(m).model_dump(),
                            profile=j.profile,
                            tips=j.seal(),
                        ),
                    )
            immutable_save(root, "verified", replay(root))


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["prepare", "check", "dry", "run", "replay"])
    for field in ["build", "output", "core", "settings"]:
        parser.add_argument(field, type=Path)
    execute(parser.parse_args())
