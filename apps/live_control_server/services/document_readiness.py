"""Explicit processing of enrolled Build documents. Reserve processing in the same transaction as readiness."""

from typing import Literal
from uuid import UUID

from application_state.errors import ApplicationStateValidationError
from application_state.ingest.document_work import DocumentRevisionWork, schedule_verified_page
from apps.live_control_server.services import recap_ingest_context
from graph_memory.extraction.worldbuilding_extraction_profile import WORLDBUILDING_PROFILE


def _validate_worldbuilding_class(document_class: str | None) -> None:
    if WORLDBUILDING_PROFILE.admits(
        source_domain="worldbuilding", document_class=document_class, session_id=None,
    ):
        raise ApplicationStateValidationError("Choose a supported Worldbuilding document class before processing")


def processing_profile(recap: bool) -> str:
    if recap:
        from graph_memory.extraction.recap_extraction_profile import resolve_legacy_graph_extraction_profile
        from graph_memory.extraction.bounded_recap_execution import DEEPSEEK_MODEL
        name, version = resolve_legacy_graph_extraction_profile("category_baseline")
        return f"{name}@{version}:{DEEPSEEK_MODEL}"
    from graph_memory.extraction.worldbuilding_extraction_profile import (
        WORLDBUILDING_PROFILE_ID, WORLDBUILDING_PROFILE_VERSION,
    )
    return f"{WORLDBUILDING_PROFILE_ID}@{WORLDBUILDING_PROFILE_VERSION}"


class CorpusProfileRequired(ValueError):
    """The selected World cannot publish directed corpus links."""


def request_processing(
    *, world_id: str, document_id: str, expected_revision: int,
    expected_content_sha256: str, kind: Literal["worldbuilding", "recap"],
    campaign_id: str | None = None, session: int | None = None,
    request_id: UUID | None = None, subject: str | None = None, binding_token: str | None = None,
) -> DocumentRevisionWork:
    """Caller must authorize processing in this World before invoking this service.

    Resolve membership outside the App transaction. The worker's independent
    target checks still apply when the queued request eventually executes.
    """
    if type(expected_revision) is not int or expected_revision < 1:
        raise ApplicationStateValidationError("An acknowledged revision is required")
    recap_binding = None
    if kind == "recap":
        if not campaign_id or type(session) is not int or not 1 <= session <= 2147483647:
            raise ApplicationStateValidationError("A campaign and session are required")
        binding = recap_ingest_context.resolve_verified_recap_campaign(
            managed_world_id=world_id, campaign_id=campaign_id,
        )
        recap_binding = (binding.native_world_id, binding.binding_version)
    elif kind != "worldbuilding" or session is not None:
        raise ApplicationStateValidationError("Invalid processing target")
    if request_id is not None:
        from apps.live_control_server.services.managed_world_graph_projection import resolve_managed_world_binding
        from application_state.errors import ApplicationStateConflictError
        if kind == "worldbuilding":
            binding = resolve_managed_world_binding(world_id)
        if binding_token != recap_ingest_context.recap_binding_token(binding):
            raise ApplicationStateConflictError("World binding changed")
        recap_binding = (binding.native_world_id, binding.binding_version)
    from .corpus_worker import PROFILE, supports_topology
    validate_new = None
    import os
    active = os.environ.get("DMB_CORPUS_READER") == "v1.1"
    profile = processing_profile(kind == "recap")
    if active and subject and request_id and binding_token:
        from dataclasses import asdict
        from . import automatic_record_document as records
        from ..integrations.dungeonmind import native_registry_source as native
        repo = native.repository()
        head = records.current(repo, asdict(binding))
        if head is not None:
            profile = PROFILE
            if not supports_topology(repo, binding.native_world_id, head):
                def validate_new():
                    raise CorpusProfileRequired("Upgrade the World profile before extraction")
    return schedule_verified_page(
        request_id=request_id, subject=subject, binding=binding_token, profile=profile, validate_new=validate_new,
        world_id=world_id, document_id=UUID(document_id), expected_revision=expected_revision,
        expected_content_sha256=expected_content_sha256, campaign_id=campaign_id, session=session,
        recap_binding=recap_binding, validate_worldbuilding_class=_validate_worldbuilding_class,
    )
