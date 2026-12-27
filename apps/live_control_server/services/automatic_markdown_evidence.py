"""Convert a checked reader witness into exact native source intervals."""

from datetime import UTC, datetime
from hashlib import sha256

from dungeonmind.application.vnext import open_admitted_native_text_batch, publish_native_source_evidence_extension
from dungeonmind.application.vnext.errors import NativeTextSourceAdmissionIntegrityError
from dungeonmind.contracts.vnext.native_source import (
    MAX_NATIVE_TEXT_PASSAGE_BYTES, MAX_NATIVE_TEXT_SPANS,
    NativeSourceEvidenceExtensionV1, NativeTextEvidenceSpanRequestV1,
)

from apps.live_control_server.integrations.dungeonmind import native_registry_source as native
from apps.live_control_server.integrations.worldkeeper import registry_standing_consumer as transport
from apps.live_control_server.models.extract_promote import ExactRunReviewAssertion
from apps.live_control_server.services.extract_promote import candidate_evidence_projector
from graph_memory.anchor_quotes import find_anchor_quote_matches
from graph_memory.candidate_graph_preview import CandidateEdge, CandidateNode, CandidateSourceObservation


class AutomaticEvidence:
    """Resolve candidates against one immutable saved source, including its original line endings."""

    def __init__(self, data):
        self.source = data.source_bytes
        text = self.source.decode("utf-8")
        self.project = candidate_evidence_projector(
            source_prose=text, source_artifact_id=data.source_artifact.source_artifact_id, span_index=data.span_index,
        )
        self.offsets = [0]
        for line in text.splitlines(keepends=True):
            self.offsets.append(self.offsets[-1] + len(line.encode("utf-8")))

    def support(self, record: CandidateNode | CandidateEdge | CandidateSourceObservation):
        if isinstance(record, CandidateEdge):
            identifier, kind, label = record.edge_id, "relationship", record.label
        elif isinstance(record, CandidateSourceObservation):
            identifier, kind, label = record.observation_id, "source_observation", record.title
        else:
            identifier, kind, label = record.node_id, "object", record.label
        witness = self.project(
            assertion_id=identifier, kind=kind, label=label, summary="", evidence_refs=record.evidence_refs,
        )
        return self.exact_support(witness)

    def exact_support(self, assertion: ExactRunReviewAssertion) -> tuple[tuple[NativeTextEvidenceSpanRequestV1, ...], list[str]]:
        """Verify exact byte intervals and retain whole blocks, including any negation."""
        source_bytes, offsets = self.source, self.offsets
        blocks = {}
        intervals = set()
        for witness in assertion.evidence:
            first, last = witness.start_line, witness.end_line
            if first is None or last is None or not 1 <= first <= last < len(offsets):
                raise ValueError("Candidate support is outside the saved source")
            if witness.invalid_anchor_quotes or not witness.anchor_quotes:
                raise ValueError("Candidate support requires verified anchor quotes")
            block_start = offsets[first - 1]
            block = source_bytes[block_start:offsets[last]].decode("utf-8")
            blocks[block] = None
            for quote in witness.anchor_quotes:
                matches = find_anchor_quote_matches(block, [quote])
                if len(matches) != 1:
                    raise ValueError("Candidate support does not identify one passage in its saved source block")
                match = matches[0]
                start = block_start + len(block[:match.char_start].encode("utf-8"))
                end = block_start + len(block[:match.char_end].encode("utf-8"))
                if end - start > MAX_NATIVE_TEXT_PASSAGE_BYTES:
                    raise ValueError("Candidate support exceeds the native passage limit")
                intervals.add((start, end))

        if not intervals:
            raise ValueError("Candidate support is missing")
        if len(intervals) > MAX_NATIVE_TEXT_SPANS:
            raise ValueError("Candidate support exceeds the native passage count limit")
        spans = tuple(
            NativeTextEvidenceSpanRequestV1(
                client_ref=f"support:{start}:{end}", evidence_role="support",
                start_byte=start, end_byte=end, expected_slice_sha256=sha256(source_bytes[start:end]).hexdigest(),
            )
            for start, end in sorted(intervals)
        )
        return spans, list(blocks)


class AutomaticSupportRoleConflict(ValueError):
    """An exact span is reserved for a different evidence role."""


def register_candidate_support(repository, admission, spans, *, source_fence):
    """Reuse exact passages shared by multiple Graph assertions."""
    space = admission.space_id
    source_identity = (admission.source_artifact_id, admission.source_revision_id, admission.body_sha256)
    from . import automatic_record_document as document

    with source_fence():
        if type(repository) is native._GraphRepository:
            binding = native.binding(admission.world_id)
            head = document.current(repository, binding)
            if head is not None:
                return document.register(repository, admission, spans, binding, head)
        context, access = native.access_context(repository, space)
        roles = {
            evidence.evidence_ref_id: evidence.evidence_role
            for evidence in access.parsed.evidence_by_id.values()
            if (evidence.source_artifact_id, evidence.source_revision_id) == source_identity[:2]
        }
        existing = {}
        occupied = set()
        for evidence_id, opened in zip(roles, open_admitted_native_text_batch(access, list(roles)), strict=True):
            if opened.status != "available":
                continue
            if (opened.source_artifact_id, opened.source_revision_id, opened.body_sha256) != source_identity:
                continue
            interval = opened.span_start_byte, opened.span_end_byte
            occupied.add(interval)
            if roles[evidence_id] == "support":
                existing[(*interval, opened.span_sha256)] = evidence_id
        bindings = {}
        missing = []
        for span in spans:
            evidence_id = existing.get((span.start_byte, span.end_byte, span.expected_slice_sha256))
            if evidence_id is None:
                if (span.start_byte, span.end_byte) in occupied:
                    raise AutomaticSupportRoleConflict("Exact passage is registered with a different evidence role")
                missing.append(span)
            else:
                bindings[span.client_ref] = evidence_id
        if missing:
            extension_key = [admission.admission_id, [span.model_dump(mode="json") for span in missing]]
            extension_id = "automatic-markdown-support:" + sha256(transport.canonical(extension_key)).hexdigest()
            domain, profile = native.descriptors(repository, space, context["revision_id"])
            try:
                receipt = publish_native_source_evidence_extension(
                    repository=repository, domain_contract=domain, semantic_profile=profile,
                    audience_labels=(native.GM_LABEL, native.PLAYER_LABEL),
                    request=NativeSourceEvidenceExtensionV1(
                        space_id=space, extension_id=extension_id, original_admission_id=admission.admission_id,
                        source_artifact_id=admission.source_artifact_id, source_revision_id=admission.source_revision_id,
                        expected_body_sha256=admission.body_sha256, expected_parent_revision_id=context["revision_id"],
                        expected_source_authority_epoch=context["source_epoch"], created_at=datetime.now(UTC), spans=missing,
                    ),
                )
            except NativeTextSourceAdmissionIntegrityError as exc:
                if exc.reason != "extension_interval_already_registered":
                    raise
                current, _ = native.access_context(repository, space)
                if current != context:
                    raise
                raise AutomaticSupportRoleConflict("Exact passage is reserved by native source storage") from exc
            if (receipt.space_id, receipt.original_admission_id, receipt.source_artifact_id, receipt.source_revision_id) != (
                space, admission.admission_id, admission.source_artifact_id, admission.source_revision_id,
            ):
                raise ValueError("Publication support receipt differs from the admitted source")
            new_bindings = {item.client_ref: item.evidence_ref_id for item in receipt.bindings}
            if set(new_bindings) != {span.client_ref for span in missing}:
                raise ValueError("Publication support receipt differs from the candidate spans")
            bindings.update(new_bindings)
            context, access = native.access_context(repository, space)

        opened_passages = open_admitted_native_text_batch(access, [bindings[span.client_ref] for span in spans])
        for span, opened in zip(spans, opened_passages, strict=True):
            if (
                opened.status != "available"
                or (opened.source_artifact_id, opened.source_revision_id, opened.body_sha256) != source_identity
                or (opened.span_start_byte, opened.span_end_byte, opened.span_sha256)
                != (span.start_byte, span.end_byte, span.expected_slice_sha256)
            ):
                raise ValueError("Publication support passage failed exact source readback")
        return context, frozenset(bindings.values())
