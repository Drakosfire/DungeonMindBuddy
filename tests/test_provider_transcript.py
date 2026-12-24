import gzip
from types import SimpleNamespace

import pytest
from generationengine.dispatch_observation import DispatchObservation

from apps.live_control_server.services import provider_transcript as capture


@pytest.mark.parametrize("mode", ["normal", "early", "http", "event", "compressed", "oversized", "raw", "storage"])
def test_private_observation_never_changes_delivery(monkeypatch, mode):
    saved = []
    adapter = SimpleNamespace(context_capture=SimpleNamespace(trace=object()))

    def save(trace, calls):
        saved.extend(calls)
        if mode == "storage":
            raise OSError("unavailable")

    monkeypatch.setattr(capture, "_save", save)
    monkeypatch.setattr(capture, "MAX_PROMPT_BYTES", 256)
    text = 'data: {"type":"response.output_text.delta","delta":"hello"}\n\n'
    if mode in ("http", "event"):
        text = 'data: {"type":"response.failed","response":{"error":"private"}}\n\n'
    body = text.encode() * (10 if mode in ("oversized", "raw") else 1)
    compressed = mode in ("compressed", "oversized")
    if compressed:
        body = gzip.compress(body)
    events = []

    def emit(phase, payload=b"", **kwargs):
        events.append(phase)
        sink(DispatchObservation("id", "openai", "responses", "model", phase, 0., payload, **kwargs))

    def observe(callback):
        from contextlib import nullcontext
        nonlocal sink
        sink = callback
        return nullcontext()

    sink = None
    monkeypatch.setattr(capture, "observe_dispatch", observe)
    with capture.capture_dispatch(adapter):
        emit("prepared", b"{}")
        emit("sending")
        capture.application_step("different", "other", "Ignored")
        capture.application_step("id", "test", "Accepted")
        emit("headers", status=401 if mode == "http" else 200,
             encoding="gzip" if compressed else "identity")
        emit("chunk", body)
        emit("interrupted" if mode == "early" else "complete")
    call, = saved
    step, = call["application"]
    assert step["operation"] == "test" and step["outcome"] == "Accepted"
    assert events.count("sending") == 1 and call["phase"] == events[-1]
    if mode in ("http", "event", "oversized", "raw"):
        assert "response" not in call and "omission" in call and "private" not in str(call.get("response"))
    else:
        assert call["response"] == text


@pytest.mark.parametrize("text", [
    'data: {"type":"response.error","message":"private"}',
    'data: {"type":"response.unknown","message":"private"}',
    '{"message":"credential echoed"}',
    'event: response.failed\ndata: {"type":"response.output_text.delta","delta":"private"}\n\n',
    'data: {"message":"private"}\n\n',
])
def test_unrecognized_success_or_failure_event_is_withheld(text):
    assert not capture._safe_response(text)


def test_application_record_failure_does_not_change_control_flow(caplog):
    def unavailable(*args):
        raise ValueError("private content")

    token = capture._application.set(unavailable)
    try:
        capture.application_step("id", "test", "Accepted")
        assert "Application step unavailable" in caplog.text
        assert "private content" not in caplog.text
    finally:
        capture._application.reset(token)


def test_direct_discussion_capture_exact_bytes_and_failure_privacy(monkeypatch):
    import httpx
    from time import monotonic
    from apps.live_control_server.services.provider_transcript import direct_scope, send_discussion

    response = b'{ "object":"response","output":[],"usage":{"input_tokens":4} }'
    replies = iter([httpx.Response(200, content=response), httpx.Response(401, text="private")])
    calls = {}
    with httpx.Client(transport=httpx.MockTransport(lambda _: next(replies))) as client, direct_scope(calls, monotonic()):
        for key in ("ok", "denied"):
            request = client.build_request("POST", "https://example.test", content=b'{ "input":[] }',
                                           headers={"Authorization":"Bearer secret"})
            send_discussion(client, request, request_id=key, provider="openai", model="fixture", mode="responses")
    assert calls["ok"]["response"].encode() == response
    assert calls["ok"]["request"] == '{ "input":[] }'
    assert "secret" not in str(calls) and "private" not in str(calls)
    assert "response" not in calls["denied"] and calls["denied"]["status"] == 401
    monkeypatch.setattr("apps.live_control_server.services.provider_transcript.MAX_PROMPT_BYTES", 20)
    with httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(200, content=response))) as client, direct_scope(calls, monotonic()):
        result = send_discussion(client, request, request_id="large", provider="openai", model="fixture", mode="responses")
    assert result.content == response
    assert calls["large"]["omission"] == "private_evidence_size" and "response" not in calls["large"]


@pytest.mark.parametrize("encoding", ["identity", "gzip", "deflate", "raw_deflate"])
def test_stream_break_keeps_only_verified_events_and_distinct_next_attempt(encoding):
    import asyncio
    import zlib
    import httpx
    from generationengine.providers.openai_dispatch import GuardedOpenAITransport
    from generationengine.text_dispatch import TextDispatchGate

    good = b'event: response.output_text.delta\r\ndata: {"type":"response.output_text.delta","delta":"yes"}\r\n\r\n'
    partial = b'data: {"type":"response.output_text.delta","delta":"private\xe2'
    payload = b'{"model":"test","tools":[],"stream":true,"input":"example"}'
    sent = []

    async def allow(event):
        return True

    class Body(httpx.AsyncByteStream):
        def __init__(self, interrupted):
            self.interrupted = interrupted

        async def __aiter__(self):
            body = good + (partial if self.interrupted else b"")
            if encoding != "identity":
                compressor = zlib.compressobj(wbits={"raw_deflate": -15, "deflate": 15, "gzip": 31}[encoding])
                body = compressor.compress(body) + compressor.flush(zlib.Z_SYNC_FLUSH if self.interrupted else zlib.Z_FINISH)
            yield body
            if self.interrupted:
                raise httpx.ReadError("private connection error")

    class Wire(httpx.AsyncBaseTransport):
        async def handle_async_request(self, request):
            sent.append(request.content)
            return httpx.Response(200, stream=Body(len(sent) == 1),
                                  headers={"content-encoding": encoding.removeprefix("raw_")})

    async def run():
        with capture.capture_calls() as calls:
            for attempt in range(2):
                client = GuardedOpenAITransport(TextDispatchGate(allow, allow), Wire())
                request = httpx.Request("POST", "https://api.openai.com/v1/responses", content=payload)
                response = await client.handle_async_request(request)
                if attempt == 0:
                    with pytest.raises(httpx.ReadError):
                        await response.aread()
                else:
                    assert await response.aread() == good
                await response.aclose()
        return calls

    calls = asyncio.run(run())
    first, last = calls.values()
    assert sent == [payload, payload] and first["provider_attempt_id"] != last["provider_attempt_id"]
    assert first["phase"] == "interrupted" and last["phase"] == "complete"
    assert first["response"].encode() == last["response"].encode() == good
    assert first["omission"] == "incomplete_stream_tail" and "omission" not in last
    report = capture.operation_trace("world", "operation", calls, "done", None)
    assert len(report["gaps"]) == 1 and "private" not in str(report)


@pytest.mark.parametrize("bad", [
    b'data: {"type":"response.failed","error":"private"}\n\n',
    b'data: {"type":"error","message":"private"}\n\n',
    b'data: {"type":"response.output_text.delta","delta":"private"}',
])
def test_incomplete_stream_does_not_retain_unverified_data(bad):
    call = dict(_bytes=bad, provider="openai", encoding="identity", status=200, phase="interrupted")
    capture._finish(call)
    assert "response" not in call and "private" not in str(call)


@pytest.mark.parametrize("leading", [b"", b"\n", b"\r\n"])
def test_clean_eof_without_sse_separator_is_not_a_dispatched_event(leading):
    prefix = leading + b'data: {"type":"response.output_text.delta","delta":"first"}\n\n'
    tail = b'data: {"type":"response.output_text.delta","delta":"last"}\n'
    call = dict(_bytes=prefix + tail, provider="openai", encoding="identity", status=200, phase="complete")
    capture._finish(call)
    assert call["response"].encode() == prefix
    assert call["phase"] == "interrupted" and call["omission"] == "incomplete_stream_tail"
