"""Bounded identifiers and summaries for graph tool telemetry."""
import hashlib

import json
from typing import Any, Mapping
from graph_memory.retrieval.models import (
    RETRIEVAL_ERROR_SCHEMA,
    RETRIEVAL_SOURCE_ANCHOR_READ_SCHEMA,
)

_MAX_FOCUS_KIND_CHARS = 64
_MAX_FOCUS_SESSION_ID_CHARS = 128
_MAX_BOUNDED_ID_CHARS = 256
_MAX_BOUNDED_ID_LIST = 32
_MAX_MATCHED_IDS = 64


def _clip_str(value: Any, *, max_chars: int) -> str | None:
    if value is None:
        return None
    text = str(value)
    if len(text) > max_chars:
        return text[:max_chars]
    return text


def _bounded_focus(focus: Any) -> dict[str, Any] | None:
    if not isinstance(focus, Mapping):
        return None
    bounded: dict[str, Any] = {}
    if "kind" in focus:
        kind = _clip_str(focus.get("kind"), max_chars=_MAX_FOCUS_KIND_CHARS)
        if kind is not None:
            bounded["kind"] = kind
    if "sessionId" in focus and focus.get("sessionId") is not None:
        session_id = _clip_str(
            focus.get("sessionId"),
            max_chars=_MAX_FOCUS_SESSION_ID_CHARS,
        )
        if session_id is not None:
            bounded["sessionId"] = session_id
    return bounded or None


def _safe_ids_from_args(args: Mapping[str, Any]) -> dict[str, Any]:
    """Bounded, non-prompt identifiers for tool-event telemetry."""
    bounded: dict[str, Any] = {}
    query_text = args.get("queryText")
    if isinstance(query_text, str):
        bounded["queryTextChars"] = len(query_text)
        bounded["queryTextSha25616"] = hashlib.sha256(
            query_text.encode("utf-8", errors="replace")
        ).hexdigest()[:16]
    for key in ("nodeId", "anchorId"):
        if key in args and args[key] is not None:
            clipped = _clip_str(args[key], max_chars=_MAX_BOUNDED_ID_CHARS)
            if clipped is not None:
                bounded[key] = clipped
    anchor_ids = args.get("anchorIds", args.get("anchor_ids"))
    if isinstance(anchor_ids, list):
        from apps.live_control_server.services.agent_source_read_telemetry import (
            summarize_requested_anchor_ids,
        )

        bounded.update(summarize_requested_anchor_ids(anchor_ids))
    seed_ids = args.get("seedNodeIds")
    if isinstance(seed_ids, list):
        bounded["seedNodeIds"] = [
            clipped
            for item in seed_ids[:_MAX_BOUNDED_ID_LIST]
            if (clipped := _clip_str(item, max_chars=_MAX_BOUNDED_ID_CHARS)) is not None
        ]
        if len(seed_ids) > _MAX_BOUNDED_ID_LIST:
            bounded["seedNodeIdsTruncated"] = True
    for key in ("maxDepth", "maxChars"):
        if key in args and isinstance(args[key], (int, float)):
            bounded[key] = args[key]
    target = args.get("target")
    if isinstance(target, Mapping):
        bounded["target"] = {
            "kind": _clip_str(target.get("kind"), max_chars=_MAX_FOCUS_KIND_CHARS),
            "id": _clip_str(target.get("id"), max_chars=_MAX_BOUNDED_ID_CHARS),
        }
    return bounded


def _cap_id_list(values: list[str]) -> list[str]:
    if len(values) <= _MAX_MATCHED_IDS:
        return values
    return values[:_MAX_MATCHED_IDS]


def _summarize_tool_result(raw: Any) -> dict[str, Any]:
    summary: dict[str, Any] = {
        "retrieval_schema": None,
        "outcome": None,
        "matched_node_ids": [],
        "relationship_ids": [],
        "source_anchor_ids": [],
        "diagnostic_codes": [],
        "is_error": False,
        "source_read_metadata": {},
    }
    if not isinstance(raw, str):
        return summary
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        return summary
    if not isinstance(parsed, dict):
        return summary
    summary["retrieval_schema"] = parsed.get("schema")
    summary["outcome"] = parsed.get("outcome")
    matched = parsed.get("matchedNodeIds") or []
    if isinstance(matched, list):
        summary["matched_node_ids"] = _cap_id_list([str(x) for x in matched])
    relationships = parsed.get("relationships") or []
    if isinstance(relationships, list):
        ids: list[str] = []
        for rel in relationships:
            if not isinstance(rel, Mapping):
                continue
            edge_id = rel.get("edgeId")
            if edge_id is None:
                edge_id = rel.get("id")
            if edge_id is not None:
                ids.append(str(edge_id))
        summary["relationship_ids"] = _cap_id_list(ids)
    if parsed.get("anchorId"):
        summary["source_anchor_ids"] = [str(parsed["anchorId"])]
    else:
        anchors = parsed.get("sourceAnchors") or []
        if isinstance(anchors, list):
            summary["source_anchor_ids"] = _cap_id_list(
                [
                    str(a.get("anchorId") or a.get("id"))
                    for a in anchors
                    if isinstance(a, Mapping) and (a.get("anchorId") or a.get("id"))
                ]
            )
    from apps.live_control_server.services.agent_source_read_telemetry import (
        summarize_source_reads,
    )

    metadata, batch_anchors = summarize_source_reads(parsed)
    summary["source_read_metadata"] = metadata
    if batch_anchors:
        summary["source_anchor_ids"] = _cap_id_list(batch_anchors)
    diagnostics = parsed.get("diagnostics") or []
    if isinstance(diagnostics, list):
        summary["diagnostic_codes"] = [
            str(d.get("code"))
            for d in diagnostics
            if isinstance(d, Mapping) and d.get("code")
        ][:_MAX_MATCHED_IDS]
    if parsed.get("code") and not summary["outcome"]:
        summary["diagnostic_codes"] = list(
            dict.fromkeys([*summary["diagnostic_codes"], str(parsed["code"])])
        )
    schema = summary["retrieval_schema"]
    summary["is_error"] = bool(
        schema == RETRIEVAL_ERROR_SCHEMA
        or (
            parsed.get("code")
            and schema != RETRIEVAL_SOURCE_ANCHOR_READ_SCHEMA
            and summary["outcome"] is None
        )
    )
    return summary
