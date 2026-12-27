"""Closed journal encoding for Graph changes prepared directly on their source child."""

from __future__ import annotations

from dataclasses import asdict, fields
import json
from typing import get_type_hints

from dungeonmind.domain.canonical import canonical_sha256
from worldkeeper.application import contracts as wk
from worldkeeper.integrations.dungeonmind import compile_prepared_change_to_dungeonmind

from . import registry_standing_consumer as wire

CODEC = "dmb_graph_record_review_v1"
CONVERTED_CODEC = "dmb_statement_converted_passage_v1"
EXTENSION_CODEC = "dmb_statement_converted_extension_v1"
_FIELDS = (
    "prepared_change_id",
    "dungeonmind_publication_id",
    "prepared_at",
    "space_id",
    "producer",
    "expected_parent_revision_id",
    "domain_contract_ref",
    "semantic_profile_ref",
    "evidence_witnesses",
    "prepared_operations",
    "prospective_handles",
    "compiled_plan_digest",
    "warnings",
    "_domain_contract_json",
    "_semantic_profile_json",
)


def _proof_type():
    proof = getattr(wk, "RecordParentProof", None)
    if proof is None:
        raise ValueError("record reviews require WorldKeeper record support")
    if {f.name for f in fields(wk.PreparedWorldChange)} != {
        *_FIELDS,
        "parent_graph_payload_sha256",
        "record_parent",
    }:
        raise ValueError("unsupported WorldKeeper review fields")
    return proof


def _format(converted, extended, document=False, pdf=False):
    if pdf:
        if document or converted or extended:
            raise ValueError("Ambiguous PDF packet")
        return "dmb_pdf_review_v1", wk.PdfPassageProof
    if document:
        if converted or extended:
            raise ValueError("Ambiguous document packet")
        return "dmb_automatic_document_v1", wk.DocumentPassageProof
    if not converted:
        return CODEC, _proof_type()
    if extended:
        return EXTENSION_CODEC, wk.ConvertedExtensionProof
    return CONVERTED_CODEC, wk.ConvertedPassageProof


def encode_record_review(prepared: wk.PreparedWorldChange, *, converted=False, document=False, pdf=False) -> dict:
    """Encode a sealed record plan. Do not reinterpret a signed snapshot packet."""
    if type(prepared) is not wk.PreparedWorldChange:
        raise ValueError("record preparation required")
    schema, proof_type = _format(
        converted, converted and type(prepared.record_parent) is wk.ConvertedExtensionProof, document, pdf
    )
    if type(prepared.record_parent) is not proof_type or prepared.parent_graph_payload_sha256 is not None:
        raise ValueError("record preparation required")
    # WorldKeeper seals the compiled operations, but these review-only fields
    # are outside that digest. Graph preparation produces sorted creation
    # handles and no warnings. Refuse an unfamiliar review shape.
    handles = tuple(
        sorted(
            op.client_op_id
            for op in prepared.prepared_operations
            if isinstance(op, wk.CreateObject)
        )
    )
    if prepared.warnings or prepared.prospective_handles != tuple(
        wk.ProspectiveHandle(key) for key in handles
    ):
        raise ValueError("unexpected Graph review annotations")
    compile_prepared_change_to_dungeonmind(prepared)
    return {
        "schema": schema,
        "parent": asdict(prepared.record_parent),
        "fields": {key: wire._encode(getattr(prepared, key)) for key in _FIELDS},
    }


def _restore(packet: dict, *, converted=False, extended=False, document=False, pdf=False) -> wk.PreparedWorldChange:
    schema, proof_type = _format(converted, extended, document, pdf)
    if (
        type(packet) is not dict
        or set(packet) != {"schema", "parent", "fields"}
        or packet["schema"] != schema
        or type(packet["parent"]) is not dict
        or type(packet["fields"]) is not dict
        or set(packet["fields"]) != set(_FIELDS)
    ):
        raise ValueError("invalid record review envelope")
    try:
        values = {key: wire._decode(packet["fields"][key]) for key in _FIELDS}
        hints = get_type_hints(wk.PreparedWorldChange)
        if not all(wire._matches(value, hints[key]) for key, value in values.items()):
            raise ValueError("invalid record review field type")
        prepared = wk.PreparedWorldChange(
            **values,
            parent_graph_payload_sha256=None,
            record_parent=proof_type(**packet["parent"]),
        )
        # Recompilation checks the sealed plan. Exact re-encoding catches lossy inputs.
        if wire.canonical(encode_record_review(prepared, converted=converted, document=document, pdf=pdf)) != wire.canonical(packet):
            raise ValueError("lossy record review")
        return prepared
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError) as exc:
        raise ValueError("invalid record review") from exc


def restore_pdf_review(packet):
    return _restore(packet, pdf=True)


def restore_document_review(packet):
    """Recompile only the worker's explicit document proof format."""
    return _restore(packet, document=True)


def _restore_bound(
    packet: dict,
    *,
    publication_id: str,
    intent: wk.WorldChangeIntent,
    source_receipt,
    domain_contract,
    semantic_profile,
    converted_intent=None,
    record_extension=None,
) -> wk.PreparedWorldChange:
    """Verify the sealed operations and publication independently of parent policy."""
    from dungeonmind.contracts.vnext.native_source import (
        NativeSourceAdmissionReceiptV1, NativeSourceAdmissionReceiptV2,
    )

    converted = converted_intent is not None
    if converted:
        from dungeonmind.application.vnext.converted_passage import ConvertedExtensionIntent

        extended = isinstance(converted_intent, ConvertedExtensionIntent)
    else:
        extended = False
    prepared = _restore(packet, converted=converted, extended=extended)
    if record_extension is not None:
        from dungeonmind.application.vnext.record_extension_receipt import RecordExtensionReceipt

        if (
            converted or type(record_extension) is not RecordExtensionReceipt
            or type(source_receipt) not in (NativeSourceAdmissionReceiptV1, NativeSourceAdmissionReceiptV2)
            or record_extension.original_admission_id != source_receipt.publication_receipt.publication_id
            or record_extension.original_admission_sha256 != canonical_sha256(source_receipt.model_dump(mode="json"))
            or record_extension.command_sha256 != record_extension.publication_receipt.command_sha256
        ):
            raise ValueError("record extension differs from original admission")
    elif converted_intent is None:
        if type(source_receipt) is not NativeSourceAdmissionReceiptV2:
            raise ValueError("record source receipt required")
    elif (
        type(source_receipt) is not NativeSourceAdmissionReceiptV1
        or asdict(prepared.record_parent) != asdict(converted_intent)
        or converted_intent.publication_id != source_receipt.admission_id
        or converted_intent.admission_sha256 != canonical_sha256(source_receipt.model_dump(mode="json"))
    ):
        raise ValueError("converted passage review differs from original admission")
    for ref, descriptor, authority_id, revision, raw in (
        (
            prepared.domain_contract_ref,
            domain_contract,
            domain_contract.domain_id,
            domain_contract.domain_revision,
            prepared._domain_contract_json,
        ),
        (
            prepared.semantic_profile_ref,
            semantic_profile,
            semantic_profile.profile_id,
            semantic_profile.profile_revision,
            prepared._semantic_profile_json,
        ),
    ):
        expected = descriptor.model_dump(mode="json")
        if ref != wk.AuthorityRef(
            authority_id, revision, canonical_sha256(expected)
        ) or wire.canonical(json.loads(raw)) != wire.canonical(expected):
            raise ValueError("record review differs from pinned descriptors")
    publication = (record_extension or source_receipt).publication_receipt
    proof = prepared.record_parent
    if (
        prepared.prepared_change_id != publication_id
        or prepared.dungeonmind_publication_id != publication_id
        or prepared.space_id != intent.space_id
        or prepared.space_id != publication.space_id
        or prepared.producer != intent.producer
        or wire.canonical(wire._encode(prepared.prepared_operations))
        != wire.canonical(wire._encode(intent.operations))
        or (converted_intent is None and (
            proof.source_publication_id != publication.publication_id
            or proof.source_command_sha256 != publication.command_sha256
            or proof.source_header_sha256 != publication.header_sha256
        ))
        or len(prepared.evidence_witnesses) != 1
    ):
        raise ValueError("record review differs from requested operation or source")
    return prepared


def decode_record_review(
    packet: dict,
    *,
    publication_id: str,
    intent: wk.WorldChangeIntent,
    source_receipt,
    domain_contract,
    semantic_profile,
) -> wk.PreparedWorldChange:
    """Match the sealed review to the requested intent and supplied receipt.

    Dispatch requires a freshly verified active source. For historical
    recovery Core must verify this receipt before any result is accepted.
    """
    prepared = _restore_bound(
        packet, publication_id=publication_id, intent=intent, source_receipt=source_receipt,
        domain_contract=domain_contract, semantic_profile=semantic_profile,
    )
    publication = source_receipt.publication_receipt
    if (
        prepared.expected_parent_revision_id != publication.published_revision_id
        or prepared.record_parent.header_sha256 != publication.header_sha256
        or len(source_receipt.bindings) != 1
    ):
        raise ValueError("record review differs from requested operation or source")
    (witness,) = prepared.evidence_witnesses
    (binding,) = source_receipt.bindings
    citations = [
        item.metadata.evidence_ref_ids
        for operation in intent.operations
        for item in (
            (operation,)
            if isinstance(operation, wk.CreateRelationship)
            else operation.facts
        )
    ]
    expected_witness = wk.PreparedEvidenceWitness(
        evidence_ref_id=binding.evidence_ref_id,
        source_artifact_id=source_receipt.source_artifact_id,
        source_revision_id=source_receipt.source_revision_id,
        evidence_role="support",
        locator=None,
        uri=None,
        source_locator=None,
        line_ref=None,
        source_span_ref_id=binding.span_id,
    )
    if (
        not citations
        or any(refs != (binding.evidence_ref_id,) for refs in citations)
        or witness != expected_witness
    ):
        raise ValueError("record review differs from source evidence")
    return prepared
