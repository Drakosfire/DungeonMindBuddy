"""Restore an exact qualified statement prepared against an independently pinned parent."""

from dungeonmind.application.vnext.record_revision import record_revision_id
from dungeonmind.domain.canonical import canonical_sha256
from dungeonmind.application.vnext.records import ParsedEvidenceRef
from worldkeeper.application import contracts as wk

from . import source_statements as mapping
from .record_graph_review import _restore_bound


def decode_statement_review(
    packet: dict,
    *,
    payload: dict,
    parent_revision_id: str,
    parent_header_sha256: str | None,
    evidence: ParsedEvidenceRef,
    source_receipt,
    domain_contract,
    semantic_profile,
    audience_schema: bool,
    converted_intent=None,
    extension=None,
) -> wk.PreparedWorldChange:
    """Bind the review to the validated payload and independently admitted evidence.

    The caller authenticates the envelope, parent and selected passage. This
    check does not authorize dispatch or prove that a write committed.
    """
    clause = payload["clause"]
    proof = payload["proof"]
    source_key = "source_admission_id" if extension is None else "source_evidence_extension_id"
    if (
        set(proof) != {source_key, "evidence_ref_id"}
        or proof["evidence_ref_id"] != evidence.evidence_ref_id
        or evidence.can_open_source is not True
        or evidence.can_highlight_span is not True
        or type(audience_schema) is not bool
    ):
        raise ValueError("statement requires one admitted source span")
    intent = mapping.intent(
        clause["world"], payload, evidence.evidence_ref_id, audience_schema=audience_schema
    )
    prepared = _restore_bound(
        packet,
        publication_id=mapping.publication_id(clause),
        intent=intent,
        source_receipt=source_receipt,
        domain_contract=domain_contract,
        semantic_profile=semantic_profile,
        converted_intent=converted_intent,
        record_extension=extension if converted_intent is None else None,
    )
    if extension is not None and converted_intent is None:
        if (
            extension.extension_id != proof[source_key]
            or extension.source_artifact_id != source_receipt.source_artifact_id
            or extension.source_revision_id != source_receipt.source_revision_id
            or extension.origin != source_receipt.origin
            or extension.body_sha256 != clause["source_sha256"]
            or extension.source_authority_epoch <= source_receipt.source_authority_epoch
        ):
            raise ValueError("statement differs from record extension")
    elif extension is not None:
        if (
            type(prepared.record_parent) is not wk.ConvertedExtensionProof
            or extension.extension_id != converted_intent.extension_id
            or canonical_sha256(extension.model_dump(mode="json")) != converted_intent.extension_sha256
            or extension.original_admission_id != converted_intent.publication_id
            or extension.original_admission_sha256 != converted_intent.admission_sha256
            or extension.source_authority_epoch > converted_intent.source_epoch
        ):
            raise ValueError("statement differs from converted extension")
    elif converted_intent is not None and type(prepared.record_parent) is not wk.ConvertedPassageProof:
        raise ValueError("statement requires original admission proof")
    selected_receipt = extension or source_receipt
    publication = selected_receipt.publication_receipt
    origin = source_receipt.origin
    if converted_intent is None:
        if (
            parent_header_sha256 is None
            or prepared.record_parent.header_sha256 != parent_header_sha256
            or record_revision_id(parent_header_sha256) != parent_revision_id
            or record_revision_id(publication.header_sha256) != publication.published_revision_id
            or (
                publication.published_revision_id == parent_revision_id
                and publication.header_sha256 != parent_header_sha256
            )
        ):
            raise ValueError("statement review differs from the parent or source")
    elif (
        parent_header_sha256 is not None
        or converted_intent.parent_revision_id != parent_revision_id
        or converted_intent.evidence_ref_id != evidence.evidence_ref_id
    ):
        raise ValueError("statement differs from converted selection")
    if (
        prepared.expected_parent_revision_id != parent_revision_id
        or publication.publication_id != proof[source_key]
        or origin is None
        or clause["logical_source"] != {"namespace": origin.namespace, "object_id": origin.object_id}
        or source_receipt.source_artifact_id != evidence.source_artifact_id
        or source_receipt.source_revision_id != evidence.source_revision_id
    ):
        raise ValueError("statement review differs from the parent or source")
    selected = [b for b in selected_receipt.bindings if b.evidence_ref_id == evidence.evidence_ref_id]
    if len(selected) != 1 or selected[0].span_id != evidence.source_span_ref_id:
        raise ValueError("statement review requires the selected source binding")
    witness = wk.PreparedEvidenceWitness(
        evidence_ref_id=evidence.evidence_ref_id,
        source_artifact_id=evidence.source_artifact_id,
        source_revision_id=evidence.source_revision_id,
        evidence_role=evidence.evidence_role,
        locator=evidence.locator,
        uri=evidence.uri,
        source_locator=evidence.source_locator,
        line_ref=evidence.line_ref,
        source_span_ref_id=evidence.source_span_ref_id,
    )
    if prepared.evidence_witnesses != (witness,):
        raise ValueError("statement review differs from selected evidence")
    return prepared
