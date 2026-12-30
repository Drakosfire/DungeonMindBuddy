"""Observe the real SDK stream and its saved-turn replay with a synthetic writer."""
import asyncio
import json

import httpx

from apps.live_control_server.services import agent_turn_trace
from tests.test_plan_jev_harness import _world_discussion


def test_stream_receive_is_private_on_replay(application_state_dsn, monkeypatch, tmp_path, request):
    logs = []
    monkeypatch.setattr(agent_turn_trace, "emit_baseline_trace_log",
        lambda row: logs.append(agent_turn_trace.retained_trace_payload(row)))

    def inspect(service, world, post, capture_pointer, wire, **kwargs):
        original = wire.handle_async_request

        async def stream(request):
            response = await original(request)
            return httpx.Response(200, request=request, headers=response.headers,
                stream=httpx.ByteStream(response.content))

        monkeypatch.setattr(wire, "handle_async_request", stream)
        response = asyncio.run(post(stream=True))
        assert response.status_code == 200
        frames = [json.loads(line[5:]) for line in response.text.splitlines() if line.startswith("data:")]
        prose = "".join(frame["text"] for frame in frames if frame["kind"] == "reply_text")
        conversation = capture_pointer()["expected_active_conversation_id"]
        turn, = service.list_turns(world, conversation)
        assert prose and turn.status == "completed" and turn.assistant_text == prose
        assert "receive_to_first_delta_ms" not in response.text
        timing, = [row["writer_timing"] for row in logs if row.get("writer_timing")]
        gap = timing["first_answer_delta_offset_ms"] - timing["response_headers_offset_ms"]
        assert 0 <= timing["receive_to_first_delta_ms"] <= gap + 0.2
        assert timing["first_answer_delta_offset_ms"] <= timing["first_preview_offset_ms"]
        replay = asyncio.run(post(stream=True))
        assert replay.status_code == 200 and len(wire.calls) == 1
        assert len(service.list_turns(world, conversation)) == 1

    _world_discussion(application_state_dsn, monkeypatch, tmp_path, "plan", "direct",
        request, retry_probe=inspect)
