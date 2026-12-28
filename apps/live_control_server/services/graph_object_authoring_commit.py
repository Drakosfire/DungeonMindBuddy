"""Recover completed classic Graph Review receipts from retained authority."""

from __future__ import annotations

from typing import Any

from apps.live_control_server.services.graph_authoring_ids import (
    authored_object_node_id,
)
from apps.live_control_server.services.graph_object_authoring_prepare import (
    GraphObjectAuthoringCommitRequest,
    GraphObjectAuthoringCommitResponse,
    GraphObjectAuthoringError,
    authoring_prepare_request_from_write,
    build_assertions_from_proposals,
    classify_graph_review_expressibility,
    decode_publication_intent,
    graph_review_actor,
    proposed_assertions_digest,
    validate_authoring_campaign_scope,
    _blocking_assertion_diagnostics,
)


def _created_node_ids_for_assertions(
    assertions: list,
    local_proposal_id_by_assertion_id: dict[str, str],
) -> dict[str, str]:
    created: dict[str, str] = {}
    for assertion in assertions:
        if assertion.assertion_kind != "object":
            continue
        local_proposal_id = local_proposal_id_by_assertion_id.get(assertion.assertion_id)
        if not local_proposal_id:
            continue
        created[local_proposal_id] = authored_object_node_id(assertion.assertion_id)
    return created


def _validate_original_confirmation(
    request: GraphObjectAuthoringCommitRequest, authenticated_actor: str | None,
):
    if not request.proposals:
        raise GraphObjectAuthoringError(
            "At least one staged proposal is required to commit.",
            code="empty_proposals",
        )
    if request.merge_into_union is False:
        raise GraphObjectAuthoringError(
            "Overlay-only Graph Review confirmation is no longer supported.",
            code="governed_write_inexpressible",
            status_code=409,
        )

    validate_authoring_campaign_scope(request.campaign_id, request.campaign_rel)
    intent = decode_publication_intent(request.confirm_token, allow_expired_recovery=True)
    if str(intent.get("expressibility") or "") == "INEXPRESSIBLE":
        raise GraphObjectAuthoringError(
            "merge_objects and unknown Graph Review operations cannot be published.",
            code="governed_write_inexpressible",
            status_code=409,
        )

    prepare_request = authoring_prepare_request_from_write(request)
    assertions, assertion_diagnostics = build_assertions_from_proposals(prepare_request)
    blocking = _blocking_assertion_diagnostics(assertion_diagnostics)
    if blocking:
        raise GraphObjectAuthoringError(blocking[0].message, code=blocking[0].code)
    if not assertions:
        raise GraphObjectAuthoringError("No valid assertions could be built.", code="empty_proposals")

    expressibility = classify_graph_review_expressibility(request.proposals)
    if expressibility == "INEXPRESSIBLE":
        raise GraphObjectAuthoringError(
            "merge_objects and unknown Graph Review operations cannot be published.",
            code="governed_write_inexpressible",
            status_code=409,
        )

    actor = authenticated_actor or graph_review_actor(request.campaign_id)
    assertions_digest = proposed_assertions_digest(assertions)
    if str(intent.get("campaign_id") or "") != request.campaign_id:
        raise GraphObjectAuthoringError(
            "Confirm token does not match the prepared publication intent.",
            code="confirmation_invalid",
            status_code=409,
        )
    if intent.get("campaign_rel") != request.campaign_rel:
        raise GraphObjectAuthoringError(
            "Confirm token does not match the prepared publication intent.",
            code="confirmation_invalid",
            status_code=409,
        )
    if (intent.get("source_run_id") or None) != (request.source_run_id or None):
        raise GraphObjectAuthoringError(
            "Confirm token does not match the prepared publication intent.",
            code="confirmation_invalid",
            status_code=409,
        )
    document_source = request.document_source.model_dump(mode="json", by_alias=True) if request.document_source else None
    if intent.get("document_source") != document_source:
        raise GraphObjectAuthoringError("Confirm token does not match the prepared document source.",
                                        code="confirmation_invalid", status_code=409)
    if (intent.get("recap_artifact_id") or None) != (request.recap_artifact_id or None):
        raise GraphObjectAuthoringError(
            "Confirm token does not match the prepared publication intent.",
            code="confirmation_invalid",
            status_code=409,
        )
    if str(intent.get("assertions_digest") or "") != assertions_digest:
        raise GraphObjectAuthoringError(
            "Confirm token does not match the prepared publication intent.",
            code="confirmation_invalid",
            status_code=409,
        )
    if str(intent.get("actor") or "") != actor:
        raise GraphObjectAuthoringError(
            "Confirm token does not match the prepared publication intent.",
            code="confirmation_invalid",
            status_code=409,
        )

    sealed_parent = str(intent.get("expected_parent_revision_id") or "")
    sealed_operation = str(intent.get("authority_operation_id") or "")
    source_artifact_id = str(intent.get("source_artifact_id") or "")
    source_revision_id = str(intent.get("source_revision_id") or "")
    sealed_contribution_digest = str(intent.get("contribution_digest") or "")
    if (
        not sealed_parent
        or not sealed_operation
        or not source_artifact_id
        or not source_revision_id
        or not sealed_contribution_digest
    ):
        raise GraphObjectAuthoringError(
            "Prepared confirmation is missing DungeonMind publication bindings.",
            code="confirmation_invalid",
            status_code=409,
        )

    return intent, assertions, actor


def recover_classic_graph_review_receipt(
    request: GraphObjectAuthoringCommitRequest,
    *,
    authenticated_actor: str | None = None,
    authorize_world=None,
) -> GraphObjectAuthoringCommitResponse:
    """Reopen a publication that already has a verified terminal receipt."""
    intent, assertions, actor = _validate_original_confirmation(request, authenticated_actor)

    from apps.live_control_server.integrations.dungeonmind.historical_manual_recovery import recover_original_receipt

    receipt = recover_original_receipt(
        request, intent=intent, assertions=assertions, actor=actor,
        authorize_world=authorize_world,
    )
    return _commit_response(
        request, assertions=assertions, receipt=receipt,
        world_id=receipt.world_id, operation_id=str(intent["authority_operation_id"]),
    )


def _commit_response(
    request: GraphObjectAuthoringCommitRequest, *, assertions: list, receipt: Any,
    world_id: str, operation_id: str,
) -> GraphObjectAuthoringCommitResponse:
    local_proposal_ids = {
        assertion.assertion_id: proposal.local_proposal_id
        for assertion, proposal in zip(assertions, request.proposals, strict=False)
    }
    idempotency = "already_applied" if receipt.outcome == "already_applied" else "published"
    return GraphObjectAuthoringCommitResponse(
        committed=True,
        campaign_id=request.campaign_id,
        overlay_path=None,
        event_log_path=None,
        backup_path=None,
        assertion_count=len(assertions),
        event_count=0,
        new_overlay_token=None,
        diagnostics=[],
        no_mutation_guarantees=[
            "Published through DungeonMind World Graph authority.",
            "Authored overlay was not the graph authority.",
            "UnionSupergraph was not mutated.",
            "Source markdown was not mutated.",
        ],
        union_store_materialization=None,
        created_node_ids=_created_node_ids_for_assertions(assertions, local_proposal_ids),
        committed_proposal_ids=[
            local_proposal_ids[assertion.assertion_id]
            for assertion in assertions
            if assertion.assertion_id in local_proposal_ids
        ],
        world_id=world_id,
        parent_revision_id=receipt.parent_revision_id,
        published_revision_id=receipt.published_revision_id,
        operation_id=operation_id,
        result=idempotency,
        idempotency_status=idempotency,
        audit_status="skipped",
    )
