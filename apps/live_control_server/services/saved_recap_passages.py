"""Publish the committed recap binding without requesting semantic extraction."""

from collections.abc import Callable
from pathlib import Path

from application_state.ingest.document_search_work import DocumentSearchWork, complete_document_search_work
from application_state.source.service import get_source_revision_metadata
from ..integrations.dungeonmind import native_world_source_admission as pages
from . import native_recap_source_admission as admission
from .recap_ingest_context import resolve_recap_source_scope
from .source_artifact_registry import create_recap_source_artifact_from_workspace_document


def publish_pending_recap(
    root: Path, work: DocumentSearchWork, *, authorize_world: Callable[[str], None],
) -> bool:
    """Only the saved campaign/session can authorize a typed recap publication."""
    campaign, session = work.recap_campaign_id, work.recap_session
    if not campaign or not session:
        return False
    world = work.world_id
    document = str(work.source_id)
    authorize_world(world)
    snapshot, _, _, _, binding = pages._load_exact_snapshot(
        root, document, work.object_revision, work.content_sha256, expected_campaign_id=work.campaign_id,
    )
    record = snapshot.record
    if ((record.world_id, record.recap_campaign_id, record.recap_session) != (world, campaign, session)
            or (binding.native_world_id, binding.binding_version) != (work.native_world_id, work.binding_version)):
        return False

    def check():
        authorize_world(world)
        pages._require_source_binding(root, world, binding)

    scope = resolve_recap_source_scope(managed_world_id=world, campaign_id=campaign)
    if (scope.native_world_id, scope.binding_version) != (binding.native_world_id, binding.binding_version):
        return False
    with pages.saved_source_write_fence(root, snapshot, binding, check):
        pages._ensure_native_source_space(
            pages._repository(), world, work.native_world_id, authorize_world=authorize_world,
        )
        artifact = create_recap_source_artifact_from_workspace_document(
            root, document_id=document, expected_revision=work.object_revision,
            expected_content_sha256=work.content_sha256, managed_world_id=world,
            native_world_id=work.native_world_id, campaign_id=campaign, session_id=f"session-{session}",
            authorize=check,
        )
        revision, = get_source_revision_metadata(
            bindings=[(artifact.source_artifact_id, work.content_sha256)], world_id=work.native_world_id,
        )
        selection = admission.SourceSelection(
            source_artifact_id=artifact.source_artifact_id, source_revision_id=revision.source_revision_id,
            content_sha256=work.content_sha256,
        )
        delivery = dict(actor="buddy:page-search", authority_basis="committed_page", accept_record=True)
        check()
        status = admission.admit(root, context=scope, selection=selection, session=session, authorize_write=check, **delivery)
        if status.state != "admitted":
            return False
        _, saved, _ = admission._load(status.run_id, world, campaign, session)
        command, = [item for item in saved.commands if item.request["expected_parent_revision_id"]
                    == status.native_receipt.publication_receipt.expected_parent_revision_id]
        if not any(
            tag["payload"].get("context_type") == "recap_passage_coverage"
            and tag["payload"].get("complete") is True
            for tag in command.request["spans"][0]["domain_metadata"]
        ):
            return False
        check()
    return complete_document_search_work(work)
