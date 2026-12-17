"""Shared bounded provider diagnostics for stored and current replies."""

from collections.abc import Mapping
from typing import Any

MAX_ID_CHARS = 256
_TERMINAL_FAILURE_ALLOWED_KEYS = frozenset(
    {
        "phase",
        "reason",
        "transition",
        "acknowledged",
        "transportExceptionClass",
        "responseStatus",
        "incompleteReason",
    }
)
_TERMINAL_FAILURE_REASONS = frozenset(
    {
        "lifecycle_ack_denied",
        "provider_transport_ambiguous",
        "provider_exception_ambiguous",
        "provider_response_incomplete",
    }
)
_PROVIDER_LIFECYCLE_TRANSITIONS = frozenset(
    {"sdk_entered", "response_received", "outcome_unknown"}
)
_SAFE_TRANSPORT_EXCEPTION_CLASSES = frozenset(
    {"RemoteProtocolError", "ReadTimeout", "ConnectError", "ConnectionError"}
)
_SAFE_PROVIDER_RESPONSE_STATUSES = frozenset({"incomplete", "failed", "other"})
_SAFE_INCOMPLETE_REASONS = frozenset(
    {"max_output_tokens", "length", "content_filter", "unspecified", "other"}
)


def _serialize_terminal_failure(value: Any) -> dict[str, Any]:
    """Rebuild bounded provider-lifecycle facts; never copy worker values through."""
    if not isinstance(value, Mapping):
        raise ValueError("terminalFailure must be a mapping")
    if set(value) - _TERMINAL_FAILURE_ALLOWED_KEYS:
        raise ValueError("terminalFailure contains unknown keys")
    if value.get("phase") != "provider_lifecycle":
        raise ValueError("terminalFailure.phase is unsupported")
    reason = value.get("reason")
    if not isinstance(reason, str) or reason not in _TERMINAL_FAILURE_REASONS:
        raise ValueError("terminalFailure.reason is unsupported")
    transition = value.get("transition")
    if (
        not isinstance(transition, str)
        or transition not in _PROVIDER_LIFECYCLE_TRANSITIONS
    ):
        raise ValueError("terminalFailure.transition is unsupported")
    acknowledged = value.get("acknowledged")
    if not isinstance(acknowledged, bool):
        raise ValueError("terminalFailure.acknowledged must be boolean")

    result: dict[str, Any] = {
        "phase": "provider_lifecycle",
        "reason": reason,
        "transition": transition,
        "acknowledged": acknowledged,
    }
    exception_class = value.get("transportExceptionClass")
    if exception_class is not None:
        if (
            not isinstance(exception_class, str)
            or exception_class not in _SAFE_TRANSPORT_EXCEPTION_CLASSES
            or reason != "provider_transport_ambiguous"
        ):
            raise ValueError("terminalFailure.transportExceptionClass is unsupported")
        result["transportExceptionClass"] = exception_class

    response_status = value.get("responseStatus")
    if response_status is not None:
        if (
            not isinstance(response_status, str)
            or response_status not in _SAFE_PROVIDER_RESPONSE_STATUSES
            or reason != "provider_response_incomplete"
        ):
            raise ValueError("terminalFailure.responseStatus is unsupported")
        result["responseStatus"] = response_status

    incomplete_reason = value.get("incompleteReason")
    if incomplete_reason is not None:
        if (
            not isinstance(incomplete_reason, str)
            or incomplete_reason not in _SAFE_INCOMPLETE_REASONS
            or reason != "provider_response_incomplete"
            or response_status != "incomplete"
        ):
            raise ValueError("terminalFailure.incompleteReason is unsupported")
        result["incompleteReason"] = incomplete_reason

    if reason == "provider_response_incomplete" and response_status is None:
        raise ValueError("terminalFailure.responseStatus is required")
    if reason != "provider_response_incomplete" and response_status is not None:
        raise ValueError(
            "terminalFailure.responseStatus is only valid for incomplete responses"
        )
    if reason != "provider_transport_ambiguous" and exception_class is not None:
        raise ValueError(
            "terminalFailure.transportExceptionClass is only valid for transport failures"
        )
    if reason == "lifecycle_ack_denied" and acknowledged:
        raise ValueError(
            "terminalFailure acknowledgement-denied reason requires a false acknowledgement"
        )
    if (
        reason
        in {
            "provider_transport_ambiguous",
            "provider_exception_ambiguous",
            "provider_response_incomplete",
        }
        and transition != "outcome_unknown"
    ):
        raise ValueError(
            "terminalFailure ambiguous outcome requires outcome_unknown transition"
        )
    return result


def sanitize_terminal_failure_diagnostic(value: Any) -> dict[str, Any] | None:
    """Project producer metadata onto the strict, safe result-contract allowlist."""
    if not isinstance(value, Mapping):
        return None
    candidate: dict[str, Any] = {
        "phase": "provider_lifecycle",
        "reason": value.get("reason"),
        "transition": value.get("transition"),
        "acknowledged": value.get("acknowledged"),
    }
    if "transport_exception_class" in value:
        candidate["transportExceptionClass"] = value.get("transport_exception_class")
    if "response_status" in value:
        candidate["responseStatus"] = value.get("response_status")
    if "incomplete_reason" in value:
        candidate["incompleteReason"] = value.get("incomplete_reason")
    return validate_terminal_failure_record(candidate)


def validate_terminal_failure_record(value: Any) -> dict[str, Any] | None:
    """Validate and rebuild a camel-case terminal failure wire record."""
    try:
        return _serialize_terminal_failure(value)
    except (TypeError, ValueError):
        return None
