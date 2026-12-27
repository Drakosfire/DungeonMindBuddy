"""Stable status/prepare/confirm routes for extract → World Supergraph promote."""

from __future__ import annotations

import logging
import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute

from application_state.errors import ApplicationStateError
from apps.live_control_server.integrations.dungeonmind.native_recap_source_admission import NativeRecapError
from apps.live_control_server.integrations.dungeonmind.native_world_source_admission import NativeWorldSourceAdmissionError
from apps.live_control_server.models.native_recap_preparation import NativeRecapPrepareRequest, NativeWorldbuildingPrepareRequest, NativeRecapConfirmRequest, NativeWorldbuildingContextRequest, NativeRecapContextRequest
from apps.live_control_server.routes.strict_json import StrictJSONRoute
from apps.live_control_server.services.hosted_native_graph_access import (
    first_world_authorizer, require_hosted_exact_review_package, worldbuilding_evidence_authorizer,
)
from apps.live_control_server import config as live_config
from apps.live_control_server.models.ingest_selection_context import IngestSelectionContextRequest
from apps.live_control_server.models.worldbuilding_publication_coverage import WorldbuildingPublicationCoverage
from apps.live_control_server.models.extract_promote import (
    ExtractPromoteConfirmReceipt,
    ExtractPromoteConfirmRequest,
    ExtractPromoteDiagnostic,
    ExtractPromotePrepareRequest,
    ExtractPromotePrepareResponse,
    ExactRunReviewPackage,
    RecapSemanticDecisionRequest,
    RecapSemanticDecisionResponse,
    ExactRunEvidenceCorrectionRequest,
    WorldbuildingEvidenceCorrectionRequest,
    WorldbuildingFrozenSpanCatalog,
    ExactRunEvidenceCorrectionResponse,
    RecapEvidenceCorrectionResponse,
    RecapCandidateCorrectionRequest,
    RecapCandidateCorrectionRequestV2,
    RecapCandidateCorrectionRequestV3,
    RecapCandidateCorrectionRequestV4,
    RecapCandidateCorrectionRequestV5,
    RecapCandidateCorrectionRequestV6,
    RecapCandidateCorrectionRequestV7,
    RecapCandidateCorrectionRequestV8,
    RecapCandidateCorrectionRequestV9,
    RecapCandidateCorrectionRequestV10,
    RecapCandidateCorrectionResponse,
    RecapCandidateCorrectionResponseV2,
    RecapCandidateCorrectionResponseV3,
    RecapCandidateCorrectionResponseV4,
    RecapCandidateCorrectionResponseV5,
    RecapCandidateCorrectionResponseV6,
    RecapCandidateCorrectionResponseV7,
    RecapCandidateCorrectionResponseV8,
    RecapCandidateCorrectionResponseV9,
    RecapCandidateCorrectionResponseV10,
    RecapCandidateCorrectionRequestV11,
    RecapCandidateCorrectionResponseV11,
    FirstWorldGraphConfirmRequest,
    FirstWorldGraphPrepareRequest,
    WorldbuildingPublicationCapabilities,
    WorldbuildingWritePlanConfirmReceipt,
    WorldbuildingWritePlanConfirmRequest,
    WorldbuildingWritePlanPrepareRequest,
    WorldbuildingWritePlanResponse,
)
from apps.live_control_server.services.extract_promote import (
    ExtractPromoteError,
    confirm,
    confirm_worldbuilding,
    decide_recap_semantic_disposition,
    get_exact_run_review_package,
)
from apps.live_control_server.services.exact_run_evidence_correction import (
    correct_exact_run_evidence,
    get_worldbuilding_frozen_spans,
    correct_recap_run_evidence,
)
from apps.live_control_server.services.recap_semantic_candidate_correction import correct_recap_candidate
from apps.live_control_server.services.hosted_native_graph_access import (
    HostedOwnerGraphPrincipal, native_graph_explorer_dependency, require_explorer_access,
)
from apps.live_control_server.services.agent_graph_auth import (
    NativeGraphPrincipal,
    native_graph_gm_dependency,
)

logger = logging.getLogger(__name__)


def _error_response(exc: ExtractPromoteError) -> JSONResponse:
    body = exc.response().model_dump(mode="json", by_alias=True, exclude_none=True)
    # Interim dogfood inspect until review-package returns inspectable 200s for
    # binding failures (Backlog: false_anchor / run_not_promotable).
    logger.warning(
        "extract-promote error code=%s status=%s message=%s diagnostics=%s",
        exc.code,
        exc.status_code,
        str(exc),
        [
            {"code": item.code, "message": item.message, "severity": item.severity}
            for item in exc.diagnostics
        ],
    )
    return JSONResponse(status_code=exc.status_code, content=body)


def _request_validation_error_response(exc: RequestValidationError) -> JSONResponse:
    errors = exc.errors()
    if any(error.get("type") == "extra_forbidden" for error in errors):
        code = "invalid_request"
        message = "Extract-promote request contains unsupported fields."
    elif any(
        "confirming_principal" in {str(item) for item in error.get("loc", ())}
        or "prepared_by" in {str(item) for item in error.get("loc", ())}
        for error in errors
    ):
        code = "invalid_principal"
        message = "Prepared-by / confirming principal must be a bounded non-blank string."
    else:
        code = "invalid_request"
        message = "Extract-promote request does not match the required contract."
    return _error_response(
        ExtractPromoteError(
            message,
            code=code,
            status_code=422,
            diagnostics=[ExtractPromoteDiagnostic(code=code, message=message)],
        )
    )


class _ExtractPromoteAPIRoute(APIRoute):
    def get_route_handler(self):
        route_handler = super().get_route_handler()

        async def wrapped_route_handler(request: Request):
            try:
                return await route_handler(request)
            except RequestValidationError as exc:
                return _request_validation_error_response(exc)

        return wrapped_route_handler


router = APIRouter(
    prefix="/api/live/extract-promote",
    tags=["extract-promote"],
    route_class=_ExtractPromoteAPIRoute,
)


@router.get("/runs/{run_id}/worldbuilding-publication-coverage", response_model=WorldbuildingPublicationCoverage)
def get_worldbuilding_publication_coverage_route(
    request: Request,
    run_id: str,
) -> dict[str, Any] | JSONResponse:
    """Authenticated historical proof; no publication replay or caller selectors."""
    from apps.live_control_server.services.worldbuilding_publication_coverage import (
        get_worldbuilding_publication_coverage,
    )
    from apps.live_control_server.services import hosted_auth
    from apps.live_control_server.services.agent_graph_auth import enforce_native_graph_gm
    from apps.live_control_server.services.hosted_native_graph_access import require_hosted_build_native_source

    local = hosted_auth.deployment_environment() in hosted_auth.LOCAL_ENVIRONMENTS
    if local:
        enforce_native_graph_gm(request)
    else:
        require_hosted_build_native_source(request, getattr(request.state, "hosted_build_page_world", ""))

    try:
        _reject_selector_query(request)
        coverage = get_worldbuilding_publication_coverage(run_id)
    except ExtractPromoteError as exc:
        return _error_response(exc)
    except Exception:
        return _error_response(ExtractPromoteError(
            "Publication coverage is unknown because native evidence could not be read.",
            code="publication_coverage_unavailable", status_code=503,
        ))

    if not local:
        require_hosted_build_native_source(request, coverage.managed_world_id)
    return coverage.model_dump(mode="json", by_alias=True)


def _reject_selector_query(request: Request) -> None:
    if request.query_params:
        raise ExtractPromoteError(
            "Extract-promote routes do not accept query parameters.",
            code="invalid_request",
            status_code=422,
            diagnostics=[
                ExtractPromoteDiagnostic(
                    code="invalid_request",
                    message="Extract-promote routes do not accept query parameters.",
                )
            ],
        )


@router.get("/runs/{run_id}/review-package", response_model=ExactRunReviewPackage)
def get_extract_promote_exact_run_review(
    request: Request,
    run_id: str,
) -> dict[str, Any] | JSONResponse:
    """Server-owned exact-run source/evidence projection (no sealed proposal)."""
    try:
        _reject_selector_query(request)
        response = get_exact_run_review_package(run_id)
    except ExtractPromoteError as exc:
        return _error_response(exc)
    except Exception:
        return _error_response(
            ExtractPromoteError(
                "The exact-run review package operation failed unexpectedly.",
                code="extract_promote_internal_error",
                status_code=500,
            )
        )
    result = response.model_dump(mode="json", by_alias=True)
    require_hosted_exact_review_package(
        request, run_id=response.run_id, source_domain=response.source_domain,
        source_artifact_id=response.source_artifact_id,
    )
    return result


@router.get("/runs/{run_id}/frozen-source-spans", response_model=WorldbuildingFrozenSpanCatalog)
def get_exact_run_frozen_source_spans(request_context: Request, run_id: str):
    try:
        _reject_selector_query(request_context)
        catalog = get_worldbuilding_frozen_spans(run_id)
        result = catalog.model_dump(mode="json", by_alias=True)
        authorize = worldbuilding_evidence_authorizer(request_context, catalog.world_id)
        if authorize is not None:
            authorize()
        return result
    except ExtractPromoteError as exc:
        return _error_response(exc)


@router.post("/runs/{run_id}/evidence-corrections", response_model=ExactRunEvidenceCorrectionResponse)
def post_exact_run_evidence_corrections(
    request_context: Request,
    run_id: str,
    request: WorldbuildingEvidenceCorrectionRequest,
) -> dict[str, Any] | JSONResponse:
    """Partition exact frozen evidence into an unpublished child."""
    try:
        _reject_selector_query(request_context)
        if run_id != request.parent_run_id:
            raise ExtractPromoteError(
                "path run ID does not match parentRunId",
                code="invalid_request",
                status_code=422,
            )
        authorize_write = worldbuilding_evidence_authorizer(request_context, request.world_id)
        if authorize_write is None:
            response = correct_exact_run_evidence(request)
        else:
            response = correct_exact_run_evidence(request, authorize_write=authorize_write)
        result = response.model_dump(mode="json", by_alias=True)
        if authorize_write is not None:
            authorize_write()
        return result
    except HTTPException:
        raise
    except ExtractPromoteError as exc:
        return _error_response(exc)
    except Exception:
        logger.exception("exact-run evidence correction failed unexpectedly")
        return _error_response(
            ExtractPromoteError(
                "The exact-run evidence correction failed unexpectedly.",
                code="extract_promote_internal_error",
                status_code=500,
            )
        )


@router.post(
    "/runs/{run_id}/recap-evidence-corrections",
    response_model=RecapEvidenceCorrectionResponse,
)
def post_recap_evidence_corrections(
    request_context: Request,
    run_id: str,
    request: ExactRunEvidenceCorrectionRequest,
) -> dict[str, Any] | JSONResponse:
    """GM-only literal evidence child; semantic disposition starts held."""
    from apps.live_control_server.services import hosted_auth
    from apps.live_control_server.services.hosted_native_graph_access import require_hosted_recap_correction

    world_id = request_context.query_params.get("managed_world_id")
    require_hosted_recap_correction(request_context, world_id or "")
    try:
        local = hosted_auth.deployment_environment() in hosted_auth.LOCAL_ENVIRONMENTS
        if local:
            _reject_selector_query(request_context)
        if run_id != request.parent_run_id:
            raise ExtractPromoteError(
                "path run ID does not match parentRunId",
                code="invalid_request", status_code=422,
            )
        if local:
            response = correct_recap_run_evidence(request)
        else:
            def authorize_write() -> None:
                require_hosted_recap_correction(request_context, world_id or "")

            response = correct_recap_run_evidence(request, authorize_write=authorize_write)
        result = response.model_dump(mode="json", by_alias=True)
        if not local:
            authorize_write()
        return result
    except HTTPException:
        raise
    except ExtractPromoteError as exc:
        return _error_response(exc)
    except Exception:
        logger.exception("recap evidence correction failed unexpectedly")
        return _error_response(
            ExtractPromoteError(
                "The recap evidence correction failed unexpectedly.",
                code="extract_promote_internal_error", status_code=500,
            )
        )


def recap_candidate_correction_access(request: Request, managed_world_id: str | None = None) -> None:
    from apps.live_control_server.services.hosted_native_graph_access import require_hosted_recap_correction

    require_hosted_recap_correction(request, managed_world_id or "")


@router.post(
    "/runs/{run_id}/recap-candidate-corrections",
    response_model=(
        RecapCandidateCorrectionResponse
        | RecapCandidateCorrectionResponseV2
        | RecapCandidateCorrectionResponseV3
        | RecapCandidateCorrectionResponseV4
        | RecapCandidateCorrectionResponseV5
        | RecapCandidateCorrectionResponseV6
        | RecapCandidateCorrectionResponseV7
        | RecapCandidateCorrectionResponseV8
        | RecapCandidateCorrectionResponseV9
        | RecapCandidateCorrectionResponseV10
        | RecapCandidateCorrectionResponseV11
    ),
)
def post_recap_candidate_corrections(
    request_context: Request,
    run_id: str,
    request: RecapCandidateCorrectionRequest | RecapCandidateCorrectionRequestV2 | RecapCandidateCorrectionRequestV3 | RecapCandidateCorrectionRequestV4 | RecapCandidateCorrectionRequestV5 | RecapCandidateCorrectionRequestV6 | RecapCandidateCorrectionRequestV7 | RecapCandidateCorrectionRequestV8 | RecapCandidateCorrectionRequestV9 | RecapCandidateCorrectionRequestV10 | RecapCandidateCorrectionRequestV11,
    _access: None = Depends(recap_candidate_correction_access),
) -> dict[str, Any] | JSONResponse:
    """GM-only bounded semantic candidate child; no World publication."""
    from apps.live_control_server.services import hosted_auth

    try:
        if hosted_auth.deployment_environment() in hosted_auth.LOCAL_ENVIRONMENTS:
            _reject_selector_query(request_context)
        if run_id != request.parent_run_id:
            raise ExtractPromoteError(
                "path run ID does not match parentRunId",
                code="invalid_request", status_code=422,
            )
        authorize = None
        if hosted_auth.deployment_environment() not in hosted_auth.LOCAL_ENVIRONMENTS:
            def authorize() -> None:
                recap_candidate_correction_access(
                    request_context, request_context.query_params.get("managed_world_id"),
                )
        if authorize is None:
            response = correct_recap_candidate(request)
        else:
            response = correct_recap_candidate(request, authorize_write=authorize)
        result = response.model_dump(mode="json", by_alias=True)
        if authorize is not None:
            authorize()
        return result
    except HTTPException:
        raise
    except ExtractPromoteError as exc:
        return _error_response(exc)
    except Exception:
        logger.exception("recap candidate correction failed unexpectedly")
        return _error_response(ExtractPromoteError(
            "The recap candidate correction failed unexpectedly.",
            code="extract_promote_internal_error", status_code=500,
        ))


@router.post(
    "/runs/{run_id}/semantic-disposition",
    response_model=RecapSemanticDecisionResponse,
)
def post_recap_semantic_disposition(
    request_context: Request,
    run_id: str,
    request: RecapSemanticDecisionRequest,
    principal: NativeGraphPrincipal = Depends(native_graph_explorer_dependency),
) -> dict[str, Any] | JSONResponse:
    """GM-only exact-child decision; caller cannot supply reviewer or time."""
    authorize = None
    if isinstance(principal, HostedOwnerGraphPrincipal):
        world_id = request_context.query_params.get("managed_world_id", "")

        def authorize() -> None:
            require_explorer_access(principal, world_id)
            recap_candidate_correction_access(request_context, world_id)

        authorize()
    try:
        if authorize is None:
            _reject_selector_query(request_context)
            response = decide_recap_semantic_disposition(
                run_id, request, reviewer_id=principal.subject,
            )
        else:
            response = decide_recap_semantic_disposition(
                run_id, request, reviewer_id=principal.subject, authorize_write=authorize,
            )
    except HTTPException:
        raise
    except ExtractPromoteError as exc:
        return _error_response(exc)
    except Exception:
        logger.exception("recap semantic decision failed unexpectedly")
        return _error_response(
            ExtractPromoteError(
                "The recap semantic decision failed unexpectedly.",
                code="extract_promote_internal_error", status_code=500,
            )
        )
    result = response.model_dump(mode="json", by_alias=True)
    if authorize is not None:
        authorize()
    return result


@router.post("/runs/{run_id}/selection-context", response_model=None)
def post_ingest_selection_context(
    request_context: Request,
    run_id: str,
    request: IngestSelectionContextRequest,
) -> dict[str, Any] | JSONResponse:
    """Read-only, exact-run selection packet; never invokes a model or Graph write."""
    from apps.live_control_server.services.ingest_selection_context import resolve_ingest_selection_context
    from apps.live_control_server.services.graph_run_registry import GraphRunRegistryError
    from apps.live_control_server.services.hosted_native_graph_access import recap_selection_subject

    subject = recap_selection_subject(request_context, request.expected_world_id)
    try:
        _reject_selector_query(request_context)
        result = resolve_ingest_selection_context(run_id, request, operator_subject=subject)
    except ExtractPromoteError as exc:
        return _error_response(exc)
    except GraphRunRegistryError as exc:
        return _error_response(ExtractPromoteError(str(exc), code="ingest_selection_unavailable", status_code=exc.status_code))
    except Exception:
        logger.exception("ingest selection context failed unexpectedly")
        return _error_response(ExtractPromoteError(
            "Selected ingestion context could not be resolved.",
            code="ingest_selection_unavailable", status_code=503,
        ))


    recap_selection_subject(request_context, request.expected_world_id)
    return result


@router.post("/prepare", response_model=ExtractPromotePrepareResponse)
def post_extract_promote_prepare(
    request_context: Request,
    request: ExtractPromotePrepareRequest,
) -> dict[str, Any] | JSONResponse:
    try:
        _reject_selector_query(request_context)
        if not request.managed_world_id:
            raise ExtractPromoteError("An explicit managed World publication target is required.",
                code="publication_target_required", status_code=422)
        from apps.live_control_server.services.extract_promote import _resolve_publication_target
        _resolve_publication_target(request.managed_world_id)
        raise ExtractPromoteError("Classic extract preparation is retired; use current native review.",
            code="classic_extract_prepare_retired", status_code=410)
    except ExtractPromoteError as exc:
        return _error_response(exc)
    except Exception:
        # Log the full traceback server-side; never echo exception text to clients.
        correlation_id = uuid.uuid4().hex[:12]
        logger.exception(
            "extract-promote prepare failed unexpectedly correlation_id=%s",
            correlation_id,
        )
        return _error_response(
            ExtractPromoteError(
                "The extract-promote prepare operation failed unexpectedly.",
                code="extract_promote_internal_error",
                status_code=500,
                diagnostics=[
                    ExtractPromoteDiagnostic(
                        code="internal_error",
                        message=f"Internal error. Reference: {correlation_id}",
                        severity="error",
                    )
                ],
            )
        )


@router.get(
    "/worldbuilding/capabilities",
    response_model=WorldbuildingPublicationCapabilities,
)
def get_worldbuilding_publication_capabilities(
    request_context: Request,
    world_id: str | None = None,
) -> WorldbuildingPublicationCapabilities | JSONResponse:
    """Report configuration without attempting publication or testing reachability."""
    from apps.live_control_server.services import hosted_auth
    from apps.live_control_server.services.agent_graph_auth import enforce_native_graph_gm
    from apps.live_control_server.services.hosted_native_graph_access import require_hosted_plan_world_context

    if hosted_auth.deployment_environment() in hosted_auth.LOCAL_ENVIRONMENTS:
        enforce_native_graph_gm(request_context)
    else:
        require_hosted_plan_world_context(request_context, world_id)
    selectors = request_context.query_params.multi_items()
    if selectors and (not world_id or selectors != [("world_id", world_id)]):
        try:
            _reject_selector_query(request_context)
        except ExtractPromoteError as exc:
            return _error_response(exc)
    reasons = []
    try:
        live_config.world_graph_authority_mode()
    except live_config.WorldGraphAuthorityConfigurationError:
        reasons.append("native_authority_configuration_invalid")
    if live_config.world_graph_authority_database_url() is None:
        reasons.append("native_database_unconfigured")
    result = WorldbuildingPublicationCapabilities(
        configured=not reasons, unavailability_reasons=reasons,
    )
    if hosted_auth.deployment_environment() not in hosted_auth.LOCAL_ENVIRONMENTS:
        require_hosted_plan_world_context(request_context, world_id)
    return result


@router.post(
    "/worldbuilding/prepare",
    response_model=WorldbuildingWritePlanResponse,
)
def post_worldbuilding_write_plan_prepare(
    request_context: Request,
    request: WorldbuildingWritePlanPrepareRequest,
) -> dict[str, Any] | JSONResponse:
    _reject_selector_query(request_context)
    authorize = worldbuilding_evidence_authorizer(
        request_context, getattr(request_context.state, "hosted_build_page_world", ""),
    )
    if authorize is not None:
        authorize()
    return _error_response(ExtractPromoteError(
        "Classic preparation is retired. Use the current World review flow for new changes; retain existing confirmation requests.",
        code="classic_worldbuilding_prepare_retired", status_code=410,
        diagnostics=[ExtractPromoteDiagnostic(code="classic_worldbuilding_prepare_retired",
            message="Use the current World review flow for new changes.", severity="error")],
    ))


@router.post(
    "/worldbuilding/confirm",
    response_model=WorldbuildingWritePlanConfirmReceipt,
)
def post_worldbuilding_write_plan_confirm(
    request_context: Request,
    request: WorldbuildingWritePlanConfirmRequest,
) -> dict[str, Any] | JSONResponse:
    try:
        _reject_selector_query(request_context)
        binding = request.plan.publication_binding
        authorize = worldbuilding_evidence_authorizer(
            request_context, binding.managed_world_id if binding is not None else "",
        )
        if authorize is None:
            response = confirm_worldbuilding(request)
        else:
            response = confirm_worldbuilding(request, authorize_write=authorize)
    except HTTPException:
        raise
    except ExtractPromoteError as exc:
        return _error_response(exc)
    except Exception:
        correlation_id = uuid.uuid4().hex[:12]
        logger.exception(
            "worldbuilding write-plan confirm failed unexpectedly correlation_id=%s",
            correlation_id,
        )
        return _error_response(
            ExtractPromoteError(
                "The worldbuilding write-plan confirm operation failed unexpectedly.",
                code="extract_promote_internal_error",
                status_code=500,
                diagnostics=[
                    ExtractPromoteDiagnostic(
                        code="internal_error",
                        message=f"Internal error. Reference: {correlation_id}",
                        severity="error",
                    )
                ],
            )
        )
    result = response.model_dump(mode="json", by_alias=True)
    if authorize is not None:
        authorize()
    return result


# Dedicated protocol wiring for the two first-World handlers only.
from apps.live_control_server.models.native_first_world_publication import (  # noqa: E402 - pinned first-World section split
    NativeFirstWorldPrepareRequest, NativeFirstWorldPlan,
    NativeFirstWorldConfirmRequest, NativeFirstWorldConfirmReceipt, HistoricalFirstWorldReceipt,
)
from dungeonmind.domain.errors import DungeonMindError  # noqa: E402 - pinned first-World section split
from apps.live_control_server.models.native_first_world_compilation import FirstWorldCompilationError  # noqa: E402 - pinned first-World section split
from apps.live_control_server.services.promotable_ingest_run import PromotableIngestRunError  # noqa: E402 - pinned first-World section split
from graph_memory.worldbuilding_write_plan import WorldbuildingWritePlanError  # noqa: E402 - pinned first-World section split


@router.post(
    "/worldbuilding/first-world/prepare",
    response_model=NativeFirstWorldPlan,
)
def post_first_world_prepare(
    request_context: Request,
    request: NativeFirstWorldPrepareRequest | FirstWorldGraphPrepareRequest,
) -> dict[str, Any] | JSONResponse:
    try:
        _reject_selector_query(request_context)
        from apps.live_control_server.services.native_first_world_publication import prepare_native_first_world
        from apps.live_control_server.services.agent_graph_auth import enforce_native_graph_gm
        from apps.live_control_server.services.hosted_native_graph_access import _hosted_subject

        authorize = first_world_authorizer(request_context)
        if not isinstance(request, NativeFirstWorldPrepareRequest):
            raise ExtractPromoteError("This review protocol is retired. Prepare a new native review.",
                                     code="stale_review_plan", status_code=409)
        principal = (enforce_native_graph_gm(request_context).subject if authorize is None
                     else "hosted_dms:" + _hosted_subject(request_context))
        response = prepare_native_first_world(request, principal_subject=principal, authorize_world=authorize)
    except ExtractPromoteError as exc:
        return _error_response(exc)
    except HTTPException:
        raise
    except (NativeWorldSourceAdmissionError, PromotableIngestRunError, WorldbuildingWritePlanError) as exc:
        return _error_response(ExtractPromoteError(
            "The reviewed source or choices are no longer eligible for this publication.",
            code=exc.code, status_code=exc.status_code,
        ))
    except FirstWorldCompilationError as exc:
        return _error_response(ExtractPromoteError(
            "This exact reviewed effect cannot be published by the native compiler.", code=exc.code, status_code=409,
        ))
    except DungeonMindError as exc:
        code = getattr(exc, "code", "native_first_world_failed")
        return _error_response(ExtractPromoteError(
            "The native publication could not be completed. Retain and retry the exact reviewed request.",
            code=code, status_code=503 if "unavailable" in code or "outcome_unknown" in code else 409,
        ))
    except Exception:
        correlation_id = uuid.uuid4().hex[:12]
        logger.exception(
            "first-world prepare failed unexpectedly correlation_id=%s",
            correlation_id,
        )
        return _error_response(
            ExtractPromoteError(
                "The first-world prepare operation failed unexpectedly.",
                code="extract_promote_internal_error",
                status_code=500,
                diagnostics=[
                    ExtractPromoteDiagnostic(
                        code="internal_error",
                        message=f"Internal error. Reference: {correlation_id}",
                        severity="error",
                    )
                ],
            )
        )
    return response.model_dump(mode="json", by_alias=True)


@router.post(
    "/worldbuilding/first-world/confirm",
    response_model=NativeFirstWorldConfirmReceipt | HistoricalFirstWorldReceipt,
)
def post_first_world_confirm(
    request_context: Request,
    request: NativeFirstWorldConfirmRequest | FirstWorldGraphConfirmRequest,
) -> dict[str, Any] | JSONResponse:
    try:
        _reject_selector_query(request_context)
        from apps.live_control_server.services.native_first_world_publication import confirm_native_first_world
        from apps.live_control_server.services.first_world_graph_publication import recover_historical_first_world
        from apps.live_control_server.services.agent_graph_auth import enforce_native_graph_gm
        from apps.live_control_server.services.hosted_native_graph_access import _hosted_subject

        authorize = first_world_authorizer(request_context)
        if isinstance(request, NativeFirstWorldConfirmRequest):
            principal = (enforce_native_graph_gm(request_context).subject if authorize is None
                         else "hosted_dms:" + _hosted_subject(request_context))
            response = confirm_native_first_world(request, principal_subject=principal, authorize_world=authorize)
        else:
            response = recover_historical_first_world(request, authorize_world=authorize)
    except ExtractPromoteError as exc:
        return _error_response(exc)
    except HTTPException:
        raise
    except (NativeWorldSourceAdmissionError, PromotableIngestRunError, WorldbuildingWritePlanError) as exc:
        return _error_response(ExtractPromoteError(
            "The reviewed source or choices are no longer eligible for this publication.",
            code=exc.code, status_code=exc.status_code,
        ))
    except FirstWorldCompilationError as exc:
        return _error_response(ExtractPromoteError(
            "This exact reviewed effect cannot be published by the native compiler.", code=exc.code, status_code=409,
        ))
    except DungeonMindError as exc:
        code = getattr(exc, "code", "native_first_world_failed")
        return _error_response(ExtractPromoteError(
            "The native publication could not be completed. Retain and retry the exact reviewed request.",
            code=code, status_code=503 if "unavailable" in code or "outcome_unknown" in code else 409,
        ))
    except Exception:
        correlation_id = uuid.uuid4().hex[:12]
        logger.exception(
            "first-world confirm failed unexpectedly correlation_id=%s",
            correlation_id,
        )
        return _error_response(
            ExtractPromoteError(
                "The first-world confirm operation failed unexpectedly.",
                code="extract_promote_internal_error",
                status_code=500,
                diagnostics=[
                    ExtractPromoteDiagnostic(
                        code="internal_error",
                        message=f"Internal error. Reference: {correlation_id}",
                        severity="error",
                    )
                ],
            )
        )
    return response.model_dump(mode="json", by_alias=True)


@router.post("/confirm", response_model=ExtractPromoteConfirmReceipt)
def post_extract_promote_confirm(
    request_context: Request,
    request: ExtractPromoteConfirmRequest,
) -> dict[str, Any] | JSONResponse:
    try:
        _reject_selector_query(request_context)
        response = confirm(request)
    except ExtractPromoteError as exc:
        return _error_response(exc)
    except Exception:
        correlation_id = uuid.uuid4().hex[:12]
        logger.exception(
            "extract-promote confirm failed unexpectedly correlation_id=%s",
            correlation_id,
        )
        return _error_response(
            ExtractPromoteError(
                "The extract-promote confirm operation failed unexpectedly.",
                code="extract_promote_internal_error",
                status_code=500,
                diagnostics=[
                    ExtractPromoteDiagnostic(
                        code="internal_error",
                        message=f"Internal error. Reference: {correlation_id}",
                        severity="error",
                    )
                ],
            )
        )
    return response.model_dump(mode="json", by_alias=True)


# Native WK packets use their own authenticated confirmation; never classic promote.
def _native_recap_operation(body, request, principal, operation):
    from dungeonmind.domain.errors import DungeonMindError, PersistenceUnavailableError
    from worldkeeper.integrations.dungeonmind.record_commit import RecordLookupUnavailable
    from worldkeeper.application.preparation import InvalidWorldChange
    from worldkeeper.application.commit import (
        PreparedChangeIntegrityFailure, PreparedChangeStale, PreparedChangeConflict,
        CommitAuthorityIntegrityFailure, CommittedChangeOutcomeUnknown,
        CommittedChangeVerificationUnavailable, CommittedChangeVerificationIntegrityFailure,
    )
    commit_errors = {
        PreparedChangeIntegrityFailure: (409, "native_recap_prepared_invalid"),
        PreparedChangeStale: (409, "native_recap_commit_stale"),
        PreparedChangeConflict: (409, "native_recap_commit_conflict"),
        CommitAuthorityIntegrityFailure: (503, "native_recap_commit_authority_unavailable"),
        CommittedChangeOutcomeUnknown: (503, "native_recap_commit_outcome_unknown"),
        CommittedChangeVerificationUnavailable: (503, "native_recap_commit_verification_unavailable"),
        CommittedChangeVerificationIntegrityFailure: (409, "native_recap_committed_integrity_failure"),
    }
    try:
        _reject_selector_query(request)
        return operation(body, principal)
    except ExtractPromoteError as exc:
        return _error_response(exc)
    except tuple(commit_errors) as exc:
        status, code = commit_errors[type(exc)]
        detail = {"code": code, "message": str(exc),
                  "retry_original_packet": bool(getattr(exc, "retry_safe", False)),
                  "committed": getattr(exc, "committed", None)}
        for field in ("prepared_change_id", "publication_id", "child_revision_id",
                      "expected_published_revision_id"):
            if hasattr(exc, field):
                detail[field] = getattr(exc, field)
        raise HTTPException(status, detail=detail) from exc
    except RecordLookupUnavailable as exc:
        raise HTTPException(503, detail={"code": "native_recap_commit_authority_unavailable",
                                         "retry_original_packet": True}) from exc
    except PermissionError as exc:
        raise HTTPException(409, detail={"code": "candidate_support_unavailable"}) from exc
    except PersistenceUnavailableError as exc:
        raise HTTPException(503, detail={"code": exc.code, "message": str(exc)}) from exc
    except (ValueError, ApplicationStateError, NativeRecapError, NativeWorldSourceAdmissionError, DungeonMindError, InvalidWorldChange) as exc:
        raise HTTPException(getattr(exc, "status_code", 409), detail={
            "code": getattr(exc, "code", "native_recap_review_refused"),
            "message": str(exc),
        }) from exc


def prepare_native_recap(
    body: NativeRecapPrepareRequest | NativeWorldbuildingPrepareRequest,
    request: Request,
    principal: NativeGraphPrincipal = Depends(native_graph_explorer_dependency),
):
    from apps.live_control_server.services.native_recap_preparation import prepare
    require_explorer_access(principal, body.managed_world_id)
    response = _native_recap_operation(body, request, principal, prepare)
    require_explorer_access(principal, body.managed_world_id)
    return response


def confirm_native_recap(
    body: NativeRecapConfirmRequest,
    request: Request,
    principal: NativeGraphPrincipal = Depends(native_graph_explorer_dependency),
):
    from apps.live_control_server.services.native_recap_preparation import confirm
    require_explorer_access(principal, body.envelope.review.managed_world_id)
    response = _native_recap_operation(body, request, principal, confirm)
    require_explorer_access(principal, body.envelope.review.managed_world_id)
    return response


router.add_api_route(
    "/native-prepare", prepare_native_recap, methods=["POST"],
    route_class_override=StrictJSONRoute,
)
router.add_api_route(
    "/native-confirm", confirm_native_recap, methods=["POST"],
    route_class_override=StrictJSONRoute,
)


def native_worldbuilding_context(
    body: NativeWorldbuildingContextRequest,
    request: Request,
    principal: NativeGraphPrincipal = Depends(native_graph_explorer_dependency),
):
    from apps.live_control_server.services.native_recap_preparation import worldbuilding_review_context

    require_explorer_access(principal, body.managed_world_id)
    response = _native_recap_operation(body, request, principal, worldbuilding_review_context)
    require_explorer_access(principal, body.managed_world_id)
    return response


router.add_api_route(
    "/native-worldbuilding-context", native_worldbuilding_context, methods=["POST"],
    route_class_override=StrictJSONRoute,
)


def native_recap_context(
    body: NativeRecapContextRequest,
    request: Request,
    principal: NativeGraphPrincipal = Depends(native_graph_explorer_dependency),
):
    from apps.live_control_server.services.native_recap_preparation import recap_review_context

    require_explorer_access(principal, body.managed_world_id)
    response = _native_recap_operation(body, request, principal, recap_review_context)
    require_explorer_access(principal, body.managed_world_id)
    return response


router.add_api_route(
    "/native-recap-context", native_recap_context, methods=["POST"],
    route_class_override=StrictJSONRoute,
)
