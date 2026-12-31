import json
import logging
from types import SimpleNamespace

from apps.live_control_server.services import memory_watch


def _records(caplog):
    return [
        json.loads(record.getMessage().removeprefix("buddy_memory "))
        for record in caplog.records if record.getMessage().startswith("buddy_memory {")
    ]


def test_jump_records_active_registered_route_recent_generation_and_existing_trace(monkeypatch, caplog):
    rss = 700 * memory_watch._MIB
    now = 100.0
    monkeypatch.setattr(memory_watch, "_resident_bytes", lambda: rss)
    monkeypatch.setattr(memory_watch, "monotonic", lambda: now)
    watch = memory_watch._MemoryWatch()
    watch.sample()
    scope = {
        "method": "GET",
        "path": "/api/live/agent/worlds/private-world/search-publication",
        "query_string": b"private-query",
        "headers": [(b"authorization", b"private-cookie")],
        "state": {"hosted_memory_route": "/api/live/agent/worlds/{world_id}/search-publication"},
    }
    timing = SimpleNamespace(trace_id="server-issued-id")
    with watch.operation("http", lambda: memory_watch.request_memory_fields(scope, timing)):
        with watch.operation("recap_search_publication", lambda: {"generation": 517}):
            now += 0.5
        now += 0.5
        rss += 190 * memory_watch._MIB
        watch.sample()

    event, = _records(caplog)
    assert event["event"] == "jump"
    assert (event["rss_mib"], event["delta_mib"]) == (890, 190)
    active, = event["active"]
    assert active["operation"] == "http"
    assert active["route"] == "/api/live/agent/worlds/{world_id}/search-publication"
    assert active["trace_id"] == "server-issued-id"
    assert active["elapsed_ms"] == 1000
    recent, = event["recent"]
    assert recent["operation"] == "recap_search_publication"
    assert recent["generation"] == 517
    assert recent["ended_ago_ms"] == 500
    assert "private-" not in caplog.text


def test_pressure_records_growth_and_rate_limits_steady_samples(monkeypatch, caplog):
    now = 1.0
    rss = 1450 * memory_watch._MIB
    monkeypatch.setattr(memory_watch, "monotonic", lambda: now)
    monkeypatch.setattr(memory_watch, "_resident_bytes", lambda: rss)
    watch = memory_watch._MemoryWatch()
    watch.sample()

    now, rss = 2.0, 1550 * memory_watch._MIB
    watch.sample()
    now = 3.0
    watch.sample()
    now, rss = 4.0, 1700 * memory_watch._MIB
    watch.sample()
    now = 18.0
    watch.sample()
    now = 19.0
    watch.sample()
    assert [(event["event"], event["rss_mib"]) for event in _records(caplog)] == [
        ("pressure", 1550), ("pressure", 1700), ("pressure", 1700),
    ]


def test_code_stacks_include_functions_without_locals(monkeypatch):
    def spike():
        secret = "private-local-text"
        monkeypatch.setattr(memory_watch, "get_ident", lambda: 1)
        import sys

        monkeypatch.setattr(sys, "_current_frames", lambda: {2: sys._getframe(1)})
        return memory_watch._code_stacks({2}), secret

    stacks, secret = spike()
    assert stacks[0]["thread"] == 2
    assert any(".spike:" in frame for frame in stacks[0]["frames"])
    assert secret not in str(stacks)


def test_missing_procfs_leaves_operation_observation_disabled(monkeypatch, caplog):
    monkeypatch.setattr(memory_watch, "_resident_bytes", lambda: None)
    with caplog.at_level(logging.INFO), memory_watch.watch_process_memory():
        with memory_watch.observe_memory("page_search_publication"):
            assert memory_watch._watch is None
    assert _records(caplog) == []
