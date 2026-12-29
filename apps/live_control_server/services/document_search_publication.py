"""Publish ordinary saved Pages from durable App work without running Graph."""

from collections.abc import Callable
from pathlib import Path

from application_state.ingest.document_search_work import DocumentSearchWork, complete_document_search_work
from .managed_world_graph_projection import resolve_managed_source_identity
from .saved_page_passages import publish_page_passages


def publish_pending_page(
    root: Path, work: DocumentSearchWork, *, authorize_world: Callable[[str], None],
) -> bool:
    """Return true only for a complete publication acknowledged against this save."""
    if work.document_class == "recap" or work.recap_session is not None:
        raise ValueError("Recap publication requires session authority")

    def check_world(selected: str) -> None:
        if selected != work.world_id:
            raise PermissionError("Unexpected publication World")
        authorize_world(selected)
        binding = resolve_managed_source_identity(selected)
        if (binding.native_world_id, binding.binding_version) != (work.native_world_id, work.binding_version):
            raise PermissionError("Publication binding changed")

    result = publish_page_passages(
        root, str(work.source_id), world_id=work.world_id, revision=work.object_revision,
        digest=work.content_sha256, campaign=work.campaign_id, authorize_world=check_world,
    )
    if not result.complete or not result.evidence:
        return False
    check_world(work.world_id)
    return complete_document_search_work(work)
