"""One private response to an admitted draft read on a live discussion stream."""
from concurrent.futures import Future, InvalidStateError
from contextvars import ContextVar
from threading import Lock
from uuid import UUID, uuid4
from typing import Literal

from pydantic import Field, model_validator

from application_state.agent_conversation.adventure_placement import AdventureCapture
from application_state.build_proposal.types import BuildWriteCapability
from application_state.agent_conversation.types import (
    StrictModel, WorkingText, WorldDiscussionOrigin, SavedSceneReply, world_turn_key,
)


class PlacementTarget(StrictModel):
    """Host-only coordinates. An editor response grants no permission to write."""
    model_config = {"frozen": True}

    conversation_id: UUID
    pointer_revision: int = Field(strict=True, ge=1)
    document_id: str = Field(min_length=1)
    revision: int = Field(strict=True, ge=1)
    content_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")


class BuildTarget(PlacementTarget):
    saved_boundary: Literal[True] | None = Field(default=None, exclude_if=lambda value: value is None)

    def matches(self, capture, world, client_turn_id):
        basis = capture.basis
        return (basis.world_id == world and basis.document_id == self.document_id
                and basis.registry_revision == self.revision and basis.content_sha256 == self.content_sha256
                and basis.editor_sha256 is not None and capture.reference_image_id is None
                and capture.conversation_id == self.conversation_id
                and capture.expected_pointer_revision == self.pointer_revision
                and capture.idempotency_key == world_turn_key(world, client_turn_id))


class AdventureTarget(PlacementTarget):
    def matches(self, capture, world, client_turn_id):
        return (capture.world_id == world and capture.document_id == self.document_id
                and capture.base_revision == self.revision and capture.base_content_sha256 == self.content_sha256
                and capture.conversation_id == self.conversation_id
                and capture.expected_pointer_revision == self.pointer_revision
                and capture.idempotency_key == world_turn_key(world, client_turn_id))


class DraftReply(StrictModel):
    request_id: UUID
    client_turn_id: str
    turn_id: UUID
    attempt: int = Field(strict=True, ge=1)
    surface_id: WorldDiscussionOrigin
    instance_id: str
    draft: WorkingText | None
    purpose: Literal["draft", "saved_scene", "plan_authoring", "build_authoring"] = "draft"
    build: BuildWriteCapability | None = None
    authoring: AdventureCapture | None = None
    saved_scene: SavedSceneReply | None = None

    @model_validator(mode="after")
    def separate_reads(self):
        if self.purpose == "build_authoring":
            if (self.surface_id != "build" or self.draft is not None or self.authoring is not None
                    or self.saved_scene is not None):
                raise ValueError("Build placement requires its own read")
        elif self.build is not None:
            raise ValueError("Only a Build placement request may receive a Build capture")
        elif self.purpose == "plan_authoring":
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
                             *, purpose="draft", target: AdventureTarget | BuildTarget | None = None):
        placement = {"plan_authoring": ("plan", AdventureTarget), "build_authoring": ("build", BuildTarget)}
        if (purpose in placement and placement[purpose] != (surface_id, type(target))
                or purpose not in placement and target is not None):
            raise ValueError("A placement request requires its original target")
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
        if body.build is not None and (not isinstance(target, BuildTarget) or not target.matches(
                body.build, world_id, body.client_turn_id)):
            return False
        _pending.pop(body.request_id)
    try:
        value = {"build_authoring": body.build, "plan_authoring": body.authoring,
                 "saved_scene": body.saved_scene, "draft": body.draft}[body.purpose]
        reply.set_result(value)
    except InvalidStateError:
        return False
    return True
