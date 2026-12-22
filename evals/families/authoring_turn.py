"""One B05 editor turn inside an admitted worker. No entry point or acceptance."""

from contextlib import contextmanager
from hashlib import sha256
import json
import os
from unittest.mock import patch

from evals.buddy_benchmark.artifacts import immutable_save as save
from evals.buddy_benchmark.cohort_capture import CORE_DSN, require_read_only_core
from evals.creative_partner.home_wire import Wire
from evals.think_with_me import fixture, journal, mount, turns
from evals.think_with_me.reload_evidence import load
from evals.think_with_me.supplemental_run import distinct
from . import (
    agency_binding as binding,
    agency_worker as lab,
    authoring_editor as editor,
)
from .authoring_browser import EditorJourney, verify_close
from .inventory import require

# Original synthetic three-by-two green PNG. Never upload it.
IMAGE = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000030000000208020000001216f14d0000001149444154789c6364686080002606180000093c0084fa8014d00000000049454e44ae426082"
)
WORLD = "test-tower-crossing"
LIMIT = 27


def job(position):
    # Validate against the pinned fixture and exclude marked cases here.
    editor.fixture(position, "00000000-0000-0000-0000-000000000000")
    return dict(
        id=position["id"],
        variant=f"{position['surface']}-{position['number']}",
        fixture=dict(
            surface=position["surface"].lower(), question=position["question"]
        ),
    )


def _scope(position):
    spec = job(position)
    return binding._turn_scope(spec["id"], spec["fixture"], LIMIT)


class Capture(EditorJourney):
    def __init__(self, position, asset, work, directory):
        super().__init__(position, asset, WORLD, work, directory)
        self.initial["postReceipt"] = str(directory / "browser-posts.json")

    def command(self):
        cmd = super().command()
        cmd["blockTurn"] = cmd.pop("authoring")
        return cmd

    def validate(self, raw, history, question, prefer):
        super().validate(raw, history, question, prefer)
        save(
            self.directory,
            "submission-header",
            dict(client=raw["turn_id"], prefer=prefer.decode("ascii")),
        )


def _image(asset):
    from application_state import media

    body = media.read_staged_bytes(asset, "local_operator")
    require(body == IMAGE, "Changed B05 image")
    return dict(asset=asset, digest=sha256(body).hexdigest())


def _seed(app, core, reader, position):
    import psycopg
    from application_state import media
    from application_state.world_catalog.service import create_world, list_worlds
    from application_state.content.pages import create_committed_lore_page
    from application_state.content.service import commit_plan, create_world_plan
    from apps.live_control_server.services.world_graph_binding import (
        initialize_empty_world_graph,
    )

    dsn = fixture._database(app)
    fixture._database(core, CORE_DSN)
    require(not list_worlds(), "Nonempty B05 template")
    world = create_world(name="[TEST] Tower Crossing").record.world_id
    require(world == WORLD, "Unexpected B05 World")

    def allow(scope):
        require(scope == WORLD, "Unexpected B05 graph")

    initialize_empty_world_graph(world, authorize_world=allow)
    os.environ[CORE_DSN] = reader
    require_read_only_core(fixture._database(core, CORE_DSN))
    asset = str(
        media.stage_image(IMAGE, "local_operator", {"fixture": "Tower Crossing"})[
            "asset_id"
        ]
    )
    markdown = editor.fixture(position, asset)["markdown"]
    kind = position["surface"].lower()
    if kind == "build":
        with psycopg.connect(dsn) as conn:
            page, revision = create_committed_lore_page(
                conn, world_id=world, title="Tower Crossing", markdown=markdown
            )
        obj = page.page
    else:
        obj = create_world_plan(title="Tower Crossing", world_id=world)
        obj, revision = commit_plan(
            str(obj.work_object_id),
            markdown,
            expected_revision=obj.object_revision,
            expected_world_id=world,
        )
    work = dict(
        kind=kind,
        object_id=str(revision.work_object_id),
        expected_revision=obj.object_revision,
        expected_content_sha256=revision.content_sha256,
    )
    if kind == "plan":
        work.update(expected_revision_n=revision.revision_n)
    return work, asset


@contextmanager
def member(pins, bundle, root, position):
    key = position["id"]
    directory = root / "sample"
    with _scope(position), lab._clones(pins, root) as (app, core, reader):
        work, asset = _seed(app, core, reader, position)
        journey = Capture(position, asset, work, directory / key)
        save(
            root,
            "fixture",
            dict(app=app, core=core, work=work, image=_image(asset), position=position),
        )
        wire = Wire(root / "wire", order=(key,))
        with (
            wire.observe(),
            mount.browser(
                bundle, journey.record, directory, arm="candidate", journey=journey
            ) as session,
        ):
            session[0].journal = journal.install(app)
            history = load(directory, "thread")
            require(
                history["world_id"] == WORLD
                and not history["turns"]
                and history["active_conversation_id"]
                and session[0].pending is None,
                "Unexpected B05 thread",
            )
            initial = lab.snapshot(session, journey)
            lab._document(
                initial, WORLD, work, editor.fixture(position, asset)["markdown"]
            )
            save(directory, "initial", initial)
            yield session, journey, wire
            require(
                wire.used == {key} and not wire.refused and session[0].pending is None,
                "Incomplete B05 turn",
            )
        require(session[3].returncode == 0, "B05 browser did not close")
        save(root, "final-image", _image(asset))
    save(root, "verified-turn", audit(root, position))


def record(session, journey, wire, root):
    directory = root / "sample"
    key = journey.position["id"]

    def exchange(process, cmd):
        if "message" in cmd:
            expected = journey.command()
            require(
                cmd == {k: v for k, v in expected.items() if k != "blockTurn"},
                "Unexpected B05 command",
            )
            cmd = expected
        return mount.exchange(process, cmd)

    with patch.object(turns, "exchange", exchange), wire.turn(key):
        turns.record_group(session, [(key, journey.position["question"])], directory)
    binding.retain(directory)
    save(directory, "after", lab.snapshot(session, journey))


def audit(root, position):
    spec = job(position)
    data = load(root, "fixture")
    require(
        data["position"] == position
        and all(load(root, k + "-removed") == data[k] for k in ("app", "core")),
        "Unbound B05 fixture or cleanup",
    )
    distinct(data["app"], data["core"])
    asset = data["image"]["asset"]
    require(
        load(root, "final-image")
        == data["image"]
        == dict(asset=asset, digest=sha256(IMAGE).hexdigest()),
        "Unbound B05 image",
    )
    directory = root / "sample"
    path = directory / spec["id"]
    work = data["work"]
    journey = EditorJourney(position, asset, WORLD, work, path)
    verify_close(path, load(path, "request"))
    with _scope(position):
        result = binding._audit_turn(
            directory, root / "wire" / spec["id"], spec, journey
        )
    before = lab._document(
        load(directory, "initial"),
        WORLD,
        work,
        editor.fixture(position, asset)["markdown"],
    )
    after = lab._document(load(directory, "after"), WORLD, work)
    result["original_unchanged"] = before == after
    result["draft"] = draft(path)
    return result


def draft(path):
    raw = bytes.fromhex(load(path, "plan-wire-response")["raw_body_hex"])
    events = [
        json.loads(line[5:]) for line in raw.splitlines() if line.startswith(b"data:")
    ]
    asked = [event for event in events if event.get("kind") == "draft_requested"]
    replies = load(path, "draft-exchanges")
    require(len(asked) == len(replies) <= 1, "Missing or duplicate editor exchange")
    if not asked:
        return None
    request = load(path, "request")
    (row,) = load(path, "attempt-rows")
    return verify_draft(request, row, asked[0], replies[0])


def verify_draft(request, row, event, reply):
    purpose = event.get("purpose", "draft")
    payloads = {
        "build_authoring": "build",
        "plan_authoring": "authoring",
        "saved_scene": "saved_scene",
        "draft": "draft",
    }
    fields = dict(
        client_turn_id=request["turn_id"],
        turn_id=row["turn_id"],
        attempt=1,
        request_id=event["request_id"],
        **request["surface"],
    )
    supplied = reply["supplied"]
    require(
        event["world_id"] == WORLD
        and fields["request_id"]
        and all(event[k] == v and reply[k] == v for k, v in fields.items())
        and reply.get("purpose", "draft") == purpose
        and purpose in payloads
        and supplied in ([], [payloads[purpose]])
        and reply["path"] == f"/api/live/agent/worlds/{WORLD}/conversation/draft-reply"
        and type(reply["status"]) is int
        and 100 <= reply["status"] <= 599,
        "Unbound editor reply",
    )
    if purpose.endswith("_authoring"):
        from application_state.agent_conversation.types import world_turn_key

        target = event["target"]
        work = request["origin_work"]["work"]
        baseline = request["conversation_baseline"]
        require(
            purpose == fields["surface_id"] + "_authoring"
            and target["document_id"] == work["object_id"]
            and target["revision"] == work["expected_revision"]
            and target["content_sha256"] == work["expected_content_sha256"]
            and event.get("idempotency_key")
            == str(world_turn_key(WORLD, request["turn_id"]))
            and target["conversation_id"] == baseline["expected_active_conversation_id"]
            and target["pointer_revision"] == baseline["expected_pointer_revision"],
            "Unbound editor target",
        )
    else:
        require(
            "target" not in event
            and "idempotency_key" not in event
            and (purpose != "saved_scene" or fields["surface_id"] == "plan"),
            "Unexpected editor target",
        )
    return dict(purpose=purpose, supplied=supplied, status=reply["status"])
