"""Prepare authored graph overlay writes from staged local proposals."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from apps.live_control_server.models.graph_authoring_overlay import (
    AuthoredGraphAssertion,
    AuthoredGraphLinkExistingAssertion,
    AuthoredGraphMergeObjectsAssertion,
    AuthoredGraphObjectAssertion,
    AuthoredGraphObjectRef,
    AuthoredGraphRelationshipAssertion,
    GraphAuthoringProvenance,
    GraphAuthoringSourceAnchor,
    GraphObjectCandidateScope,
    GraphScope,
    GraphVisibility,
    GraphVisibilityPolicy,
    UnsafeCampaignIdError,
    UnsafeCampaignRelError,
    build_source_anchor_from_payload,
    default_graph_authoring_provenance,
    validate_campaign_id,
)
from apps.live_control_server.services.graph_authoring_ids import (
    authored_object_node_id,
)

from apps.live_control_server.services.graph_document_source import GraphDocumentSource

STABLE_ASSERTION_TIMESTAMP = "1970-01-01T00:00:00Z"

GRAPH_REVIEW_PREPARE_BINDING_SCHEMA = "dmb_graph_review_prepare_binding_v1"
GRAPH_REVIEW_PREPARE_BINDING_KEY_ENV = "DMB_GRAPH_REVIEW_PREPARE_BINDING_KEY"
EXPRESSIBLE_KINDS = frozenset({"object", "link_existing", "relationship"})

PREPARE_TTL = timedelta(hours=1)

NO_MUTATION_GUARANTEES_COMMIT_SHARED = [
    "Source markdown was not mutated.",
    "Extracted live run artifacts were not mutated.",
    "Candidate graph gold was not mutated.",
]

NO_MUTATION_GUARANTEES_COMMIT = [
    "Committed authored graph memory.",
    "Wrote authored graph overlay.",
    "Appended authoring event log.",
    *NO_MUTATION_GUARANTEES_COMMIT_SHARED,
]


def commit_no_mutation_guarantees(
    *,
    overlay_written: bool,
    event_log_written: bool,
    union_store_materialized: bool = False,
) -> list[str]:
    guarantees: list[str] = []
    if overlay_written and event_log_written:
        guarantees.append("Committed authored graph memory.")
    elif overlay_written:
        guarantees.append("Partial commit: authored graph overlay was written.")
    if overlay_written:
        guarantees.append("Wrote authored graph overlay.")
    if event_log_written:
        guarantees.append("Appended authoring event log.")
    elif overlay_written:
        guarantees.append("Authoring event log was not appended.")
    if union_store_materialized:
        guarantees.append("Updated preview union graph store for committed identity merges.")
    guarantees.extend(NO_MUTATION_GUARANTEES_COMMIT_SHARED)
    return guarantees


def validate_authoring_campaign_scope(
    campaign_id: str,
    campaign_rel: str | None,
) -> None:
    try:
        validate_campaign_id(campaign_id)
    except UnsafeCampaignIdError as exc:
        raise GraphObjectAuthoringError(str(exc), code="unsafe_campaign_id") from exc

    if campaign_rel is not None:
        from apps.live_control_server.models.graph_authoring_overlay import validate_campaign_rel

        try:
            validate_campaign_rel(campaign_rel)
        except UnsafeCampaignRelError as exc:
            raise GraphObjectAuthoringError(str(exc), code="unsafe_campaign_rel") from exc


class GraphObjectAuthoringError(ValueError):
    status_code = 422

    def __init__(self, message: str, *, code: str = "invalid_request", status_code: int = 422) -> None:
        super().__init__(message)
        self.code = code
        self.status_code = status_code


class GraphAuthoringDiagnostic(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str
    message: str
    local_proposal_id: str | None = None
    severity: Literal["error", "warning", "info"] = "error"


class GraphObjectAuthoringNewObjectPayload(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    label: str
    kind: str | None = None
    role: str | None = None
    aliases: list[str] = Field(default_factory=list)
    summary: str | None = None


class GraphObjectAuthoringObjectRefPayload(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    ref_kind: Literal["existing_graph_node", "local_proposal", "manual_ref"] = Field(
        alias="refKind",
    )
    node_id: str | None = Field(default=None, alias="nodeId")
    local_proposal_id: str | None = Field(default=None, alias="localProposalId")
    label: str
    kind: str | None = None
    role: str | None = None
    graph_scope: str | None = Field(default=None, alias="graphScope")
    source_label: str | None = Field(default=None, alias="sourceLabel")
    source_graph_id: str | None = Field(default=None, alias="sourceGraphId")
    source_path: str | None = Field(default=None, alias="sourcePath")
    visibility: str | None = None


class GraphObjectAuthoringVisibilityPayload(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    visibility: GraphVisibility
    reveal_state: Literal["unrevealed", "partial", "revealed"] = Field(
        default="unrevealed",
        alias="revealState",
    )
    visibility_note: str | None = Field(default=None, alias="visibilityNote")


class GraphObjectAuthoringProvenancePayload(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    origin: Literal["human_authored"] = "human_authored"
    authoring_surface: Literal["memory_ingest_graph_authoring"] = Field(
        default="memory_ingest_graph_authoring",
        alias="authoringSurface",
    )
    source_graph_id: str | None = Field(default=None, alias="sourceGraphId")
    source_artifact_path: str | None = Field(default=None, alias="sourceArtifactPath")
    operator_note: str | None = Field(default=None, alias="operatorNote")


class GraphObjectAuthoringProposalPayload(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    local_proposal_id: str = Field(alias="localProposalId")
    proposal_kind: Literal["object", "link_existing", "relationship", "merge_objects"] = Field(
        alias="proposalKind",
    )
    status: Literal["staged_local"] = "staged_local"
    selection: dict[str, Any] | None = None
    object_ref: dict[str, Any] | None = Field(default=None, alias="objectRef")
    selected_text: str | None = Field(default=None, alias="selectedText")
    normalized_selected_text: str | None = Field(default=None, alias="normalizedSelectedText")
    existing_object_ref: dict[str, Any] | None = Field(default=None, alias="existingObjectRef")
    operation: str | None = None
    alias_text: str | None = Field(default=None, alias="aliasText")
    source_object_ref: dict[str, Any] | None = Field(default=None, alias="sourceObjectRef")
    target_object_ref: dict[str, Any] | None = Field(default=None, alias="targetObjectRef")
    relationship_type: str | None = Field(default=None, alias="relationshipType")
    relationship_label: str | None = Field(default=None, alias="relationshipLabel")
    direction: Literal["directed", "undirected"] | None = None
    summary: str | None = None
    survivor_object_ref: dict[str, Any] | None = Field(default=None, alias="survivorObjectRef")
    merged_object_refs: list[dict[str, Any]] | None = Field(
        default=None,
        alias="mergedObjectRefs",
    )
    merge_reason: str | None = Field(default=None, alias="mergeReason")
    matched_features: list[str] = Field(default_factory=list, alias="matchedFeatures")
    alias_policy: Literal["preserve_all_aliases", "manual"] | None = Field(
        default=None,
        alias="aliasPolicy",
    )
    relationship_policy: Literal[
        "preserve_all_relationships",
        "manual_review_required",
    ] | None = Field(default=None, alias="relationshipPolicy")
    evidence_policy: Literal["preserve_all_evidence"] | None = Field(
        default=None,
        alias="evidencePolicy",
    )
    visibility: GraphObjectAuthoringVisibilityPayload
    graph_scopes: list[GraphScope] = Field(default_factory=lambda: ["recap_graph", "campaign_memory_graph"], alias="graphScopes")
    provenance_preview: GraphObjectAuthoringProvenancePayload = Field(alias="provenancePreview")


class GraphObjectAuthoringPrepareRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    campaign_id: str = Field(alias="campaignId")
    campaign_rel: str | None = Field(default=None, alias="campaignRel")
    session_id: str | None = Field(default=None, alias="sessionId")
    world_id: str | None = Field(default=None, alias="worldId")
    source_run_id: str | None = Field(default=None, alias="sourceRunId")
    document_source: GraphDocumentSource | None = Field(default=None, alias="documentSource")
    recap_artifact_id: str | None = Field(default=None, alias="recapArtifactId")
    source_graph_id: str | None = Field(default=None, alias="sourceGraphId")
    source_projection_id: str | None = Field(default=None, alias="sourceProjectionId")
    proposals: list[GraphObjectAuthoringProposalPayload]
    operator_note: str | None = Field(default=None, alias="operatorNote")


class GraphObjectAuthoringCommitRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    campaign_id: str = Field(alias="campaignId")
    campaign_rel: str | None = Field(default=None, alias="campaignRel")
    session_id: str | None = Field(default=None, alias="sessionId")
    world_id: str | None = Field(default=None, alias="worldId")
    source_run_id: str | None = Field(default=None, alias="sourceRunId")
    document_source: GraphDocumentSource | None = Field(default=None, alias="documentSource")
    recap_artifact_id: str | None = Field(default=None, alias="recapArtifactId")
    source_graph_id: str | None = Field(default=None, alias="sourceGraphId")
    source_projection_id: str | None = Field(default=None, alias="sourceProjectionId")
    proposals: list[GraphObjectAuthoringProposalPayload]
    confirm_token: str = Field(alias="confirmToken")
    current_overlay_token: str | None = Field(default=None, alias="currentOverlayToken")
    operator_note: str | None = Field(default=None, alias="operatorNote")
    preview_union_store_path: str | None = Field(default=None, alias="previewUnionStorePath")
    merge_into_union: bool | None = Field(default=None, alias="mergeIntoUnion")


def authoring_prepare_request_from_write(
    request: GraphObjectAuthoringPrepareRequest | GraphObjectAuthoringCommitRequest,
) -> GraphObjectAuthoringPrepareRequest:
    if isinstance(request, GraphObjectAuthoringPrepareRequest):
        return request
    return GraphObjectAuthoringPrepareRequest(
        campaign_id=request.campaign_id,
        campaign_rel=request.campaign_rel,
        session_id=request.session_id,
        world_id=request.world_id,
        source_run_id=request.source_run_id,
        document_source=request.document_source,
        recap_artifact_id=request.recap_artifact_id,
        source_graph_id=request.source_graph_id,
        source_projection_id=request.source_projection_id,
        proposals=request.proposals,
        operator_note=request.operator_note,
    )


class AuthoredGraphAssertionPreview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    assertion_id: str
    assertion_kind: Literal["object", "link_existing", "relationship", "merge_objects"]
    operation: str
    local_proposal_id: str
    summary: str


class GraphAuthoringOverlaySummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    existing_assertion_count: int
    proposed_assertion_count: int
    total_assertion_count: int
    object_count: int
    link_existing_count: int
    relationship_count: int
    merge_objects_count: int


class GraphObjectAuthoringPrepareResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    prepared: bool = True
    campaign_id: str
    overlay_path: str | None = None
    event_log_path: str | None = None
    current_overlay_token: str | None = None
    proposed_assertions_digest: str
    confirm_token: str
    assertion_count: int
    event_count: int
    assertions_preview: list[AuthoredGraphAssertionPreview]
    overlay_summary: GraphAuthoringOverlaySummary
    diagnostics: list[GraphAuthoringDiagnostic]
    no_mutation_guarantees: list[str]
    world_id: str | None = None
    expected_parent_revision_id: str | None = None
    source_artifact_id: str | None = None
    source_revision_id: str | None = None
    authority_operation_id: str | None = None
    contribution_digest: str | None = None
    expressibility: Literal["EXPRESSIBLE", "INEXPRESSIBLE"] = "EXPRESSIBLE"
    expires_at: str | None = None
    actor: str | None = None


UnionStoreMaterializationReason = Literal[
    "no_preview_union_store_selected",
    "no_actionable_merge_assertions",
    "materialized",
    "materialization_failed",
    "event_log_failed",
]


class GraphObjectAuthoringUnionStoreMaterializationSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    attempted: bool
    applied: bool
    reason: UnionStoreMaterializationReason
    union_store_path: str | None = None
    backup_path: str | None = None
    applied_assertion_ids: list[str] = Field(default_factory=list)
    redirects_added: int = 0
    edges_rewired: int = 0
    survivor_nodes_updated: int = 0
    diagnostics: list[GraphAuthoringDiagnostic] = Field(default_factory=list)


class GraphObjectAuthoringCommitResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    committed: bool
    campaign_id: str
    overlay_path: str | None = None
    event_log_path: str | None = None
    backup_path: str | None = None
    assertion_count: int = 0
    event_count: int = 0
    new_overlay_token: str | None = None
    diagnostics: list[GraphAuthoringDiagnostic] = Field(default_factory=list)
    no_mutation_guarantees: list[str] = Field(default_factory=list)
    union_store_materialization: GraphObjectAuthoringUnionStoreMaterializationSummary | None = None
    created_node_ids: dict[str, str] = Field(default_factory=dict)
    committed_proposal_ids: list[str] = Field(default_factory=list)
    world_id: str | None = None
    parent_revision_id: str | None = None
    published_revision_id: str | None = None
    operation_id: str | None = None
    result: str | None = None
    idempotency_status: str | None = None
    audit_status: Literal["recorded", "degraded", "skipped"] | None = None


def stable_json_digest(payload: object) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def contribution_binding_digest(contribution: Any) -> str:
    payload = contribution.model_dump(mode="json")
    payload.pop("produced_at", None)
    return stable_json_digest(payload)


def _diag(
    code: str,
    message: str,
    *,
    local_proposal_id: str | None = None,
    severity: Literal["error", "warning", "info"] = "error",
) -> GraphAuthoringDiagnostic:
    return GraphAuthoringDiagnostic(
        code=code,
        message=message,
        local_proposal_id=local_proposal_id,
        severity=severity,
    )


def _blocking_assertion_diagnostics(
    diagnostics: list[GraphAuthoringDiagnostic],
) -> list[GraphAuthoringDiagnostic]:
    return [item for item in diagnostics if item.severity == "error"]


def _non_blocking_assertion_diagnostics(
    diagnostics: list[GraphAuthoringDiagnostic],
) -> list[GraphAuthoringDiagnostic]:
    return [item for item in diagnostics if item.severity != "error"]


def _validate_merge_object_ref(
    payload: dict[str, Any],
    *,
    local_proposal_id: str,
    context: str,
) -> AuthoredGraphObjectRef:
    parsed = GraphObjectAuthoringObjectRefPayload.model_validate(payload)
    if parsed.ref_kind == "manual_ref":
        raise GraphObjectAuthoringError(
            f"{context}: manual_ref is not supported for merge MVP",
            code="unsupported_merge_ref",
        )
    if parsed.ref_kind not in ("existing_graph_node", "local_proposal"):
        raise GraphObjectAuthoringError(
            f"{context}: ref kind {parsed.ref_kind!r} is not supported for merge MVP",
            code="unsupported_merge_ref",
        )
    if parsed.ref_kind == "existing_graph_node" and not (parsed.node_id or "").strip():
        raise GraphObjectAuthoringError(
            f"{context}: existing_graph_node ref requires nodeId",
            code="invalid_merge_ref",
        )
    if parsed.ref_kind == "local_proposal" and not (parsed.local_proposal_id or "").strip():
        raise GraphObjectAuthoringError(
            f"{context}: local_proposal ref requires localProposalId",
            code="invalid_merge_ref",
        )
    if not parsed.label.strip():
        raise GraphObjectAuthoringError(
            f"{context}: object ref label must be non-blank",
            code="invalid_merge_ref",
        )
    return _build_object_ref(payload)


_CANDIDATE_GRAPH_SCOPE_VALUES: frozenset[str] = frozenset(
    {
        "current_recap_projection",
        "authored_overlay",
        "campaign_memory",
        "worldbuilding",
        "party_pc",
        "gm_private",
    }
)

_CANDIDATE_GRAPH_SCOPE_ALIASES: dict[str, GraphObjectCandidateScope] = {
    "recap": "current_recap_projection",
    "live_projection": "current_recap_projection",
    "gold_fixture": "current_recap_projection",
}


def _normalize_candidate_graph_scope(
    value: str | None,
) -> GraphObjectCandidateScope | None:
    if value is None:
        return None
    trimmed = value.strip()
    if not trimmed:
        return None
    if trimmed in _CANDIDATE_GRAPH_SCOPE_VALUES:
        return trimmed  # type: ignore[return-value]
    return _CANDIDATE_GRAPH_SCOPE_ALIASES.get(trimmed)


def _build_object_ref(payload: dict[str, Any]) -> AuthoredGraphObjectRef:
    parsed = GraphObjectAuthoringObjectRefPayload.model_validate(payload)
    return AuthoredGraphObjectRef(
        ref_kind=parsed.ref_kind,
        node_id=parsed.node_id,
        local_proposal_id=parsed.local_proposal_id,
        label=parsed.label,
        kind=parsed.kind,
        role=parsed.role,
        candidate_graph_scope=_normalize_candidate_graph_scope(parsed.graph_scope),
        source_label=parsed.source_label,
        source_graph_id=parsed.source_graph_id,
        source_path=parsed.source_path,
        source_visibility=parsed.visibility,
    )


def _merge_kind_conflict_warning(
    survivor: AuthoredGraphObjectRef,
    merged_refs: list[AuthoredGraphObjectRef],
    *,
    local_proposal_id: str,
) -> GraphAuthoringDiagnostic | None:
    survivor_kind = (survivor.kind or "").strip().lower()
    if not survivor_kind or survivor_kind == "unknown":
        return None
    for ref in merged_refs:
        merged_kind = (ref.kind or "").strip().lower()
        if merged_kind and merged_kind != "unknown" and merged_kind != survivor_kind:
            return _diag(
                "merge_kind_role_conflict",
                (
                    f"Kind mismatch: survivor {survivor.label!r} ({survivor.kind}) vs "
                    f"merged-away {ref.label!r} ({ref.kind}). Review before commit."
                ),
                local_proposal_id=local_proposal_id,
                severity="warning",
            )
    return None


def _build_visibility(payload: GraphObjectAuthoringVisibilityPayload) -> GraphVisibilityPolicy:
    return GraphVisibilityPolicy(
        visibility=payload.visibility,
        reveal_state=payload.reveal_state,
        visibility_note=payload.visibility_note,
    )


def _build_provenance(
    *,
    request_source_run_id: str | None,
    request_source_graph_id: str | None,
    request_source_projection_id: str | None,
    request_operator_note: str | None,
    preview: GraphObjectAuthoringProvenancePayload,
) -> GraphAuthoringProvenance:
    return default_graph_authoring_provenance(
        created_at=STABLE_ASSERTION_TIMESTAMP,
        operator_note=request_operator_note or preview.operator_note,
        source_graph_id=request_source_graph_id or preview.source_graph_id,
    ).model_copy(
        update={
            "updated_at": STABLE_ASSERTION_TIMESTAMP,
            "source_run_id": request_source_run_id,
            "source_projection_id": request_source_projection_id,
        }
    )


def _assertion_id(
    campaign_id: str,
    proposal: GraphObjectAuthoringProposalPayload,
    *,
    normalized_payload: dict[str, Any],
) -> str:
    digest = stable_json_digest(
        {
            "campaign_id": campaign_id,
            "proposal_kind": proposal.proposal_kind,
            "local_proposal_id": proposal.local_proposal_id,
            "payload": normalized_payload,
        }
    )
    return f"assert-{digest[:16]}"


def _normalized_proposal_payload(proposal: GraphObjectAuthoringProposalPayload) -> dict[str, Any]:
    return proposal.model_dump(mode="json", by_alias=False)


def _optional_source_anchor(selection: dict[str, Any] | None) -> GraphAuthoringSourceAnchor | None:
    if not selection:
        return None
    selected_text = str(
        selection.get("selected_text")
        or selection.get("selectedText")
        or selection.get("normalized_selected_text")
        or selection.get("normalizedSelectedText")
        or ""
    ).strip()
    if not selected_text:
        # Graph-node and manually authored relationship selections can carry
        # campaign/source identity without a highlighted text span. They are
        # valid proposals, but there is no source anchor to materialize.
        return None
    return build_source_anchor_from_payload(selection)


def build_assertions_from_proposals(
    request: GraphObjectAuthoringPrepareRequest | GraphObjectAuthoringCommitRequest,
) -> tuple[list[AuthoredGraphAssertion], list[GraphAuthoringDiagnostic]]:
    campaign_id = validate_campaign_id(request.campaign_id)
    assertions: list[AuthoredGraphAssertion] = []
    diagnostics: list[GraphAuthoringDiagnostic] = []

    source_run_id = getattr(request, "source_run_id", None)
    source_graph_id = getattr(request, "source_graph_id", None)
    source_projection_id = getattr(request, "source_projection_id", None)

    for proposal in request.proposals:
        normalized_payload = _normalized_proposal_payload(proposal)
        assertion_id = _assertion_id(campaign_id, proposal, normalized_payload=normalized_payload)
        provenance = _build_provenance(
            request_source_run_id=source_run_id,
            request_source_graph_id=source_graph_id,
            request_source_projection_id=source_projection_id,
            request_operator_note=request.operator_note,
            preview=proposal.provenance_preview,
        )
        visibility = _build_visibility(proposal.visibility)
        base_kwargs = {
            "assertion_id": assertion_id,
            "campaign_id": campaign_id,
            "session_id": request.session_id,
            "source_anchor": _optional_source_anchor(proposal.selection),
            "provenance": provenance,
            "visibility": visibility,
            "graph_scope": proposal.graph_scopes,
        }

        try:
            if proposal.proposal_kind == "object":
                if not proposal.object_ref:
                    raise GraphObjectAuthoringError(
                        "object proposal requires objectRef",
                        code="invalid_proposal",
                    )
                new_object = GraphObjectAuthoringNewObjectPayload.model_validate(proposal.object_ref)
                object_ref = AuthoredGraphObjectRef(
                    ref_kind="local_proposal",
                    local_proposal_id=proposal.local_proposal_id,
                    label=new_object.label,
                    kind=new_object.kind,
                    role=new_object.role,
                )
                assertion = AuthoredGraphObjectAssertion(
                    **base_kwargs,
                    assertion_kind="object",
                    operation="create",
                    object_ref=object_ref,
                    aliases=list(new_object.aliases),
                    summary=new_object.summary,
                )
            elif proposal.proposal_kind == "link_existing":
                if not proposal.existing_object_ref:
                    raise GraphObjectAuthoringError(
                        "link_existing proposal requires existingObjectRef",
                        code="invalid_proposal",
                    )
                selected_text = (proposal.selected_text or "").strip()
                normalized = (proposal.normalized_selected_text or selected_text).strip()
                if not selected_text or not normalized:
                    raise GraphObjectAuthoringError(
                        "link_existing proposal requires selected text",
                        code="invalid_proposal",
                    )
                assertion = AuthoredGraphLinkExistingAssertion(
                    **base_kwargs,
                    assertion_kind="link_existing",
                    operation=proposal.operation or "alias",
                    selected_text=selected_text,
                    normalized_selected_text=normalized,
                    existing_object_ref=_build_object_ref(proposal.existing_object_ref),
                    alias_text=proposal.alias_text,
                )
            elif proposal.proposal_kind == "relationship":
                if not proposal.source_object_ref or not proposal.target_object_ref:
                    raise GraphObjectAuthoringError(
                        "relationship proposal requires source and target object refs",
                        code="invalid_proposal",
                    )
                relationship_type = (proposal.relationship_type or "").strip()
                if not relationship_type:
                    raise GraphObjectAuthoringError(
                        "relationship proposal requires relationshipType",
                        code="invalid_relationship_type",
                    )
                assertion = AuthoredGraphRelationshipAssertion(
                    **base_kwargs,
                    assertion_kind="relationship",
                    operation="create",
                    source_object_ref=_build_object_ref(proposal.source_object_ref),
                    target_object_ref=_build_object_ref(proposal.target_object_ref),
                    relationship_type=relationship_type,
                    relationship_label=proposal.relationship_label,
                    direction=proposal.direction or "directed",
                    summary=proposal.summary,
                )
            elif proposal.proposal_kind == "merge_objects":
                if not proposal.survivor_object_ref:
                    raise GraphObjectAuthoringError(
                        "merge_objects proposal requires survivorObjectRef",
                        code="invalid_proposal",
                    )
                if not proposal.merged_object_refs:
                    raise GraphObjectAuthoringError(
                        "merge_objects proposal requires at least one mergedObjectRef",
                        code="invalid_proposal",
                    )
                survivor_ref = _validate_merge_object_ref(
                    proposal.survivor_object_ref,
                    local_proposal_id=proposal.local_proposal_id,
                    context="survivorObjectRef",
                )
                merged_refs = [
                    _validate_merge_object_ref(
                        ref_payload,
                        local_proposal_id=proposal.local_proposal_id,
                        context="mergedObjectRef",
                    )
                    for ref_payload in proposal.merged_object_refs
                ]
                assertion = AuthoredGraphMergeObjectsAssertion(
                    **base_kwargs,
                    assertion_kind="merge_objects",
                    operation="merge",
                    survivor_object_ref=survivor_ref,
                    merged_object_refs=merged_refs,
                    merge_reason=proposal.merge_reason,
                    matched_features=list(proposal.matched_features),
                    alias_policy=proposal.alias_policy or "preserve_all_aliases",
                    relationship_policy=proposal.relationship_policy or "preserve_all_relationships",
                    evidence_policy=proposal.evidence_policy or "preserve_all_evidence",
                )
                kind_warning = _merge_kind_conflict_warning(
                    survivor_ref,
                    merged_refs,
                    local_proposal_id=proposal.local_proposal_id,
                )
                if kind_warning:
                    diagnostics.append(kind_warning)
            else:
                raise GraphObjectAuthoringError(
                    f"Unsupported proposal kind: {proposal.proposal_kind}",
                    code="invalid_proposal",
                )
            assertions.append(assertion)
        except (GraphObjectAuthoringError, ValidationError) as exc:
            message = str(exc)
            code = getattr(exc, "code", "invalid_proposal")
            diagnostics.append(
                _diag(code, message, local_proposal_id=proposal.local_proposal_id),
            )

    return assertions, diagnostics


def build_assertions_preview(
    assertions: list[AuthoredGraphAssertion],
    proposals: list[GraphObjectAuthoringProposalPayload],
) -> list[AuthoredGraphAssertionPreview]:
    proposal_ids = [proposal.local_proposal_id for proposal in proposals]
    previews: list[AuthoredGraphAssertionPreview] = []
    for assertion, local_proposal_id in zip(assertions, proposal_ids, strict=False):
        if assertion.assertion_kind == "object":
            summary = f"Object: {assertion.object_ref.label}"
        elif assertion.assertion_kind == "link_existing":
            summary = (
                f"Link existing: {assertion.selected_text} → "
                f"{assertion.existing_object_ref.label}"
            )
        elif assertion.assertion_kind == "merge_objects":
            merged_labels = ", ".join(ref.label for ref in assertion.merged_object_refs)
            summary = (
                f"Merge: {assertion.survivor_object_ref.label} ← {merged_labels}"
            )
        else:
            summary = (
                f"Relationship: {assertion.source_object_ref.label} "
                f"{assertion.relationship_type} {assertion.target_object_ref.label}"
            )
        previews.append(
            AuthoredGraphAssertionPreview(
                assertion_id=assertion.assertion_id,
                assertion_kind=assertion.assertion_kind,
                operation=assertion.operation,
                local_proposal_id=local_proposal_id,
                summary=summary,
            )
        )
    return previews


def build_overlay_summary(
    existing_count: int,
    assertions: list[AuthoredGraphAssertion],
) -> GraphAuthoringOverlaySummary:
    object_count = sum(1 for item in assertions if item.assertion_kind == "object")
    link_count = sum(1 for item in assertions if item.assertion_kind == "link_existing")
    relationship_count = sum(1 for item in assertions if item.assertion_kind == "relationship")
    merge_count = sum(1 for item in assertions if item.assertion_kind == "merge_objects")
    proposed_count = len(assertions)
    return GraphAuthoringOverlaySummary(
        existing_assertion_count=existing_count,
        proposed_assertion_count=proposed_count,
        total_assertion_count=existing_count + proposed_count,
        object_count=object_count,
        link_existing_count=link_count,
        relationship_count=relationship_count,
        merge_objects_count=merge_count,
    )


def proposed_assertions_digest(assertions: list[AuthoredGraphAssertion]) -> str:
    payload = [assertion.model_dump(mode="json") for assertion in assertions]
    return stable_json_digest(payload)


def classify_graph_review_expressibility(
    proposals: list[GraphObjectAuthoringProposalPayload],
) -> Literal["EXPRESSIBLE", "INEXPRESSIBLE"]:
    ids = [getattr(proposal, "local_proposal_id", None) for proposal in proposals]
    if not proposals or any(not isinstance(pid, str) or not pid.strip() for pid in ids) or len(ids) != len(set(ids)):
        return "INEXPRESSIBLE"
    objects = {proposal.local_proposal_id for proposal in proposals if proposal.proposal_kind == "object"}

    def exact(ref, *, allow_local=True):
        if not isinstance(ref, dict):
            return False
        node = str(ref.get("nodeId") or ref.get("node_id") or "").strip()
        local = str(ref.get("localProposalId") or ref.get("local_proposal_id") or "").strip()
        kind = ref.get("refKind") or ref.get("ref_kind")
        if kind == "local_proposal":
            return allow_local and not node and local in objects
        return bool(node) and not local

    for proposal in proposals:
        if proposal.proposal_kind not in EXPRESSIBLE_KINDS:
            return "INEXPRESSIBLE"
        if proposal.proposal_kind == "link_existing" and not exact(proposal.existing_object_ref, allow_local=False):
            return "INEXPRESSIBLE"
        if proposal.proposal_kind == "relationship" and not (
                exact(proposal.source_object_ref) and exact(proposal.target_object_ref)):
            return "INEXPRESSIBLE"
    return "EXPRESSIBLE"


def authored_world_id(request: GraphObjectAuthoringPrepareRequest | GraphObjectAuthoringCommitRequest) -> str:
    explicit = (request.world_id or "").strip()
    if explicit:
        return explicit
    return request.campaign_id


def graph_review_actor(campaign_id: str) -> str:
    return f"graph-review:{campaign_id}"


def _prepare_binding_key() -> bytes:
    explicit = os.environ.get(GRAPH_REVIEW_PREPARE_BINDING_KEY_ENV, "").strip()
    if not explicit:
        raise GraphObjectAuthoringError(
            "Graph Review confirm binding key is not configured "
            f"({GRAPH_REVIEW_PREPARE_BINDING_KEY_ENV}).",
            code="authority_unavailable",
            status_code=503,
        )
    return hashlib.sha256(
        f"{GRAPH_REVIEW_PREPARE_BINDING_SCHEMA}:{explicit}".encode("utf-8")
    ).digest()


def publication_intent_payload(
    *,
    world_id: str,
    campaign_id: str,
    campaign_rel: str | None,
    source_run_id: str | None,
    source_artifact_id: str | None,
    source_revision_id: str | None,
    expected_parent_revision_id: str | None,
    authority_operation_id: str | None,
    expressibility: str,
    actor: str,
    assertions_digest: str,
    expires_at: str,
    contribution_digest: str | None = None,
    recap_artifact_id: str | None = None,
    publication_binding: dict | None = None,
    document_source: dict | None = None,
) -> dict[str, Any]:
    return {
        "schema": GRAPH_REVIEW_PREPARE_BINDING_SCHEMA,
        "publication_binding": publication_binding,
        "document_source": document_source,
        "world_id": world_id,
        "campaign_id": campaign_id,
        "campaign_rel": campaign_rel,
        "source_run_id": source_run_id,
        "recap_artifact_id": recap_artifact_id,
        "source_artifact_id": source_artifact_id,
        "source_revision_id": source_revision_id,
        "expected_parent_revision_id": expected_parent_revision_id,
        "authority_operation_id": authority_operation_id,
        "expressibility": expressibility,
        "actor": actor,
        "assertions_digest": assertions_digest,
        "contribution_digest": contribution_digest,
        "expires_at": expires_at,
    }


def sign_publication_intent(payload: dict[str, Any]) -> str:
    import base64

    raw = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("utf-8")
    body = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
    digest = hmac.new(_prepare_binding_key(), raw, hashlib.sha256).hexdigest()
    return f"v1.{body}.{digest}"


def decode_publication_intent(token: str, *, allow_expired_recovery: bool = False) -> dict[str, Any]:
    import base64

    raw_token = (token or "").strip()
    parts = raw_token.split(".")
    if len(parts) != 3 or parts[0] != "v1":
        raise GraphObjectAuthoringError(
            "Confirm token does not match the prepared publication intent.",
            code="confirmation_invalid",
            status_code=409,
        )
    body = parts[1] + "=" * (-len(parts[1]) % 4)
    try:
        raw = base64.urlsafe_b64decode(body.encode("ascii"))
    except Exception as exc:
        raise GraphObjectAuthoringError(
            "Confirm token does not match the prepared publication intent.",
            code="confirmation_invalid",
            status_code=409,
        ) from exc
    expected = hmac.new(_prepare_binding_key(), raw, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(parts[2], expected):
        raise GraphObjectAuthoringError(
            "Confirm token does not match the prepared publication intent.",
            code="confirmation_invalid",
            status_code=409,
        )
    try:
        payload = json.loads(raw.decode("utf-8"))
    except json.JSONDecodeError as exc:
        raise GraphObjectAuthoringError(
            "Confirm token does not match the prepared publication intent.",
            code="confirmation_invalid",
            status_code=409,
        ) from exc
    if not isinstance(payload, dict):
        raise GraphObjectAuthoringError(
            "Confirm token does not match the prepared publication intent.",
            code="confirmation_invalid",
            status_code=409,
        )
    expires_at = str(payload.get("expires_at") or "")
    if expires_at:
        try:
            expiry = datetime.fromisoformat(expires_at)
        except ValueError as exc:
            raise GraphObjectAuthoringError(
                "Prepared confirmation has an invalid expiry.",
                code="confirmation_invalid",
                status_code=409,
            ) from exc
        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=UTC)
        if datetime.now(UTC) > expiry and not allow_expired_recovery:
            raise GraphObjectAuthoringError(
                "Prepared confirmation has expired. Prepare again.",
                code="confirmation_expired",
                status_code=409,
            )
    return payload


def verify_publication_intent(token: str, payload: dict[str, Any]) -> None:
    decoded = decode_publication_intent(token)
    expected = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    actual = json.dumps(decoded, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    if not hmac.compare_digest(expected, actual):
        raise GraphObjectAuthoringError(
            "Confirm token does not match the prepared publication intent.",
            code="confirmation_invalid",
            status_code=409,
        )


@dataclass(frozen=True)
class VerifiedGraphReviewSpan:
    assertion_id: str
    evidence_ref_id: str
    source_artifact_id: str
    source_revision_id: str
    source_domain: str
    source_span_ref_id: str
    source_content_sha256: str
    span_content_sha256: str
    span_index_sha256: str | None
    visibility_state: str


def graph_review_source_evidence_ref_id(source_artifact_id: str, assertion_id: str) -> str:
    """Keep independently verified assertion passages distinct in one contribution."""
    return f"grauth-ev:{source_artifact_id}:{assertion_id}"


def _source_span_error(message: str, *, drift: bool = False) -> GraphObjectAuthoringError:
    return GraphObjectAuthoringError(
        message,
        code="source_span_drift" if drift else "source_span_unreadable",
        status_code=409 if drift else 422,
    )


def translate_assertions_to_contribution(
    *,
    world_id: str,
    campaign_id: str | None,
    actor: str,
    source_artifact_id: str,
    source_revision_id: str,
    assertions: list[AuthoredGraphAssertion],
    verified_spans: dict[str, VerifiedGraphReviewSpan],
):
    from apps.live_control_server.models.world_graph_contributions import (
        build_assertion,
        create_graph_contribution,
    )

    node_id_by_local_proposal_id = {
        str(assertion.object_ref.local_proposal_id): authored_object_node_id(
            assertion.assertion_id
        )
        for assertion in assertions
        if assertion.assertion_kind == "object"
        and assertion.object_ref.local_proposal_id
    }

    def exact_node_id(ref: AuthoredGraphObjectRef) -> str:
        return (
            (ref.node_id or "").strip()
            or node_id_by_local_proposal_id.get(str(ref.local_proposal_id or ""), "")
        )

    accepted = []
    for assertion in assertions:
        verified = verified_spans.get(assertion.assertion_id)
        if verified is None or verified.source_artifact_id != source_artifact_id or verified.source_revision_id != source_revision_id:
            raise _source_span_error("A reviewed assertion has no verified source passage. Prepare again.")
        evidence_ref_ids = [verified.evidence_ref_id]
        evidence_value = {"evidence": [asdict(verified)]}
        if assertion.assertion_kind == "object":
            node_id = authored_object_node_id(assertion.assertion_id)
            accepted.append(
                build_assertion(
                    assertion_kind="node",
                    acceptance_state="accepted",
                    subject_node_id=node_id,
                    label=assertion.object_ref.label,
                    value={
                        "kind": assertion.object_ref.kind or "unknown",
                        "role": assertion.object_ref.role or assertion.object_ref.kind or "unknown",
                        "source_domains": [verified.source_domain],
                        **evidence_value,
                        "aliases": list(assertion.aliases or [assertion.object_ref.label]),
                        "summary": assertion.summary,
                    },
                    evidence_ref_ids=evidence_ref_ids,
                    source_artifact_id=source_artifact_id,
                    source_revision_id=source_revision_id,
                    campaign_scope=campaign_id,
                    epistemic_kind="fact",
                    visibility="gm",
                    identity_resolution_outcome="created_new",
                )
            )
        elif assertion.assertion_kind == "link_existing":
            node_id = (assertion.existing_object_ref.node_id or "").strip()
            if not node_id:
                raise GraphObjectAuthoringError(
                    "link_existing requires an exact existing graph node id",
                    code="governed_write_inexpressible",
                )
            alias_text = (assertion.alias_text or assertion.selected_text or "").strip()
            accepted.append(
                build_assertion(
                    assertion_kind="alias",
                    acceptance_state="accepted",
                    subject_node_id=node_id,
                    label=alias_text or assertion.existing_object_ref.label,
                    value={
                        "alias": alias_text or assertion.existing_object_ref.label,
                        "source_domains": [verified.source_domain],
                        **evidence_value,
                    },
                    evidence_ref_ids=evidence_ref_ids,
                    source_artifact_id=source_artifact_id,
                    source_revision_id=source_revision_id,
                    campaign_scope=campaign_id,
                    epistemic_kind="fact",
                    visibility="gm",
                    identity_resolution_outcome="resolved_existing",
                )
            )
        elif assertion.assertion_kind == "relationship":
            source_id = exact_node_id(assertion.source_object_ref)
            target_id = exact_node_id(assertion.target_object_ref)
            if not source_id or not target_id:
                raise GraphObjectAuthoringError(
                    "relationship requires exact source and target node ids",
                    code="governed_write_inexpressible",
                )
            accepted.append(
                build_assertion(
                    assertion_kind="edge",
                    acceptance_state="accepted",
                    subject_node_id=source_id,
                    target_node_id=target_id,
                    predicate=assertion.relationship_type,
                    label=assertion.relationship_label,
                    value={"source_domains": [verified.source_domain], "direction": assertion.direction, **evidence_value},
                    evidence_ref_ids=evidence_ref_ids,
                    source_artifact_id=source_artifact_id,
                    source_revision_id=source_revision_id,
                    campaign_scope=campaign_id,
                    epistemic_kind="fact",
                    visibility="gm",
                    identity_resolution_outcome="created_new",
                )
            )
        else:
            raise GraphObjectAuthoringError(
                f"{assertion.assertion_kind} is not a DungeonMind-publishable Graph Review operation",
                code="governed_write_inexpressible",
            )
    return create_graph_contribution(
        world_id=world_id,
        source_kind="graph_review_authored_assertion",
        source_artifact_id=source_artifact_id,
        source_revision_id=source_revision_id,
        campaign_scope=campaign_id,
        authored_by=actor,
        proposal_digest=stable_json_digest(
            [assertion.model_dump(mode="json") for assertion in accepted]
        ),
        accepted_assertions=accepted,
        produced_at=STABLE_ASSERTION_TIMESTAMP,
    )


def graph_review_supported_object_kinds() -> tuple[str, ...]:
    """Choices come from the exact native target used by the publication writer."""
    from apps.live_control_server.integrations.dungeonmind.assertion_qualification import (
        CURRENT_V5_TARGET,
    )

    return tuple(sorted(CURRENT_V5_TARGET.buddy_to_dm_kind))


def validate_graph_review_object_kinds(assertions: list[AuthoredGraphAssertion]) -> None:
    supported = graph_review_supported_object_kinds()
    for assertion in assertions:
        if assertion.assertion_kind == "object" and assertion.object_ref.kind not in supported:
            raise GraphObjectAuthoringError(
                f"Object kind '{assertion.object_ref.kind}' is not supported for World publication. "
                "Edit the proposal and explicitly choose a supported kind.",
                code="authoring_kind_unsupported",
                status_code=409,
            )


def validate_graph_review_predicates(assertions: list[AuthoredGraphAssertion]) -> None:
    """Use the governed writer's mapping; never guess a predicate from prose."""
    from apps.live_control_server.integrations.dungeonmind.assertion_qualification import (
        CONNECTED_PLACE_OPERATION_V7_TARGET, resolve_buddy_predicate_mapping_v4,
    )

    for assertion in assertions:
        if assertion.assertion_kind != "relationship":
            continue
        mapping = resolve_buddy_predicate_mapping_v4(assertion.relationship_type, target=CONNECTED_PLACE_OPERATION_V7_TARGET)
        if assertion.relationship_type == "belongs_to" or mapping is None or not mapping[0]:
            raise GraphObjectAuthoringError(
                f"Relationship type '{assertion.relationship_type}' is not supported for World publication. "
                "Edit the review and explicitly choose a supported relationship type.",
                code="authoring_predicate_unsupported",
                status_code=409,
            )
