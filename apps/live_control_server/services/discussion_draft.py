"""One private response to an admitted draft read on a live discussion stream."""
from concurrent.futures import Future, InvalidStateError
from contextvars import ContextVar
from threading import Lock
from typing import Literal
from uuid import UUID, uuid4

from pydantic import Field

from application_state.agent_conversation.types import StrictModel, WorkingText


class DraftReply(StrictModel):
    request_id: UUID
    client_turn_id: str
    turn_id: UUID
    attempt: int = Field(strict=True, ge=1)
    surface_id: Literal["build", "plan", "play"]
    instance_id: str
    draft: WorkingText | None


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

    def call_soon_threadsafe(self, reply: Future, world_id, turn_id, attempt, surface_id, instance_id):
        self.loop.call_soon_threadsafe(self._open, reply, world_id, turn_id, attempt, surface_id, instance_id)

    def _open(self, reply, world_id, turn_id, attempt, surface_id, instance_id):
        if self.closed or self.reply is not None or reply.done():
            reply.cancel()
            return
        self.reply = reply
        request_id = uuid4()
        binding = (self.subject, world_id, self.client_turn_id, turn_id, attempt, surface_id, instance_id)
        with _lock:
            _pending[request_id] = (binding, reply)
        reply.add_done_callback(lambda _: _retire(request_id))
        if not reply.done():
            self.publish(dict(kind="draft_requested", world_id=world_id, request_id=str(request_id),
                              turn_id=str(turn_id), attempt=attempt, surface_id=surface_id, instance_id=instance_id))

    def close(self):
        self.closed = True
        if self.reply is not None:
            self.reply.cancel()


def _retire(request_id):
    with _lock:
        _pending.pop(request_id, None)


def deliver(subject, world_id, body: DraftReply):
    binding = (subject, world_id, body.client_turn_id, body.turn_id, body.attempt, body.surface_id, body.instance_id)
    with _lock:
        entry = _pending.get(body.request_id)
        if entry is None or entry[0] != binding:
            return False
        _, reply = _pending.pop(body.request_id)
    try:
        reply.set_result(body.draft)
    except InvalidStateError:
        return False
    return True
