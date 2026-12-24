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
