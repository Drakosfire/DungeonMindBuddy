"""Private per-attempt transport record. Never a source of runtime authority."""
from __future__ import annotations

from contextlib import contextmanager
from hashlib import sha256
import json
import logging
import os
import stat
from threading import Lock
from time import monotonic
from uuid import uuid5

from generationengine.dispatch_observation import observe_dispatch

from .agent_prompt_evidence import _directory
from .conversation_erasure import register_private_evidence


def _key(trace):
    return uuid5(trace.trace_id, "buddy-provider-transcript-v1")


def _scope(trace):
    return dict(world_id=trace.world_id, conversation_id=str(trace.conversation_id),
                turn_id=str(trace.turn_id), trace_id=str(trace.trace_id), attempt=trace.attempt)


def _encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode()


def _save(trace, calls):
    key = _key(trace)
    data = dict(schema="buddy_provider_transcript_v1", **_scope(trace), calls=calls)
    payload = _encode(dict(data=data, sha256=sha256(_encode(data)).hexdigest()))
    with register_private_evidence((trace.world_id, trace.conversation_id), kind="prompt",
                                   evidence_id=key), _directory() as directory:
        fd = os.open(f"{key}.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                     0o600, dir_fd=directory)
        with os.fdopen(fd, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.fsync(directory)


def read_transcript(trace):
    """Only supply an already authorized APP trace. Never accept a client path."""
    with _directory() as directory:
        fd = os.open(f"{_key(trace)}.json", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                     dir_fd=directory)
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(fd)
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                    or stat.S_IMODE(info.st_mode) != 0o600):
                raise ValueError("Private provider record unavailable")
            record = json.load(stream)
    data = record["data"]
    if (sha256(_encode(data)).hexdigest() != record["sha256"]
            or data["schema"] != "buddy_provider_transcript_v1"
            or any(data[k] != v for k, v in _scope(trace).items())):
        raise ValueError("Invalid provider transcript binding")
    return data


def _finish(call):
    chunks = call.pop("_bytes")
    encoding = call["encoding"]
    if call["phase"] == "headers" or call["phase"] == "chunk":
        call["phase"] = "interrupted"
    if call["status"] is None:
        return
    # Never expose error bodies which may echo the authorization credential.
    if not 200 <= call["status"] < 300:
        call["omission"] = "provider_error_body"
        return
    try:
        if encoding != "identity":
            import httpx
            if encoding == "unknown":
                raise ValueError()
            response = httpx.Response(200, headers={"Content-Encoding": encoding},
                                      stream=httpx.ByteStream(bytes(chunks)))
            if encoding not in httpx._decoders.SUPPORTED_DECODERS:
                raise ValueError()
            chunks = response.read()
        call["response"] = chunks.decode("utf-8")
    except Exception:
        call["omission"] = "undecodable_response"


@contextmanager
def capture_dispatch(adapter):
    calls = {}
    lock = Lock()
    started = monotonic()

    def observe(event):
        with lock:
            if event.phase == "prepared":
                calls[event.attempt_id] = dict(
                    provider_attempt_id=event.attempt_id, provider=event.provider, model=event.model,
                    api_mode=event.api_mode, request=event.body.decode("utf-8"), status=None,
                    encoding="identity", _bytes=bytearray(), start_ms=(monotonic()-started)*1000,
                    chunks=[])
            call = calls[event.attempt_id]
            call.update(phase=event.phase, elapsed_ms=event.elapsed_seconds*1000)
            if event.phase == "headers":
                call.update(status=event.status, encoding=event.encoding)
            if event.phase == "chunk":
                call["_bytes"].extend(event.body)
                call["chunks"].append([call["elapsed_ms"], len(event.body)])

    try:
        with observe_dispatch(observe):
            yield
    finally:
        try:
            with lock:
                trace = getattr(adapter.context_capture, "trace", None)
                if calls and trace:
                    for call in calls.values():
                        _finish(call)
                    _save(trace, list(calls.values()))
        except Exception:
            logging.getLogger(__name__).warning("Private provider transcript unavailable")
