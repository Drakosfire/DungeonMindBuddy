"""Keep a creature's selected PDF regions and extracted text on the same review."""

from datetime import datetime
from hashlib import sha256

from dungeonmind.application.vnext import open_admitted_native_text
from dungeonmind.application.vnext.native_pdf_access import open_native_pdf_region
from dungeonmind.contracts.vnext.common import LabelsAllVisibility
from dungeonmind.contracts.vnext.native_source import (
    NativeTextEvidenceSpanRequestV1, NativeTextSourceAdmissionV1, NativeTextSourceOriginV1,
)
from dungeonmind.infrastructure.postgres.record_admission import RecordAdmissionSelection
from dungeonmind.infrastructure.postgres.record_passage import open_record_passage_if_active

from application_state.errors import ApplicationStateConflictError
from graph_memory.vnext.domain_runtime import GM_LABEL, resolve_dungeonbuddy_descriptors
from ..integrations.dungeonmind import native_registry_source as native
from ..integrations.dungeonmind import record_document_source as records
from . import automatic_record_document as document
from . import record_pdf_evidence as pdf
from .build_pdf_region_render import request_pdf_tools
from .native_pdf_evidence import (
    PDF_REGION_TEXT_CLIENT_REF, pdf_region_text_admission_id, pdf_region_text_evidence_id,
)


def _origin(region):
    return NativeTextSourceOriginV1(
        namespace="dungeonbuddy.pdf-region", object_id=pdf_region_text_admission_id(region),
        revision_id=region.source_revision_id,
    )


def _admit(repo, bound, head, region, created_at, read_text, check):
    space = head.space_id
    origin = _origin(region)
    key = origin.object_id
    receipt = records.receipt(repo, space, key, check)
    if receipt is None:
        check()
        data = open_native_pdf_region(
            region, authorized_space_id=space, audience=frozenset(), declared_labels=frozenset(),
            load=repo.get_native_pdf_source,
        )
        if data is None:
            raise ApplicationStateConflictError("Reviewed PDF is unavailable")
        text = read_text(data, region)
        check()
        if not text.strip():
            return head, None
        encoded = text.encode()
        digest = sha256(encoded).hexdigest()
        request = NativeTextSourceAdmissionV1(
            space_id=space, admission_id=key, expected_parent_revision_id=head.revision_id,
            created_at=created_at, body_text=text, expected_body_sha256=digest,
            source_classification="dungeonbuddy.source:worldbuilding", authority="derived",
            visibility=LabelsAllVisibility(labels=[GM_LABEL]), origin=origin,
            spans=[NativeTextEvidenceSpanRequestV1(
                client_ref=PDF_REGION_TEXT_CLIENT_REF, evidence_role="support", start_byte=0,
                end_byte=len(encoded), expected_slice_sha256=digest,
            )],
        )
        domain, profile = resolve_dungeonbuddy_descriptors(
            domain_ref=head.domain_contract_ref, profile_ref=head.semantic_profile_ref,
        )
        def still_available():
            # Core repeats this callback after acquiring the source epoch lock.
            # A withdrawal during extraction must prevent the derived write.
            check()
            if open_native_pdf_region(
                region, authorized_space_id=space, audience=frozenset(), declared_labels=frozenset(),
                load=repo.get_native_pdf_source,
            ) != data:
                raise ApplicationStateConflictError("The reviewed PDF changed during extraction")

        receipt = records.publish(
            repo, request, domain, profile, still_available, lambda: pdf.guard(bound, check),
        )
        head = pdf.current(repo, space, check)
        if head is None or head.revision_id != receipt.publication_receipt.published_revision_id:
            raise ApplicationStateConflictError("The World changed during PDF text admission")
    evidence_id = pdf_region_text_evidence_id(space, region)
    if (
        receipt.origin != origin
        or receipt.publication_receipt.space_id != space
        or receipt.publication_receipt.publication_id != key
        or len(receipt.bindings) != 1
        or receipt.bindings[0].client_ref != PDF_REGION_TEXT_CLIENT_REF
        or receipt.bindings[0].evidence_ref_id != evidence_id
    ):
        raise ApplicationStateConflictError("The reviewed PDF passage changed")
    return head, evidence_id


def register(repo, bound, head, regions, draft, check):
    created_at = datetime.fromisoformat(draft.updated_at)
    head, ids, reviewed = pdf.register(repo, bound, head, regions, created_at, check)
    _, read_text = request_pdf_tools()
    passages = []
    for region in reviewed:
        head, evidence = _admit(repo, bound, head, region, created_at, read_text, check)
        if evidence is not None:
            passages.append(evidence)
    return head, ids, reviewed, tuple(passages)


def selected_text(repo, head, review, check):
    space, revision = head.space_id, head.revision_id
    reviewed = {pdf_region_text_evidence_id(space, region): region for region in review.pdf_regions}
    for key in review.stored_region_evidence_ids:
        origin = _origin(reviewed[key])
        receipt = records.receipt(repo, space, origin.object_id, check)
        if receipt is None or receipt.origin != origin:
            raise ApplicationStateConflictError("The reviewed PDF text origin changed")

        def allowed(_, selected, rid, evidence):
            check()
            return (selected, rid, evidence) == (space, revision, key)

        with open_record_passage_if_active(
            repo.record_database, space_id=space, revision_id=revision, evidence_ref_id=key,
            authorize=allowed, project=document.projection, source_projection=native.project_current_document_sources,
        ) as selected:
            if selected is None or selected.head != head:
                raise ApplicationStateConflictError("The PDF review changed")
            opened = open_admitted_native_text(selected.access, key)
            if (opened.status != "available" or opened.source_artifact_id != receipt.source_artifact_id
                    or opened.source_revision_id != receipt.source_revision_id
                    or opened.span_start_byte != 0 or opened.span_end_byte != len(opened.body_text.encode())
                    or opened.body_sha256 != opened.span_sha256):
                raise ApplicationStateConflictError("The exact reviewed PDF passage is unavailable")
            pin = RecordAdmissionSelection(
                space, revision, head.source_epoch, origin.object_id, key,
                opened.source_artifact_id, opened.source_revision_id, opened.body_sha256,
            )
        yield pin

def verify_reply(repo, bound, review, check, *, verified_epoch=None):
    """An allocation alone cannot grant access to the reviewed PDF or its text."""
    space = bound["native_world_id"]
    head = pdf.current(repo, space, check)
    if head is None:
        raise ApplicationStateConflictError("The reviewed storage changed")
    if head.source_epoch != verified_epoch:
        for region in review.pdf_regions:
            if open_native_pdf_region(
                region, authorized_space_id=space, audience=frozenset(), declared_labels=frozenset(),
                load=repo.get_native_pdf_source,
            ) is None:
                raise ApplicationStateConflictError("The reviewed PDF is unavailable")
        tuple(selected_text(repo, head, review, check))
        key = review.source_evidence_id

        def allowed(_, selected, rid, evidence):
            check()
            return (selected, rid, evidence) == (space, head.revision_id, key)

        with open_record_passage_if_active(
            repo.record_database, space_id=space, revision_id=head.revision_id, evidence_ref_id=key,
            authorize=allowed, project=document.projection, source_projection=native.project_current_document_sources,
        ) as selected:
            if selected is None or selected.head != head:
                raise ApplicationStateConflictError("The creature source changed")
            opened = open_admitted_native_text(selected.access, key)
            if (opened.status != "available" or opened.source_artifact_id != review.source_artifact_id
                    or opened.source_revision_id != review.source_revision_id
                    or opened.body_sha256 != review.body_sha256):
                raise ApplicationStateConflictError("The reviewed creature source is unavailable")
        if pdf.current(repo, space, check) != head:
            raise ApplicationStateConflictError("Source authority changed during verification")
    check()
