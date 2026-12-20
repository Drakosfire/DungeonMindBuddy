from __future__ import annotations

import uuid
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from apps.live_control_server.config import repo_root, session_dir
from apps.live_control_server.services.citation_freshness import build_evidence_snapshots
from apps.live_control_server.session_store import (
    append_events_and_jobs,
    load_session_packet,
    refresh_current_state,
)
from live_play.classify_live_turn import classify_live_turn
from live_play.live_query_context import run_context_lookup_turn
from live_play.live_turn import LiveTurnResult, handle_live_turn

def _utc_now_z() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _new_event_id() -> str:
    return f"evt-live-{uuid.uuid4().hex[:12]}"


def _new_agent_thread_id() -> str:
    return f"agent-thread-{uuid.uuid4().hex[:12]}"


def _new_turn_id() -> str:
    return f"agent-turn-{uuid.uuid4().hex[:12]}"


def _with_conversation_fields(
    response: dict[str, Any],
    *,
    agent_thread_id: str | None,
    turn_id: str | None,
) -> dict[str, Any]:
    response["agent_thread_id"] = agent_thread_id
    response["turn_id"] = turn_id
    return response


def build_retrieval_freshness_decision(*, context_packet: dict[str, Any] | None) -> dict[str, Any]:
    """Live session lookups are stateless. Only admitted evidence counts."""
    packet = context_packet or {}
    admitted = len(packet.get("admitted_evidence") or [])
    return {
        "schema": "dmb_retrieval_freshness_decision_v1",
        "decision": "fresh_retrieval" if admitted else "insufficient_grounding",
        "used_fresh_retrieval": bool(admitted),
        "used_thread_context": False,
        "admitted_evidence_count": admitted,
        "rejected_evidence_count": len(packet.get("rejected_evidence") or []),
        "prior_turn_count": 0,
        "reason": "Fresh corpus evidence was admitted." if admitted else "No corpus evidence was admitted.",
        "warnings": [] if admitted else ["No admitted corpus evidence was available for this turn."],
    }


def _should_route_context_lookup(text: str, event_type: str) -> bool:
    if event_type == "context_question":
        return True
    lowered = text.lower()
    if "?" not in lowered:
        return False
    return any(
        token in lowered
        for token in (
            "what ",
            "how ",
            "which ",
            "session ",
            "outcome",
            "prep",
            "context",
            "evidence",
            "ground",
            "canon",
        )
    )


def process_live_query(
    text: str,
    *,
    base: Path | None = None,
    root: Path | None = None,
    request_manifest_path: str | None = None,
    agent_thread_id: str | None = None,
) -> dict[str, Any]:
    session_base = base or session_dir()
    resolved_agent_thread_id = agent_thread_id or _new_agent_thread_id()
    resolved_turn_id = _new_turn_id()
    repo = root or repo_root()
    packet = load_session_packet(session_base)
    classification = classify_live_turn(text)
    if _should_route_context_lookup(text, classification.event_type):
        context_result = run_context_lookup_turn(
            question=text,
            classification=classification,
            packet=packet,
            root=repo,
            session=int(packet["session"]),
            request_manifest_path=request_manifest_path,
        )
        response = dict(context_result.response)
        response["retrieval_freshness"] = build_retrieval_freshness_decision(
            context_packet=response.get("context_packet") if isinstance(response.get("context_packet"), dict) else None,
        )
        response = _with_evidence_snapshots(response)
        response = _with_conversation_fields(
            response,
            agent_thread_id=resolved_agent_thread_id,
            turn_id=resolved_turn_id,
        )
        return response

    result: LiveTurnResult = handle_live_turn(
        packet,
        text,
        root=repo,
        created_at=_utc_now_z(),
        event_id_factory=_new_event_id,
    )

    append_events_and_jobs(session_base, result.events_to_write, result.jobs_to_queue)
    refresh_current_state(session_base)

    response = {
        "schema": "dmb_live_query_response_v1",
        "query_id": f"live-query-{uuid.uuid4().hex[:12]}",
        "session": int(packet["session"]),
        "mode": "live_turn",
        "status": "ok",
        "answer": result.answer,
        "classification": asdict(result.classification),
        "events_written": [event["id"] for event in result.events_to_write],
        "jobs_queued": [job["id"] for job in result.jobs_to_queue],
        "next_suggestions": result.next_suggestions,
        "diagnostics": result.diagnostics,
        "provenance": result.provenance,
        "citations": [],
        "context_packet": None,
        "warnings": [],
        "mutations": [],
    }
    response = _with_conversation_fields(
        response,
        agent_thread_id=resolved_agent_thread_id,
        turn_id=resolved_turn_id,
    )
    return response


def _with_evidence_snapshots(response: dict[str, Any]) -> dict[str, Any]:
    citations = response.get("citations") if isinstance(response.get("citations"), list) else []
    response["evidence_snapshots"] = build_evidence_snapshots(repo_root(), citations)
    return response
