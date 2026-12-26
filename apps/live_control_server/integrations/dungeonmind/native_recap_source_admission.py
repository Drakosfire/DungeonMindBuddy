"""Exact APP recap source composition over Core's owning native source contracts."""

from __future__ import annotations

from dataclasses import asdict
from hashlib import sha256
from itertools import chain, islice, pairwise
import re

from dungeonmind.application.vnext import (
    open_admitted_native_text,
    open_native_text_source_access_context,
    publish_native_text_source_evidence,
)
from dungeonmind.contracts.vnext.common import DomainMetadataEntry, LabelsAllVisibility
from dungeonmind.contracts.vnext.native_source import (
    MAX_NATIVE_TEXT_BYTES,
    NativeSourceAdmissionReceiptV2,
    MAX_NATIVE_TEXT_PASSAGE_BYTES,
    MAX_NATIVE_TEXT_SPANS,
    NativeTextEvidenceSpanRequestV1,
    NativeTextSourceAdmissionV1,
    NativeTextSourceOriginV1,
)
from dungeonmind.domain.canonical import canonical_sha256
from dungeonmind.infrastructure.postgres import (
    PostgresDatabase,
    PostgresNativeSourceEvidenceRepository,
)

from application_state.agent_conversation.native_source_catalog import (
    FRONTMATTER_LABEL,
    RECAP_AUTHORITY_SELECTOR,
    iter_section_ranges,
    recap_coverage_limit,
)
from application_state.world_catalog.purge import world_publication_guard
from apps.live_control_server import config
from . import record_document_source as records
from apps.live_control_server.services.managed_world_graph_projection import (
    resolve_managed_source_identity,
)
from graph_memory.ingestion.native_recap_source import (
    WHOLE_RECAP_SPAN_REF,
    Command,
    Opening,
)
from graph_memory.vnext.domain_runtime import GM_LABEL, resolve_dungeonbuddy_descriptors

CLASSIFICATION = "dungeonbuddy.source:session_recap"
SUBSTANTIVE_EXTENT = "recap_substantive_extent_v1"
ADJACENT_RECAP_PASSAGE = "recap_adjacent_passage"
SECTION_TAIL_RECAP_PASSAGE = "recap_section_tail_passage"
MAX_PARAGRAPH_GROUP_BYTES = 1024


def _recap_paragraph_groups(body, start, end, limit):
    """Keep nearby short paragraphs together without consuming the full allowance."""
    # Leave space for several useful selections from one recap even when
    # an oversized section contains many small paragraphs.
    target = min(MAX_PARAGRAPH_GROUP_BYTES, max(1, limit // 3))
    origin = start
    boundaries = (origin + match.end() for match in re.finditer(rb"\n\s*\n", body[origin:end]))
    previous = start
    for stop in chain(boundaries, (end,)):
        if start < previous and stop - start > target:
            yield start, previous
            start = previous
        previous = stop
    if start < end:
        yield start, end


def _recap_passage_ranges(body, start, end, limit):
    """Split an oversized section at existing paragraph boundaries first."""
    if end - start <= limit:
        yield start, end
        return
    for start, paragraph_end in _recap_paragraph_groups(body, start, end, limit):
        while start < paragraph_end:
            stop = min(paragraph_end, start + limit)
            if stop < paragraph_end:
                line_end = body.rfind(b"\n", start + limit // 2, stop)
                if line_end != -1:
                    stop = line_end + 1
                else:
                    while body[stop] & 0xC0 == 0x80:
                        stop -= 1
                    if body[stop - 1:stop + 1] == b"\r\n":
                        stop -= 1
            if stop <= start:
                # No proper UTF-8 range fits this very short recap.
                return
            yield start, stop
            start = stop


def _recap_passage_span(body, start, stop, planned, *, kind="recap_passage"):
    return NativeTextEvidenceSpanRequestV1(
        client_ref=f"{kind.replace('_', '-')}-v1:{start}:{stop}",
        evidence_role="context",
        start_byte=start,
        end_byte=stop,
        expected_slice_sha256=sha256(body[start:stop]).hexdigest(),
        domain_metadata=[DomainMetadataEntry(
            schema_term="dungeonbuddy.domain_metadata:world_context_v1",
            payload={"context_type": kind, "planned": planned},
        )],
    )


def _recap_passage_spans(markdown, body, sections, body_start, *, section_tails=None):
    """Build exact searchable subranges while the publisher owns the source."""
    limit = min(MAX_NATIVE_TEXT_PASSAGE_BYTES, recap_coverage_limit(len(body) - body_start))
    if limit == 0:
        return
    if limit < 4:
        # Certify tiny sources before yielding anything. A scalar or CRLF that
        # cannot fit must not leave an apparently complete prefix publication.
        tail = body[body_start:]
        if ((limit < 2 and b"\r\n" in tail)
                or any(len(char.encode()) > limit for char in tail.decode())):
            return
    end = body_start
    for _, _, _, char_start, char_end, planned in sections:
        section_start = end
        end = section_start + len(markdown[char_start:char_end].encode())
        penultimate = last = None
        for start, stop in _recap_passage_ranges(body, section_start, end, limit):
            if (start != 0 or stop != len(body)) and body[start:stop].strip():
                penultimate, last = last, (start, stop)
                yield _recap_passage_span(body, start, stop, planned)
        # Preserve a searchable lead-in for the final split within this section.
        # The original primary passages retain their slots and citation bounds.
        if (section_tails is not None and end - section_start > limit and penultimate is not None
                and penultimate[1] == last[0] and last[1] == end and end - penultimate[0] <= limit):
            section_tails.append(_recap_passage_span(body, penultimate[0], end, planned, kind=SECTION_TAIL_RECAP_PASSAGE))


def _first_sentence_end(raw):
    text = raw.decode()
    boundary = re.search(r"[.!?][”’)\]'\"]*(?=\s|$)", text)
    return len(text[:boundary.end()].encode()) if boundary is not None else None


def _recap_adjacent_spans(body, passages):
    """Publish shorter exact windows across adjacent passages of the same kind."""
    passages = tuple(passages)
    seen = {(span.start_byte, span.end_byte) for span in passages}
    for left, right in pairwise(passages):
        lo, mid = left.start_byte, left.end_byte
        planning = left.domain_metadata[0].payload["planned"]
        if mid != right.start_byte or planning != right.domain_metadata[0].payload["planned"]:
            continue
        following = body[mid:right.end_byte]
        if following.lstrip().startswith(b"#"):
            continue
        first_end = _first_sentence_end(body[lo:mid])
        next_end = _first_sentence_end(following)
        if first_end is None or next_end is None:
            continue
        start = lo + first_end
        remainder = body[start:mid]
        start += len(remainder) - len(remainder.lstrip())
        end = mid + next_end
        if not lo < start < mid < end or end - start >= mid - lo or (start, end) in seen:
            continue
        seen.add((start, end))
        yield NativeTextEvidenceSpanRequestV1(
            client_ref=f"{ADJACENT_RECAP_PASSAGE}:{start}:{end}",
            evidence_role="context",
            start_byte=start,
            end_byte=end,
            expected_slice_sha256=sha256(body[start:end]).hexdigest(),
            domain_metadata=[DomainMetadataEntry(
                schema_term="dungeonbuddy.domain_metadata:world_context_v1",
                payload={
                    "context_type": ADJACENT_RECAP_PASSAGE, "planned": planning,
                    "start_byte": start, "end_byte": end,
                    "parent_start_byte": lo, "parent_end_byte": mid,
                },
            )],
        )


def recap_publication_sections(markdown, body_bytes):
    """Return the substantive byte start and the shared publication sections."""
    if body_bytes > MAX_NATIVE_TEXT_BYTES or not markdown.strip():
        return 0, iter(())
    sections = iter_section_ranges(markdown, selector_policy=RECAP_AUTHORITY_SELECTOR)
    first = next(sections, None)
    if first is None:
        return 0, sections
    label, _, _, _, char_end, _ = first
    if label == FRONTMATTER_LABEL:
        return len(markdown[:char_end].encode()), sections
    return 0, chain((first,), sections)


def recap_extent_annotation(body_sha256, body_bytes, substantive_start_byte):
    return DomainMetadataEntry(
        schema_term="dungeonbuddy.domain_metadata:world_context_v1",
        payload={
            "context_type": SUBSTANTIVE_EXTENT,
            "body_sha256": body_sha256,
            "body_bytes": body_bytes,
            "substantive_start_byte": substantive_start_byte,
        },
    )


def _recap_source_spans(markdown, body, body_sha256):
    body_start, sections = recap_publication_sections(markdown, len(body))
    # Read one extra candidate to distinguish a full publication from a cap.
    section_tails = []
    candidates = list(islice(
        _recap_passage_spans(markdown, body, sections, body_start, section_tails=section_tails), MAX_NATIVE_TEXT_SPANS,
    ))
    complete = 0 < len(candidates) < MAX_NATIVE_TEXT_SPANS
    primary = candidates[:MAX_NATIVE_TEXT_SPANS - 1]
    return [
        NativeTextEvidenceSpanRequestV1(
            client_ref=WHOLE_RECAP_SPAN_REF,
            evidence_role="context",
            start_byte=0,
            end_byte=len(body),
            expected_slice_sha256=body_sha256,
            domain_metadata=[
                DomainMetadataEntry(
                    schema_term="dungeonbuddy.domain_metadata:world_context_v1",
                    payload={"context_type": "recap_passage_coverage", "complete": complete},
                ),
                recap_extent_annotation(body_sha256, len(body), body_start),
            ],
        ),
        *primary,
        *islice(chain(_recap_adjacent_spans(body, primary), section_tails), MAX_NATIVE_TEXT_SPANS - 1 - len(primary)),
    ]


class NativeRecapError(RuntimeError):
    def __init__(self, code, *, status_code=409):
        super().__init__(code)
        self.code = code
        self.status_code = status_code


class NativeRecapAuthority:
    def __init__(self, managed_root, repository=None, *, accept_record=False):
        self.accept_record = accept_record
        self.managed_root = managed_root
        self.repository = repository or PostgresNativeSourceEvidenceRepository(
            PostgresDatabase(config.world_graph_authority_database_url())
        )

    def check_binding(self, record):
        binding = resolve_managed_source_identity(
            record.managed_world_id, root=self.managed_root
        )
        if (
            binding.native_world_id != record.native_world_id
            or binding.binding_version != record.binding_version
        ):
            raise NativeRecapError("native_recap_binding_changed")

    def require_compatible_writer(self, record):
        if self.accept_record:
            return
        self.check_binding(record)
        space = record.native_world_id
        head = self.repository.get_head(space)
        if head and records.metadata(self.repository, space, head.head_revision_id) is not None:
            raise NativeRecapError("native_recap_record_receipt_required", status_code=406)

    def prepare(self, record, markdown):
        self.check_binding(record)
        head = self.repository.get_head(record.native_world_id)
        if head is None:
            raise NativeRecapError("native_recap_head_unavailable", status_code=503)
        selected = records.metadata(self.repository, record.native_world_id, head.head_revision_id)
        if selected is None:
            snapshot = self.repository.get_revision(record.native_world_id, head.head_revision_id)
            if snapshot is None:
                raise NativeRecapError("native_recap_revision_unavailable", status_code=503)
            domain_ref = snapshot.revision.domain_contract_ref
            profile_ref = snapshot.revision.semantic_profile_ref
        else:
            from dungeonmind.contracts.semantic_profile import SemanticProfileRef
            from dungeonmind.contracts.vnext import DomainContractRef

            domain_ref = DomainContractRef(**asdict(selected.domain_contract_ref))
            profile_ref = SemanticProfileRef(**asdict(selected.semantic_profile_ref))
        resolve_dungeonbuddy_descriptors(domain_ref=domain_ref, profile_ref=profile_ref)
        body = markdown.encode()
        request = NativeTextSourceAdmissionV1(
            space_id=record.native_world_id,
            admission_id=record.admission_id,
            expected_parent_revision_id=head.head_revision_id,
            created_at=record.created_at,
            body_text=markdown,
            expected_body_sha256=record.app_body_sha256,
            source_classification=CLASSIFICATION,
            authority="primary",
            visibility=LabelsAllVisibility(labels=[GM_LABEL]),
            origin=NativeTextSourceOriginV1(
                namespace="dungeonbuddy.app-recap-source.v1",
                object_id=record.app_source_artifact_id,
                revision_id=str(record.app_source_revision_id),
            ),
            spans=_recap_source_spans(markdown, body, record.app_body_sha256),
        )
        wire = request.model_dump(mode="json")
        sha = canonical_sha256(
            {
                "request": wire,
                "domain_ref": domain_ref.model_dump(mode="json"),
                "profile_ref": profile_ref.model_dump(mode="json"),
            }
        )
        return Command(
            request={k: v for k, v in wire.items() if k != "body_text"},
            domain_ref=domain_ref,
            profile_ref=profile_ref,
            sha256=sha,
        )

    def receipt(self, record):
        return records.receipt(
            self.repository, record.native_world_id, record.admission_id, lambda: self.check_binding(record),
        )

    def dispatch(self, record, markdown):
        self.check_binding(record)
        command = record.command
        domain, profile = resolve_dungeonbuddy_descriptors(
            domain_ref=command.domain_ref, profile_ref=command.profile_ref
        )
        request = command.resolve(markdown)
        if self.accept_record:
            saved = records.publish_if_active(
                self.repository, request, domain, profile, lambda: self.check_binding(record),
                lambda: world_publication_guard(record.managed_world_id, record.native_world_id),
            )
            if saved is not None:
                return saved
        else:
            self.require_compatible_writer(record)
        return publish_native_text_source_evidence(
            repository=self.repository,
            request=request,
            domain_contract=domain,
            semantic_profile=profile,
        )

    def verify(self, record, markdown, receipt):
        self.check_binding(record)
        origin = {
            "namespace": "dungeonbuddy.app-recap-source.v1",
            "object_id": record.app_source_artifact_id,
            "revision_id": str(record.app_source_revision_id),
        }
        commands = [
            c
            for c in record.commands
            if c.request["expected_parent_revision_id"]
            == receipt.publication_receipt.expected_parent_revision_id
        ]
        if (
            receipt.publication_receipt.publication_id != record.admission_id
            or receipt.publication_receipt.space_id != record.native_world_id
            or receipt.origin is None
            or receipt.origin.model_dump() != origin
            or len(commands) != 1
        ):
            raise NativeRecapError("native_recap_receipt_mismatch")
        command = commands[0]
        requested = command.resolve(markdown)
        if requested.spans[0].client_ref != WHOLE_RECAP_SPAN_REF or [
            binding.client_ref for binding in receipt.bindings
        ] != [span.client_ref for span in requested.spans]:
            raise NativeRecapError("native_recap_receipt_mismatch")
        domain, profile = resolve_dungeonbuddy_descriptors(
            domain_ref=command.domain_ref, profile_ref=command.profile_ref
        )
        revision = receipt.publication_receipt.published_revision_id
        if isinstance(receipt, NativeSourceAdmissionReceiptV2):
            whole = requested.spans[0]
            if (requested.visibility != LabelsAllVisibility(labels=[GM_LABEL])
                    or requested.source_classification != CLASSIFICATION
                    or requested.authority != "primary"
                    or (whole.start_byte, whole.end_byte, whole.expected_slice_sha256)
                    != (0, len(markdown.encode()), record.app_body_sha256)):
                raise NativeRecapError("native_recap_opening_mismatch")
            if not records.verify(
                self.repository, requested, domain, profile, lambda: self.check_binding(record), receipt,
            ):
                return Opening(state="unavailable", read_revision_id=revision)
            self.check_binding(record)
            return Opening(
                state="verified", body_sha256=record.app_body_sha256,
                span_start_byte=0, span_end_byte=whole.end_byte,
                span_sha256=whole.expected_slice_sha256, read_revision_id=revision,
                acquisition_epoch=receipt.source_authority_epoch,
            )
        context = records.converted_access(
            self.repository, record.native_world_id, revision, domain, GM_LABEL,
            lambda: self.check_binding(record),
        )
        if context is None:
            context = open_native_text_source_access_context(
                repository=self.repository,
                space_id=record.native_world_id,
                revision_id=revision,
                domain_contract=domain,
                audience_labels=[GM_LABEL],
            )
        binding = receipt.bindings[0]
        opened = open_admitted_native_text(context, binding.evidence_ref_id)
        if opened.status != "available":
            return Opening(
                state="unavailable", read_revision_id=receipt.published_revision_id
            )
        stored = context.source_view.get_native_text_source(
            source_artifact_id=receipt.source_artifact_id,
            source_revision_id=receipt.source_revision_id,
            span_id=binding.span_id,
        )
        if (
            stored is None
            or stored.source_artifact.source_classification != CLASSIFICATION
            or stored.source_artifact.authority != "primary"
            or stored.source_artifact.visibility
            != LabelsAllVisibility(labels=[GM_LABEL])
            or opened.body_text != markdown
            or opened.body_sha256 != record.app_body_sha256
            or opened.span_start_byte != 0
            or opened.span_end_byte != len(markdown.encode())
            or opened.span_sha256 != record.app_body_sha256
            or opened.source_artifact_id != receipt.source_artifact_id
            or opened.source_revision_id != receipt.source_revision_id
        ):
            raise NativeRecapError("native_recap_opening_mismatch")
        self.check_binding(record)
        return Opening(
            state="verified",
            body_sha256=opened.body_sha256,
            span_start_byte=0,
            span_end_byte=opened.span_end_byte,
            span_sha256=opened.span_sha256,
            read_revision_id=receipt.published_revision_id,
            acquisition_epoch=opened.source_authority_epoch,
        )
