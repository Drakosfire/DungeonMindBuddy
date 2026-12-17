"""Explicit processing of enrolled Build documents. No HTTP activation in R2."""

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


def request_processing(
    *, world_id: str, document_id: str, expected_revision: int,
    expected_content_sha256: str, kind: Literal["worldbuilding", "recap"],
    campaign_id: str | None = None, session: int | None = None,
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
    return schedule_verified_page(
        world_id=world_id, document_id=UUID(document_id), expected_revision=expected_revision,
        expected_content_sha256=expected_content_sha256, campaign_id=campaign_id, session=session,
        recap_binding=recap_binding, validate_worldbuilding_class=_validate_worldbuilding_class,
    )
