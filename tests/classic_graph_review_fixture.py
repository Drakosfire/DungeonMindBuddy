"""Classic Graph Review packet and publication fixtures for historical recovery tests."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from apps.live_control_server.ports.world_graph_authority import WorldGraphAuthorityError, WorldGraphPublishRequest
from apps.live_control_server.services.graph_object_authoring_commit import (
    _commit_response,
    _validate_original_confirmation,
)
from apps.live_control_server.services.graph_object_authoring_overlap import detect_prepare_overlap_warnings
from apps.live_control_server.services.graph_object_authoring_prepare import (
    GraphObjectAuthoringCommitRequest,
    GraphObjectAuthoringCommitResponse,
    GraphObjectAuthoringError,
    GraphObjectAuthoringPrepareRequest,
    GraphObjectAuthoringPrepareResponse,
    PREPARE_TTL,
    _blocking_assertion_diagnostics,
    _diag,
    _non_blocking_assertion_diagnostics,
    authored_world_id,
    build_assertions_from_proposals,
    build_assertions_preview,
    build_overlay_summary,
    classify_graph_review_expressibility,
    contribution_binding_digest,
    decode_publication_intent,
    graph_review_actor,
    proposed_assertions_digest,
    prove_graph_review_source,
    prove_or_admit_graph_review_source,
    publication_intent_payload,
    resolve_graph_review_source,
    sign_publication_intent,
    translate_assertions_to_contribution,
    validate_authoring_campaign_scope,
    validate_graph_review_object_kinds,
    validate_graph_review_predicates,
    verify_graph_review_assertion_spans,
)


NO_MUTATION_GUARANTEES_PREPARE = [
    "Prepared a World Graph change; no graph assertions were published.",
    "Exact source provenance may have been admitted to the source catalog.",
    "Source markdown was not mutated.",
    "Extracted live run artifacts were not mutated.",
    "Candidate graph gold was not mutated.",
    "DungeonMind graph head was not advanced.",
    "Authored overlay and UnionSupergraph were not mutated.",
]


def _authority_error(exc: Exception) -> GraphObjectAuthoringError:
    from apps.live_control_server.ports.world_graph_authority import WorldGraphAuthorityError

    if isinstance(exc, WorldGraphAuthorityError):
        reason = str(exc.details.get("reason") or "").strip()
        message = f"{exc}{f': {reason}' if reason else ''}"
        if exc.code == "stale_parent":
            return GraphObjectAuthoringError(message, code="stale_parent", status_code=409)
        if exc.code == "inexpressible":
            return GraphObjectAuthoringError(
                message,
                code="governed_write_inexpressible",
                status_code=409,
            )
        if exc.code == "authority_unavailable":
            return GraphObjectAuthoringError(
                message,
                code="authority_unavailable",
                status_code=503,
            )
        return GraphObjectAuthoringError(
            message,
            code="authority_unavailable",
            status_code=502,
        )
    return GraphObjectAuthoringError(str(exc), code="authority_unavailable", status_code=503)


def prepare_classic_graph_review_fixture(
    request: GraphObjectAuthoringPrepareRequest,
    *,
    corpus_root: Path | None = None,
    authenticated_actor: str | None = None,
    authority: Any | None = None,
    resolved_source: Any | None = None,
    source_admission: Any | None = None,
) -> GraphObjectAuthoringPrepareResponse:
    validate_authoring_campaign_scope(request.campaign_id, request.campaign_rel)

    if not request.proposals:
        raise GraphObjectAuthoringError(
            "At least one staged proposal is required to prepare a write preview.",
            code="empty_proposals",
        )

    assertions, assertion_diagnostics = build_assertions_from_proposals(request)
    blocking = _blocking_assertion_diagnostics(assertion_diagnostics)
    if blocking:
        raise GraphObjectAuthoringError(
            blocking[0].message,
            code=blocking[0].code,
        )
    if not assertions:
        raise GraphObjectAuthoringError("No valid assertions could be built.", code="empty_proposals")

    validate_graph_review_object_kinds(assertions)
    validate_graph_review_predicates(assertions)

    overlap_warnings = detect_prepare_overlap_warnings(request)
    prepare_warnings = _non_blocking_assertion_diagnostics(assertion_diagnostics)
    expressibility = classify_graph_review_expressibility(request.proposals)
    world_id = authored_world_id(request)
    actor = authenticated_actor or graph_review_actor(request.campaign_id)
    expires_at = (datetime.now(UTC) + PREPARE_TTL).isoformat()
    assertions_digest = proposed_assertions_digest(assertions)
    preview = build_assertions_preview(assertions, request.proposals)
    summary = build_overlay_summary(0, assertions)
    diagnostics = [*prepare_warnings, *overlap_warnings]

    source_artifact_id = None
    source_revision_id = None
    expected_parent = None
    operation_id = None
    contribution_digest = None
    publication_binding = None
    if expressibility == "INEXPRESSIBLE":
        diagnostics.append(
            _diag(
                "governed_write_inexpressible",
                "merge_objects and unknown Graph Review operations are not publishable through DungeonMind.",
                severity="error",
            )
        )
    else:
        resolved = resolve_graph_review_source(
            request,
            authored_world=world_id,
            resolved_source=resolved_source,
            source_root=corpus_root,
        )
        buddy_artifact_id = str(getattr(resolved, "source_artifact_id"))
        buddy_revision_id = str(getattr(resolved, "source_revision_id"))
        from apps.live_control_server.config import repo_root

        verified_spans = verify_graph_review_assertion_spans(
            assertions=assertions,
            resolved_source=resolved,
            source_root=(corpus_root or repo_root()).resolve(),
            world_id=world_id,
            campaign_id=request.campaign_id,
        )
        from apps.live_control_server.services.graph_object_authoring_binding import resolve_publication_context

        context = resolve_publication_context(request, resolved, source_root=(corpus_root or repo_root()).resolve())
        world_id = context.world_id
        publication_binding = context.binding
        from apps.live_control_server.ports.world_graph_authority_access import get_world_graph_authority

        mounted = authority or get_world_graph_authority()
        try:
            expected_parent = mounted.current_head(world_id).revision_id
        except WorldGraphAuthorityError as exc:
            code = "authority_unavailable" if exc.code == "authority_unavailable" else "authority_unavailable"
            raise GraphObjectAuthoringError(str(exc), code=code, status_code=503) from exc
        source_artifact_id, source_revision_id = prove_or_admit_graph_review_source(
            world_id=world_id,
            campaign_id=request.campaign_id,
            resolved_source=resolved,
            source_admission=source_admission,
            publication_context=context,
            expected_head_revision_id=expected_parent,
        )
        from apps.live_control_server.integrations.dungeonmind.world_graph_writes import graph_review_authority_operation_id

        operation_id = graph_review_authority_operation_id(
            world_id=world_id,
            campaign_id=request.campaign_id,
            campaign_rel=request.campaign_rel,
            source_artifact_id=source_artifact_id,
            source_revision_id=source_revision_id,
            sealed_proposal_digest=assertions_digest,
            expected_parent_revision_id=expected_parent,
        )
        contribution = translate_assertions_to_contribution(
            world_id=world_id,
            campaign_id=context.campaign_scope,
            actor=actor,
            source_artifact_id=buddy_artifact_id,
            source_revision_id=buddy_revision_id,
            assertions=assertions,
            verified_spans=verified_spans,
        )
        contribution_digest = contribution_binding_digest(contribution)

    intent = publication_intent_payload(
        world_id=world_id,
        campaign_id=request.campaign_id,
        campaign_rel=request.campaign_rel,
        source_run_id=request.source_run_id,
        recap_artifact_id=request.recap_artifact_id,
        source_artifact_id=source_artifact_id,
        source_revision_id=source_revision_id,
        expected_parent_revision_id=expected_parent,
        authority_operation_id=operation_id,
        expressibility=expressibility,
        actor=actor,
        assertions_digest=assertions_digest,
        contribution_digest=contribution_digest,
        publication_binding=publication_binding,
        document_source=request.document_source.model_dump(mode="json", by_alias=True) if request.document_source else None,
        expires_at=expires_at,
    )
    confirm_token = sign_publication_intent(intent)
    event_count = 0

    return GraphObjectAuthoringPrepareResponse(
        campaign_id=request.campaign_id,
        overlay_path=None,
        event_log_path=None,
        current_overlay_token=None,
        proposed_assertions_digest=assertions_digest,
        confirm_token=confirm_token,
        assertion_count=len(assertions),
        event_count=event_count,
        assertions_preview=preview,
        overlay_summary=summary,
        diagnostics=diagnostics,
        no_mutation_guarantees=list(NO_MUTATION_GUARANTEES_PREPARE),
        world_id=world_id,
        expected_parent_revision_id=expected_parent,
        source_artifact_id=source_artifact_id,
        source_revision_id=source_revision_id,
        authority_operation_id=operation_id,
        contribution_digest=contribution_digest,
        expressibility=expressibility,
        expires_at=expires_at,
        actor=actor,
    )

def publish_classic_graph_review_fixture(
    request: GraphObjectAuthoringCommitRequest,
    *,
    corpus_root: Path | None = None,
    authenticated_actor: str | None = None,
    authorize_world=None,
    repo_root_override: Path | None = None,
    authority: Any | None = None,
    resolved_source: Any | None = None,
    source_admission: Any | None = None,
) -> GraphObjectAuthoringCommitResponse:
    """Produce an old terminal receipt within a test-owned authority."""
    from apps.live_control_server.integrations.dungeonmind.world_graph_writes import graph_review_authority_operation_id
    from apps.live_control_server.ports.world_graph_authority_access import get_world_graph_authority

    del repo_root_override
    intent, assertions, actor = _validate_original_confirmation(request, authenticated_actor)
    world_id = authored_world_id(request)
    assertions_digest = proposed_assertions_digest(assertions)
    sealed_parent = str(intent["expected_parent_revision_id"])
    sealed_operation = str(intent["authority_operation_id"])
    source_artifact_id = str(intent["source_artifact_id"])
    source_revision_id = str(intent["source_revision_id"])
    sealed_contribution_digest = str(intent["contribution_digest"])

    resolved = resolve_graph_review_source(
        request,
        authored_world=world_id,
        resolved_source=resolved_source,
        source_root=corpus_root,
    )
    mounted = authority or get_world_graph_authority()

    buddy_artifact_id = str(getattr(resolved, "source_artifact_id"))
    buddy_revision_id = str(getattr(resolved, "source_revision_id"))
    from apps.live_control_server.config import repo_root

    verified_spans = verify_graph_review_assertion_spans(
        assertions=assertions,
        resolved_source=resolved,
        source_root=(corpus_root or repo_root()).resolve(),
        world_id=world_id,
        campaign_id=request.campaign_id,
    )
    from apps.live_control_server.services.graph_object_authoring_binding import resolve_publication_context

    context = resolve_publication_context(request, resolved, source_root=(corpus_root or repo_root()).resolve())
    world_id = context.world_id
    if (intent.get("publication_binding") != context.binding
            or intent.get("world_id") != world_id):
        raise GraphObjectAuthoringError(
            "Prepared World/source binding changed. Prepare again.",
            code="world_binding_changed", status_code=409,
        )
    admitted_artifact, admitted_revision = prove_graph_review_source(
        world_id=world_id,
        source_artifact_id=source_artifact_id,
        source_revision_id=source_revision_id,
        source_revision_token=buddy_revision_id,
        source_admission=source_admission,
    )
    if admitted_artifact != source_artifact_id or admitted_revision != source_revision_id:
        raise GraphObjectAuthoringError(
            "Admitted source pair drifted from the prepared binding.",
            code="source_inadmissible",
            status_code=409,
        )

    operation_id = graph_review_authority_operation_id(
        world_id=world_id,
        campaign_id=request.campaign_id,
        campaign_rel=request.campaign_rel,
        source_artifact_id=source_artifact_id,
        source_revision_id=source_revision_id,
        sealed_proposal_digest=assertions_digest,
        expected_parent_revision_id=sealed_parent,
    )
    if operation_id != sealed_operation:
        raise GraphObjectAuthoringError(
            "Confirm token does not match the prepared publication intent.",
            code="confirmation_invalid",
            status_code=409,
        )

    contribution = translate_assertions_to_contribution(
        world_id=world_id,
        campaign_id=context.campaign_scope,
        actor=actor,
        source_artifact_id=buddy_artifact_id,
        source_revision_id=buddy_revision_id,
        assertions=assertions,
        verified_spans=verified_spans,
    )
    if contribution_binding_digest(contribution) != sealed_contribution_digest:
        raise GraphObjectAuthoringError(
            "Confirm token does not match the prepared DungeonMind contribution.",
            code="confirmation_invalid",
            status_code=409,
        )

    try:
        recovered = mounted.recover(
            world_id,
            operation_id,
            expected_parent_revision_id=sealed_parent,
            contribution=contribution,
            actor=actor,
            operation_namespace="worldbuilding",
        )
    except WorldGraphAuthorityError as exc:
        raise _authority_error(exc) from exc

    receipt = recovered
    if recovered is None:
        # Recheck expiry before any fresh publication. A valid expired intent
        # may only recover the exact already-applied receipt above.
        decode_publication_intent(request.confirm_token)
        # A recovered publication wins over newer capability checks. This explicit
        # refusal happens before publish and is safe for deliberate proposal editing.
        validate_graph_review_object_kinds(assertions)
        validate_graph_review_predicates(assertions)
        try:
            head = mounted.current_head(world_id)
        except WorldGraphAuthorityError as exc:
            raise _authority_error(exc) from exc
        if head.revision_id != sealed_parent:
            raise GraphObjectAuthoringError(
                "expected parent revision is not the current World Graph head",
                code="stale_parent",
                status_code=409,
            )
        publish_request = WorldGraphPublishRequest(
            world_id=world_id,
            expected_parent_revision_id=sealed_parent,
            authority_operation_id=operation_id,
            actor=actor,
            contribution=contribution,
            operation_namespace="worldbuilding",
        )
        if authorize_world is not None:
            authorize_world()
        try:
            receipt = mounted.publish(publish_request)
        except WorldGraphAuthorityError as exc:
            try:
                recovered = mounted.recover(
                    world_id,
                    operation_id,
                    expected_parent_revision_id=sealed_parent,
                    contribution=contribution,
                    actor=actor,
                    operation_namespace="worldbuilding",
                )
            except WorldGraphAuthorityError as recover_exc:
                raise _authority_error(recover_exc) from recover_exc
            if recovered is None:
                raise _authority_error(exc) from exc
            receipt = recovered

    assert receipt is not None
    return _commit_response(
        request, assertions=assertions, receipt=receipt,
        world_id=world_id, operation_id=operation_id,
    )
