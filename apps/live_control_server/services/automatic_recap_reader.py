"""Run saved recaps under the document worker's exclusive work lease."""

from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from apps.live_control_server.models.build_recap_launch import BuildRecapLaunchRequest
from apps.live_control_server.services.build_recap_launch import launch_build_recap, recover_build_recap_launch
from apps.live_control_server.services.graph_run_registry import GraphRunRegistryError, update_extraction_run_status
from apps.live_control_server.services.managed_world_graph_projection import resolve_managed_world_binding
from apps.live_control_server.services.recap_ingest_context import resolve_verified_recap_campaign
from graph_memory.ingestion.extraction_run import ExtractionRunStatus


MAX_RECAP_READER_ATTEMPTS = 3
_RETRYABLE_RECAP_FAILURES = {"interrupted_reader", "model", "extraction", "incomplete"}
_INTERRUPTED_RECAP_STAGES = {
    ExtractionRunStatus.DRAFT, ExtractionRunStatus.PREPARED,
    ExtractionRunStatus.EXTRACTED, ExtractionRunStatus.VALIDATED,
}


def recap_reader_can_retry(run):
    # An INCOMPLETE run with uncertain evidence retention requires reconciliation.
    return run.status == ExtractionRunStatus.FAILED and run.lineage.get("failure_kind") in _RETRYABLE_RECAP_FAILURES


def recap_reader_request_id(work, binding_version, attempt):
    return uuid5(
        NAMESPACE_URL,
        f"dungeonbuddy:recap-reader:{work.work_id}:{work.context_sha256}:{binding_version}:{attempt}",
    )


def recover_recap_reader_run(root, work, binding_version, attempt):
    try:
        return recover_build_recap_launch(
            root, request_id=recap_reader_request_id(work, binding_version, attempt),
            document_id=work.source_id, managed_world_id=work.world_id, automatic=True,
        )
    except GraphRunRegistryError as exc:
        if exc.status_code != 404:
            raise
        return None


def read_saved_recap_run(root: Path, work, saved, *, is_current):
    """Read or recover the retained result without repeating an interrupted request."""
    campaign = saved.metadata.recap_campaign_id
    session = saved.metadata.recap_session
    revision = saved.revision
    if (
        campaign is None or campaign != work.campaign_id or session is None
        or saved.page.status != "active" or revision is None
        or revision.work_revision_id != work.revision_id
        or revision.content_sha256 != work.content_sha256 or not is_current()
    ):
        return None

    context = resolve_verified_recap_campaign(managed_world_id=work.world_id, campaign_id=campaign)
    binding_version = context.binding_version
    for attempt in range(1, MAX_RECAP_READER_ATTEMPTS + 1):
        run = recover_recap_reader_run(root, work, binding_version, attempt)
        if run is not None:
            if recap_reader_can_retry(run):
                continue
            if run.status not in _INTERRUPTED_RECAP_STAGES:
                return run
            # A previous process owned the lease for this attempt. Recover the
            # run for inspection and let a later pass use a new request ID.
            update_extraction_run_status(
                root, run.run_id, status=ExtractionRunStatus.FAILED, expected_revision=run.revision,
                lineage={**run.lineage, "failure_kind": "interrupted_reader"},
            )
            return None

        def authorize():
            binding = resolve_managed_world_binding(work.world_id)
            if not is_current() or (binding.native_world_id, binding.binding_version) != (
                context.native_world_id, context.binding_version,
            ):
                raise GraphRunRegistryError("Saved recap source or World binding changed", status_code=409)

        authorize()
        run = launch_build_recap(root, BuildRecapLaunchRequest(
            request_id=recap_reader_request_id(work, binding_version, attempt), document_id=work.source_id,
            managed_world_id=work.world_id, campaign_id=campaign, session=session,
            expected_revision=saved.page.object_revision, expected_content_sha256=work.content_sha256,
        ), authorize=authorize, automatic=True)
        return None if attempt < MAX_RECAP_READER_ATTEMPTS and recap_reader_can_retry(run) else run

    return run
