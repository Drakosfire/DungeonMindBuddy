"""Seed the PDF evidence that old saved reviews refer to in snapshot fixtures."""

from hashlib import sha256

from dungeonmind.application.vnext import publish_native_text_source_evidence
from dungeonmind.application.vnext.native_pdf_access import (
    bind_native_pdf_evidence,
    register_native_pdf_evidence,
)
from dungeonmind.contracts.vnext.common import LabelsAllVisibility
from dungeonmind.contracts.vnext.native_source import (
    NativeTextEvidenceSpanRequestV1,
    NativeTextSourceAdmissionV1,
    NativeTextSourceOriginV1,
)

from apps.live_control_server.integrations.dungeonmind import (
    native_registry_source as native,
)
from apps.live_control_server.services.build_pdf_region_render import request_pdf_tools
from apps.live_control_server.services.native_pdf_evidence import (
    PDF_REGION_TEXT_CLIENT_REF,
    open_admitted_pdf_evidence,
    pdf_region_text_admission_id,
    pdf_region_text_evidence_id,
)
from graph_memory.vnext.domain_runtime import GM_LABEL


def seed_legacy_regions(repo, space, regions, created_at):
    context, access = native.access_context(repo, space)
    read = {
        "authorized_space_id": space,
        "audience": frozenset(),
        "declared_labels": frozenset(),
        "load": repo.get_native_pdf_source,
    }
    ids, reviewed = [], []
    for region in regions:
        evidence = bind_native_pdf_evidence(region, **read)
        assert evidence is not None
        if evidence.evidence_ref_id in ids:
            continue
        if access.parsed.get_evidence(evidence.evidence_ref_id) is None:
            parent = context["revision_id"]
            assert register_native_pdf_evidence(
                region, **read, repository=repo, expected_parent_revision_id=parent,
                publication_id=f"{evidence.evidence_ref_id}:{parent}", created_at=created_at,
            ) is not None
            context, access = native.access_context(repo, space)
        ids.append(evidence.evidence_ref_id)
        reviewed.append(region)
    return context, access, tuple(ids), tuple(reviewed)


def seed_legacy_region_text(repo, space, regions, context, access, created_at):
    _, read_text = request_pdf_tools()
    ids = []
    for region in regions:
        key = pdf_region_text_admission_id(region)
        existing = repo.get_native_source_admission_receipt(space, key)
        if existing is not None:
            (binding,) = existing.bindings
            assert binding.evidence_ref_id == pdf_region_text_evidence_id(space, region)
            ids.append(binding.evidence_ref_id)
            continue
        locator_id = "pdf-region:" + sha256(region.model_dump_json().encode()).hexdigest()
        locator = access.parsed.get_evidence(locator_id)
        assert locator is not None
        _, pdf = open_admitted_pdf_evidence(locator, space_id=space, load=repo.get_native_pdf_source)
        text = read_text(pdf, region)
        if not text.strip():
            continue
        raw = text.encode()
        digest = sha256(raw).hexdigest()
        domain, profile = native.descriptors(repo, space, context["revision_id"])
        saved = publish_native_text_source_evidence(
            repository=repo, domain_contract=domain, semantic_profile=profile,
            request=NativeTextSourceAdmissionV1(
                space_id=space, admission_id=key, expected_parent_revision_id=context["revision_id"],
                created_at=created_at, body_text=text, expected_body_sha256=digest,
                source_classification="dungeonbuddy.source:worldbuilding", authority="derived",
                visibility=LabelsAllVisibility(labels=[GM_LABEL]),
                origin=NativeTextSourceOriginV1(
                    namespace="dungeonbuddy.pdf-region", object_id=key, revision_id=region.source_revision_id,
                ),
                spans=[NativeTextEvidenceSpanRequestV1(
                    client_ref=PDF_REGION_TEXT_CLIENT_REF, evidence_role="support", start_byte=0,
                    end_byte=len(raw), expected_slice_sha256=digest,
                )],
            ),
        )
        (binding,) = saved.bindings
        assert binding.evidence_ref_id == pdf_region_text_evidence_id(space, region)
        ids.append(binding.evidence_ref_id)
        context, access = native.access_context(repo, space)
    return context, access, tuple(ids)
