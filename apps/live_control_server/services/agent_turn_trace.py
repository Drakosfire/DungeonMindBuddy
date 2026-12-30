"""DungeonBuddy-owned Agent Turn Trace v1.

Hermes (and later adapters) contribute observations. This module owns identity,
span/model-call vocabulary, usage/cost aggregation, and the baseline log.
"""

from __future__ import annotations

import json
import logging
import math
import re
import sys
import time
from threading import Lock
import uuid
from collections.abc import Iterable, Mapping, Sequence
from contextvars import ContextVar
from contextlib import contextmanager, nullcontext
from datetime import datetime, timezone
from typing import Any, Iterator, Literal

from apps.live_control_server.services.agent_turn_http_timing import trace_log_phase
from apps.live_control_server.services.provider_diagnostics import MAX_ID_CHARS
from application_state.storage_observation import STORAGE_METRIC_NAMES, StorageIntervals, observe_storage
from llm.planner_pricing import usage_cost_usd

SCHEMA = "dmb_agent_turn_trace_v1"
LOGGER = logging.getLogger("dmb.agent.turn_trace")
LOG_EVENT = "dmb_agent_turn_trace"
APP_STORAGE_OVERFLOW_EVENT = "dmb_agent_turn_app_storage_overflow"
MODEL_CALLS_TRUNCATED_WARNING = "model_calls_truncated"

UsageStatus = Literal["reported", "partial", "unavailable"]
CostStatus = Literal["estimated", "partial", "reported", "no_provider_fee", "unavailable"]
CallStatus = Literal["ok", "error"]
SpanStatus = Literal["ok", "error", "unavailable"]
JevTransportMilestone = Literal[
    "dispatch", "tcp_connected", "tls_ready", "body_sent", "response_headers", "response_acknowledged", "response_body",
    "sdk_result", "transport_interrupted", "response_body_interrupted",
]
WriterTimingMilestone = Literal[
    "ready", "dispatch", "tcp_connected", "tls_ready", "body_sent",
    "response_headers", "first_answer_delta", "first_preview", "sdk_result",
    "reply_captured", "completion", "failed",
]
MAX_JEV_TRANSPORT_ATTEMPTS = 32
MAX_APP_STORAGE_OPERATIONS = 96
# The serving-image source fixture records 99 work intervals with writer delivery.
# Keep bounded collection headroom while enforcing the combined log byte limit.
MAX_RETRIEVAL_WORK_INTERVALS = 128
CLAIM_LOCK_WAIT_RESOLUTION_SECONDS = 0.0001
_APP_STORAGE_INTERVAL_OPERATIONS = frozenset({
    "authorize_plan_jev_provider",
    "capture_prepared_prompt",
    "record_provider_outcome",
    "authorize_native_direct_sources",
    "observe_native_direct_sources",
    "conclude_native_read_batch",
    "authorize_native_writer",
    "authorize_pending_build_writer",
})

_WRITER_WORK_OPERATIONS = frozenset({
    "build_writer_selection_response_settlement",
    "writer_packet_composition",
    "writer_evidence_frame",
    "writer_work_frame",
    "writer_output_schema",
    "writer_client_setup",
    "writer_sdk_preparation",
    "writer_wire_validation",
    "writer_pre_app_authorization",
    "writer_input_accounting",
    "writer_work_commitment",
    "writer_post_app_authorization",
    "writer_rules_claim_lock_wait",
    "writer_rules_owner_binding",
    "writer_rules_committed_input",
    "writer_client_close",
    "writer_claim_shutdown",
    "writer_rules_completion",
    "writer_output_normalization",
    "writer_answer_context",
    "writer_result_acceptance",
})
_CLAIM_LOCK_WAIT_OPERATIONS = frozenset({
    "sdk_entry_claim_lock_wait", "prompt_capture_claim_lock_wait", "native_batch_closure_claim_wait",
})
_PRIORITY_WORK_OPERATIONS = _WRITER_WORK_OPERATIONS | _CLAIM_LOCK_WAIT_OPERATIONS | {
    "native_retrieval_schedule",
}
_GRAPH_PREGRANT_WORK_OPERATIONS = frozenset({
    "plan_opening_selection_check",
    "plan_opening_related_catalog",
    "plan_admitted_selection_check",
    "native_graph_read_state",
    "native_graph_read_catalog",
    "native_graph_read_record_ids",
    "native_graph_read_grant_binding",
})
_RETRIEVAL_HANDOFF_WORK_OPERATIONS = frozenset({
    "controller_owned_client_close",
    "retrieval_client_close",
    "retrieval_proof_preparation",
})
_SUPPLEMENTAL_WORK_TIERS = (_RETRIEVAL_HANDOFF_WORK_OPERATIONS, _GRAPH_PREGRANT_WORK_OPERATIONS)
_RETRIEVAL_WORK_OPERATIONS = frozenset({
    "turn_admission_receipt_preparation",
    "pending_build_source_handoff",
    "pending_build_discovery_publication",
    "build_retrieval_setup",
    "build_retrieval_terminal",
    "pending_rules_restore",
    "settled_retrieval_pass",
    "settled_retrieval_offer_projection",
    "retrieval_selection_apply",
    "native_acknowledged_read_application",
    "native_source_selection",
    "native_source_selection_validation",
    "native_source_grant_group",
    "native_source_materialization",
    "native_batch_closure_snapshot",
    "native_batch_closure_proof",
    "retrieval_driver_initialization",
    "retrieval_run_preflight",
    "retrieval_pending_owner_snapshot",
    "retrieval_pending_owner_validation",
    "retrieval_candidate_preparation",
    "plan_jev_request_preparation",
    "plan_graph_need_usage_capture",
    "plan_graph_need_client_close",
    "plan_graph_need_settlement_state",
    "controller_sdk_preparation",
    "controller_context_mode_selection",
    "controller_pre_app_authorization",
    "controller_wire_validation",
    "controller_envelope_accounting",
    "controller_input_size_estimate",
    "controller_response_serialization",
    "controller_selection_preparation",
    "controller_selection_post_append",
    "controller_usage_capture",
    "retrieval_round_completion",
    "build_controller_response_serialization",
    "build_writer_selection_initialize",
    "build_writer_selection_material",
    "build_writer_selection_catalog",
    "build_writer_selection_controller_stage",
    "build_writer_selection_request_preparation",
    "build_writer_selection_authorization",
    "build_writer_selection_sending_acknowledgement",
}) | _PRIORITY_WORK_OPERATIONS | _GRAPH_PREGRANT_WORK_OPERATIONS | _RETRIEVAL_HANDOFF_WORK_OPERATIONS

_claim_lock_wait_observer = ContextVar("claim_lock_wait_observer", default=None)


@contextmanager
def observe_claim_lock_waits(trace, operation):
    observe = getattr(trace, "observe_claim_lock_wait", None)
    token = _claim_lock_wait_observer.set((observe, operation) if observe is not None else None)
    try:
        yield
    finally:
        _claim_lock_wait_observer.reset(token)


def observed_claim_lock(lock):
    observer = _claim_lock_wait_observer.get()
    return lock if observer is None else _measure_claim_lock(lock, *observer)


@contextmanager
def _measure_claim_lock(lock, observe, operation):
    started = time.monotonic()
    acquired = None
    try:
        with lock:
            acquired = time.monotonic()
            yield
    finally:
        # Record after releasing this acquisition.
        if acquired is not None and acquired - started >= CLAIM_LOCK_WAIT_RESOLUTION_SECONDS:
            observe(operation, started, acquired)


async def send_with_wire_timing(transport, request, observe):
    """Keep only completed milestones. Trace info may contain headers or sockets."""
    async def hook(name, info):
        if name == "connection.connect_tcp.complete":
            observe("tcp_connected")
        elif name == "connection.start_tls.complete":
            observe("tls_ready")
        elif name in ("http11.send_request_body.complete", "http2.send_request_body.complete"):
            observe("body_sent")

    request.extensions.setdefault("trace", hook)
    try:
        return await transport.handle_async_request(request)
    finally:
        if request.extensions.get("trace") is hook:
            del request.extensions["trace"]


_WORK_INTERVAL_KEYS = ("operation", "start_offset_ms", "end_offset_ms", "failed")

_JEV_TRANSPORT_KEYS = (
    "provider_attempt_id", "dispatch_offset_ms", "tcp_connected_offset_ms",
    "tls_ready_offset_ms", "body_sent_offset_ms", "response_headers_offset_ms",
    "response_acknowledged_offset_ms", "response_body_offset_ms", "sdk_result_offset_ms",
    "transport_interrupted_offset_ms", "response_body_interrupted_offset_ms",
)
_WRITER_TIMING_KEYS = (
    "provider_attempt_id", "authorization_event_id", "streaming", "ready_offset_ms",
    "dispatch_offset_ms", "tcp_connected_offset_ms", "tls_ready_offset_ms",
    "body_sent_offset_ms", "response_headers_offset_ms", "first_answer_delta_offset_ms", "first_preview_offset_ms",
    "receive_to_first_delta_ms", "sdk_result_offset_ms", "reply_captured_offset_ms", "completion_offset_ms", "failed_offset_ms",
)

_PRIVACY_KEY_DENY = frozenset(
    {
        "request",
        "response",
        "question",
        "prompt",
        "system_prompt",
        "user_message",
        "assistant_response",
        "conversation_history",
        "messages",
        "content",
        "body",
        "args",
        "arguments",
        "result",
        "raw_result",
        "tool_result",
        "assistant_message",
    }
)


def utc_now_z() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def new_trace_id() -> str:
    return f"agent-trace-{uuid.uuid4().hex[:12]}"


def new_span_id() -> str:
    return f"span-{uuid.uuid4().hex[:12]}"


def new_call_id() -> str:
    return f"model-call-{uuid.uuid4().hex[:12]}"


def _nonnegative_ms(value: Any) -> int | float | None:
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number < 0:
        return 0
    if number == int(number):
        return int(number)
    return number


def _optional_int(value: Any) -> int | None:
    if value is None or value is False:
        return None
    if isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _optional_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _bounded_optional_str(value: Any, *, max_chars: int = MAX_ID_CHARS) -> str | None:
    text = _optional_str(value)
    return text[:max_chars] if text else None


def _unix_to_iso(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        text = value.strip()
        return text or None
    if isinstance(value, (int, float)) and value > 0:
        return datetime.fromtimestamp(float(value), tz=timezone.utc).strftime(
            "%Y-%m-%dT%H:%M:%S.%fZ"
        )
    return None


def _duration_ms_from_observer(payload: Mapping[str, Any]) -> int | float | None:
    api_duration = payload.get("api_duration")
    if api_duration is not None:
        try:
            return _nonnegative_ms(float(api_duration) * 1000.0)
        except (TypeError, ValueError):
            pass
    started = payload.get("started_at")
    ended = payload.get("ended_at")
    if isinstance(started, (int, float)) and isinstance(ended, (int, float)):
        return _nonnegative_ms((float(ended) - float(started)) * 1000.0)
    return None


def normalize_model_call_usage(raw: Any) -> dict[str, Any]:
    """Normalize a Hermes observer usage payload into product token fields.

    Hermes CanonicalUsage (as emitted on ``post_api_request``):
    ``input_tokens`` is the uncached bucket; ``prompt_tokens`` is the full
    prompt including cache read/write; ``reasoning_tokens`` is informational
    and is already excluded from ``output_tokens`` / ``total_tokens``.
    """
    if not isinstance(raw, Mapping) or not raw:
        return {"status": "unavailable"}

    cache_read = _optional_int(
        raw.get("cached_input_tokens")
        if raw.get("cached_input_tokens") is not None
        else raw.get("cache_read_tokens", raw.get("cached_tokens"))
    )
    cache_write = _optional_int(
        raw.get("cache_write_input_tokens", raw.get("cache_write_tokens"))
    )
    reasoning = _optional_int(raw.get("reasoning_tokens"))
    output_tokens = _optional_int(raw.get("output_tokens", raw.get("completion_tokens")))

    prompt_tokens = _optional_int(raw.get("prompt_tokens"))
    uncached = _optional_int(raw.get("uncached_input_tokens"))
    raw_input = _optional_int(raw.get("input_tokens"))

    if prompt_tokens is not None:
        input_tokens = prompt_tokens
        if uncached is None and raw_input is not None and cache_read is not None:
            uncached = raw_input
        elif uncached is None and cache_read is not None:
            uncached = max(0, input_tokens - cache_read - (cache_write or 0))
    elif raw_input is not None and (
        cache_read is not None or cache_write is not None or "cache_read_tokens" in raw
    ):
        # Hermes canonical: input_tokens is already uncached.
        uncached = raw_input if uncached is None else uncached
        input_tokens = raw_input + (cache_read or 0) + (cache_write or 0)
    elif raw_input is not None:
        # OpenAI-style: input_tokens includes the cached subset when present.
        input_tokens = raw_input
        if uncached is None and cache_read is not None:
            uncached = max(0, input_tokens - cache_read)
    else:
        return {"status": "unavailable"}

    total = _optional_int(raw.get("total_tokens"))
    if total is None and output_tokens is not None:
        total = input_tokens + output_tokens

    usage: dict[str, Any] = {
        "status": "reported",
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "total_tokens": total,
    }
    if cache_read is not None:
        usage["cached_input_tokens"] = cache_read
    if cache_write is not None:
        usage["cache_write_input_tokens"] = cache_write
    if uncached is not None:
        usage["uncached_input_tokens"] = uncached
    if reasoning is not None:
        usage["reasoning_tokens"] = reasoning
    return usage


def estimate_model_call_cost(*, model: str | None, usage: Mapping[str, Any]) -> dict[str, Any]:
    if str(usage.get("status") or "") != "reported":
        return {"status": "unavailable"}
    model_id = (model or "").strip()
    input_tokens = _optional_int(usage.get("input_tokens"))
    output_tokens = _optional_int(usage.get("output_tokens"))
    if not model_id or input_tokens is None or output_tokens is None:
        return {"status": "unavailable"}
    cached = _optional_int(usage.get("cached_input_tokens")) or 0
    priced = usage_cost_usd(
        model_id=model_id,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cached_tokens=cached,
    )
    if not priced.get("pricing_table_matched"):
        return {
            "status": "unavailable",
            "pricing_table_matched": False,
            "rates_per_1m_usd": priced.get("rates_per_1m_usd"),
        }
    if (_optional_int(usage.get("cache_write_input_tokens")) or 0) > 0:
        # The current rate card has no cache-write bucket. Reporting the
        # read/input-only calculation would hide a known unpriced charge.
        return {
            "status": "unavailable",
            "pricing_table_matched": True,
            "rates_per_1m_usd": priced.get("rates_per_1m_usd"),
        }
    return {
        "status": "estimated",
        "usd": float(priced["total_usd"]),
        "currency": "USD",
        "pricing_table_matched": True,
        "rates_per_1m_usd": priced.get("rates_per_1m_usd"),
    }


def map_hermes_observer_to_model_call(
    payload: Mapping[str, Any],
    *,
    status: CallStatus,
    sequence: int,
    call_id: str | None = None,
) -> dict[str, Any]:
    usage_raw = payload.get("usage") if status == "ok" else None
    usage = normalize_model_call_usage(usage_raw)
    requested_model = _optional_str(payload.get("model"))
    response_model = _optional_str(payload.get("response_model"))
    cost = estimate_model_call_cost(
        model=response_model or requested_model,
        usage=usage,
    )
    error = payload.get("error") if isinstance(payload.get("error"), Mapping) else {}
    request_summary = {
        key: payload.get(key)
        for key in (
            "api_call_count",
            "message_count",
            "tool_count",
            "approx_input_tokens",
            "request_char_count",
            "max_tokens",
        )
        if payload.get(key) is not None
    }
    if payload.get("assistant_content_chars") is not None:
        request_summary["assistant_content_chars"] = payload.get("assistant_content_chars")
    if payload.get("assistant_tool_call_count") is not None:
        request_summary["assistant_tool_call_count"] = payload.get(
            "assistant_tool_call_count"
        )
    call: dict[str, Any] = {
        "call_id": call_id or new_call_id(),
        "runtime_api_request_id": _bounded_optional_str(payload.get("api_request_id")),
        "runtime_turn_id": _bounded_optional_str(payload.get("turn_id")),
        "sequence": sequence,
        "status": status,
        "provider": _optional_str(payload.get("provider")),
        "requested_model": requested_model,
        "response_model": response_model,
        "api_mode": _bounded_optional_str(payload.get("api_mode")),
        "started_at": _unix_to_iso(payload.get("started_at")),
        "completed_at": _unix_to_iso(payload.get("ended_at")),
        "duration_ms": _duration_ms_from_observer(payload),
        "request_summary": request_summary,
        "usage": usage,
        "cost": cost,
    }
    finish_reason = _optional_str(payload.get("finish_reason"))
    if finish_reason:
        call["finish_reason"] = finish_reason
    retry_count = _optional_int(payload.get("retry_count"))
    if retry_count is not None:
        call["retry_count"] = retry_count
    if payload.get("retryable") is not None:
        call["retryable"] = bool(payload.get("retryable"))
    status_code = _optional_int(payload.get("status_code"))
    if status_code is not None:
        call["status_code"] = status_code
    error_type = _optional_str(error.get("type") if error else payload.get("error_type"))
    if error_type:
        call["error_type"] = error_type
    return call


def aggregate_usage(
    model_calls: Sequence[Mapping[str, Any]],
    *,
    truncated: bool = False,
    observed_model_call_count: int | None = None,
) -> dict[str, Any]:
    call_count = len(model_calls)
    reported = [
        call
        for call in model_calls
        if isinstance(call.get("usage"), Mapping)
        and call["usage"].get("status") == "reported"
    ]
    if call_count == 0:
        usage: dict[str, Any] = {
            "available": False,
            "status": "unavailable",
            "input_tokens": None,
            "output_tokens": None,
            "total_tokens": None,
            "model_call_count": 0,
            "usage_reported_call_count": 0,
        }
        return _with_observed_model_call_count(
            usage,
            truncated=truncated,
            retained_count=0,
            observed_model_call_count=observed_model_call_count,
        )
    if not reported:
        usage = {
            "available": False,
            "status": "unavailable",
            "input_tokens": None,
            "output_tokens": None,
            "total_tokens": None,
            "model_call_count": call_count,
            "usage_reported_call_count": 0,
        }
        return _with_observed_model_call_count(
            usage,
            truncated=truncated,
            retained_count=call_count,
            observed_model_call_count=observed_model_call_count,
        )

    def _sum(field: str) -> int | None:
        # Counts cover usage-reported retained calls, not missing attempts.
        # Unknown is distinct from explicit zero; per-call subtotals remain
        # available in the call rows without masquerading as complete buckets.
        values = [call["usage"].get(field) for call in reported]
        if any(type(value) is not int or value < 0 for value in values):
            return None
        return sum(values)

    core_complete = all(
        _sum(field) is not None
        for field in ("input_tokens", "output_tokens", "total_tokens")
    )
    complete = len(reported) == call_count and not truncated and core_complete
    usage = {
        "available": True,
        "status": "reported" if complete else "partial",
        "input_tokens": _sum("input_tokens"),
        "output_tokens": _sum("output_tokens"),
        "total_tokens": _sum("total_tokens"),
        "cached_input_tokens": _sum("cached_input_tokens"),
        "cache_write_input_tokens": _sum("cache_write_input_tokens"),
        "uncached_input_tokens": _sum("uncached_input_tokens"),
        "reasoning_tokens": _sum("reasoning_tokens"),
        "model_call_count": call_count,
        "usage_reported_call_count": len(reported),
    }
    return _with_observed_model_call_count(
        usage,
        truncated=truncated,
        retained_count=call_count,
        observed_model_call_count=observed_model_call_count,
    )


def aggregate_cost(
    model_calls: Sequence[Mapping[str, Any]],
    *,
    truncated: bool = False,
) -> dict[str, Any]:
    if not model_calls:
        return {
            "status": "unavailable",
            "usd": None,
            "priced_call_count": 0,
            "unpriced_call_count": 0,
        }
    priced: list[Mapping[str, Any]] = []
    unpriced = 0
    for call in model_calls:
        cost = call.get("cost") if isinstance(call.get("cost"), Mapping) else {}
        if cost.get("status") == "estimated" and cost.get("usd") is not None:
            priced.append(cost)
        else:
            unpriced += 1
    if not priced:
        return {
            "status": "unavailable",
            "usd": None,
            "priced_call_count": 0,
            "unpriced_call_count": unpriced,
        }
    total = sum(float(item["usd"]) for item in priced)
    status: CostStatus = "estimated" if unpriced == 0 and not truncated else "partial"
    result: dict[str, Any] = {
        "status": status,
        "usd": total,
        "currency": "USD",
        "priced_call_count": len(priced),
        "unpriced_call_count": unpriced,
    }
    rates = priced[0].get("rates_per_1m_usd") if len(priced) == 1 else None
    if isinstance(rates, Mapping):
        result["rates_per_1m_usd"] = dict(rates)
    return result


def _with_observed_model_call_count(
    usage: dict[str, Any],
    *,
    truncated: bool,
    retained_count: int,
    observed_model_call_count: int | None,
) -> dict[str, Any]:
    if observed_model_call_count is None:
        return usage
    observed = max(0, int(observed_model_call_count))
    if truncated:
        observed = max(observed, retained_count)
    if observed <= retained_count:
        return usage
    usage["observed_model_call_count"] = observed
    return usage


def unambiguous_identity(model_calls: Sequence[Mapping[str, Any]]) -> tuple[str | None, str | None]:
    providers = {
        str(call.get("provider"))
        for call in model_calls
        if _optional_str(call.get("provider"))
    }
    models = {
        str(call.get("response_model") or call.get("requested_model"))
        for call in model_calls
        if _optional_str(call.get("response_model") or call.get("requested_model"))
    }
    provider = next(iter(providers)) if len(providers) == 1 else None
    model = next(iter(models)) if len(models) == 1 else None
    return provider, model


def strip_privacy_fields(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {
            str(key): strip_privacy_fields(item)
            for key, item in value.items()
            if str(key) not in _PRIVACY_KEY_DENY
        }
    if isinstance(value, list):
        return [strip_privacy_fields(item) for item in value]
    return value


def trace_json_bytes(trace: Mapping[str, Any]) -> str:
    safe = strip_privacy_fields(dict(trace))
    return json.dumps(safe, sort_keys=True, default=str, ensure_ascii=False, separators=(",", ":"))


# Keep ordinary spans with App and provider rows in the rotating json-file sink.
MAX_LOG_BYTES = 80_000
MAX_APP_STORAGE_OVERFLOW_BYTES = 16_000
_LOG_TOKEN = re.compile(r"^[A-Za-z0-9_.:/@+\-]{1,256}$")


def configure_turn_trace_logging() -> None:
    """Enable only the sanitized trace stream; stdout is retained by the service journal."""
    if not any(getattr(handler, "dmb_turn_trace", False) for handler in LOGGER.handlers):
        handler = logging.StreamHandler(sys.stdout)
        handler.dmb_turn_trace = True  # type: ignore[attr-defined]
        handler.setFormatter(logging.Formatter("%(message)s"))
        LOGGER.addHandler(handler)
    LOGGER.setLevel(logging.INFO)
    LOGGER.propagate = False


def _log_scalars(value: Mapping[str, Any], keys: Iterable[str]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key in keys:
        item = value.get(key)
        if item is None or isinstance(item, bool):
            if key in value:
                out[key] = item
        elif isinstance(item, (int, float)) and math.isfinite(item):
            out[key] = item
        elif isinstance(item, str) and _LOG_TOKEN.fullmatch(item):
            out[key] = item
    return out


_USAGE_KEYS = (
    "status", "available", "input_tokens", "output_tokens", "total_tokens",
    "cached_input_tokens", "cache_write_input_tokens", "uncached_input_tokens",
    "reasoning_tokens", "model_call_count", "usage_reported_call_count",
    "observed_model_call_count",
)
_COST_KEYS = ("status", "usd", "currency", "pricing_table_matched",
              "priced_call_count", "unpriced_call_count")
_REQUEST_SUMMARY_KEYS = (
    "api_call_count", "message_count", "tool_count", "approx_input_tokens",
    "request_char_count", "max_tokens", "assistant_content_chars", "assistant_tool_call_count",
)
_CONTEXT_KEYS = (
    "context_schema", "world_id", "campaign_id", "revision_id", "focus_kind",
    "admissibility", "history_message_count", "history_char_count", "retrieval_session_id",
    "retrieval_candidate_count", "retrieval_claim_count", "runtime_continuity_present",
    "surface_context_schema", "request_present", "surface_id", "resolution_status",
    "current_work_present", "current_work_kind", "pointer_count", "model_context_char_count",
)
_SPAN_ATTRIBUTE_KEYS = (*_CONTEXT_KEYS, "count", "reason", "is_error", "outcome",
                        "retrieval_schema", "result_count", "source_count", "error_count", "max_duration_ms",
                        "start_offset_ms", "end_offset_ms", "selected_graph_record_family")


def _log_metrics(value: Any, keys: Iterable[str]) -> dict[str, Any]:
    # Both names and values are bounded; unknown names may themselves contain prose/secrets.
    return _log_scalars(value, keys) if isinstance(value, Mapping) else {}


def _retained_span(span: Mapping[str, Any]) -> dict[str, Any]:
    row = _log_scalars(span, (
        "span_id", "parent_span_id", "kind", "name", "status",
        "started_at", "completed_at", "duration_ms",
    ))
    if row.get("parent_span_id") is None:
        row.pop("parent_span_id", None)
    attributes = _log_metrics(span.get("attributes"), _SPAN_ATTRIBUTE_KEYS)
    # Match the 0.1 ms resolution of the turn waterfall. App child intervals
    # use their own precision and are projected separately.
    for fields, keys in ((row, ("duration_ms",)),
                         (attributes, ("start_offset_ms", "end_offset_ms", "max_duration_ms"))):
        for key in keys:
            if isinstance(value := fields.get(key), float):
                fields[key] = round(value, 1)
    row["attributes"] = attributes
    return row


def _discard_latest_non_priority_work(rows: list[dict[str, Any]]) -> dict[str, Any] | None:
    for index in range(len(rows) - 1, -1, -1):
        if rows[index]["operation"] not in _PRIORITY_WORK_OPERATIONS:
            return rows.pop(index)
    return None


def _discard_latest_supplemental_work(
    rows: list[dict[str, Any]], *, incoming: str | None = None,
) -> dict[str, Any] | None:
    for tier in _SUPPLEMENTAL_WORK_TIERS:
        if incoming in tier:
            break
        for index in range(len(rows) - 1, -1, -1):
            if rows[index]["operation"] in tier:
                return rows.pop(index)
    return None


def _retained_app_operation(row: Mapping[str, Any]) -> dict[str, Any]:
    out = _log_scalars(row, _WORK_INTERVAL_KEYS) | {
        "metrics": {name: _log_scalars(value, ("count", "failures", "elapsed_ms"))
                    for name, value in row["metrics"].items() if name in STORAGE_METRIC_NAMES},
    }
    if row.get("operation") not in _APP_STORAGE_INTERVAL_OPERATIONS:
        return out
    count = row.get("storage_interval_count")
    if type(count) is not int or count < 0:
        return out
    out["storage_interval_count"] = count
    intervals = {
        name: [
            [start, end, failed] for start, end, failed in group
            if type(start) in (int, float) and type(end) in (int, float)
            and math.isfinite(start) and math.isfinite(end) and 0 <= start <= end
            and type(failed) is bool
        ]
        for name, group in row.get("storage_intervals", {}).items() if name in STORAGE_METRIC_NAMES
    }
    if intervals:
        out["storage_intervals"] = intervals
    return out


def retained_trace_payload(
    trace: Mapping[str, Any], *, app_storage_overflow: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Log-only allowlist. The HTTP trace contract is unchanged."""
    out = _log_scalars(trace, (
        "schema", "trace_id", "agent_thread_id", "turn_id", "runtime", "backend",
        "mode", "status", "started_at", "completed_at", "elapsed_ms", "provider", "model",
        "http_start_to_turn_trace_ms",
    ))
    out["correlation"] = _log_scalars(trace.get("correlation", {}), (
        "durable_turn_id", "conversation_id", "attempt",
    ))
    out["usage"] = _log_metrics(trace.get("usage"), _USAGE_KEYS)
    out["cost"] = _log_metrics(trace.get("cost"), _COST_KEYS)
    out["context_summary"] = _log_metrics(trace.get("context_summary"), _CONTEXT_KEYS)
    out["warnings"] = [w for w in trace.get("warnings", [])
                       if isinstance(w, str) and _LOG_TOKEN.fullmatch(w)][:32]
    calls = trace.get("model_calls") or []
    spans = trace.get("spans") or []
    out["model_calls"] = []
    for call in calls:
        row = _log_scalars(call, (
            "call_id", "runtime_api_request_id", "runtime_turn_id", "provider_attempt_id",
            "sequence", "status", "provider", "requested_model", "response_model", "api_mode",
            "started_at", "completed_at", "duration_ms", "finish_reason", "retry_count",
            "retryable", "status_code", "error_type",
        ))
        for key, keys in (("usage", _USAGE_KEYS), ("cost", _COST_KEYS),
                          ("request_summary", _REQUEST_SUMMARY_KEYS)):
            row[key] = _log_metrics(call.get(key), keys)
        out["model_calls"].append(row)
    out["spans"] = [_retained_span(span) for span in spans]
    out["retention"] = {"scope": "allowlisted_metadata", "complete": True, "original_model_calls": len(calls),
                        "original_spans": len(spans)}
    if attempts := trace.get("jev_transport_attempt_count", 0):
        rows = trace.get("jev_transport", ())
        out["jev_transport"] = [_log_scalars(row, _JEV_TRANSPORT_KEYS) for row in rows]
        out["retention"]["original_jev_transport_attempts"] = attempts
        if len(rows) != attempts:
            out["retention"]["complete"] = False
    if writer := trace.get("writer_timing"):
        out["writer_timing"] = _log_scalars(writer, _WRITER_TIMING_KEYS)
    if intervals := trace.get("retrieval_work_interval_count", 0):
        out["retrieval_work"] = [
            _log_scalars(row, _WORK_INTERVAL_KEYS) for row in trace.get("retrieval_work", ())
            if row.get("operation") in _RETRIEVAL_WORK_OPERATIONS
        ]
        out["retention"]["original_retrieval_work_intervals"] = intervals
        if len(out["retrieval_work"]) != intervals:
            out["retention"]["complete"] = False
    if operations := trace.get("app_storage_operation_count", 0):
        out["app_storage"] = [_retained_app_operation(row) for row in trace.get("app_storage", ())]
        out["retention"]["original_app_storage_operations"] = operations
        if len(out["app_storage"]) != operations or any(
            sum(map(len, row.get("storage_intervals", {}).values())) != row.get("storage_interval_count", 0)
            for row in out["app_storage"]
        ):
            out["retention"]["complete"] = False
    # Error fallback's empty call list does not establish absence of dispatch.
    if trace.get("status") != "ok" and not calls:
        out["usage"]["model_call_count"] = None
        out["usage"]["status"] = "unavailable"
        out["retention"]["provider_accounting"] = "unknown"
    encoded_bytes = len((LOG_EVENT + " " + trace_json_bytes(out)).encode("utf-8"))
    if encoded_bytes <= MAX_LOG_BYTES:
        return out
    if out["retention"]["complete"]:
        out["retention"]["complete"] = False
        encoded_bytes += 1  # The JSON literal false is one byte longer than true.

    # Keep the count when supplemental detail cannot fit alongside the existing timeline.
    app_storage = out.get("app_storage", ())
    for index in range(len(app_storage) - 1, -1, -1):
        row = app_storage[index]
        if (detail := row.pop("storage_intervals", None)) is not None:
            encoded_bytes -= len(',"storage_intervals":') + len(trace_json_bytes(detail).encode("utf-8"))
            if app_storage_overflow is not None:
                app_storage_overflow.append(_log_scalars(row, _WORK_INTERVAL_KEYS) | {
                    "app_storage_index": index,
                    "storage_interval_count": row["storage_interval_count"],
                    "storage_intervals": detail,
                })
            if encoded_bytes <= MAX_LOG_BYTES:
                return out

    # Supplemental detail must not displace the established timeline near the log cap.
    work = out.get("retrieval_work", [])
    while (discarded := _discard_latest_supplemental_work(work)) is not None:
        encoded_bytes -= len(trace_json_bytes(discarded).encode("utf-8")) + (1 if work else 0)
        if encoded_bytes <= MAX_LOG_BYTES:
            return out

    for key in ("spans", "retrieval_work", "model_calls", "app_storage", "jev_transport"):
        rows = out.get(key)
        while rows:
            discarded = _discard_latest_non_priority_work(rows) if key == "retrieval_work" else None
            if discarded is None:
                discarded = rows.pop()
            row_bytes = len(trace_json_bytes(discarded).encode("utf-8"))
            # Compact JSON removes one comma when other rows remain in the array.
            encoded_bytes -= row_bytes + (1 if rows else 0)
            if encoded_bytes <= MAX_LOG_BYTES:
                return out

    # Keep the existing fallback if the remaining metadata itself is too large.
    for key in ("context_summary", "usage", "cost"):
        out[key] = {}
    out["warnings"] = []
    return out


def _encode_app_storage_overflow(primary: Mapping[str, Any], rows: Sequence[dict[str, Any]]) -> str:
    """Fit a prefix of the displaced operations into one independently bounded log line."""
    payload = {
        "trace_id": primary["trace_id"],
        "correlation": primary["correlation"],
        "original_app_storage_operations": len(rows),
        "original_storage_intervals": sum(row["storage_interval_count"] for row in rows),
        "complete": False,
        "app_storage": [],
    }
    retained = payload["app_storage"]
    encoded_bytes = len((APP_STORAGE_OVERFLOW_EVENT + " " + trace_json_bytes(payload)).encode("utf-8"))
    retained_intervals = 0
    # The primary budget removes detail from latest to earliest.
    for row in reversed(rows):
        row_bytes = len(trace_json_bytes(row).encode("utf-8")) + bool(retained)
        if encoded_bytes + row_bytes > MAX_APP_STORAGE_OVERFLOW_BYTES:
            break
        retained.append(row)
        encoded_bytes += row_bytes
        retained_intervals += sum(map(len, row["storage_intervals"].values()))
    payload["complete"] = len(retained) == len(rows) and retained_intervals == payload["original_storage_intervals"]
    return trace_json_bytes(payload)


def emit_baseline_trace_log(trace: Mapping[str, Any]) -> None:
    trace_id = trace.get("trace_id")
    with trace_log_phase(trace_id, "log_encode"):
        overflow = []
        primary = retained_trace_payload(trace, app_storage_overflow=overflow)
        encoded = trace_json_bytes(primary)
        extra = _encode_app_storage_overflow(primary, overflow) if overflow and primary.get("trace_id") else None
    with trace_log_phase(trace_id, "log_emit"):
        LOGGER.info("%s %s", LOG_EVENT, encoded)
        if extra is not None:
            LOGGER.info("%s %s", APP_STORAGE_OVERFLOW_EVENT, extra)


# Evaluator-only subscriber. Context propagation limits detailed observation
# to the selected ordinary request, including its synchronous route worker.
host_work_observer = ContextVar("host_work_observer", default=None)


class AgentTurnTraceBuilder:
    """Accumulate one DungeonBuddy-owned turn trace."""

    def __init__(
        self,
        *,
        agent_thread_id: str | None,
        turn_id: str | None,
        runtime: str,
        backend: str,
        mode: str,
        trace_id: str | None = None,
        http_started_monotonic: float | None = None,
    ) -> None:
        self.trace_id = trace_id or new_trace_id()
        self.agent_thread_id = agent_thread_id
        self.turn_id = turn_id
        self.runtime = runtime
        self.backend = backend
        self.mode = mode
        self.started_at = utc_now_z()
        self._started_mono = time.monotonic()
        self._http_start_to_turn_trace_ms = (
            None if http_started_monotonic is None
            else round((self._started_mono - http_started_monotonic) * 1000, 1)
        )
        self.spans: list[dict[str, Any]] = []
        self.warnings: list[str] = []
        self.logged = False
        self.correlation: dict[str, Any] = {}
        self.context_summary: dict[str, Any] = {}
        self._open_phases: dict[str, dict[str, Any]] = {}
        self._phase_offsets: dict[str, dict[str, float]] = {}
        self._captured_accounting: dict[str, Any] | None = None
        self._host_work_spans: dict[str, dict[str, Any]] = {}
        self._host_work_lock = Lock()
        self._first_jev_dispatch_recorded = False
        self._jev_transport: dict[str, dict[str, str | float]] = {}
        self._jev_transport_attempt_count = 0
        self._writer_timing: dict[str, str | float | bool] | None = None
        self._app_storage_lock = Lock()
        self._app_storage: list[dict[str, Any]] = []
        self._app_storage_operation_count = 0
        self._retrieval_work: list[dict[str, Any]] = []
        self._retrieval_work_interval_count = 0

    @contextmanager
    def measure_app_storage(self, operation: str) -> Iterator[None]:
        """Measure one App operation without duplicating thread-local nested scopes."""
        started = time.monotonic()
        failed = False
        intervals = StorageIntervals() if operation in _APP_STORAGE_INTERVAL_OPERATIONS else None
        with observe_storage(intervals=intervals) as metrics:
            try:
                yield
            except BaseException:
                failed = True
                raise
            finally:
                if metrics is not None:
                    ended = time.monotonic()
                    with self._app_storage_lock:
                        self._app_storage_operation_count += 1
                        if len(self._app_storage) < MAX_APP_STORAGE_OPERATIONS:
                            precision = 3 if intervals is not None else 1
                            row = {
                                "operation": operation,
                                "start_offset_ms": round((started - self._started_mono) * 1000, precision),
                                "end_offset_ms": round((ended - self._started_mono) * 1000, precision),
                                "failed": failed,
                                "metrics": {name: {"count": metric.count, "failures": metric.failures,
                                                   "elapsed_ms": round(metric.elapsed_ns / 1_000_000, 1)}
                                            for name, metric in metrics.items()},
                            }
                            if intervals is not None:
                                origin = round(self._started_mono * 1_000_000_000)
                                detail = {}
                                for name, start, end, interval_failed in intervals.rows:
                                    detail.setdefault(name, []).append([
                                        round((start - origin) / 1_000_000, 3),
                                        round((end - origin) / 1_000_000, 3),
                                        interval_failed,
                                    ])
                                row.update(storage_interval_count=intervals.count, storage_intervals=detail)
                            self._app_storage.append(row)

    def observe_writer_timing(
        self, milestone: WriterTimingMilestone, *, attempt_id: str, authorization_id: str, streaming: bool,
        receive_ms: float | None = None,
    ) -> None:
        """Record the shared writer's marks under its exact admitted attempt."""
        offset = round((time.monotonic() - self._started_mono) * 1000, 1)
        if milestone == "ready" and self._writer_timing is None:
            self._writer_timing = {
                "provider_attempt_id": attempt_id,
                "authorization_event_id": authorization_id,
                "streaming": streaming,
                "ready_offset_ms": offset,
            }
        elif self._writer_timing is not None and (
            self._writer_timing["provider_attempt_id"], self._writer_timing["authorization_event_id"],
        ) == (attempt_id, authorization_id):
            key = f"{milestone}_offset_ms"
            if key in self._writer_timing:
                return
            self._writer_timing[key] = offset
            if (milestone == "first_answer_delta" and self._writer_timing["streaming"]
                    and receive_ms is not None and math.isfinite(receive_ms) and receive_ms >= 0):
                self._writer_timing["receive_to_first_delta_ms"] = round(receive_ms, 1)

    def observe_jev_transport(self, attempt_id: str, milestone: JevTransportMilestone) -> None:
        """Record in-process offsets from trace start, including unfinished attempts."""
        offset = round((time.monotonic() - self._started_mono) * 1000, 1)
        if milestone == "dispatch":
            self._jev_transport_attempt_count += 1
            if len(self._jev_transport) < MAX_JEV_TRANSPORT_ATTEMPTS:
                self._jev_transport[attempt_id] = {
                    "provider_attempt_id": attempt_id, "dispatch_offset_ms": offset,
                }
            self.mark_first_jev_dispatch()
        elif row := self._jev_transport.get(attempt_id):
            row.setdefault(f"{milestone}_offset_ms", offset)

    def mark_first_jev_dispatch(self) -> None:
        """Record the first outbound transport entry, after dispatch authorization."""
        if self._first_jev_dispatch_recorded or not self.turn_id:
            return
        self._first_jev_dispatch_recorded = True
        observer = host_work_observer.get()
        if observer is not None:
            dispatched = time.monotonic()
            observer(self.trace_id, "first_jev_transport_entry", dispatched, dispatched, False)
        LOGGER.info(
            "buddy_first_jev_dispatch turn_id=%s trace_id=%s unix_ms=%d server_elapsed_ms=%.1f",
            self.turn_id, self.trace_id, time.time_ns() // 1_000_000,
            (time.monotonic() - self._started_mono) * 1000,
        )

    @contextmanager
    def phase_before_first_jev(self, name: str) -> Iterator[None]:
        if self._first_jev_dispatch_recorded:
            yield
        else:
            with self.phase(name):
                yield

    @contextmanager
    def measure_host_work(self, name: str) -> Iterator[None]:
        """Inclusive cumulative timings, not additive critical-path spans.

        Callers supply fixed host labels, never source/request-derived names.
        One span per operation avoids a per-read flood. Observation grants no
        execution authority and failures propagate unchanged.
        """
        started_at, started = utc_now_z(), time.monotonic()
        observer = host_work_observer.get()
        failed = False
        try:
            yield
        except BaseException:
            failed = True
            raise
        finally:
            ended = time.monotonic()
            duration = max(0.0, (ended - started) * 1000)
            if observer is not None:
                observer(self.trace_id, name, started, ended, failed)
            with self._host_work_lock:
                if name in _RETRIEVAL_WORK_OPERATIONS:
                    self._record_work_interval(name, started, ended, failed=failed)
                span = self._host_work_spans.get(name)
                if span is None:
                    span = dict(span_id=new_span_id(), parent_span_id=None,
                        kind="cumulative", name=name, status="ok",
                        started_at=started_at, completed_at=started_at,
                        duration_ms=0.0,
                        attributes={"count": 0, "error_count": 0, "max_duration_ms": 0.0})
                    self._host_work_spans[name] = span
                    self.spans.append(span)
                span["duration_ms"] += duration
                span["completed_at"] = utc_now_z()
                span["attributes"]["count"] += 1
                span["attributes"]["error_count"] += int(failed)
                span["attributes"]["max_duration_ms"] = max(span["attributes"]["max_duration_ms"], duration)
                if failed:
                    span["status"] = "error"

    @contextmanager
    def measure_retrieval_interval(self, operation: str) -> Iterator[None]:
        """Keep an exact log interval without a duplicate cumulative span."""
        started = time.monotonic()
        failed = False
        try:
            yield
        except BaseException:
            failed = True
            raise
        finally:
            ended = time.monotonic()
            with self._host_work_lock:
                self._record_work_interval(operation, started, ended, failed=failed)

    def _record_work_interval(self, operation: str, start: float, end: float, *, failed: bool) -> None:
        self._retrieval_work_interval_count += 1
        if (len(self._retrieval_work) < MAX_RETRIEVAL_WORK_INTERVALS
                or _discard_latest_supplemental_work(self._retrieval_work, incoming=operation) is not None
                or (operation in _PRIORITY_WORK_OPERATIONS
                    and _discard_latest_non_priority_work(self._retrieval_work) is not None)):
            self._retrieval_work.append({
                "operation": operation,
                "start_offset_ms": round((start - self._started_mono) * 1000, 1),
                "end_offset_ms": round((end - self._started_mono) * 1000, 1),
                "failed": failed,
            })

    def observe_claim_lock_wait(self, operation: str, start: float, acquired: float) -> None:
        if operation in _CLAIM_LOCK_WAIT_OPERATIONS:
            with self._host_work_lock:
                self._record_work_interval(operation, start, acquired, failed=False)

    def elapsed_ms(self) -> int:
        return max(0, int((time.monotonic() - self._started_mono) * 1000))

    def add_warning(self, warning: str) -> None:
        text = str(warning or "").strip()
        if text and text not in self.warnings:
            self.warnings.append(text)

    def start_phase(
        self,
        name: str,
        *,
        kind: str = "phase",
        parent_span_id: str | None = None,
        attributes: Mapping[str, Any] | None = None,
    ) -> str:
        span_id = new_span_id()
        self._open_phases[span_id] = {
            "name": name,
            "kind": kind,
            "parent_span_id": parent_span_id,
            "attributes": dict(attributes or {}),
            "started_at": utc_now_z(),
            "started_mono": time.monotonic(),
        }
        return span_id

    def complete_phase(
        self,
        span_id: str,
        *,
        status: SpanStatus = "ok",
        attributes: Mapping[str, Any] | None = None,
    ) -> None:
        open_span = self._open_phases.pop(span_id, None)
        if open_span is None:
            return
        merged_attributes = dict(open_span["attributes"])
        if attributes:
            merged_attributes.update(dict(attributes))
        completed_mono = time.monotonic()
        observer = host_work_observer.get()
        if observer is not None:
            observer(self.trace_id, open_span["name"], open_span["started_mono"],
                     completed_mono, status == "error")
        self._phase_offsets[span_id] = {
            "start_offset_ms": (open_span["started_mono"] - self._started_mono) * 1000,
            "end_offset_ms": (completed_mono - self._started_mono) * 1000,
        }
        self.spans.append(
            {
                "span_id": span_id,
                "parent_span_id": open_span["parent_span_id"],
                "kind": open_span["kind"],
                "name": open_span["name"],
                "status": status,
                "started_at": open_span["started_at"],
                "completed_at": utc_now_z(),
                "duration_ms": max(
                    0, int((completed_mono - open_span["started_mono"]) * 1000)
                ),
                "attributes": merged_attributes,
            }
        )

    @contextmanager
    def phase(
        self,
        name: str,
        *,
        kind: str = "phase",
        parent_span_id: str | None = None,
        status: SpanStatus | None = None,
        attributes: Mapping[str, Any] | None = None,
    ) -> Iterator[str]:
        span_id = self.start_phase(
            name,
            kind=kind,
            parent_span_id=parent_span_id,
            attributes=attributes,
        )
        observed_status: SpanStatus = "ok"
        try:
            yield span_id
        except Exception:
            observed_status = "error"
            raise
        finally:
            self.complete_phase(span_id, status=status or observed_status)

    def add_unavailable_phase(
        self,
        name: str,
        *,
        kind: str = "phase",
        attributes: Mapping[str, Any] | None = None,
    ) -> None:
        self.spans.append(
            {
                "span_id": new_span_id(),
                "parent_span_id": None,
                "kind": kind,
                "name": name,
                "status": "unavailable",
                "started_at": utc_now_z(),
                "completed_at": utc_now_z(),
                "duration_ms": None,
                "attributes": dict(attributes or {}),
            }
        )

    def capture_accounting(
        self,
        *,
        model_calls: Sequence[Mapping[str, Any]],
        extra_warnings: Iterable[str] = (),
        observed_model_call_count: int | None = None,
    ) -> None:
        """Freeze bounded log-safe observations before delivery can fail."""
        try:
            snapshot = retained_trace_payload(
                {
                    "status": "error",
                    "model_calls": model_calls,
                    "spans": [],
                    "warnings": list(extra_warnings),
                }
            )
            warnings = snapshot["warnings"]
            if not snapshot["retention"]["complete"]:
                warnings.append(MODEL_CALLS_TRUNCATED_WARNING)
                if observed_model_call_count is None:
                    observed_model_call_count = len(model_calls)
            self._captured_accounting = {
                "model_calls": snapshot["model_calls"],
                "warnings": tuple(warnings),
                "observed_model_call_count": observed_model_call_count,
            }
        except Exception:
            # Accounting must not alter delivery, authority or provider replay.
            self.add_warning("accounting_capture_failed")

    def finalize(
        self,
        *,
        status: str,
        model_calls: Sequence[Mapping[str, Any]] | None = None,
        extra_warnings: Iterable[str] = (),
        hermes_fields: Mapping[str, Any] | None = None,
        completed_at: str | None = None,
        elapsed_ms: int | None = None,
        observed_model_call_count: int | None = None,
    ) -> dict[str, Any]:
        leftover_status: SpanStatus = "error" if status == "error" else "ok"
        for span_id in list(self._open_phases):
            self.complete_phase(span_id, status=leftover_status)
        if model_calls is None and self._captured_accounting is not None:
            model_calls = self._captured_accounting["model_calls"]
            extra_warnings = (*self._captured_accounting["warnings"], *extra_warnings)
            if observed_model_call_count is None:
                observed_model_call_count = self._captured_accounting["observed_model_call_count"]
        calls = [dict(call) for call in (model_calls or [])]
        for warning in extra_warnings:
            self.add_warning(warning)
        truncated = MODEL_CALLS_TRUNCATED_WARNING in self.warnings
        usage = aggregate_usage(
            calls,
            truncated=truncated,
            observed_model_call_count=observed_model_call_count,
        )
        cost = aggregate_cost(calls, truncated=truncated)
        provider, model = unambiguous_identity(calls)
        finished = completed_at or utc_now_z()
        measured = self.elapsed_ms() if elapsed_ms is None else max(0, int(elapsed_ms))
        trace: dict[str, Any] = {
            "schema": SCHEMA,
            "trace_id": self.trace_id,
            "agent_thread_id": self.agent_thread_id,
            "turn_id": self.turn_id,
            "runtime": self.runtime,
            "backend": self.backend,
            "mode": self.mode,
            "status": status,
            "started_at": self.started_at,
            "completed_at": finished,
            "elapsed_ms": measured,
            "usage": usage,
            "cost": cost,
            "model_calls": calls,
            "spans": list(self.spans),
            "steps": [],
            "context_summary": dict(self.context_summary),
            "artifact_refs": [],
            "warnings": list(self.warnings),
        }
        if provider:
            trace["provider"] = provider
        if model:
            trace["model"] = model
        if hermes_fields:
            for key, value in hermes_fields.items():
                if value is not None or key in {
                    "tool_events",
                    "hermes_session_id",
                    "process_isolation",
                    "conversation_context",
                }:
                    trace[key] = value
        return trace

    def bind_durable_turn(self, turn: Any) -> None:
        """Bind known validated APP identity; never query or overwrite client turn_id."""
        self.correlation = {
            "durable_turn_id": str(turn.turn_id),
            "conversation_id": str(turn.conversation_id),
            "attempt": turn.attempt,
        }

    def finalize_and_log(self, **kwargs: Any) -> dict[str, Any]:
        with trace_log_phase(self.trace_id, "finalize") if not self.logged else nullcontext():
            trace = self.finalize(**kwargs)
        if not self.logged:
            self.logged = True
            try:
                with trace_log_phase(self.trace_id, "log_snapshot"):
                    with self._app_storage_lock:
                        app_storage = tuple(self._app_storage)
                        app_storage_operation_count = self._app_storage_operation_count
                    logged_spans = [
                        dict(span, attributes={
                            **span["attributes"],
                            **self._phase_offsets.get(span["span_id"], {}),
                        })
                        for span in trace["spans"]
                    ]
                    logged_trace = dict(trace, spans=logged_spans, correlation=dict(self.correlation),
                        **({"http_start_to_turn_trace_ms": self._http_start_to_turn_trace_ms}
                           if self._http_start_to_turn_trace_ms is not None else {}),
                        jev_transport=tuple(self._jev_transport.values()),
                        jev_transport_attempt_count=self._jev_transport_attempt_count,
                        retrieval_work=self._retrieval_work,
                        retrieval_work_interval_count=self._retrieval_work_interval_count,
                        writer_timing=self._writer_timing, app_storage=app_storage,
                        app_storage_operation_count=app_storage_operation_count)
                emit_baseline_trace_log(logged_trace)
            except Exception:
                # Observability must neither change authority nor trigger a provider replay.
                pass
        return trace
