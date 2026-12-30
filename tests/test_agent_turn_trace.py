"""Owning tests for DungeonBuddy Agent Turn Trace v1 normalization and logging."""

from __future__ import annotations

import json
import logging
from typing import Any

import pytest

from apps.live_control_server.services.agent_turn_trace import (
    SCHEMA,
    AgentTurnTraceBuilder,
    aggregate_cost,
    aggregate_usage,
    emit_baseline_trace_log,
    estimate_model_call_cost,
    map_hermes_observer_to_model_call,
    normalize_model_call_usage,
    trace_json_bytes,
)

PRIVACY_SENTINEL = "TRACE-PRIVACY-SENTINEL-QUESTION-BODY-9f3c"


def _hermes_usage(
    *,
    uncached: int = 100,
    cache_read: int = 0,
    cache_write: int = 0,
    output: int = 20,
    reasoning: int = 0,
) -> dict[str, Any]:
    prompt = uncached + cache_read + cache_write
    return {
        "input_tokens": uncached,
        "output_tokens": output,
        "cache_read_tokens": cache_read,
        "cache_write_tokens": cache_write,
        "reasoning_tokens": reasoning,
        "request_count": 1,
        "prompt_tokens": prompt,
        "total_tokens": prompt + output,
    }


def _observer_payload(
    *,
    api_request_id: str,
    turn_id: str = "hermes-turn-1",
    status: str = "ok",
    usage: dict[str, Any] | None = None,
    model: str = "gpt-5.4-mini",
    response_model: str | None = "gpt-5.4-mini",
    api_duration: float = 0.250,
    retry_count: int | None = None,
    retryable: bool | None = None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "telemetry_schema_version": "hermes.observer.v1",
        "session_id": "hermes-session-1",
        "task_id": "hermes-task-1",
        "turn_id": turn_id,
        "api_request_id": api_request_id,
        "platform": "cli",
        "model": model,
        "provider": "openai-api",
        "base_url": "https://api.openai.com/v1",
        "api_mode": "chat_completions",
        "api_call_count": 1,
        "message_count": 4,
        "tool_count": 2,
        "approx_input_tokens": 2048,
        "request_char_count": 8192,
        "max_tokens": 4096,
        "started_at": 1_700_000_000.0,
        "ended_at": 1_700_000_000.250,
        "api_duration": api_duration,
        "request": {"method": "POST", "body": {"messages": [PRIVACY_SENTINEL]}},
        "response": {"assistant_message": {"content": PRIVACY_SENTINEL}},
    }
    if status == "ok":
        payload["finish_reason"] = "stop"
        payload["response_model"] = response_model
        payload["usage"] = usage if usage is not None else _hermes_usage()
        payload["assistant_content_chars"] = 120
        payload["assistant_tool_call_count"] = 1
    else:
        payload["status_code"] = 429
        payload["retry_count"] = 0 if retry_count is None else retry_count
        payload["max_retries"] = 3
        payload["retryable"] = True if retryable is None else retryable
        payload["reason"] = "rate_limit"
        payload["error"] = {"type": "RateLimitError", "message": PRIVACY_SENTINEL}
    if extra:
        payload.update(extra)
    return payload


def test_one_successful_model_call_normalizes_hermes_usage_and_cost() -> None:
    call = map_hermes_observer_to_model_call(
        _observer_payload(api_request_id="api-req-1"),
        status="ok",
        sequence=1,
        call_id="model-call-1",
    )
    assert call["runtime_api_request_id"] == "api-req-1"
    assert call["runtime_turn_id"] == "hermes-turn-1"
    assert call["status"] == "ok"
    assert call["provider"] == "openai-api"
    assert call["requested_model"] == "gpt-5.4-mini"
    assert call["duration_ms"] == 250
    assert call["usage"]["status"] == "reported"
    assert call["usage"]["input_tokens"] == 100
    assert call["usage"]["output_tokens"] == 20
    assert call["usage"]["total_tokens"] == 120
    assert call["cost"]["status"] == "estimated"
    assert call["cost"]["usd"] > 0
    assert call["cost"]["pricing_table_matched"] is True
    assert "request" not in call
    assert "response" not in call


def test_multiple_successful_model_calls_aggregate_exactly() -> None:
    first = map_hermes_observer_to_model_call(
        _observer_payload(api_request_id="api-req-1", usage=_hermes_usage(uncached=80, output=10)),
        status="ok",
        sequence=1,
    )
    second = map_hermes_observer_to_model_call(
        _observer_payload(
            api_request_id="api-req-2",
            usage=_hermes_usage(uncached=40, output=5),
            extra={"api_call_count": 2},
        ),
        status="ok",
        sequence=2,
    )
    usage = aggregate_usage([first, second])
    assert usage["status"] == "reported"
    assert usage["available"] is True
    assert usage["input_tokens"] == 120
    assert usage["output_tokens"] == 15
    assert usage["total_tokens"] == 135
    assert usage["model_call_count"] == 2
    assert usage["usage_reported_call_count"] == 2
    cost = aggregate_cost([first, second])
    assert cost["status"] == "estimated"
    assert cost["usd"] == first["cost"]["usd"] + second["cost"]["usd"]


def test_cached_input_accounting_and_openai_estimate() -> None:
    usage = normalize_model_call_usage(
        _hermes_usage(uncached=2000, cache_read=8000, output=500)
    )
    assert usage["input_tokens"] == 10_000
    assert usage["cached_input_tokens"] == 8000
    assert usage["uncached_input_tokens"] == 2000
    assert usage["total_tokens"] == 10_500
    cost = estimate_model_call_cost(model="gpt-5.3-chat-latest", usage=usage)
    assert cost["status"] == "estimated"
    expected = (2000 / 1e6) * 1.75 + (8000 / 1e6) * 0.175 + (500 / 1e6) * 14.00
    assert abs(cost["usd"] - expected) < 1e-12
    assert cost["rates_per_1m_usd"]["cached_input"] == 0.175


def test_reasoning_tokens_are_not_added_to_output_or_total() -> None:
    usage = normalize_model_call_usage(
        _hermes_usage(uncached=100, output=50, reasoning=400)
    )
    assert usage["output_tokens"] == 50
    assert usage["reasoning_tokens"] == 400
    assert usage["total_tokens"] == 150
    assert usage["total_tokens"] != 50 + 400
    assert usage["total_tokens"] != 150 + 400


def test_failed_attempt_with_no_usage_is_unavailable_not_zero() -> None:
    call = map_hermes_observer_to_model_call(
        _observer_payload(api_request_id="api-req-err", status="error"),
        status="error",
        sequence=1,
    )
    assert call["status"] == "error"
    assert call["usage"]["status"] == "unavailable"
    assert call["cost"]["status"] == "unavailable"
    assert "usd" not in call["cost"] or call["cost"].get("usd") is None
    assert call["retryable"] is True
    assert call["error_type"] == "RateLimitError"


def test_failed_attempt_followed_by_successful_retry_stays_two_calls() -> None:
    error = map_hermes_observer_to_model_call(
        _observer_payload(api_request_id="api-req-a", status="error", retryable=True),
        status="error",
        sequence=1,
    )
    success = map_hermes_observer_to_model_call(
        _observer_payload(
            api_request_id="api-req-b",
            extra={"api_call_count": 2, "retry_count": 1},
        ),
        status="ok",
        sequence=2,
    )
    usage = aggregate_usage([error, success])
    cost = aggregate_cost([error, success])
    assert usage["status"] == "partial"
    assert usage["model_call_count"] == 2
    assert usage["usage_reported_call_count"] == 1
    assert usage["input_tokens"] == success["usage"]["input_tokens"]
    assert cost["status"] == "partial"
    assert cost["priced_call_count"] == 1
    assert cost["unpriced_call_count"] == 1
    assert cost["usd"] == success["cost"]["usd"]


def test_unknown_pricing_is_unavailable_not_zero() -> None:
    call = map_hermes_observer_to_model_call(
        _observer_payload(
            api_request_id="api-req-unknown",
            model="unknown-model-xyz",
            response_model="unknown-model-xyz",
        ),
        status="ok",
        sequence=1,
    )
    assert call["usage"]["status"] == "reported"
    assert call["usage"]["input_tokens"] == 100
    assert call["cost"]["status"] == "unavailable"
    assert call["cost"].get("usd") is None
    aggregate = aggregate_cost([call])
    assert aggregate["status"] == "unavailable"
    assert aggregate["usd"] is None


def test_zero_model_call_turn_is_unavailable_not_measured_zero() -> None:
    usage = aggregate_usage([])
    cost = aggregate_cost([])
    assert usage["available"] is False
    assert usage["status"] == "unavailable"
    assert usage["model_call_count"] == 0
    assert usage["input_tokens"] is None
    assert cost["status"] == "unavailable"
    assert cost["usd"] is None


def test_partial_aggregate_usage_and_cost() -> None:
    reported = map_hermes_observer_to_model_call(
        _observer_payload(api_request_id="api-ok"),
        status="ok",
        sequence=1,
    )
    missing = {
        "call_id": "model-call-missing",
        "runtime_api_request_id": "api-missing",
        "sequence": 2,
        "status": "ok",
        "usage": {"status": "unavailable"},
        "cost": {"status": "unavailable"},
    }
    usage = aggregate_usage([reported, missing])
    cost = aggregate_cost([reported, missing])
    assert usage["status"] == "partial"
    assert usage["available"] is True
    assert cost["status"] == "partial"


def test_complete_phase_merges_completion_attributes() -> None:
    builder = AgentTurnTraceBuilder(
        agent_thread_id="agent-thread-1",
        turn_id="agent-turn-1",
        runtime="process_isolated",
        backend="hermes",
        mode="hermes_graph_agent",
        trace_id="agent-trace-attrs",
    )
    span_id = builder.start_phase(
        "context_assembly",
        attributes={"start_only": "keep", "overlap": "start"},
    )
    builder.complete_phase(
        span_id,
        attributes={"overlap": "complete", "complete_only": 3},
    )
    span = builder.spans[0]
    assert span["name"] == "context_assembly"
    assert span["status"] == "ok"
    assert span["duration_ms"] is not None
    assert span["duration_ms"] >= 0
    assert span["attributes"] == {
        "start_only": "keep",
        "overlap": "complete",
        "complete_only": 3,
    }
    # Callers without completion attributes remain unchanged.
    with builder.phase("harness_turn", attributes={"phase_attr": True}):
        pass
    assert builder.spans[1]["attributes"] == {"phase_attr": True}


def test_span_ordering_and_nonnegative_duration() -> None:
    builder = AgentTurnTraceBuilder(
        agent_thread_id="agent-thread-1",
        turn_id="agent-turn-1",
        runtime="process_isolated",
        backend="hermes",
        mode="hermes_graph_agent",
        trace_id="agent-trace-fixed",
    )
    with builder.phase("session_load"):
        pass
    with builder.phase("harness_turn"):
        pass
    names = [span["name"] for span in builder.spans]
    assert names == ["session_load", "harness_turn"]
    for span in builder.spans:
        assert span["duration_ms"] is not None
        assert span["duration_ms"] >= 0


def test_json_serialization_is_safe_and_includes_schema() -> None:
    builder = AgentTurnTraceBuilder(
        agent_thread_id="agent-thread-1",
        turn_id="agent-turn-1",
        runtime="process_isolated",
        backend="hermes",
        mode="hermes_graph_agent",
        trace_id="agent-trace-json",
    )
    call = map_hermes_observer_to_model_call(
        _observer_payload(api_request_id="api-req-1"),
        status="ok",
        sequence=1,
    )
    with builder.phase("harness_turn"):
        pass
    trace = builder.finalize(status="ok", model_calls=[call])
    payload = json.loads(trace_json_bytes(trace))
    assert payload["schema"] == SCHEMA
    assert payload["trace_id"] == "agent-trace-json"
    assert payload["usage"]["input_tokens"] == 100
    json.dumps(payload)


def test_baseline_log_privacy_excludes_sentinel(caplog) -> None:
    builder = AgentTurnTraceBuilder(
        agent_thread_id="agent-thread-secret",
        turn_id="agent-turn-secret",
        runtime="process_isolated",
        backend="hermes",
        mode="hermes_graph_agent",
        trace_id="agent-trace-secret",
    )
    call = map_hermes_observer_to_model_call(
        _observer_payload(api_request_id="api-req-secret"),
        status="ok",
        sequence=1,
    )
    trace = builder.finalize(
        status="ok",
        model_calls=[call],
        hermes_fields={"conversation_context": {"message_count": 2, "history_present": True}},
    )
    with caplog.at_level(logging.INFO, logger="dmb.agent.turn_trace"):
        emit_baseline_trace_log(trace)
    blob = " ".join(record.getMessage() for record in caplog.records)
    assert "dmb_agent_turn_trace" in blob
    assert "agent-trace-secret" in blob
    assert PRIVACY_SENTINEL not in blob
    assert "request" not in json.loads(trace_json_bytes(trace)).get("model_calls", [{}])[0]


def test_truncated_complete_calls_mark_usage_and_cost_partial() -> None:
    first = map_hermes_observer_to_model_call(
        _observer_payload(api_request_id="api-req-1", usage=_hermes_usage(uncached=80, output=10)),
        status="ok",
        sequence=1,
    )
    second = map_hermes_observer_to_model_call(
        _observer_payload(
            api_request_id="api-req-2",
            usage=_hermes_usage(uncached=40, output=5),
            extra={"api_call_count": 2},
        ),
        status="ok",
        sequence=2,
    )
    usage = aggregate_usage(
        [first, second],
        truncated=True,
        observed_model_call_count=65,
    )
    cost = aggregate_cost([first, second], truncated=True)
    assert usage["status"] == "partial"
    assert usage["available"] is True
    assert usage["input_tokens"] == 120
    assert usage["output_tokens"] == 15
    assert usage["model_call_count"] == 2
    assert usage["observed_model_call_count"] == 65
    assert cost["status"] == "partial"
    assert cost["usd"] == first["cost"]["usd"] + second["cost"]["usd"]
    assert cost["priced_call_count"] == 2
    assert cost["unpriced_call_count"] == 0

    complete_usage = aggregate_usage([first, second])
    complete_cost = aggregate_cost([first, second])
    assert complete_usage["status"] == "reported"
    assert complete_cost["status"] == "estimated"
    assert "observed_model_call_count" not in complete_usage

    builder = AgentTurnTraceBuilder(
        agent_thread_id="agent-thread-truncated",
        turn_id="agent-turn-truncated",
        runtime="process_isolated",
        backend="hermes",
        mode="hermes_graph_agent",
        trace_id="agent-trace-truncated",
    )
    trace = builder.finalize(
        status="ok",
        model_calls=[first, second],
        extra_warnings=["model_calls_truncated"],
        observed_model_call_count=65,
    )
    assert "model_calls_truncated" in trace["warnings"]
    assert trace["usage"]["status"] == "partial"
    assert trace["cost"]["status"] == "partial"
    assert trace["usage"]["observed_model_call_count"] == 65
    assert trace["usage"]["model_call_count"] == 2


def test_retained_trace_allowlist_size_and_unknown_accounting():
    from apps.live_control_server.services.agent_turn_trace import MAX_LOG_BYTES, retained_trace_payload
    span_count = 2_000
    trace = AgentTurnTraceBuilder(agent_thread_id='thread', turn_id='client', runtime='test', backend='test', mode='test').finalize(status='error')
    trace['unexpected'] = {'secret': PRIVACY_SENTINEL}
    trace['spans'] = [{'name': 'work', 'duration_ms': 12, 'attributes': {'unexpected': PRIVACY_SENTINEL, 'count': 2}}] * span_count
    trace['context_summary'] = {'unexpected': PRIVACY_SENTINEL, 'count': 3}
    saved = retained_trace_payload(trace)
    blob = 'dmb_agent_turn_trace ' + trace_json_bytes(saved)
    assert PRIVACY_SENTINEL not in blob
    assert len(blob.encode('utf-8')) <= MAX_LOG_BYTES
    assert saved['retention']['complete'] is False
    assert saved['retention']['original_spans'] == span_count
    assert saved['usage']['model_call_count'] is None
    assert saved['retention']['provider_accounting'] == 'unknown'
    assert saved['spans'][0]['attributes'] == {'count': 2}


def test_retained_trace_drops_rows_at_exact_byte_limit_without_reencoding_payload(monkeypatch):
    from apps.live_control_server.services import agent_turn_trace as module

    trace = {"status": "ok", "spans": [
        {"name": f"work-{index}", "attributes": {"count": index}}
        for index in range(6)
    ]}
    expected = module.retained_trace_payload(trace)
    expected["spans"] = expected["spans"][:2]
    expected["retention"]["complete"] = False
    expected_json = trace_json_bytes(expected)
    monkeypatch.setattr(module, "MAX_LOG_BYTES", len((module.LOG_EVENT + " " + expected_json).encode("utf-8")))

    whole_payload_encodes = 0
    original_encode = module.trace_json_bytes

    def spy(value):
        nonlocal whole_payload_encodes
        if "retention" in value and "spans" in value:
            whole_payload_encodes += 1
        return original_encode(value)

    monkeypatch.setattr(module, "trace_json_bytes", spy)
    saved = module.retained_trace_payload(trace)

    assert trace_json_bytes(saved) == expected_json
    assert saved["retention"]["complete"] is False
    assert whole_payload_encodes == 1


def test_retained_span_times_fit_reporting_resolution_without_changing_trace_or_app_intervals():
    from apps.live_control_server.services import agent_turn_trace as module

    root = {"span_id":"root", "parent_span_id":None, "kind":"phase", "status":"ok",
            "started_at":"2026-12-03T12:00:00.000Z", "completed_at":"2026-12-03T12:00:00.013Z",
            "duration_ms":12.9683, "attributes":{"start_offset_ms":1.02421, "end_offset_ms":13.99251}}
    child = {"span_id":"child", "parent_span_id":"root", "kind":"cumulative", "status":"error",
             "duration_ms":1.349941, "attributes":{"count":2, "error_count":1, "max_duration_ms":1.004831}}
    app = {"operation":"authorize_native_writer", "start_offset_ms":13.992, "end_offset_ms":15.036,
           "metrics":{}, "storage_interval_count":1, "storage_intervals":{"sql_select":[[14.005, 14.056, False]]}}
    source = {"status":"ok", "spans":[root, child], "app_storage":[app], "app_storage_operation_count":1}
    result = module.retained_trace_payload(source)
    first, second = result["spans"]

    assert result["retention"]["complete"]
    assert "parent_span_id" not in first
    assert first["started_at"] == root["started_at"] and first["completed_at"] == root["completed_at"]
    assert first["duration_ms"] == 13.0
    assert first["attributes"] == {"start_offset_ms":1.0, "end_offset_ms":14.0}
    assert second["parent_span_id"] == "root" and second["status"] == "error"
    assert second["duration_ms"] == 1.3
    assert second["attributes"] == {"count":2, "error_count":1, "max_duration_ms":1.0}
    assert result["app_storage"] == [app]
    assert root["parent_span_id"] is None and root["attributes"]["start_offset_ms"] == 1.02421
    assert child["duration_ms"] == 1.349941


@pytest.mark.parametrize(
    ("work_count", "span_count", "app_count"),
    [(18, 41, 39), (68, 41, 39), (87, 77, 66), (99, 85, 60)],
)
def test_retained_source_turn_keeps_spans_and_app_storage_together(work_count, span_count, app_count):
    from apps.live_control_server.services.agent_turn_trace import MAX_LOG_BYTES, retained_trace_payload

    builder = AgentTurnTraceBuilder(
        agent_thread_id="thread", turn_id="client", runtime="test", backend="test", mode="graph",
    )
    completion_work = (
        "build_writer_selection_response_settlement", "writer_claim_shutdown", "writer_rules_completion",
        "writer_output_normalization", "writer_answer_context", "writer_result_acceptance",
    )
    for operation in ["controller_pre_app_authorization"] * (work_count - len(completion_work)) + list(completion_work):
        with builder.measure_host_work(operation):
            pass
    trace = builder.finalize(status="ok")
    # Include both the live 77-span case and the 85-span serving-image fixture.
    trace["spans"] = [
        {
            "span_id": f"span-source-{index:04d}",
            "parent_span_id": "span-runtime-dispatch",
            "kind": "tool",
            "name": "source_read",
            "status": "ok",
            "started_at": "2026-12-02T06:00:00.000000Z",
            "completed_at": "2026-12-02T06:00:00.333333Z",
            "duration_ms": 333.333,
            "attributes": {"count": 1, "result_count": 3, "start_offset_ms": index * 1000,
                           "end_offset_ms": index * 1000 + 333.333},
        }
        for index in range(span_count)
    ]
    trace["model_calls"] = [
        {"call_id": f"call-{index}", "provider_attempt_id": f"attempt-{index}", "status": "ok",
         "request_summary": {"message_count": 3, "request_char_count": 2048}}
        for index in range(6)
    ]
    trace["app_storage"] = [
        {
            "operation": "observe_pending_native_read",
            "start_offset_ms": index * 1000.0 + 333.4,
            "end_offset_ms": index * 1000.0 + 777.7,
            "failed": False,
            "metrics": {
                name: {"count": 2, "failures": 0, "elapsed_ms": 240.7}
                for name in (
                    "connection", "sql_select", "sql_mutation", "sql_other", "commit",
                    "locked_load", "turn_decode_validation", "execution_validation", "write_readback",
                )
            },
        }
        for index in range(app_count)
    ]
    trace["app_storage_operation_count"] = len(trace["app_storage"])
    trace["jev_transport"] = [
        {"provider_attempt_id": f"attempt-{index}", "dispatch_offset_ms": index * 6000.0,
         "response_headers_offset_ms": index * 6000.0 + 500.0}
        for index in range(5)
    ]
    trace["jev_transport_attempt_count"] = len(trace["jev_transport"])
    trace["writer_timing"] = {"provider_attempt_id": "attempt-5", "ready_offset_ms": 40_000.0}
    trace["retrieval_work"] = builder._retrieval_work
    trace["retrieval_work_interval_count"] = builder._retrieval_work_interval_count

    saved = retained_trace_payload(trace)
    size = len(("dmb_agent_turn_trace " + trace_json_bytes(saved)).encode("utf-8"))
    assert (48_000 if span_count >= 77 else 24_000) < size <= MAX_LOG_BYTES
    assert saved["retention"]["original_spans"] == len(saved["spans"]) == span_count
    assert saved["retention"]["complete"] is True
    assert len(saved["app_storage"]) == app_count
    assert len(saved["model_calls"]) == 6
    assert len(saved["jev_transport"]) == 5
    assert saved["writer_timing"]["ready_offset_ms"] == 40_000.0
    assert len(saved["retrieval_work"]) == work_count
    assert tuple(row["operation"] for row in saved["retrieval_work"][-6:]) == completion_work
    assert saved["retrieval_work"] == trace["retrieval_work"]


def test_retrieval_work_keeps_occurrence_offsets_and_failure_in_bounded_log_only_rows(monkeypatch):
    from apps.live_control_server.services import agent_turn_trace as module

    logs = []
    monkeypatch.setattr(module, "emit_baseline_trace_log",
        lambda value: logs.append(module.retained_trace_payload(value)))
    monkeypatch.setattr(module, "MAX_RETRIEVAL_WORK_INTERVALS", 2)
    ticks = iter((10., 11., 11.25, 12., 13., 14., 15., 16., 17.))
    monkeypatch.setattr(module.time, "monotonic", lambda: next(ticks, 30.))
    trace = AgentTurnTraceBuilder(agent_thread_id=None, turn_id="client",
        runtime="test", backend="test", mode="graph")

    with trace.measure_host_work("plan_jev_request_preparation"):
        pass
    with pytest.raises(ValueError, match=PRIVACY_SENTINEL):
        with trace.measure_retrieval_interval("native_graph_read_state"):
            raise ValueError(PRIVACY_SENTINEL)
    with trace.measure_retrieval_interval("native_graph_read_catalog"):
        pass
    with trace.measure_host_work("unrelated_host_work"):
        pass
    trace._retrieval_work[0]["request"] = PRIVACY_SENTINEL
    response = trace.finalize_and_log(status="error")
    assert "retrieval_work" not in response
    assert not any(span["name"] == "native_graph_read_state" for span in response["spans"])
    saved, = logs
    assert saved["retention"]["complete"] is False
    assert saved["retention"]["original_retrieval_work_intervals"] == 3
    assert saved["retrieval_work"] == [
        {"operation": "plan_jev_request_preparation", "start_offset_ms": 1000.0,
         "end_offset_ms": 1250.0, "failed": False},
        {"operation": "native_graph_read_state", "start_offset_ms": 2000.0,
         "end_offset_ms": 3000.0, "failed": True},
    ]
    assert PRIVACY_SENTINEL not in json.dumps(saved)


@pytest.mark.parametrize("budget", ["rows", "bytes"])
@pytest.mark.parametrize("retain_pregrant", [False, True])
def test_supplemental_intervals_yield_to_existing_stages_near_trace_limits(monkeypatch, budget, retain_pregrant):
    from apps.live_control_server.services import agent_turn_trace as module

    retained = []
    monkeypatch.setattr(module, "emit_baseline_trace_log", retained.append)
    established = {"controller_wire_validation", "plan_jev_request_preparation",
                   "controller_selection_post_append", "controller_usage_capture", "retrieval_round_completion"}
    if budget == "rows":
        monkeypatch.setattr(module, "MAX_RETRIEVAL_WORK_INTERVALS", len(established) + int(retain_pregrant))
    trace = AgentTurnTraceBuilder(agent_thread_id=None, turn_id="client",
        runtime="test", backend="test", mode="graph")
    with trace.phase("native_selected_graph_materialization"):
        pass
    with trace.measure_host_work("controller_wire_validation"):
        pass
    with trace.measure_retrieval_interval("controller_owned_client_close"):
        pass
    with trace.measure_retrieval_interval("native_graph_read_state"):
        pass
    with trace.measure_retrieval_interval("retrieval_proof_preparation"):
        pass
    with trace.measure_host_work("plan_jev_request_preparation"):
        pass
    for name in ("controller_selection_post_append", "controller_usage_capture", "retrieval_round_completion"):
        with trace.measure_retrieval_interval(name):
            pass
    trace.finalize_and_log(status="ok")
    [logged] = retained
    prior_rows = [row for row in logged["retrieval_work"]
                  if row["operation"] in established
                  or (retain_pregrant and row["operation"] == "native_graph_read_state")]
    prior = dict(logged, retrieval_work=prior_rows, retrieval_work_interval_count=len(prior_rows))
    prior = module.retained_trace_payload(prior)
    if budget == "bytes":
        size = len((module.LOG_EVENT + " ").encode()) + len(trace_json_bytes(prior).encode())
        monkeypatch.setattr(module, "MAX_LOG_BYTES", size + 4)

    compact = module.retained_trace_payload(logged)
    assert compact["retrieval_work"] == prior_rows
    assert compact["spans"] == prior["spans"]
    assert compact["retention"]["original_retrieval_work_intervals"] == 8
    assert compact["retention"]["complete"] is False


def assert_direct_source_app_timing(trace, *, pending_build):
    rows = [row for row in trace["app_storage"] if row["operation"] in {
        "authorize_native_direct_sources", "observe_native_direct_sources"}]
    assert {row["operation"] for row in rows} == {"authorize_native_direct_sources", "observe_native_direct_sources"}
    for row in rows:
        assert not row["failed"]
        metrics = row["metrics"]
        expected = {"native_source_event": 1, "native_source_event_owner": 1,
                    "native_source_event_selection": 1, "native_source_event_authority": 1}
        if pending_build:
            expected["native_source_access"] = 2
        else:
            assert "native_source_access" not in metrics
        for name, count in expected.items():
            assert metrics[name]["count"] == count and metrics[name]["failures"] == 0
        intervals = row["storage_intervals"]
        assert row["storage_interval_count"] == sum(map(len, intervals.values()))
        for name, group in intervals.items():
            assert metrics[name]["count"] == len(group)
            assert all(row["start_offset_ms"] <= start <= end <= row["end_offset_ms"] and not failed
                       for start, end, failed in group)


def assert_app_base_reply_acceptance(trace, *, pending_build=False):
    [completion] = [row for row in trace["app_storage"] if row["operation"] == "writer_completion"]
    assert not completion["failed"]
    metrics = completion["metrics"]
    for name in ("native_completion_output_verification", "completion_binding_validation", "write_readback",
                 "completion_locked_owner_validation", "completion_before_turn_write"):
        assert metrics[name]["count"] == 1 and metrics[name]["failures"] == 0
    assert metrics["completion_locked_proof_inputs"]["count"] == 2
    assert metrics["completion_locked_proof_inputs"]["failures"] == 0
    if pending_build:
        assert metrics["pending_completion_input_validation"]["count"] == 1
        assert metrics["pending_completion_input_validation"]["failures"] == 0
    else:
        assert "pending_completion_input_validation" not in metrics


def assert_writer_completion_trace(trace):
    app = trace["app_storage"]
    [draft] = [row for row in app if row["operation"] == "writer_draft_capture"]
    [usage] = [row for row in app if row["operation"] == "writer_usage_capture"]
    [completion] = [row for row in app if row["operation"] == "writer_completion"]
    names = ("writer_client_close", "writer_claim_shutdown", "writer_rules_completion", "writer_output_normalization",
             "writer_answer_context", "writer_result_acceptance")
    close, shutdown, rules, output, capture, accept = [
        next(row for row in trace["retrieval_work"] if row["operation"] == name) for name in names
    ]
    assert not any(row["failed"] for row in (draft, usage, close, completion, shutdown, rules, output, capture, accept))
    assert (trace["writer_timing"]["reply_captured_offset_ms"]
            <= draft["start_offset_ms"] <= draft["end_offset_ms"]
            <= usage["start_offset_ms"] <= usage["end_offset_ms"]
            <= close["start_offset_ms"] <= close["end_offset_ms"]
            <= completion["start_offset_ms"] <= shutdown["start_offset_ms"]
            <= shutdown["end_offset_ms"] <= rules["start_offset_ms"]
            <= output["start_offset_ms"] <= output["end_offset_ms"]
            <= capture["start_offset_ms"] <= capture["end_offset_ms"]
            <= accept["start_offset_ms"] <= accept["end_offset_ms"]
            <= rules["end_offset_ms"] <= completion["end_offset_ms"]
            <= trace["writer_timing"]["completion_offset_ms"])


def assert_writer_post_app_authorization_trace(trace):
    app = trace["app_storage"]
    [authorization] = [row for row in app if row["operation"] in
                       {"authorize_native_writer", "authorize_pending_build_writer"}]
    assert not any(row["operation"] == "writer_rules_authorization" for row in app)
    work = {row["operation"]: row for row in trace["retrieval_work"]}
    post = work["writer_post_app_authorization"]
    wait = work["writer_rules_claim_lock_wait"]
    binding = work["writer_rules_owner_binding"]
    committed = work["writer_rules_committed_input"]
    assert "writer_rules_ledger_reload" not in work
    writer = trace["writer_timing"]
    [capture] = [row for row in app if row["operation"] == "capture_prepared_prompt"
                 and post["end_offset_ms"] <= row["start_offset_ms"] <= writer["ready_offset_ms"]]
    assert not any(row["failed"] for row in (authorization, post, wait, binding, committed, capture))
    assert (authorization["end_offset_ms"] <= post["start_offset_ms"]
            <= wait["start_offset_ms"] <= wait["end_offset_ms"]
            <= binding["start_offset_ms"] <= binding["end_offset_ms"]
            <= committed["start_offset_ms"] <= committed["end_offset_ms"]
            <= post["end_offset_ms"] <= capture["start_offset_ms"] <= capture["end_offset_ms"]
            <= writer["ready_offset_ms"] <= writer["dispatch_offset_ms"])


def test_writer_work_survives_retrieval_work_count_and_byte_limits(monkeypatch):
    from apps.live_control_server.services import agent_turn_trace as module

    logs = []
    monkeypatch.setattr(module, "emit_baseline_trace_log", logs.append)
    monkeypatch.setattr(module, "MAX_RETRIEVAL_WORK_INTERVALS", 4)
    trace = AgentTurnTraceBuilder(agent_thread_id=None, turn_id="client",
        runtime="test", backend="test", mode="graph")
    for _ in range(6):
        with trace.measure_host_work("plan_jev_request_preparation"):
            pass
    writer_operations = ["writer_post_app_authorization", "sdk_entry_claim_lock_wait", "prompt_capture_claim_lock_wait"]
    for operation in writer_operations:
        with trace.measure_host_work(operation):
            pass
    trace.finalize_and_log(status="ok")
    [raw] = logs
    saved = module.retained_trace_payload(raw)
    assert saved["retention"]["complete"] is False
    assert saved["retention"]["original_retrieval_work_intervals"] == 9
    assert [row["operation"] for row in saved["retrieval_work"]] == [
        "plan_jev_request_preparation", *writer_operations,
    ]

    writer_only = module.retained_trace_payload(dict(
        raw, spans=[], retrieval_work=saved["retrieval_work"][-len(writer_operations):],
    ))
    byte_budget = len((module.LOG_EVENT + " " + trace_json_bytes(writer_only)).encode())
    monkeypatch.setattr(module, "MAX_LOG_BYTES", byte_budget)
    trimmed = module.retained_trace_payload(raw)
    assert [row["operation"] for row in trimmed["retrieval_work"]] == writer_operations
    assert trimmed["retention"]["original_retrieval_work_intervals"] == 9
    assert not trimmed["retention"]["complete"]
    assert len((module.LOG_EVENT + " " + trace_json_bytes(trimmed)).encode()) <= byte_budget


@pytest.mark.parametrize("operation", [
    "sdk_entry_claim_lock_wait", "native_batch_closure_claim_wait", "source_progress_claim_wait",
])
def test_claim_wait_retains_only_measurable_acquisitions_and_resets_on_failure(monkeypatch, operation):
    from threading import Lock
    from types import SimpleNamespace
    from apps.live_control_server.services import agent_turn_trace as module

    trace = AgentTurnTraceBuilder(agent_thread_id=None, turn_id="client",
        runtime="test", backend="test", mode="graph")
    logs = []
    monkeypatch.setattr(module, "emit_baseline_trace_log", logs.append)
    origin = trace._started_mono
    samples = iter(origin + step for step in (0.001, 0.00105, 0.002, 0.004))
    lock = Lock()
    with monkeypatch.context() as clock:
        clock.setattr(module, "time", SimpleNamespace(monotonic=lambda: next(samples)))
        with pytest.raises(ValueError, match="application rejection"):
            with module.observe_claim_lock_waits(trace, operation):
                with module.observed_claim_lock(lock):
                    pass
                with module.observed_claim_lock(lock):
                    raise ValueError("application rejection")
        assert module.observed_claim_lock(lock) is lock and not lock.locked()

    trace.finalize_and_log(status="error")
    [raw] = logs
    assert module.retained_trace_payload(raw)["retrieval_work"] == [{
        "operation": operation, "start_offset_ms": 2.0,
        "end_offset_ms": 4.0, "failed": False,
    }]


def test_retained_jev_transport_bounds_attempt_count_and_keeps_only_host_timings(monkeypatch):
    from apps.live_control_server.services import agent_turn_trace as module

    logs = []
    monkeypatch.setattr(module, 'emit_baseline_trace_log',
        lambda value: logs.append(module.retained_trace_payload(value)))
    trace = AgentTurnTraceBuilder(agent_thread_id=None, turn_id='client',
        runtime='test', backend='test', mode='graph')
    limit = module.MAX_JEV_TRANSPORT_ATTEMPTS
    for index in range(limit + 1):
        trace.observe_jev_transport(str(index), 'dispatch')
        trace.observe_jev_transport(str(index), 'response_headers')
    trace.observe_jev_transport('no-dispatch', 'response_headers')
    trace.observe_jev_transport('0', 'response_body')
    trace.observe_jev_transport('0', 'sdk_result')
    trace.observe_jev_transport('1', 'response_body_interrupted')
    trace.observe_jev_transport('no-dispatch', 'sdk_result')
    trace._jev_transport['0']['body'] = PRIVACY_SENTINEL
    public = trace.finalize_and_log(status='ok')
    assert 'jev_transport' not in public
    saved, = logs
    assert saved['retention']['complete'] is False
    assert saved['retention']['original_jev_transport_attempts'] == limit + 1
    assert len(saved['jev_transport']) == limit
    assert [row['provider_attempt_id'] for row in saved['jev_transport']] == list(map(str, range(limit)))
    first, interrupted = saved['jev_transport'][:2]
    assert first['response_body_offset_ms'] <= first['sdk_result_offset_ms']
    assert 'sdk_result_offset_ms' not in interrupted
    assert 'body' not in saved['jev_transport'][0]
    assert len(('dmb_agent_turn_trace ' + trace_json_bytes(saved)).encode()) <= module.MAX_LOG_BYTES


def test_writer_transport_marks_only_completed_phases_and_preserves_existing_hook():
    import asyncio
    import httpx
    from apps.live_control_server.services.plan_jev_writer import _ObservedWriterTransport

    marks = []
    existing = []

    async def original(name, info):
        existing.append(name)

    async def send(request):
        for event in ("connection.connect_tcp.complete", "connection.start_tls.complete",
                      "http11.send_request_body.started", "http11.send_request_body.complete"):
            await request.extensions["trace"](event, {"request": PRIVACY_SENTINEL})
        return httpx.Response(200)

    async def run():
        transport = _ObservedWriterTransport(httpx.MockTransport(send), marks.append)
        request = httpx.Request("POST", "https://example.invalid/")
        await transport.handle_async_request(request)
        assert "trace" not in request.extensions
        assert marks == ["dispatch", "tcp_connected", "tls_ready", "body_sent", "response_headers"]
        marks.clear()
        request.extensions["trace"] = original
        await transport.handle_async_request(request)
        assert request.extensions["trace"] is original
        assert len(existing) == 4
        assert marks == ["dispatch", "response_headers"]

    asyncio.run(run())


def test_writer_transport_disconnect_keeps_only_completed_marks():
    import asyncio
    import httpx
    import pytest
    from apps.live_control_server.services.plan_jev_writer import _ObservedWriterTransport

    async def interrupt(request):
        await request.extensions["trace"]("connection.connect_tcp.complete", {})
        raise httpx.ConnectError("disconnected")

    marks = []
    request = httpx.Request("POST", "https://example.invalid/")
    transport = _ObservedWriterTransport(httpx.MockTransport(interrupt), marks.append)
    with pytest.raises(httpx.ConnectError, match="disconnected"):
        asyncio.run(transport.handle_async_request(request))
    assert "trace" not in request.extensions
    assert marks == ["dispatch", "tcp_connected"]


def test_writer_timing_is_log_only_and_stays_on_the_exact_attempt(monkeypatch):
    from apps.live_control_server.services import agent_turn_trace as module

    logs = []
    monkeypatch.setattr(module, 'emit_baseline_trace_log',
        lambda value: logs.append(module.retained_trace_payload(value)))
    trace = AgentTurnTraceBuilder(agent_thread_id=None, turn_id='client',
        runtime='test', backend='test', mode='graph')
    writer = dict(attempt_id='writer-attempt', authorization_id='writer-grant', streaming=True)
    trace.observe_writer_timing('dispatch', **writer)
    assert trace._writer_timing is None
    trace.observe_writer_timing('ready', **writer)
    for mark in ('tcp_connected', 'tls_ready', 'body_sent'):
        trace.observe_writer_timing(mark, **writer)
    trace.observe_writer_timing('first_answer_delta', **(writer | {'attempt_id': 'foreign'}))
    assert 'first_answer_delta_offset_ms' not in trace._writer_timing
    trace.observe_writer_timing('first_answer_delta', **writer)
    delta = trace._writer_timing['first_answer_delta_offset_ms']
    trace.observe_writer_timing('first_preview', **writer)
    first = trace._writer_timing['first_preview_offset_ms']
    trace.observe_writer_timing('first_answer_delta', **writer)
    trace.observe_writer_timing('first_preview', **writer)
    trace.observe_writer_timing('completion', **(writer | {'authorization_id': 'foreign'}))
    trace._writer_timing['content'] = PRIVACY_SENTINEL
    public = trace.finalize_and_log(status='error')
    assert 'writer_timing' not in public
    saved = logs[0]['writer_timing']
    for key in ("tcp_connected_offset_ms", "tls_ready_offset_ms", "body_sent_offset_ms"):
        assert saved.pop(key) <= first
    assert saved.pop('first_answer_delta_offset_ms') == delta <= first
    assert saved == {'provider_attempt_id': 'writer-attempt', 'authorization_event_id': 'writer-grant',
        'streaming': True, 'ready_offset_ms': saved['ready_offset_ms'], 'first_preview_offset_ms': first}


def test_app_storage_is_log_only_bounded_and_never_double_counts_nested_scopes(monkeypatch):
    from application_state.storage_observation import storage_phase
    from apps.live_control_server.services import agent_turn_trace as module

    logs = []
    monkeypatch.setattr(module, 'emit_baseline_trace_log',
        lambda value: logs.append(module.retained_trace_payload(value)))
    monkeypatch.setattr(module, 'MAX_APP_STORAGE_OPERATIONS', 2)
    trace = AgentTurnTraceBuilder(agent_thread_id=None, turn_id='client',
        runtime='test', backend='test', mode='graph')
    with trace.measure_app_storage('writer_reply_capture'):
        with trace.measure_app_storage('record_provider_outcome'), storage_phase('execution_validation'):
            pass
        with storage_phase(PRIVACY_SENTINEL):
            pass
    with pytest.raises(ValueError):
        with trace.measure_app_storage('writer_completion'), storage_phase('turn_decode_validation'):
            raise ValueError('synthetic failure')
    with trace.measure_app_storage('later'):
        pass
    assert 'app_storage' not in trace.finalize_and_log(status='error')
    saved, = logs
    assert saved['retention']['complete'] is False
    assert saved['retention']['original_app_storage_operations'] == 3
    capture, completion = saved['app_storage']
    assert capture['operation'] == 'writer_reply_capture' and not capture['failed']
    assert set(capture['metrics']) == {'execution_validation'}
    assert capture['metrics']['execution_validation']['count'] == 1
    assert completion['operation'] == 'writer_completion' and completion['failed']
    assert completion['metrics']['turn_decode_validation']['failures'] == 1
    assert capture['start_offset_ms'] <= capture['end_offset_ms'] <= completion['start_offset_ms']


@pytest.mark.parametrize("limit", [2, 192])
@pytest.mark.parametrize("operation", [
    "authorize_native_direct_sources",
    "authorize_plan_jev_provider",
    "capture_prepared_prompt",
    "record_provider_outcome",
])
def test_app_child_intervals_are_bounded_and_yield_to_base_trace(monkeypatch, limit, operation):
    from types import SimpleNamespace

    from application_state import storage_observation as storage
    from apps.live_control_server.services import agent_turn_trace as module

    logs = []
    monkeypatch.setattr(module, "emit_baseline_trace_log", logs.append)
    monkeypatch.setattr(storage, "MAX_STORAGE_INTERVALS", limit)
    host_ticks = iter((10.0, 11.0, 13.0, 20.0))
    storage_ticks = iter((12, 13, 14, 15, 16, 17, 18, 19))
    monkeypatch.setattr(module, "time", SimpleNamespace(monotonic=lambda: next(host_ticks, 21.0)))
    monkeypatch.setattr(storage, "monotonic_ns", lambda: next(storage_ticks) * 1_000_000_000)
    trace = AgentTurnTraceBuilder(agent_thread_id=None, turn_id="client",
        runtime="test", backend="test", mode="graph")
    with pytest.raises(ValueError):
        with trace.measure_app_storage(operation), storage.storage_phase("locked_load"):
            with trace.measure_app_storage("nested"), storage.storage_phase("sql_select"):
                pass
            with storage.storage_phase(PRIVACY_SENTINEL):
                pass
            with storage.storage_phase("turn_decode_validation"):
                raise ValueError(PRIVACY_SENTINEL)
    assert "app_storage" not in trace.finalize_and_log(status="error")
    [raw] = logs
    saved = module.retained_trace_payload(raw)
    [row] = saved["app_storage"]
    assert row["failed"] is True and row["storage_interval_count"] == 3
    assert row["start_offset_ms"] == 1000.0 and row["end_offset_ms"] == 10000.0
    assert row["storage_intervals"]["sql_select"] == [[3000.0, 4000.0, False]]
    assert row["storage_intervals"]["turn_decode_validation"] == [[7000.0, 8000.0, True]]
    assert ("locked_load" in row["storage_intervals"]) is (limit == 192)
    assert saved["retention"]["complete"] is (limit == 192)
    assert PRIVACY_SENTINEL not in trace_json_bytes(saved)

    row.pop("storage_intervals")
    saved["retention"]["complete"] = False
    byte_limit = len((module.LOG_EVENT + " " + trace_json_bytes(saved)).encode())
    monkeypatch.setattr(module, "MAX_LOG_BYTES", byte_limit)
    trimmed = module.retained_trace_payload(raw)
    assert trimmed == saved
    assert len((module.LOG_EVENT + " " + trace_json_bytes(trimmed)).encode()) == byte_limit


def test_batch_closure_child_intervals_survive_retained_projection(monkeypatch):
    from application_state.storage_observation import storage_phase
    from apps.live_control_server.services import agent_turn_trace as module

    logs = []
    monkeypatch.setattr(module, 'emit_baseline_trace_log', logs.append)
    trace = AgentTurnTraceBuilder(agent_thread_id=None, turn_id='client',
        runtime='test', backend='test', mode='graph')
    names = ('native_batch_access_scope', 'native_batch_access', 'native_batch_rules_gate',
             'native_batch_owner_binding', 'native_batch_read_proof')
    with trace.measure_app_storage('conclude_native_read_batch'):
        for name in names:
            with storage_phase(name):
                pass
    trace.finalize_and_log(status='ok')
    [raw] = logs
    [row] = module.retained_trace_payload(raw)['app_storage']
    assert row['operation'] == 'conclude_native_read_batch'
    assert set(row['storage_intervals']) == set(names)
    assert row['storage_interval_count'] == len(names)
    assert all(row['metrics'][name]['count'] == 1 and row['metrics'][name]['failures'] == 0
               for name in names)
    intervals = [row['storage_intervals'][name][0] for name in names]
    assert all(row['start_offset_ms'] <= start <= end <= row['end_offset_ms'] and not failed
               for start, end, failed in intervals)
    assert all(a[1] <= b[0] for a, b in zip(intervals, intervals[1:]))


@pytest.mark.parametrize("pressure", ["inline", "overflow", "overflow_limit"])
def test_app_interval_overflow_keeps_the_primary_trace_and_reported_joins(monkeypatch, pressure):
    from apps.live_control_server.services import agent_turn_trace as module

    rows = [{"operation": "writer_reply_capture", "metrics": {}}]
    operations = ("authorize_plan_jev_provider", "capture_prepared_prompt",
                  "record_provider_outcome", "authorize_native_writer")
    for index, operation in enumerate(operations):
        start = 30_000 + 4500 * index
        rows.append({
            "operation": operation,
            "start_offset_ms": start,
            "end_offset_ms": start + 4000,
            "failed": False,
            "metrics": {},
            "storage_interval_count": 43,
            "storage_intervals": {
                "sql_select": [[start + n + 0.125, start + n + 0.75, False] for n in range(43)],
                PRIVACY_SENTINEL: [[start, start + 1, False]],
            },
        })
    trace = {
        "status": "ok",
        "trace_id": "trace-fixture",
        "correlation": {"durable_turn_id": "turn-fixture", "attempt": 1, "request": PRIVACY_SENTINEL},
        "app_storage": rows,
        "app_storage_operation_count": len(rows),
        "spans": [{"span_id": "span-fixture", "name": "build"}],
    }
    primary_without_detail = module.retained_trace_payload(trace | {
        "app_storage": [{key: value for key, value in row.items() if key != "storage_intervals"} for row in rows],
    })
    if pressure != "inline":
        cap = len((module.LOG_EVENT + " " + trace_json_bytes(primary_without_detail)).encode("utf-8"))
        monkeypatch.setattr(module, "MAX_LOG_BYTES", cap)
    if pressure == "overflow_limit":
        monkeypatch.setattr(module, "MAX_APP_STORAGE_OVERFLOW_BYTES", 1800)

    logs = []
    monkeypatch.setattr(module.LOGGER, "info", lambda message, *args: logs.append(message % args))
    module.emit_baseline_trace_log(trace)
    assert all(PRIVACY_SENTINEL not in line for line in logs)
    primary = json.loads(logs[0].removeprefix(module.LOG_EVENT + " "))
    assert len(logs[0].encode()) <= module.MAX_LOG_BYTES
    if pressure == "inline":
        assert len(logs) == 1 and primary["retention"]["complete"]
        return
    assert primary == primary_without_detail
    assert len(logs) == 2 and len(logs[1].encode()) <= module.MAX_APP_STORAGE_OVERFLOW_BYTES
    overflow = json.loads(logs[1].removeprefix(module.APP_STORAGE_OVERFLOW_EVENT + " "))
    assert overflow["trace_id"] == primary["trace_id"]
    assert overflow["correlation"] == primary["correlation"]
    assert overflow["original_app_storage_operations"] == 4
    assert overflow["original_storage_intervals"] == 172
    expected_indices = [1, 2, 3, 4] if pressure == "overflow" else [1]
    assert [row["app_storage_index"] for row in overflow["app_storage"]] == expected_indices
    assert overflow["complete"] is (pressure == "overflow")
    for spill in overflow["app_storage"]:
        index = spill["app_storage_index"]
        parent = primary["app_storage"][index]
        assert spill["operation"] == parent["operation"]
        assert spill["start_offset_ms"] == parent["start_offset_ms"]
        assert spill["end_offset_ms"] == parent["end_offset_ms"]
        assert spill["storage_intervals"] == {"sql_select": rows[index]["storage_intervals"]["sql_select"]}


def test_failed_log_attempt_does_not_change_response_or_repeat(monkeypatch):
    import apps.live_control_server.services.agent_turn_trace as module
    calls = []
    def fail(trace):
        calls.append(trace)
        raise OSError('private sink unavailable')
    monkeypatch.setattr(module, 'emit_baseline_trace_log', fail)
    builder = AgentTurnTraceBuilder(agent_thread_id=None, turn_id='client', runtime='test', backend='test', mode='test')
    assert builder.finalize_and_log(status='error')['status'] == 'error'
    assert builder.finalize_and_log(status='error')['status'] == 'error'
    assert builder.logged and len(calls) == 1


def test_uvicorn_launch_enables_only_trace_logger_and_is_idempotent(monkeypatch):
    import io
    from logging.config import dictConfig
    from uvicorn.config import LOGGING_CONFIG
    from apps.live_control_server.services.agent_turn_trace import LOGGER, configure_turn_trace_logging
    # Restore process logging after reproducing the real launch configuration.
    handlers, level, propagate, disabled = list(LOGGER.handlers), LOGGER.level, LOGGER.propagate, LOGGER.disabled
    stream = io.StringIO()
    try:
        dictConfig(LOGGING_CONFIG)
        monkeypatch.setattr('sys.stdout', stream)
        configure_turn_trace_logging()
        configure_turn_trace_logging()
        import asyncio
        from types import SimpleNamespace
        from apps.live_control_server import main
        monkeypatch.setattr("apps.live_control_server.services.build_jev_runtime.prepare_default_build_runtime", lambda: None)
        async def startup():
            async with main.lifespan(SimpleNamespace(state=SimpleNamespace())):
                pass
        asyncio.run(startup())
        assert sum(bool(getattr(h, 'dmb_turn_trace', False)) for h in LOGGER.handlers) == 1
        builder = AgentTurnTraceBuilder(agent_thread_id=None, turn_id='client', runtime='test', backend='test', mode='test')
        builder.finalize_and_log(status='ok', observed_model_call_count=0)
        builder.finalize_and_log(status='ok', observed_model_call_count=0)
        lines = stream.getvalue().splitlines()
        assert len(lines) == 1
        assert json.loads(lines[0].removeprefix('dmb_agent_turn_trace '))['turn_id'] == 'client'
        assert LOGGER.propagate is False
    finally:
        for handler in list(LOGGER.handlers):
            if handler not in handlers:
                handler.close()
        LOGGER.handlers = handlers
        LOGGER.setLevel(level)
        LOGGER.propagate = propagate
        LOGGER.disabled = disabled


def test_durable_binding_is_log_only_and_preserves_client_identity(monkeypatch):
    from types import SimpleNamespace
    from uuid import uuid4
    import apps.live_control_server.services.agent_turn_trace as module
    emitted = []
    monkeypatch.setattr(module, 'emit_baseline_trace_log', lambda trace: emitted.append(trace))
    turn = SimpleNamespace(turn_id=uuid4(), conversation_id=uuid4(), attempt=2)
    builder = AgentTurnTraceBuilder(agent_thread_id=None, turn_id='client', runtime='test', backend='test', mode='test')
    builder.bind_durable_turn(turn)
    response = builder.finalize_and_log(status='ok')
    assert response['turn_id'] == 'client'
    assert 'correlation' not in response
    assert emitted[0]['correlation'] == {'durable_turn_id': str(turn.turn_id), 'conversation_id': str(turn.conversation_id), 'attempt': 2}


def test_emitted_line_drops_unknown_metric_names_and_values(caplog):
    builder = AgentTurnTraceBuilder(agent_thread_id="thread", turn_id="client", runtime="test", backend="test", mode="test")
    trace = builder.finalize(status="ok", model_calls=[map_hermes_observer_to_model_call(
        _observer_payload(api_request_id="request-1"), status="ok", sequence=1)])
    trace["spans"] = [{"name": "read", "duration_ms": 17, "attributes": {"count": 3}}]
    trace["context_summary"] = {"history_message_count": 4}
    bags = [trace["usage"], trace["cost"], trace["context_summary"], trace["spans"][0]["attributes"],
            trace["model_calls"][0]["usage"], trace["model_calls"][0]["cost"], trace["model_calls"][0]["request_summary"]]
    for bag in bags:
        bag["PRIVATE_PROMPT_SENTINEL_123"] = 1
        bag["PRIVATE_CREDENTIAL_SENTINEL_456"] = True
        bag["PRIVATE_NULL_SENTINEL_789"] = None
        bag["unexpected"] = PRIVACY_SENTINEL
    with caplog.at_level(logging.INFO, logger="dmb.agent.turn_trace"):
        emit_baseline_trace_log(trace)
    line = next(r.getMessage() for r in caplog.records if r.name == "dmb.agent.turn_trace")
    assert "SENTINEL" not in line
    saved = json.loads(line.removeprefix("dmb_agent_turn_trace "))
    assert saved["usage"]["input_tokens"] == 100
    assert saved["usage"]["cached_input_tokens"] == 0
    assert saved["context_summary"] == {"history_message_count": 4}
    assert saved["spans"][0]["duration_ms"] == 17
    assert saved["spans"][0]["attributes"] == {"count": 3}
    assert saved["model_calls"][0]["request_summary"]["message_count"] == 4
    assert saved["retention"]["scope"] == "allowlisted_metadata"



def test_unknown_optional_buckets_do_not_become_zero():
    from apps.live_control_server.services.agent_turn_trace import retained_trace_payload

    # Synthetic 11-controller + 1-writer fixture with the observed totals;
    # it contains no source text or copied private request payloads.
    calls = [{"usage": {"status": "reported", "input_tokens": input_count,
        "output_tokens": output_count, "total_tokens": input_count + output_count,
        "cached_input_tokens": None}} for input_count, output_count in
        zip([8000] * 10 + [10241], [900] * 10 + [1441])]
    calls.append({"usage": {"status": "reported", "input_tokens": 11766,
        "output_tokens": 532, "total_tokens": 12298, "cached_input_tokens": 0,
        "reasoning_tokens": 173}})
    usage = aggregate_usage(calls)
    assert usage["status"] == "reported"
    assert (usage["input_tokens"], usage["output_tokens"], usage["total_tokens"]) == (102007, 10973, 112980)
    for field in ("cached_input_tokens", "cache_write_input_tokens", "uncached_input_tokens", "reasoning_tokens"):
        assert usage[field] is None
    trace = retained_trace_payload({"schema": SCHEMA, "usage": usage, "model_calls": calls})
    assert trace["usage"]["cached_input_tokens"] is None
    assert trace["usage"]["reasoning_tokens"] is None
    assert calls[-1]["usage"]["reasoning_tokens"] == 173
    assert usage["model_call_count"] == 12


def test_optional_buckets_sum_independently_and_preserve_explicit_zero():
    calls = [{"usage": {"status": "reported", "input_tokens": 10, "output_tokens": 2,
        "total_tokens": 12, "cached_input_tokens": 0, "reasoning_tokens": 1}},
        {"usage": {"status": "reported", "input_tokens": 20, "output_tokens": 3,
        "total_tokens": 23, "cached_input_tokens": 0, "reasoning_tokens": 4}}]
    usage = aggregate_usage(calls)
    assert usage["cached_input_tokens"] == 0
    assert usage["reasoning_tokens"] == 5
    assert usage["cache_write_input_tokens"] is None
    assert usage["total_tokens"] == 35  # reasoning is informational
    partial = aggregate_usage([*calls, {"usage": {"status": "unavailable"}}])
    assert partial["status"] == "partial"
    assert partial["cached_input_tokens"] == 0  # reported retained subset only
    assert partial["usage_reported_call_count"] == 2
    assert partial["model_call_count"] == 3
    truncated = aggregate_usage(calls, truncated=True, observed_model_call_count=65)
    assert truncated["status"] == "partial"
    assert truncated["observed_model_call_count"] == 65
    assert truncated["model_call_count"] == 2
    assert truncated["cached_input_tokens"] == 0


def test_invalid_aggregate_counts_are_unknown_and_never_crash():
    for value in (None, True, False, -1, 1.2, float("nan"), float("inf"), "3", "garbage"):
        usage = aggregate_usage([{"usage": {"status": "reported", "input_tokens": 10,
            "output_tokens": value, "total_tokens": 12, "cached_input_tokens": value}}])
        assert usage["output_tokens"] is None
        assert usage["cached_input_tokens"] is None
        assert usage["input_tokens"] == 10
        assert usage["status"] == "partial"
    assert aggregate_usage([])["status"] == "unavailable"
    assert (
        aggregate_usage([{"usage": {"status": "unavailable"}}])["input_tokens"] is None
    )


def test_captured_error_accounting_is_immutable_private_and_explicitly_overridable():
    from apps.live_control_server.services.agent_turn_trace import (
        retained_trace_payload,
    )

    known = map_hermes_observer_to_model_call(
        _observer_payload(api_request_id="prior"), status="ok", sequence=1
    )
    unknown = map_hermes_observer_to_model_call(
        _observer_payload(api_request_id="tail", usage={}), status="error", sequence=2
    )
    unknown["usage"] = {"status": "unavailable"}
    unknown["cost"] = {"status": "unavailable", "usd": None}
    known["headers"] = {"authorization": PRIVACY_SENTINEL}
    builder = AgentTurnTraceBuilder(
        agent_thread_id=None,
        turn_id="client",
        runtime="test",
        backend="test",
        mode="test",
    )
    builder.capture_accounting(
        model_calls=[known, unknown],
        extra_warnings=["observed_warning", PRIVACY_SENTINEL + " private prompt"],
        observed_model_call_count=2,
    )
    known["usage"]["input_tokens"] = 999999
    assert PRIVACY_SENTINEL not in repr(builder._captured_accounting)
    trace = retained_trace_payload(builder.finalize(status="error"))
    assert len(trace["model_calls"]) == 2
    assert trace["usage"]["input_tokens"] == 100
    assert trace["usage"]["status"] == "partial"
    assert trace["cost"]["status"] == "partial"
    builder = AgentTurnTraceBuilder(
        agent_thread_id=None,
        turn_id="client",
        runtime="test",
        backend="test",
        mode="test",
    )
    builder.capture_accounting(
        model_calls=[unknown],
        extra_warnings=["observed_warning"],
        observed_model_call_count=1,
    )
    empty = builder.finalize(status="ok", model_calls=[], observed_model_call_count=0)
    assert empty["model_calls"] == []
    assert empty["usage"]["model_call_count"] == 0
    assert "observed_warning" not in empty["warnings"]


def test_captured_accounting_retains_count_when_details_are_capped():
    known = map_hermes_observer_to_model_call(
        _observer_payload(api_request_id="synthetic"), status="ok", sequence=1
    )
    builder = AgentTurnTraceBuilder(
        agent_thread_id=None, turn_id="client", runtime="test", backend="test", mode="test"
    )
    builder.capture_accounting(model_calls=[known] * 500, observed_model_call_count=500)
    saved = builder.finalize(status="error")
    assert len(saved["model_calls"]) < 500
    assert saved["usage"]["model_call_count"] == len(saved["model_calls"])
    assert saved["usage"]["observed_model_call_count"] == 500
    assert saved["usage"]["status"] == "partial"
    assert saved["cost"]["status"] == "partial"
    assert "model_calls_truncated" in saved["warnings"]


def test_known_unpriced_cache_writes_are_retained_without_a_misleading_cost():
    usage = normalize_model_call_usage(_hermes_usage(uncached=700,cache_read=100,cache_write=200,output=10))
    assert usage["input_tokens"] == 1000
    assert usage["cache_write_input_tokens"] == 200
    assert usage["uncached_input_tokens"] == 700
    cost = estimate_model_call_cost(model="gpt-6-luna",usage=usage)
    assert cost["status"] == "unavailable"
    assert cost["pricing_table_matched"] is True
    assert "usd" not in cost


def test_unpriced_write_call_makes_aggregate_cost_partial_not_zero_complete():
    first = map_hermes_observer_to_model_call(
        _observer_payload(api_request_id="writes",usage=_hermes_usage(cache_write=200)),
        status="ok",sequence=1,
    )
    second = map_hermes_observer_to_model_call(
        _observer_payload(api_request_id="no-writes",usage=_hermes_usage(cache_write=0)),
        status="ok",sequence=2,
    )
    usage = aggregate_usage([first,second])
    assert usage["cache_write_input_tokens"] == 200
    cost = aggregate_cost([first,second])
    assert cost["status"] == "partial"


def test_cumulative_host_work_counts_failures_and_keeps_nested_totals_inclusive(monkeypatch):
    import pytest
    from apps.live_control_server.services import agent_turn_trace as module
    trace = AgentTurnTraceBuilder(agent_thread_id=None, turn_id=None, runtime="test", backend="test", mode="test")
    ticks = iter((0., 1., 2., 4., 5., 8.))
    monkeypatch.setattr(module.time, "monotonic", lambda: next(ticks))
    with trace.measure_host_work("retrieval_selection_apply"):
        with trace.measure_host_work("native_source_append"):
            pass
    failure = ConnectionError("private diagnostic detail")
    with pytest.raises(ConnectionError) as caught:
        with trace.measure_host_work("retrieval_selection_apply"):
            raise failure
    assert caught.value is failure
    spans = {span["name"]: span for span in trace.spans}
    outer = spans["retrieval_selection_apply"]
    assert outer["kind"] == "cumulative" and outer["duration_ms"] == 7000.
    assert outer["status"] == "error"
    assert outer["attributes"] == {"count": 2, "error_count": 1, "max_duration_ms": 4000.}
    assert spans["native_source_append"]["duration_ms"] == 1000.
    retained = module.retained_trace_payload({"spans": trace.spans})
    assert retained["spans"][1]["attributes"] == outer["attributes"]
    assert "private diagnostic detail" not in json.dumps(retained)


def test_writer_receive_time_excludes_consumer_and_stops_at_first_answer(monkeypatch):
    import asyncio
    import httpx
    from apps.live_control_server.services import agent_turn_trace as trace_module, plan_jev_writer as writer

    clock = [0.0]
    closed, logs = [], []
    monkeypatch.setattr(writer, "perf_counter", lambda: clock[0])
    monkeypatch.setattr(trace_module, "emit_baseline_trace_log",
        lambda value: logs.append(trace_module.retained_trace_payload(value)))

    class Body(httpx.AsyncByteStream):
        async def __aiter__(self):
            for delay, chunk in [(0.010, b"meta"), (0.025, b"answer"), (0.050, b"end")]:
                clock[0] += delay
                yield chunk

        async def aclose(self):
            closed.append(True)

    async def run():
        trace = AgentTurnTraceBuilder(agent_thread_id=None, turn_id="client",
            runtime="test", backend="test", mode="graph")
        binding = dict(attempt_id="attempt", authorization_id="grant", streaming=True)
        trace.observe_writer_timing("ready", **binding)
        wire = writer._ObservedWriterTransport(
            httpx.MockTransport(lambda _: httpx.Response(200, stream=Body())),
            lambda mark: trace.observe_writer_timing(mark, **binding), streaming=True)
        async with httpx.AsyncClient(transport=wire) as client:
            async with client.stream("POST", "https://example.invalid") as response:
                chunks = []
                async for chunk in response.aiter_raw():
                    chunks.append(chunk)
                    clock[0] += 0.4
                    if chunk == b"answer":
                        trace.observe_writer_timing("first_answer_delta", receive_ms=999,
                            **(binding | {"authorization_id": "foreign"}))
                        trace.observe_writer_timing("first_answer_delta", receive_ms=wire.receive.elapsed_ms, **binding)
                trace.observe_writer_timing("first_answer_delta", receive_ms=wire.receive.elapsed_ms, **binding)
        assert chunks == [b"meta", b"answer", b"end"]
        assert closed == [True]
        assert "writer_timing" not in trace.finalize_and_log(status="ok")
        assert logs[0]["writer_timing"]["receive_to_first_delta_ms"] == 35

    asyncio.run(run())


def test_writer_receive_cancellation_closes_original_and_buffered_response_has_no_sample():
    import asyncio
    import httpx
    from apps.live_control_server.services.plan_jev_writer import _ObservedWriterTransport

    async def run():
        waiting, closed = asyncio.Event(), []

        class Body(httpx.AsyncByteStream):
            async def __aiter__(self):
                waiting.set()
                await asyncio.Event().wait()
                yield b"unreachable"

            async def aclose(self):
                closed.append(True)

        wire = _ObservedWriterTransport(httpx.MockTransport(lambda _: httpx.Response(200, stream=Body())),
            lambda _: None, streaming=True)
        async with httpx.AsyncClient(transport=wire) as client:
            async with client.stream("POST", "https://example.invalid") as response:
                task = asyncio.create_task(anext(response.aiter_raw()))
                await asyncio.wait_for(waiting.wait(), 2)
                task.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await task
                assert wire.receive.elapsed_ms == 0
        assert closed == [True]
        buffered = _ObservedWriterTransport(httpx.MockTransport(lambda _: httpx.Response(200, content=b"ready")),
            lambda _: None, streaming=True)
        async with httpx.AsyncClient(transport=buffered) as client:
            assert (await client.get("https://example.invalid")).content == b"ready"
            assert buffered.receive is None

    asyncio.run(run())
