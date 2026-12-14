"""Read frozen citation targets for historical Adventure actions."""

from __future__ import annotations

from typing import Any

from application_state.agent_conversation.types import PlanWorldGraphExecutionV3
from application_state.plan_action_dialogue.types import PlanActionRecord


def _source_open_targets(action: PlanActionRecord) -> list[dict[str, Any]]:
    """Project openable cited anchors from this action's own frozen source scope."""
    consultation = action.consultation
    if consultation is None or consultation.execution is None:
        return []
    result = consultation.result
    if result is None or result.kind == "context_unavailable" or result.citation_map is None:
        return []
    receipt = consultation.receipt
    authority = receipt.graph_authority
    execution = consultation.execution
    scope = execution.policy.source_read_scope
    if authority is None or scope.world_id != authority.managed_world_id or scope.graph_revision != authority.graph_revision:
        return []
    pins_by_evidence: dict[str, list[Any]] = {}
    effective_pins = (
        execution.effective_source_pins().values()
        if isinstance(execution, PlanWorldGraphExecutionV3)
        else scope.admitted_anchors
    )
    for pin in effective_pins:
        pins_by_evidence.setdefault(pin.evidence_ref_id, []).append(pin)
    auth = next((
        event for event in execution.events
        if getattr(event, "kind", None) in {
            "provider_attempt_authorized_v2", "provider_attempt_authorized_v3"
        }
        and event.provider_attempt_id == result.producing_provider_attempt_id
    ), None)
    included_ids = set(auth.included_source_read_event_ids) if auth else set()
    reads = {
        read.source_read_id: read
        for event in execution.events
        if getattr(event, "kind", None) == "validated_source_read_v2"
        and event.event_id in included_ids
        for read in event.receipts
    }
    targets: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str]] = set()
    for citation in result.citation_map.entries:
        for evidence_id in citation.evidence_ref_ids:
            for pin in pins_by_evidence.get(evidence_id, []):
                key = (citation.claim_id, evidence_id, pin.anchor_id)
                if key in seen or len(targets) >= 64:
                    continue
                seen.add(key)
                matching = [
                    reads[read_id] for read_id in citation.source_read_ids
                    if read_id in reads
                    and reads[read_id].anchor_id == pin.anchor_id
                    and reads[read_id].evidence_ref_id == pin.evidence_ref_id
                    and reads[read_id].source_artifact_id == pin.source_artifact_id
                    and reads[read_id].source_revision_id == pin.source_revision_id
                    and reads[read_id].outcome in {"enough", "partial", "truncated"}
                ]
                read = matching[0] if len(matching) == 1 else None
                targets.append({
                    "schema": "dmb_agent_evidence_anchor_open_target_v1",
                    "kind": "evidence_anchor",
                    "claim_id": citation.claim_id,
                    "anchor_id": pin.anchor_id,
                    "evidence_ref_id": evidence_id,
                    "source_artifact_id": pin.source_artifact_id,
                    "source_name": None,
                    "source_revision_id": pin.source_revision_id,
                    "managed_world_id": authority.managed_world_id,
                    "native_world_id": authority.native_world_id,
                    "binding_version": authority.binding_version,
                    "graph_revision": authority.graph_revision,
                    "source_read_id": None if read is None else read.source_read_id,
                    "read_outcome": None if read is None else read.outcome,
                })
    return targets


def project_plan_action_source_targets(action: Any) -> list[dict[str, Any]]:
    """Public action-history projection; no source body or provider output is returned."""
    return _source_open_targets(action)
