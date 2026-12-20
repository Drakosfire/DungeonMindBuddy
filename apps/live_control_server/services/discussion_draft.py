"""One private response to an admitted draft read on a live discussion stream."""
from concurrent.futures import Future, InvalidStateError
from contextvars import ContextVar
from threading import Lock
from uuid import UUID, uuid4
from typing import Literal

from pydantic import Field, model_validator

from application_state.agent_conversation.plan_authoring import PlanAuthoringOpeningCapture, PlanAuthoringComposedSnapshotV1
from application_state.agent_conversation.plan_composed_targeting import ComposedPlanPlacementCatalogV1
from application_state.agent_conversation.plan_placement import PlanPlacementCatalogV2
from application_state.agent_conversation.types import (
    StrictModel, WorkingText, WorldDiscussionOrigin, SavedSceneReply, world_turn_key,
)


class AdventureTarget(StrictModel):
    """Host-only coordinates. An editor response grants no permission to write."""
    model_config = {"frozen": True}

    conversation_id: UUID
    pointer_revision: int = Field(strict=True, ge=1)
    document_id: str = Field(min_length=1)
    revision: int = Field(strict=True, ge=1)
    content_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")

    def matches(self, capture, world, client_turn_id):
        return (capture.world_id == world and capture.document_id == self.document_id
                and capture.base_revision == self.revision and capture.base_content_sha256 == self.content_sha256
                and capture.conversation_id == self.conversation_id
                and capture.expected_pointer_revision == self.pointer_revision
                and capture.idempotency_key == world_turn_key(world, client_turn_id))


class AdventureCapture(StrictModel):
    capture: PlanAuthoringOpeningCapture
    catalog: PlanPlacementCatalogV2 | None

    @model_validator(mode="after")
    def bound_placement(self):
        if self.capture.saved_reply is not None:
            raise ValueError("Saved clarification is a separate operation")
        if isinstance(self.capture, PlanAuthoringComposedSnapshotV1):
            if self.catalog is not None:
                raise ValueError("Composed locations are derived from the saved layout")
            ComposedPlanPlacementCatalogV1.freeze(self.capture)
        elif self.catalog is None:
            raise ValueError("Missing Adventure locations")
        else:
            self.catalog.require_original(self.capture, complete=True)
        return self


class DraftReply(StrictModel):
    request_id: UUID
    client_turn_id: str
    turn_id: UUID
    attempt: int = Field(strict=True, ge=1)
    surface_id: WorldDiscussionOrigin
    instance_id: str
    draft: WorkingText | None
    purpose: Literal["draft", "saved_scene", "plan_authoring"] = "draft"
    authoring: AdventureCapture | None = None
    saved_scene: SavedSceneReply | None = None

    @model_validator(mode="after")
    def separate_reads(self):
        if self.purpose == "plan_authoring":
            if self.surface_id != "plan" or self.draft is not None or self.saved_scene is not None:
                raise ValueError("Adventure placement requires its own read")
        elif self.authoring is not None:
            raise ValueError("Only a placement request may receive an editor capture")
        elif self.purpose == "saved_scene":
            if self.surface_id != "plan" or self.draft is not None:
                raise ValueError("A save receipt cannot supply editor contents")
        elif self.saved_scene is not None:
            raise ValueError("A draft read cannot supply a save receipt")
        return self


# A disappearing worker or stream makes this read unavailable. It cannot start
# another turn or grant access to an editor. Entries live only for the read wait.
_pending = {}
_lock = Lock()
draft_sink: ContextVar["DraftChannel | None"] = ContextVar("draft_sink", default=None)


class DraftChannel:
    def __init__(self, loop, publish, subject, client_turn_id):
        self.loop, self.publish = loop, publish
        self.subject, self.client_turn_id = subject, client_turn_id
        self.reply = None
        self.closed = False

    def call_soon_threadsafe(self, reply: Future, world_id, turn_id, attempt, surface_id, instance_id,
                             *, purpose="draft", target: AdventureTarget | None = None):
        if ((purpose == "plan_authoring") != (target is not None)
                or (target is not None and surface_id != "plan")):
            raise ValueError("An Adventure capture requires its original target")
        self.loop.call_soon_threadsafe(self._open, reply, world_id, turn_id, attempt, surface_id, instance_id,
                                       purpose, target)

    def _open(self, reply, world_id, turn_id, attempt, surface_id, instance_id, purpose, target):
        if self.closed or self.reply is not None or reply.done():
            reply.cancel()
            return
        self.reply = reply
        request_id = uuid4()
        binding = (self.subject, world_id, self.client_turn_id, turn_id, attempt, surface_id, instance_id, purpose)
        with _lock:
            _pending[request_id] = (binding, reply, target)
        reply.add_done_callback(lambda _: _retire(request_id))
        if not reply.done():
            self.publish(dict(kind="draft_requested", world_id=world_id, request_id=str(request_id),
                              turn_id=str(turn_id), attempt=attempt, surface_id=surface_id, instance_id=instance_id,
                              **({"purpose": purpose} if purpose != "draft" else {}),
                              **({"target": target.model_dump(mode="json"),
                                  "idempotency_key": str(world_turn_key(world_id, self.client_turn_id))}
                                 if target is not None else {})))

    def close(self):
        self.closed = True
        if self.reply is not None:
            self.reply.cancel()


def _retire(request_id):
    with _lock:
        _pending.pop(request_id, None)


def deliver(subject, world_id, body: DraftReply):
    binding = (subject, world_id, body.client_turn_id, body.turn_id, body.attempt, body.surface_id, body.instance_id, body.purpose)
    with _lock:
        entry = _pending.get(body.request_id)
        if entry is None or entry[0] != binding:
            return False
        _, reply, target = entry
        if body.authoring is not None and (target is None or not target.matches(
                body.authoring.capture, world_id, body.client_turn_id)):
            return False
        _pending.pop(body.request_id)
    try:
        value = body.authoring if body.purpose == "plan_authoring" else (
            body.saved_scene if body.purpose == "saved_scene" else body.draft)
        reply.set_result(value)
    except InvalidStateError:
        return False
    return True
