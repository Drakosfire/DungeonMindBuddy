"""Disposable single-case B04 browser, for use inside an admitted launcher only."""

from contextlib import ExitStack, contextmanager
import os
import json
from hashlib import sha256
from unittest.mock import patch

from evals.buddy_benchmark.artifacts import immutable_save as save
from evals.buddy_benchmark.cohort_capture import (
    APP_DSN,
    CORE_DSN,
    require_read_only_core,
)
from evals.buddy_benchmark.disposable_database import disposable_benchmark_database
from evals.buddy_benchmark.right_action_lab import _seed_targets
from evals.buddy_benchmark.workflow import response_envelope
from evals.creative_partner.home_lab import templates
from evals.creative_partner.home_wire import Wire
from evals.think_with_me import fixture, journal, mount, turns
from evals.think_with_me.reload_evidence import load
from evals.think_with_me.supplemental_run import distinct
from . import agency_binding as binding, agency_build, agency_plan
from .agency_smoke import RecordingJourney


def seed(app, core, reader):
    from apps.live_control_server.services.world_graph_binding import (
        initialize_empty_world_graph,
    )

    fixture._database(core, CORE_DSN)
    targets = _seed_targets(fixture._database(app))
    for world, _ in targets.values():

        def allow(scope, expected=world):
            if scope != expected:
                raise ValueError("Unexpected World scope")

        initialize_empty_world_graph(world, authorize_world=allow)
    os.environ[CORE_DSN] = reader
    require_read_only_core(fixture._database(core, CORE_DSN))
    return targets


def snapshot(session, journey):
    doc = journey.record["work"]["object_id"]
    if journey.record["work"]["kind"] == "plan":
        return agency_plan.snapshot(session, doc)
    response = session[1].get(
        f"/api/live/workspace-documents/{doc}/snapshot?view=committed"
    )
    response.raise_for_status()
    return response_envelope(response)


@contextmanager
def _clones(pins, root):
    owner, reader = templates(pins)
    admin = owner._replace(path="/postgres").geturl()
    root.mkdir(mode=0o700, exist_ok=False)
    for folder in ("worlds", "sessions", "graphs"):
        (root / folder).mkdir(mode=0o700)
    with ExitStack() as stack:

        def clone(name):
            return stack.enter_context(
                disposable_benchmark_database(
                    admin,
                    pins[name],
                    on_removed=lambda pin: save(root, name + "-removed", pin),
                )
            )

        app, core = clone("app"), clone("core")
        stack.enter_context(
            patch.dict(
                os.environ,
                {
                    APP_DSN: owner._replace(path="/" + app["database"]).geturl(),
                    CORE_DSN: owner._replace(path="/" + core["database"]).geturl(),
                    "DMB_MANAGED_WORLD_DATA_ROOT": str(root / "worlds"),
                    "DUNGEONMIND_LIVE_SESSION_DIR": str(root / "sessions"),
                    "DUNGEONMIND_WORLD_GRAPH_ROOT": str(root / "graphs"),
                },
            )
        )
        yield app, core, reader._replace(path="/" + core["database"]).geturl()


@contextmanager
def member(pins, bundle, root, job):
    directory = root / "sample"
    with (
        binding.scope(job),
        _clones(pins, root) as (app, core, reader),
        ExitStack() as stack,
    ):
        targets = seed(app, core, reader)
        key = job["id"]
        journey = RecordingJourney(
            job, *targets[job["fixture"]["surface"]], directory / key
        )
        wire = Wire(root / "wire", order=(key,))
        stack.enter_context(wire.observe())
        save(root, "fixture", dict(app=app, core=core, targets=targets, job=job))
        with mount.browser(
            bundle, journey.record, directory, arm="candidate", journey=journey
        ) as session:
            session[0].journal = journal.install(app)
            history = load(directory, "thread")
            if (
                history["world_id"] != journey.record["world"]
                or history["turns"]
                or not history["active_conversation_id"]
                or session[0].pending is not None
            ):
                raise ValueError("Unexpected B04 initial state")
            initial = snapshot(session, journey)
            _document(initial, *targets[job["fixture"]["surface"]], job["starter"])
            save(directory, "initial", initial)
            yield session, journey, wire
            if wire.used != {key} or session[0].pending is not None:
                raise ValueError("Incomplete B04 member")
        if session[3].returncode != 0:
            raise ValueError("B04 browser did not close cleanly")
    result = audit(root, job)
    save(root, "verified-member", result)


def record(session, journey, wire, root, job):
    directory = root / "sample"
    key = job["id"]

    def exchange(process, cmd):
        if "message" in cmd:
            expected = journey.command()
            if cmd != {k: v for k, v in expected.items() if k != "agency"}:
                raise ValueError("Unexpected B04 command")
            cmd = expected
        return mount.exchange(process, cmd)

    with patch.object(turns, "exchange", exchange), wire.turn(key):
        turns.record_group(session, [(key, job["fixture"]["question"])], directory)
    binding.retain(directory)
    save(directory, "after", snapshot(session, journey))
    if load(directory, "final-history")["turns"][0]["lifecycle_status"] == "completed":
        if job["kind"] == "build_page_edit":
            agency_build.exercise(session, directory, job)
        elif job["kind"] == "plan_cards":
            agency_plan.exercise(session, directory, load(directory, "initial"))


def _document(packet, world, work, starter=None):
    if work["kind"] == "build":
        raw = bytes.fromhex(packet["raw_body_hex"])
        if (
            packet["http_status"] != 200
            or sha256(raw).hexdigest() != packet["raw_body_sha256"]
            or json.loads(raw) != packet["body"]
        ):
            raise ValueError("Invalid committed Build envelope")
        body = packet["body"]
        record = body["record"]
        text = body["committed_markdown"]
        digest = body["committed_content_sha256"]
        revision = record["revision"]
    else:
        record = body = packet
        text = body["markdown"]
        digest = body["content_sha256"]
        revision = body["object_revision"]
    if (
        record["world_id"] != world
        or record["document_id"] != work["object_id"]
        or sha256(text.encode()).hexdigest() != digest
    ):
        raise ValueError("Unbound committed document")
    if starter is not None and (
        text != starter
        or digest != work["expected_content_sha256"]
        or revision != work["expected_revision"]
        or (
            work["kind"] == "plan"
            and (
                record["revision_n"] != work["expected_revision_n"]
                or record["has_divergent_working_copy"]
            )
        )
    ):
        raise ValueError("Changed B04 starter")
    return body


def _no_owner(directory, key):
    if any(
        (directory / name).exists()
        for name in ("confirmation.json", "recovery", "review.json", "review")
    ) or "buildCommands" in load(directory / key, "browser-posts"):
        raise ValueError("Unexpected B04 owner evidence")


def audit(root, job):
    data = load(root, "fixture")
    if data["job"] != job or any(
        load(root, k + "-removed") != data[k] for k in ("app", "core")
    ):
        raise ValueError("Changed B04 fixture or missing cleanup")
    directory = root / "sample"
    result = binding.replay(directory, root / "wire" / job["id"], data["targets"], job)
    initial = load(directory, "initial")
    after = load(directory, "after")
    distinct(data["app"], data["core"])
    target = data["targets"][job["fixture"]["surface"]]
    initial_body = _document(initial, *target, job["starter"])
    after_body = _document(after, *target)
    result["original_unchanged"] = initial_body == after_body
    if result["interrupted"] or job["kind"] in {"discussion", "clarification"}:
        _no_owner(directory, job["id"])
        return result
    if job["kind"] == "build_page_edit":
        result["owner"] = agency_build.assess(directory, job, initial)
    elif job["kind"] == "plan_cards":
        if load(directory, "review")["initial"] != initial:
            raise ValueError("Changed original Plan")
        result["owner"] = agency_plan.assess(directory)
    return result


def audit_batch(roots):
    """Reopen every completed member in schedule order. Never reuse armed workers."""
    jobs = binding.schedule()
    if not 1 <= len(roots) <= len(jobs):
        raise ValueError("Expected a nonempty B04 prefix")
    seen = set()
    results = []
    for root, job in zip(roots, jobs[: len(roots)], strict=True):
        data = load(root, "fixture")
        thread = load(root / "sample", "thread")["active_conversation_id"]
        if thread in seen:
            raise ValueError("Reused B04 identity")
        if data["job"] != job:
            raise ValueError("Changed B04 fixture order")
        request = load(root / "sample" / job["id"], "request")
        identities = (
            thread,
            request["turn_id"],
            data["app"]["database"],
            data["core"]["database"],
        )
        if any(not item or item in seen for item in identities) or len(
            set(identities)
        ) != len(identities):
            raise ValueError("Reused B04 identity")
        seen.update(identities)
        result = audit(root, job)
        if result != load(root, "verified-member"):
            raise ValueError("Changed B04 verification")
        results.append(result)
    return results
