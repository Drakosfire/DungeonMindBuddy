"""One private response to an admitted draft read on a live discussion stream."""
from concurrent.futures import Future, InvalidStateError
from contextvars import ContextVar
from threading import Lock
from uuid import UUID, uuid4
from typing import Literal

from pydantic import Field, model_validator

from application_state.agent_conversation.types import StrictModel, WorkingText, WorldDiscussionOrigin, SavedSceneReply


class DraftReply(StrictModel):
    request_id: UUID
    client_turn_id: str
    turn_id: UUID
    attempt: int = Field(strict=True, ge=1)
    surface_id: WorldDiscussionOrigin
    instance_id: str
    draft: WorkingText | None
    purpose: Literal["draft", "saved_scene"] = "draft"
    saved_scene: SavedSceneReply | None = None

    @model_validator(mode="after")
    def separate_reads(self):
        if self.purpose == "saved_scene":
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
                             *, purpose="draft"):
        self.loop.call_soon_threadsafe(self._open, reply, world_id, turn_id, attempt, surface_id, instance_id, purpose)

    def _open(self, reply, world_id, turn_id, attempt, surface_id, instance_id, purpose):
        if self.closed or self.reply is not None or reply.done():
            reply.cancel()
            return
        self.reply = reply
        request_id = uuid4()
        binding = (self.subject, world_id, self.client_turn_id, turn_id, attempt, surface_id, instance_id, purpose)
        with _lock:
            _pending[request_id] = (binding, reply)
        reply.add_done_callback(lambda _: _retire(request_id))
        if not reply.done():
            self.publish(dict(kind="draft_requested", world_id=world_id, request_id=str(request_id),
                              turn_id=str(turn_id), attempt=attempt, surface_id=surface_id, instance_id=instance_id,
                              **({"purpose": purpose} if purpose != "draft" else {})))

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
        _, reply = _pending.pop(body.request_id)
    try:
        reply.set_result(body.saved_scene if body.purpose == "saved_scene" else body.draft)
    except InvalidStateError:
        return False
    return True
