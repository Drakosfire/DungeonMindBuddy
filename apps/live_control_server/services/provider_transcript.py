"""Private per-attempt transport record. Never a source of runtime authority."""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from hashlib import sha256
import json
import logging
import os
import stat
import zlib
from threading import Lock
from time import monotonic
from uuid import uuid5

from generationengine.dispatch_observation import observe_dispatch

from .agent_prompt_evidence import MAX_PROMPT_BYTES, _directory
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


def _safe_response(text):
    def check(payload):
        return (isinstance(payload, dict) and not payload.get("error")
                and payload.get("type") not in ("error", "response.failed")
                and payload.get("status") != "failed"
                and (not payload.get("response") or check(payload["response"])))

    if text.lstrip().startswith("{"):
        body = json.loads(text)
        return check(body) and (
            isinstance(body.get("answers"), dict)
            or (body.get("object") == "response" and isinstance(body.get("output"), list))
        )
    from typing import get_args
    from openai.types.responses import ResponseStreamEvent

    variants = get_args(get_args(ResponseStreamEvent)[0])
    supported = {name for variant in variants for name in get_args(variant.model_fields["type"].annotation)}
    supported -= {"error", "response.failed"}
    seen = False
    for line in text.replace("\r\n", "\n").split("\n"):
        if line.startswith("event:") and line[6:].strip() not in supported:
            return False
        if not line or line.startswith("event: response."):
            continue
        if not line.startswith("data:"):
            return False
        data = line[5:].strip()
        if data != "[DONE]":
            frame = json.loads(data)
            if not check(frame) or frame.get("type") not in supported:
                return False
        seen = True
    return seen


_SEPARATORS = (b"\r\n\r\n", b"\n\n", b"\n\r\n")


def _interrupted_events(call, chunks):
    """Only a complete, verified SSE prefix survives a broken connection."""
    end = max((pos + len(separator) for separator in _SEPARATORS
               if (pos := chunks.rfind(separator)) >= 0), default=0)
    if not end:
        call["omission"] = "incomplete_stream_tail"
        return
    prefix = chunks[:end].decode("utf-8")
    if not _safe_response(prefix):
        call["omission"] = "provider_error_or_unknown_format"
        return
    call["response"] = prefix
    if end != len(chunks):
        call["omission"] = "incomplete_stream_tail"


def _finish(call):
    chunks = call.pop("_bytes")
    encoding = call["encoding"]
    if call["phase"] in ("headers", "chunk"):
        call["phase"] = "interrupted"
    if call["status"] is None or "omission" in call:
        return
    try:
        if encoding != "identity":
            bits = {"gzip": 31, "deflate": 15}[encoding]
            decoder = zlib.decompressobj(bits)
            try:
                chunks = decoder.decompress(chunks, MAX_PROMPT_BYTES + 1)
            except zlib.error:
                if encoding != "deflate":
                    raise
                # HTTPX also accepts a raw DEFLATE stream.
                decoder = zlib.decompressobj(-15)
                chunks = decoder.decompress(chunks, MAX_PROMPT_BYTES + 1)
            if len(chunks) > MAX_PROMPT_BYTES:
                call["omission"] = "private_evidence_size"
                return
            if decoder.unused_data or (not decoder.eof and call["phase"] != "interrupted"):
                raise ValueError()
        if call.get("provider") not in ("fal","openrouter") and chunks.lstrip(b"\r\n").startswith((b"event:", b"data:")):
            if not chunks.endswith(_SEPARATORS):
                call["phase"] = "interrupted"
            if call["phase"] == "interrupted":
                _interrupted_events(call, chunks)
                return
        if call["phase"] == "interrupted":
            call["omission"] = "incomplete_response"
            return
        text = chunks.decode("utf-8")
        if call.get("provider") == "fal":
            # Image results carry bearer URLs. Only expose a positive list
            # of numeric metadata and a digest of the unmodified result.
            call["response_sha256"] = sha256(chunks).hexdigest()
            call["omission"] = "image_result_links_withheld"
            body = json.loads(text)
            if isinstance(body, dict) and isinstance(body.get("images"), list):
                call["image_metadata"] = [
                    {k: item[k] for k in ("width", "height") if type(item.get(k)) is int}
                    for item in body["images"] if isinstance(item, dict)
                ]
        elif call.get("provider") == "openrouter" and call.get("api_mode") == "chat_completions":
            from application_state.agent_conversation.hybrid_action import MODEL, decode
            if call["model"] != MODEL:
                raise ValueError("Unknown OpenRouter stream")
            decode(text)
            call["response"] = text
        elif _safe_response(text):
            call["response"] = text
        else:
            call["omission"] = "provider_error_or_unknown_format"
    except Exception:
        call["omission"] = "undecodable_response"


_application = ContextVar("transcript_application", default=None)


def application_step(attempt_id, operation, outcome):
    """Attach only host-selected labels to the exact originating transport."""
    record = _application.get()
    if record is not None:
        try:
            record(str(attempt_id), operation, outcome)
        except Exception:
            logging.getLogger(__name__).warning("Application step unavailable")


@contextmanager
def capture_calls(*, started=None):
    """Scope transport evidence to one request, independent of conversation storage."""
    calls = {}
    lock = Lock()
    started = monotonic() if started is None else started

    def observe(event):
        with lock:
            if event.phase == "prepared":
                calls[event.attempt_id] = dict(
                    provider_attempt_id=event.attempt_id, provider=event.provider, model=event.model,
                    api_mode=event.api_mode, request=event.body.decode("utf-8"), status=None,
                    encoding="identity", _bytes=bytearray(), start_ms=(monotonic()-started)*1000,
                    chunks=0)
            call = calls[event.attempt_id]
            call.update(phase=event.phase, elapsed_ms=event.elapsed_seconds*1000)
            if event.phase == "headers":
                call.update(status=event.status, encoding=event.encoding)
                if not 200 <= event.status < 300:
                    call["omission"] = "provider_error_body"
            if event.phase == "chunk" and "omission" not in call:
                if len(call["_bytes"]) + len(event.body) > MAX_PROMPT_BYTES:
                    call["omission"] = "private_evidence_size"
                    call["_bytes"].clear()
                    return
                call["_bytes"].extend(event.body)
                call["chunks"] += 1

    def record(attempt, operation, outcome):
        with lock:
            if attempt in calls:
                calls[attempt].setdefault("application", []).append(
                    dict(operation=operation, outcome=outcome, dispatch_ms=(monotonic()-started)*1000))

    token = _application.set(record)
    try:
        with observe_dispatch(observe):
            yield calls
    finally:
        _application.reset(token)
        try:
            with lock:
                for call in calls.values():
                    _finish(call)
        except Exception:
            calls.clear()
            logging.getLogger(__name__).warning("Private provider transcript unavailable")


@contextmanager
def capture_dispatch(adapter):
    calls = {}
    try:
        with capture_calls() as calls:
            yield
    finally:
        _persist(adapter, calls)


def _persist(adapter, calls):
    try:
        trace = getattr(adapter.context_capture, "trace", None)
        if calls and trace:
            _save(trace, list(calls.values()))
    except Exception:
        logging.getLogger(__name__).warning("Private provider transcript unavailable")


def operation_trace(world_id, operation, calls, outcome, result):
    """Return only to the authorized caller. Never persist uploaded images."""
    gaps = [] if calls else ["No provider request captured."]
    for call in calls.values():
        if call["phase"] != "complete" or "response" not in call or call.get("omission"):
            gaps.append(f"{call['provider_attempt_id']} · {call.get('omission', call['phase'])}")
    return dict(schema="buddy_operation_trace_v1", world_id=world_id,
                operation=operation, outcome=outcome, result=result,
                calls=list(calls.values()), gaps=gaps)


_direct = ContextVar("direct_discussion_capture", default=None)


@contextmanager
def direct_scope(calls, started, rules=None):
    token = _direct.set((calls, started, rules))
    try:
        yield
    finally:
        _direct.reset(token)


@contextmanager
def saved_scope(renewer, service):
    """Only a claimed conversation attempt may own a persisted transcript."""
    from types import SimpleNamespace
    from .agent_context_trace_collector import ContextTraceCollector

    try:
        collector = ContextTraceCollector(SimpleNamespace(renewer=renewer, service=service))
    except Exception:
        logging.getLogger(__name__).warning("Saved discussion trace unavailable")
        yield
        return
    calls = {}
    try:
        with direct_scope(calls, monotonic()):
            yield
    finally:
        _persist(SimpleNamespace(context_capture=collector), calls)


def send_discussion(client, request, *, request_id, provider, model, mode):
    """The direct Responses adapter uses HTTPX outside GenerationEngine."""
    scope = _direct.get()
    if scope is None:
        return client.send(request)
    calls, started, rules = scope
    before = monotonic()
    response = None
    try:
        response = client.send(request)
        return response
    finally:
        try:
            raw = request.content.decode("utf-8")
            key = str(rules.last_provider_attempt_id) if rules is not None else request_id
            call = calls.get(key)
            if rules is None:
                call = calls[key] = dict(provider_attempt_id=key, provider=provider, model=model,
                                         api_mode=mode, request=raw, start_ms=(before-started)*1000)
            if call is None or call["request"] != raw:
                raise ValueError("Unbound discussion call")
            call.update(response_format="http", api_request_id=request_id,
                        elapsed_ms=(monotonic()-before)*1000, phase="interrupted")
            if response is not None:
                call.update(status=response.status_code, phase="complete")
                if len(response.content) > MAX_PROMPT_BYTES:
                    call["omission"] = "private_evidence_size"
                elif response.is_success:
                    call.update(encoding="identity", _bytes=response.content)
                    _finish(call)
                else:
                    call["omission"] = "provider_error_body"
        except Exception:
            logging.getLogger(__name__).warning("Direct provider record unavailable")
