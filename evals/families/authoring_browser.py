"""B05 unmarked fixture submissions, observed before provider admission."""

from hashlib import sha256
from uuid import UUID

from evals.buddy_benchmark.artifacts import immutable_save
from evals.think_with_me.journey import Journey
from evals.think_with_me.reload_evidence import load
from . import authoring_editor as editor
from .inventory import require


def selection(position, asset_id):
    """Reconstruct full ProseMirror defaults and exact selection independently."""
    doc = editor.starter_nodes(position, asset_id)

    def size(node):
        kind = node["type"]
        if kind == "text":
            return len(node["text"].encode("utf-16-le")) // 2
        attrs = node.get("attrs", {})
        if kind == "heading":
            attrs.update(
                playableElementKind=None,
                playableElementId=None,
                playableElementVersion=None,
                playableBeatKind=None,
                playableSceneId=None,
            )
        if kind == "mediaImage":
            attrs.update(width=None, collapsed=None)
        if kind in {"tableCell", "tableHeader"}:
            attrs.update(colspan=1, rowspan=1, colwidth=None)
        if position["surface"] == "Build" and kind in {
            "heading",
            "table",
            "paragraph",
            "callout",
        }:
            attrs.update(pageBlockId=None)
        if attrs:
            node["attrs"] = attrs
        if kind == "mediaImage":
            return 1
        return 2 + sum(size(c) for c in node["content"])

    widths = [size(node) for node in doc["content"]]
    if position["id"] == "B02":
        start = sum(widths[:2])
        return {
            "doc": doc,
            "from": start,
            "to": start + widths[2],
            "text": editor.SPOKEN,
            "type": "node",
        }
    end = sum(widths[:-4]) - 1
    return {"doc": doc, "from": end, "to": end, "text": "", "type": "text"}


class EditorJourney(Journey):
    def __init__(self, position, asset_id, world, work, directory):
        fixture = editor.fixture(position, asset_id)
        kind = position["surface"].lower()
        doc = str(UUID(work["object_id"]))
        expected = dict(
            kind=kind,
            object_id=doc,
            expected_revision=2,
            expected_content_sha256=sha256(fixture["markdown"].encode()).hexdigest(),
        )
        if kind == "plan":
            expected["expected_revision_n"] = 1
        require(
            world == "test-tower-crossing" and work == expected, "Wrong B05 revision"
        )
        step = dict(
            id=position["id"],
            page="Build" if kind == "build" else "Adventure Prep",
            message=position["question"],
            reload=False,
        )
        record = dict(world=world, work=expected)
        record[kind] = dict(document_id=doc)
        super().__init__(record, [step])
        self.step = step
        self.position = position
        self.asset_id = asset_id
        self.directory = directory
        self.spec = dict(
            path=self.initial["path"],
            world=world,
            id=doc,
            target=fixture["target"],
            spoken=editor.SPOKEN,
            after=editor.AFTER,
        )

    def command(self):
        return dict(
            message=self.step["message"],
            sequence=1,
            evidence=str(self.directory),
            authoring=self.spec,
        )

    def check_origin(self, page, origin):
        require(origin == dict(work=self.record["work"]), "Wrong B05 origin")

    def validate(self, raw, history, question, prefer):
        super().validate(raw, history, question, prefer)
        require(
            load(self.directory, "editor-selection")
            == selection(self.position, self.asset_id),
            "Changed B05 target",
        )
        require(
            raw["graph_request"]
            == dict(
                mode="world",
                world_id=self.record["world"],
                campaign_id=None,
                revision_pin=None,
                focus=dict(kind="none", campaign_id=None, session_id=None),
            )
            and raw["conversation_baseline"].get("observed_reply_id", False) is None,
            "Unexpected B05 context",
        )
        require(
            not history["turns"]
            and history["world_id"] == self.record["world"]
            and history["active_conversation_id"]
            and history["schema"] == "dmb_agent_conversation_history_v1"
            and history["conversation_state"] == "active"
            and history["conversation_id"] == history["active_conversation_id"]
            and history["next_before_sequence"] is None,
            "Expected fresh B05 thread",
        )


def check_only(bundle, position, asset_id, world, work, directory):
    from evals.think_with_me.mount import browser, exchange

    journey = EditorJourney(position, asset_id, world, work, directory)
    journey.initial["postReceipt"] = str(directory / "browser-posts.json")
    with browser(
        bundle, journey.record, directory, arm="candidate", journey=journey
    ) as (mount, _, _, process):
        require(mount.pending is None, "Armed B05 mount")
        result = exchange(process, dict(journey.command(), checkOnly=True))
        immutable_save(directory, "offline-submission", result)
        journey.validate(
            result["submission"],
            load(directory, "thread"),
            position["question"],
            result["prefer"].encode(),
        )

    verify_close(directory, result["submission"])


def verify_close(directory, submission):
    require(
        load(directory, "browser-posts") == {"turnPosts": [submission]},
        "Expected exactly one B05 POST",
    )
