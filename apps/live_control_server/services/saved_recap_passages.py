"""Publish the committed recap binding without requesting semantic extraction."""

from collections import defaultdict
from collections.abc import Callable, Mapping
from pathlib import Path

from psycopg.conninfo import make_conninfo

from dungeonmind.infrastructure.postgres.record_admission import RecordAdmissionSelection
from dungeonmind.infrastructure.postgres.record_head import read_record_head_if_active
from dungeonmind.infrastructure.postgres.record_source_catalog import open_record_source_catalog_if_active

from graph_memory.vnext.domain_runtime import GM_LABEL, resolve_dungeonbuddy_descriptors
from application_state.cli import assert_connection_at_head
from application_state.config import load_runtime_dsn
from application_state.ingest import service as ingest
from application_state.ingest.document_search_work import DocumentSearchWork, complete_document_search_work
from application_state.source import repository as sources
from application_state.source.service import get_source_revision_metadata
from application_state.source.types import SourceRevisionMetadata
from application_state.unit_of_work import unit_of_work
from ..integrations.dungeonmind import native_world_source_admission as pages
from ..integrations.dungeonmind import native_registry_source as native
from ..integrations.dungeonmind.native_recap_source_admission import _recap_source_spans
from . import native_recap_source_admission as admission
from .automatic_record_document import _register_intervals
from .recap_ingest_context import resolve_recap_source_scope
from .source_artifact_registry import (
    build_recap_document_source_identity,
    create_recap_source_artifact_from_workspace_document,
)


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
    if work.binding_recheck:
        _reject_stale_recap_binding(work, campaign, session)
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
        _refresh_passages(status, command, snapshot.markdown, check)
        check()
    return complete_document_search_work(work)


def _recap_source_key(work: DocumentSearchWork, campaign: str, session: int) -> tuple[str, str]:
    _, _, artifact_id = build_recap_document_source_identity(
        document_id=str(work.source_id), document_revision=work.object_revision, content_sha256=work.content_sha256,
        managed_world_id=work.world_id, native_world_id=work.native_world_id,
        campaign_id=campaign, session_id=f"session-{session}",
    )
    return artifact_id, work.content_sha256


def _retained_selection(
    revisions: list[SourceRevisionMetadata], campaign: str, session: int,
) -> admission.SourceSelection | None:
    if len(revisions) != 1:
        return None
    revision, = revisions
    if (revision.source_domain, revision.campaign_id, revision.session_id) != ("recap", campaign, f"session-{session}"):
        return None
    return admission.SourceSelection(
        source_artifact_id=revision.source_artifact_id, source_revision_id=revision.source_revision_id,
        content_sha256=revision.content_sha256,
    )


def _reject_stale_recap_binding(work: DocumentSearchWork, campaign: str, session: int) -> None:
    revisions = get_source_revision_metadata(
        bindings=[_recap_source_key(work, campaign, session)], world_id=work.native_world_id,
    )
    selection = _retained_selection(revisions, campaign, session)
    if selection is not None:
        admission.reject_stale_retained_binding(
            world=work.world_id, native_world=work.native_world_id, campaign=campaign, session=session,
            binding_version=work.binding_version, selection=selection,
        )


def stale_recap_bindings(work_items: list[DocumentSearchWork]) -> list[DocumentSearchWork]:
    """Prove old binding-only work can defer without loading saved text."""
    requests = []
    for work in work_items:
        campaign, session = work.recap_campaign_id, work.recap_session
        if work.binding_recheck and campaign and session:
            key = (work.native_world_id, *_recap_source_key(work, campaign, session))
            requests.append((work, campaign, session, key))
    if not requests:
        return []

    selected = []
    with unit_of_work(make_conninfo(load_runtime_dsn(), connect_timeout=2)) as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        # This speculative read runs between fresh-save hint checks.
        conn.execute("SET LOCAL statement_timeout = '750ms'")
        assert_connection_at_head(conn)
        matches = defaultdict(list)
        for row in sources.get_source_revision_metadata_by_world(
            conn, bindings=list(dict.fromkeys(key for _, _, _, key in requests)),
        ):
            matches[(row.world_id, row.source_artifact_id, row.content_sha256)].append(row)
        for work, campaign, session, key in requests:
            selection = _retained_selection(matches[key], campaign, session)
            if selection is None:
                continue
            run_id = admission.retained_binding_run_id(
                world=work.world_id, native_world=work.native_world_id, campaign=campaign, session=session,
                selection=selection,
            )
            selected.append((work, campaign, session, run_id))
        runs = ingest.read_extraction_runs_by_id(conn, list({item[3] for item in selected}))
    stale = []
    for work, campaign, session, run_id in selected:
        run = runs.get(run_id)
        if run is None:
            continue
        try:
            admission._retained_record(run, work.world_id, campaign, session, expected_binding_version=work.binding_version)
        except admission.RetainedRecapBindingMismatch:
            stale.append(work)
    return stale


def _refresh_passages(status, command, markdown, check):
    """Extend older admissions under the saved Page fence. Never rewrite their receipt."""
    stored = command.resolve(markdown).spans
    expected = _recap_source_spans(markdown, markdown.encode(), status.app_body_sha256)
    if expected == stored:
        return
    if expected[0] != stored[0]:
        raise ValueError("Recap coverage or substantive extent changed")
    # Only primary ranges are required for coverage. Leave existing optional
    # adjacent windows intact, even when their boundaries would now differ.
    spans = [s for s in expected[1:] if s.domain_metadata[0].payload["context_type"] == "recap_passage"]
    repo = native.repository()
    space = status.native_world_id

    def allowed():
        check()
        return True

    def refresh():
        head = read_record_head_if_active(
            repo.record_database, space_id=space, expected_revision_id=None,
            authorize=lambda _, selected, rev: selected == space and rev is None and allowed(),
        )
        if head is None:
            raise ValueError("Recap refresh requires Core record storage")
        return head

    head = refresh()
    receipt = status.native_receipt
    pin = RecordAdmissionSelection(
        space, head.revision_id, head.source_epoch, status.admission_id,
        receipt.bindings[0].evidence_ref_id, receipt.source_artifact_id,
        receipt.source_revision_id, status.app_body_sha256,
    )
    pin, refs = _register_intervals(repo, pin, spans, allowed=allowed, refresh=refresh, role="context")
    # Interval readback verifies byte ranges, digests and roles. Also require
    # the exact planned/played metadata before acknowledging this generation.
    domain, _ = resolve_dungeonbuddy_descriptors(domain_ref=command.domain_ref, profile_ref=command.profile_ref)
    access = open_record_source_catalog_if_active(
        repo, space_id=space, revision_id=pin.revision_id, domain_contract=domain,
        audience_labels=(GM_LABEL,), evidence_ref_ids=tuple(refs.values()),
        authorize=lambda _, selected, revision: (selected, revision) == (space, pin.revision_id) and allowed(),
    )
    for span in spans:
        evidence = access.parsed.get_evidence(refs[span.client_ref]) if access else None
        if (evidence is None or evidence.source_artifact_id != pin.source_artifact_id
                or evidence.source_revision_id != pin.source_revision_id
                or evidence.evidence_role != "context" or len(evidence.domain_metadata) != 1):
            raise ValueError("Recap passage identity differs")
        actual, = evidence.domain_metadata
        required, = span.domain_metadata
        if (actual.schema_term != required.schema_term or not isinstance(actual.payload, Mapping)
                or actual.payload.get("planned") is not required.payload["planned"]
                or dict(actual.payload) != required.payload):
            raise ValueError("Recap passage authority differs")
