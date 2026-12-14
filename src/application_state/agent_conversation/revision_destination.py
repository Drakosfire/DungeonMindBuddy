"""Read-only, host-owned passage identity. Never use a stored result as write authority."""
from hashlib import sha256
from typing import Literal
from uuid import UUID

from markdown_it import MarkdownIt
from pydantic import Field, model_validator

from application_state.content.markdown_source_blocks import source_block_spans
from .collaboration import Closed


class CitedParagraph(Closed):
    document_id: UUID
    object_revision: int = Field(strict=True, ge=1)
    work_revision_id: UUID
    working_copy_revision: int | None = Field(strict=True, ge=1)
    content_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    start_byte: int = Field(strict=True, ge=0)
    end_byte: int = Field(strict=True, gt=0)
    paragraph_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")

    @model_validator(mode="after")
    def ordered(self):
        if self.end_byte <= self.start_byte:
            raise ValueError("A cited paragraph must have a nonempty range")
        return self


Destination = CitedParagraph | Literal["discovery_required", "competing", "unavailable", "stale",
                                      "dirty", "unsupported", "passage_required"]


def paragraph_span(markdown, witnesses):
    """All quoted ranges must identify the same single root prose block."""
    if not witnesses:
        return "passage_required"
    source = markdown.encode()
    left = min(start for start, _ in witnesses)
    right = max(end for _, end in witnesses)
    for start, end in source_block_spans(markdown):
        if not start <= left < right <= end:
            continue
        block = source[start:end].rstrip(b"\r\n")
        text = block.decode()
        tokens = MarkdownIt("commonmark", {"html": True}).enable("table").parse(text)
        if ([t.type for t in tokens] != ["paragraph_open", "inline", "paragraph_close"]
                or any(line.lstrip().startswith(":::") for line in text.splitlines())
                or any(child.type not in {"text", "softbreak"} for child in tokens[1].children)):
            return "unsupported"
        if not source[left:right].strip() or source[start + len(block):right].strip():
            return "passage_required"
        return start, start + len(block), sha256(block).hexdigest()
    return "passage_required"


def _page_claim(prior, ref):
    from . import types as t
    from .build_related_pages import RelatedPageClaim

    segment = prior.completion.answer_segments[ref.segment_index]
    execution = prior.graph_context_execution
    if isinstance(segment, RelatedPageClaim):
        return segment.page, [(p.start_byte, p.end_byte) for p in segment.passages]
    if isinstance(segment, t.SavedSourceClaimV1):
        basis = prior.graph_context_receipt.work_context.source_basis
        ids = {event_id for binding in prior.completion.saved_source_citations
               if binding.segment_index == ref.segment_index for event_id in binding.section_event_ids}
        reads = [event for event in execution.events if isinstance(event, t.ValidatedBuildSectionReadV1)
                 and event.event_id in ids and event.source_basis == basis]
        if not ids or len(reads) != len(ids):
            raise ValueError("Missing cited saved section")
        return basis, reads
    return None


def resolve_cited_page(conn, turn, objective, history):
    """Called after the opening vote, current access check and offer verification."""
    from .build_related_pages import RelatedPageClaim, validate_claims
    from . import repository
    from .dialogue_projection import prior_base
    from .offer_lineage import cited_claims

    objective.require_scope(turn.world_id, turn.conversation_id, turn.sequence)
    if not objective.citations:
        return "discovery_required"
    if len({(ref.artifact, ref.revision) for ref in objective.citations}) > 1:
        return "competing"
    # Reuse the rows checked under the turn lock. After a preview or explanation
    # the earlier cited answer may no longer be in the opening page.
    rows = {prior_base(row)[0].turn_id: row for row in history}
    claims = []
    verified = {}
    for ref in objective.citations:
        if ref.turn_id not in verified:
            if ref.turn_id not in rows:
                rows[ref.turn_id] = repository.get_turn(conn, turn.world_id, ref.turn_id)
            if rows[ref.turn_id] is None:
                return "unavailable"
            envelope, prior, _ = prior_base(rows[ref.turn_id])
            if (prior is None or envelope.world_id != turn.world_id
                    or envelope.conversation_id != turn.conversation_id
                    or envelope.sequence > objective.offer_sequence):
                return "unavailable"
            bindings = {bound for text, bound in cited_claims(prior)
                        if objective.proposal.basis_quote in text}
            if any(isinstance(s, RelatedPageClaim) for s in prior.completion.answer_segments):
                validate_claims(prior.completion, prior.graph_context_execution)
            verified[ref.turn_id] = prior, bindings
        prior, bindings = verified[ref.turn_id]
        if ref not in bindings:
            return "unavailable"
        claim = _page_claim(prior, ref)
        if claim is None:
            return "discovery_required"
        claims.append(claim)
    return _current_paragraph(conn, turn.world_id, claims)


def _current_paragraph(conn, world_id, claims):
    from application_state.content import pages, repository as content

    basis = claims[0][0]
    try:
        document_id = UUID(str(basis.document_id))
    except ValueError:
        return "unavailable"
    saved = pages.saved_page_in_transaction(conn, document_id, world_id=world_id)
    if saved is None or saved.revision is None or not saved.metadata.document_class:
        return "unavailable"
    page, revision = saved.page, saved.revision
    if any(b.content_sha256 != revision.content_sha256
           or b.visibility != saved.metadata.visibility_state or getattr(b, "title", page.title) != page.title
           for b, _ in claims):
        return "stale"
    markdown = revision.markdown
    if sha256(markdown.encode()).hexdigest() != basis.content_sha256:
        return "unavailable"
    copy = content.get_working_copy(conn, document_id)
    if copy is not None and copy.markdown != markdown:
        return "dirty"
    if page.object_revision != basis.registry_revision:
        return "stale"
    witnesses = []
    offsets = None
    source = markdown.encode()
    for _, reads in claims:
        if not reads:
            return "passage_required"
        for read in reads:
            if isinstance(read, tuple):
                witnesses.append(read)
            else:
                if offsets is None:
                    offsets = [0]
                    for line in markdown.splitlines(keepends=True):
                        offsets.append(offsets[-1] + len(line.encode()))
                if read.line_end >= len(offsets):
                    return "stale"
                start, end = offsets[read.line_start - 1], offsets[read.line_end]
                if source[start:end] != read.text.encode():
                    return "stale"
                witnesses.append((start, end))
    span = paragraph_span(markdown, witnesses)
    if isinstance(span, str):
        return span
    start, end, digest = span
    return CitedParagraph(document_id=document_id, object_revision=page.object_revision,
        work_revision_id=revision.work_revision_id, working_copy_revision=copy.working_copy_revision if copy else None,
        content_sha256=revision.content_sha256, start_byte=start, end_byte=end, paragraph_sha256=digest)
