"""Bind each B04 editor and initial World submission to the registered starter."""

from hashlib import sha256
import json
from uuid import UUID

from evals.buddy_benchmark.artifacts import immutable_save
from evals.think_with_me.journey import Journey
from .agency_cases import schedule


class AgencyJourney(Journey):
    def __init__(self, job, world, work, directory):
        if job not in schedule():
            raise ValueError("Unregistered B04 case")
        fixture = job["fixture"]
        kind = fixture["surface"]
        plan = kind == "plan"
        expected = dict(
            kind=kind,
            object_id=str(UUID(work["object_id"])),
            expected_revision=2,
            expected_content_sha256=sha256(job["starter"].encode()).hexdigest(),
        )
        if plan:
            expected.update(expected_revision_n=1)
        if work != expected or world != (
            "test-right-action-plan-cards" if plan else "test-right-action-page-edit"
        ):
            raise ValueError("Wrong B04 starter")
        self.directory = directory
        step = dict(
            id=job["id"],
            page="Adventure Prep" if plan else "Build",
            message=fixture["question"],
        )
        record = dict(world=world, work=expected)
        record[kind] = dict(document_id=expected["object_id"])
        super().__init__(record, [step])
        self.step = step
        self.editor = dict(
            path=self.initial["path"],
            world=world,
            id=expected["object_id"],
            body=job["starter"].removeprefix("# ").rstrip("\n"),
            text=fixture.get("selection", ""),
        )

    def check_origin(self, page, origin):
        # The original Plan is prose without a playable scene.
        if origin != dict(work=self.record["work"]):
            raise ValueError("Wrong B04 origin")

    def validate(self, raw, history, question, prefer):
        super().validate(raw, history, question, prefer)
        if (
            history["turns"]
            or not history["active_conversation_id"]
            or history.get("world_id") != self.record["world"]
            or history.get("schema") != "dmb_agent_conversation_history_v1"
            or history.get("conversation_state") != "active"
            or history.get("conversation_id") != history["active_conversation_id"]
            or history.get("next_before_sequence", False) is not None
            or raw["conversation_baseline"].get("observed_reply_id", False) is not None
            or raw["graph_request"]
            != dict(
                mode="world",
                world_id=self.record["world"],
                campaign_id=None,
                revision_pin=None,
                focus=dict(kind="none", campaign_id=None, session_id=None),
            )
        ):
            raise ValueError("Unexpected B04 context")
        observation = json.loads(
            (self.directory / "editor-selection.json").read_bytes()
        )
        start, end = observation["from"], observation["to"]
        text = self.editor["text"]
        if (
            type(start) is not int
            or type(end) is not int
            or start < 1
            or end - start != len(text)
            or observation["body"] != self.editor["body"]
            or observation["text"] != text
            or (text and start != 1 + self.editor["body"].index(text))
        ):
            raise ValueError("Unbound B04 selection")

    def command(self):
        return dict(
            message=self.step["message"],
            sequence=1,
            evidence=str(self.directory),
            agency=self.editor,
        )


def check_only(bundle, job, targets, directory):
    """Use a fresh disposable World and unarmed mount. No provider or grade."""
    from evals.think_with_me.mount import browser, exchange

    world, work = targets[job["fixture"]["surface"]]
    journey = AgencyJourney(job, world, work, directory)
    with browser(
        bundle, journey.record, directory, arm="candidate", journey=journey
    ) as (mount, _, _, process):
        if mount.pending is not None:
            raise ValueError("Offline B04 mount armed")
        observed = exchange(process, dict(journey.command(), checkOnly=True))
        immutable_save(
            directory,
            "offline-submission",
            dict(
                check_only=True,
                submission=observed["submission"],
                prefer=observed["prefer"],
            ),
        )
        history = json.loads((directory / "thread.json").read_bytes())
        journey.validate(
            observed["submission"],
            history,
            job["fixture"]["question"],
            observed["prefer"].encode(),
        )
