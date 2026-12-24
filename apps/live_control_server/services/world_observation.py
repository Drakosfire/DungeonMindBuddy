"""Versioned, request-local observation of the World runtime for private fixtures."""
from contextvars import ContextVar
from hashlib import sha256
import json
from uuid import uuid4

_ACTIVE = ContextVar("world_send_observation", default=None)
VERSION = "world_observation_v1"


class SendEvents:
    def __init__(self, run, trace, client):
        self.run = run
        self.trace = trace
        self.client = client
        self.id = str(uuid4())
        self.sequence = 0
        self.previous = None
        self.invocation = 0
        self.closed = False
        self.pending = None

    def emit(self, kind, **data):
        if self.closed:
            raise RuntimeError("Closed local observation")
        if kind == "request":
            if self.pending is not None:
                raise ValueError("Overlapping worker requests")
            self.pending = (data["pid"], data["sequence"])
        if kind == "exchange":
            if self.pending != (data["pid"], json.loads(data["wire"])["sequence"]):
                raise ValueError("Worker response without matching request")
            self.pending = None
        self.sequence += 1
        event = dict(version=VERSION, id=self.id, client=self.client, world=self.run.world_id,
                     profile_sha256=self.run.digest, sequence=self.sequence,
                     previous=self.previous, invocation=self.invocation,
                     kind=kind, data=data, **self.trace.correlation)
        wire = json.dumps(event, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()
        digest = sha256(wire).hexdigest()
        try:
            acknowledged = self.run.observe(wire)
        except Exception:
            self.closed = True
            raise
        if acknowledged != digest:
            self.closed = True
            raise RuntimeError("Missing local observation acknowledgment")
        self.previous = digest


def begin(trace, client):
    run = getattr(trace, "world_experiment", None)
    if run is None or run.observe is None:
        return None
    events = SendEvents(run, trace, client)
    events.emit("begin")
    return _ACTIVE.set(events)


def end(token, returned):
    if token is None:
        return
    events = _ACTIVE.get()
    _ACTIVE.reset(token)
    try:
        events.emit("end", returned=returned, count=events.sequence + 1, unacknowledged=events.pending)
    finally:
        events.closed = True


def current():
    return _ACTIVE.get()


def provider(kind, owner, prepared, **details):
    events = current()
    if events is None:
        return
    turn = owner.adapter.fence.turn
    events.emit(kind, provider_attempt_id=str(prepared.attempt_id),
                request_id=f"generationengine:{prepared.attempt_id}",
                sha256=prepared.body_sha256, body=prepared.body.decode(),
                attempt=turn.attempt, turn=str(turn.turn_id), conversation=str(turn.conversation_id),
                **details)


def selection(owner):
    events = current()
    if events is None or owner.authorization is None:
        return
    event = getattr(owner, "selection_event", None)
    events.emit("selection", provider_attempt_id=str(owner.authorization.provider_attempt_id),
                work=getattr(owner, "world_work", None),
                selection=event.model_dump_json() if event is not None else None)


def verify(wires, *, client, world, profile_sha256, final_sha256):
    """Check a single raw export without network, credentials or side effects."""
    previous = identity = None
    rows = []
    for index, wire in enumerate(wires, 1):
        row = json.loads(wire)
        if index == 1:
            identity = row["id"]
        if (not identity or row["id"] != identity or row["sequence"] != index
                or row["previous"] != previous or row["client"] != client or row["world"] != world
                or row["profile_sha256"] != profile_sha256 or row["version"] != VERSION
                or (row["kind"] == "begin") != (index == 1)
                or (rows and rows[-1]["kind"] == "end")):
            raise ValueError("Observation identity or order changed")
        if row["kind"] in {"domain", "opening", "ballot", "writer", "review"}:
            data = row["data"]
            if sha256(data["body"].encode()).hexdigest() != data["sha256"]:
                raise ValueError("Changed provider request")
        previous = sha256(wire).hexdigest()
        rows.append(row)
    if not rows or rows[-1]["kind"] != "end" or rows[-1]["data"]["count"] != len(rows):
        raise ValueError("Incomplete observation")
    if previous != final_sha256:
        raise ValueError("End digest changed")
    return rows
