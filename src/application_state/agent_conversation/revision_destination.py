"""Read-only, host-owned passage identity. Never use a stored result as write authority."""
from collections.abc import Callable
from dataclasses import dataclass
from hashlib import sha256
from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from application_state.content.markdown_source_blocks import cited_prose_span
from .collaboration import Closed


@dataclass(frozen=True)
class NativePageBasis:
    document_id: str
    registry_revision: int
    content_sha256: str


class CitedParagraph(Closed):
    document_id: UUID
    object_revision: int = Field(strict=True, ge=1)
    work_revision_id: UUID
    working_copy_revision: int | None = Field(strict=True, ge=1)
    content_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    start_byte: int = Field(strict=True, ge=0)
    end_byte: int = Field(strict=True, gt=0)
    continuation_byte: int | None = Field(default=None, strict=True, exclude_if=lambda value: value is None)
    paragraph_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")

    @model_validator(mode="after")
    def ordered(self):
        if self.end_byte <= self.start_byte:
            raise ValueError("A cited paragraph must have a nonempty range")
        if self.continuation_byte is not None and not self.start_byte < self.continuation_byte < self.end_byte:
            raise ValueError("Continuation must be inside the cited passage")
        return self


MAX_REVISION_LEADS = 12


class RevisionLeads(Closed):
    """Private locations for adjudication. Even a single lead is not a destination."""
    page_catalog_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$",
                                            exclude_if=lambda value: value is None)
    passages: tuple[CitedParagraph, ...] = Field(min_length=1, max_length=MAX_REVISION_LEADS)

    def candidate_digest(self):
        """Compare actual candidates across turns. The catalog guards only in-flight reads."""
        from .types import canonical_sha256
        return canonical_sha256(sorted(canonical_sha256(ref) for ref in self.passages))


Destination = CitedParagraph | RevisionLeads | Literal["discovery_required", "discovery_limit", "competing", "unavailable", "stale",
                                      "dirty", "unsupported", "passage_required"]


def _quoted_paragraph(markdown, ranges, claim):
    """Narrow a broad read only with the entire prior cited statement."""
    from .source_quote_binding import unique_quote_span

    if not claim or len(set(claim.casefold().split())) < 4:
        return None
    match = unique_quote_span(markdown, claim)
    if match is None:
        return None
    first, last = match
    a = len(markdown[:first].encode())
    b = a + len(markdown[first:last].encode())
    if any(left > a or right < b for left, right in ranges):
        return None
    span = cited_prose_span(markdown, [(a, b)], covering_reads=ranges)
    if span is None:
        return None
    start, end = span
    if not start <= a < b <= end:
        return None
    raw = markdown.encode()
    if any(raw[start:left].strip() or raw[right:end].strip() for left, right in ranges):
        return None
    # Boundaries are characters. Only the saved paragraph coordinates are bytes.
    before = raw[start:a].decode()
    after = raw[b:end].decode()
    punctuation = (".", "!", "?")
    if before.strip() and not (before[-1].isspace() and before.rstrip().endswith(punctuation)):
        return None
    if after.strip() and not (markdown[first:last].endswith(punctuation) and after[0].isspace()):
        return None
    return span


def paragraph_span(markdown, witnesses, *, claim=None):
    """All quoted ranges must identify the same single root prose block."""
    if not witnesses:
        return "passage_required"
    source = markdown.encode()
    # Saved section reads can include separator lines. They never belong to
    # the replacement, nor do reference definitions adjacent to prose.
    ranges = []
    for start, end in witnesses:
        if not 0 <= start < end <= len(source):
            return "passage_required"
        fragment = source[start:end]
        if not fragment.strip():
            return "passage_required"
        ranges.append((end - len(fragment.lstrip()), start + len(fragment.rstrip())))
    span = cited_prose_span(markdown, ranges)
    if span is None and claim:
        span = _quoted_paragraph(markdown, ranges, claim)
    if span is None:
        return "unsupported"
    start, end = span
    if any(a >= end or b <= start for a, b in ranges):
        return "unsupported"
    return start, end, sha256(source[start:end]).hexdigest()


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


def _native_body_claim(prior, ref, native_origin, origins):
    from .native_corpus import resolve_retained_body_citation

    selected = [c for c in prior.completion.native_body_citations
                if c.segment_index == ref.segment_index and c.source_artifact_id == ref.artifact
                and c.native_source_revision_id == ref.revision]
    if not selected or native_origin is None or any(c.prior_reference is not None for c in selected):
        return "discovery_required"
    spans = []
    basis = None
    for citation in selected:
        catalog, section, _ = resolve_retained_body_citation(prior.graph_context_execution, citation)
        key = catalog.catalog_sha256
        if key not in origins:
            try:
                origins[key] = native_origin(prior.world_id, catalog)
            except ValueError:
                return "unavailable"
        current = origins[key]
        if current is None or (basis is not None and current != basis):
            return "unavailable"
        basis = current
        if basis == "recap":
            continue
        if basis.content_sha256 != citation.content_sha256:
            return "unavailable"
        spans.append((section.byte_start, section.byte_end))
    return "recap" if basis == "recap" else (basis, spans)


@dataclass(frozen=True)
class RevisionReaders:
    native_origin: Callable
    graph_claim: Callable
    may_search_pages: Callable[[str], bool]
    verify_successor: Callable | None = None
    recap_origin: Callable | None = None


def _retry_destination(destination, basis):
    """An interrupted page edit cannot turn into discovery or a different page."""
    if isinstance(destination, str):
        return "unavailable" if destination == "discovery_required" else destination
    refs = destination.passages if isinstance(destination, RevisionLeads) else (destination,)
    expected = (basis.document_id, basis.registry_revision, basis.content_sha256)
    if any((str(ref.document_id), ref.object_revision, ref.content_sha256) != expected for ref in refs):
        return "stale"
    return destination


def bind_destination(conn, turn, decision, *, readers, history=(), recheck=False):
    """Enrich only a verified acceptance while the admitted turn is locked."""
    from .revision_objective import requires_destination
    response = decision.revision_response
    if not requires_destination(response):
        return decision
    if readers is None:
        raise ValueError("Accepted revision requires current source readers")
    from .revision_objective import prose_retry_action
    retry = prose_retry_action(turn)
    goal = response.objective
    if response.relation == "redirect" or goal.awaiting_source == "search" or goal.search_title is not None:
        from .revision_discovery import redirected_page_leads, titled_page_leads
        goal.require_scope(turn.world_id, turn.conversation_id, turn.sequence)
        if retry or not readers.may_search_pages(turn.world_id):
            destination = "unavailable"
        elif response.relation == "redirect":
            destination = redirected_page_leads(conn, turn.world_id, goal.proposal, turn.user_text)
        elif response.relation == "unclear":
            destination = "competing"
        else:
            destination = titled_page_leads(conn, turn.world_id, goal.proposal,
                goal.search_title or turn.user_text, clarification=True)
            if goal.search_title and destination not in ("dirty", "unavailable") and (
                    not isinstance(destination, RevisionLeads) or destination.candidate_digest() != goal.awaiting_source):
                destination = "stale"
        return decision.model_copy(update={"revision_destination": destination})
    if target := response.objective.target:
        from .revision_selection import current_passages
        response.objective.require_scope(turn.world_id, turn.conversation_id, turn.sequence)
        destination = "unavailable"
        if not retry and readers.may_search_pages(turn.world_id):
            destination = target
            # The writer rechecks the exact bytes itself under the save lock.
            if not recheck:
                checked = current_passages(conn, turn.world_id, RevisionLeads(passages=(destination,)))
                if isinstance(checked, str):
                    destination = checked
        return decision.model_copy(update={"revision_destination": destination})
    # Reuse loaded rows for discovery, including claims beyond the opening history.
    from .dialogue_projection import prior_base
    rows = {prior_base(row)[0].turn_id: row for row in history}
    # A pinned discovery already established that the citations were retellings.
    # Revalidate them, even if the title answer alone says nothing about recaps.
    searching = response.objective.awaiting_source not in (None, "cited")
    destination = resolve_cited_page(conn, turn, response.objective, rows, native_origin=readers.native_origin,
                                     verify_successor=getattr(readers, "verify_successor", None),
                                     graph_claim=readers.graph_claim, original_account=searching or response.original_account is True)
    if retry:
        return decision.model_copy(update={"revision_destination": _retry_destination(
            destination, retry.write_capability.basis)})
    if response.objective.awaiting_source == "cited":
        # A title reply cannot widen the original citations into a fresh search.
        if destination == "discovery_required":
            destination = "competing"
        return decision.model_copy(update={"revision_destination": destination})
    if destination == "discovery_required":
        from .revision_discovery import prior_search_leads, saved_page_leads
        destination = prior_search_leads(conn, turn, response.objective, rows, readers.native_origin)
        if destination == "discovery_required":
            if not readers.may_search_pages(turn.world_id):
                destination = "unavailable"
            else:
                destination = saved_page_leads(conn, turn.world_id, response.objective.proposal,
                    retained=decision.revision_destination if recheck else None)
    if response.objective.awaiting_source:
        if destination not in ("dirty", "unavailable", "stale") and (
                not isinstance(destination, RevisionLeads)
                or destination.candidate_digest() != response.objective.awaiting_source):
            destination = "stale"
    return decision.model_copy(update={"revision_destination": destination})


def _successor_paragraph(conn, prior, ref, verify, statement, quote):
    """A direct citation and a separate Build read must identify the same original."""
    from .build_related_pages import records
    from .native_corpus import acquired_body_reads, resolve_retained_body_citation
    from application_state.content import pages

    execution = prior.graph_context_execution
    citations = [c for c in prior.completion.native_body_citations if c.segment_index == ref.segment_index]
    if len(citations) != 1:
        return None
    citation, = citations
    if (citation.prior_reference is not None or citation.source_artifact_id != ref.artifact
            or citation.native_source_revision_id != ref.revision
            or citation.selector_policy != "native_full_document_v1"
            or not any(event.event_id == citation.read_event_id for event in acquired_body_reads(execution))):
        return None
    matches = [read for read in records(execution) if read.page.world_id == prior.world_id
               and read.page.content_sha256 == citation.content_sha256]
    if len(matches) != 1:
        return None
    read, = matches
    page = read.page
    saved = pages.saved_prose_snapshot(conn, page.document_id, world_id=prior.world_id)
    if saved is None or saved.content_sha256 == page.content_sha256:
        return None
    catalog, section, _ = resolve_retained_body_citation(execution, citation)
    try:
        if not verify(catalog, page, saved):
            return "unavailable"
    except ValueError:
        return "unavailable"
    # A cited reply may introduce the exact sentence with the page title.
    # Narrow only to a visible quotation that is itself the entire paragraph.
    import re
    pairs = (("“", "”"), ('"', '"'))
    prefix = statement[:-(len(quote) + 2)] if quote else ""
    for left, right in pairs:
        prefix = prefix.replace(left + page.title + right, "")
    prefix = re.sub(r"(?<=\w)['’](?=\w)", "", prefix)
    if (quote and statement.count(quote) == 1
            and not any(mark in prefix for mark in '“”"‘’«»\'')
            and any(statement.endswith(left + quote + right) for left, right in pairs)):
        span = paragraph_span(read.markdown, [(section.byte_start, section.byte_end)], claim=quote)
        if isinstance(span, tuple) and read.markdown.encode()[span[0]:span[1]] == quote.encode():
            statement = quote
    return _current_paragraph(conn, prior.world_id, [(page, [(section.byte_start, section.byte_end)])],
                              original_account=False, previous_markdown=read.markdown, claim=statement,
                              snapshots={page.document_id: saved})


def resolve_cited_page(conn, turn, objective, rows, *, native_origin=None, graph_claim=None,
                       verify_successor=None, original_account=False):
    """Populate this decision's row cache with the exact cited turns."""
    from .build_related_pages import RelatedPageClaim, citation_pages, validate_claims
    from . import repository
    from .dialogue_projection import prior_base
    from .offer_lineage import cited_claims, matches_account

    objective.require_scope(turn.world_id, turn.conversation_id, turn.sequence)
    if not objective.citations:
        return "discovery_required"
    if objective.awaiting_source != "cited" and not original_account and len({(ref.artifact, ref.revision) for ref in objective.citations}) > 1:
        return "competing"
    # Reuse the rows checked under the turn lock. After a preview or explanation
    # the earlier cited answer may no longer be in the opening page.
    claims = []
    verified = {}
    origins = {}
    graph_by_turn = {}
    previous_markdown = None
    statements = set()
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
                        if matches_account(prior, text, bound, objective.proposal.basis_quote)}
            if any(isinstance(s, RelatedPageClaim) for s in prior.completion.answer_segments):
                validate_claims(prior.completion, prior.graph_context_execution)
            verified[ref.turn_id] = prior, bindings
        prior, bindings = verified[ref.turn_id]
        if ref not in bindings:
            return "unavailable"
        segment = prior.completion.answer_segments[ref.segment_index]
        statements.add(segment.text)
        claim = _page_claim(prior, ref)
        if claim is not None:
            if len(objective.citations) == 1 and isinstance(segment, RelatedPageClaim):
                from .native_execution import FocusedRecapRead

                read = next(row for row in citation_pages(prior.graph_context_execution)
                            if row.read_id == segment.read_id)
                # A focused excerpt never authorizes relocation through unseen text.
                if not isinstance(read, FocusedRecapRead):
                    previous_markdown = read.markdown
            claims.append(claim)
            continue
        graph = [c for group in ("native_assertion_citations", "native_clause_citations")
                 for c in getattr(prior.completion, group, ())
                 if c.segment_index == ref.segment_index and c.source_artifact_id == ref.artifact
                 and c.source_revision_id == ref.revision]
        if graph:
            if graph_claim is None:
                return "unavailable"
            graph_by_turn.setdefault((ref.turn_id, ref.artifact, ref.revision), []).extend(graph)
            if not any(c.segment_index == ref.segment_index for c in prior.completion.native_body_citations):
                continue
        claim = _native_body_claim(prior, ref, native_origin, origins)
        if (claim == "unavailable" and verify_successor and len(objective.citations) == 1
                and not graph_by_turn and not objective.awaiting_source):
            successor = _successor_paragraph(conn, prior, ref, verify_successor, segment.text,
                                             objective.proposal.basis_quote)
            if successor is not None:
                return successor
        if claim == "recap":
            continue
        if isinstance(claim, str):
            return claim
        claims.append(claim)
    for (turn_id, _, _), citations in graph_by_turn.items():
        claim = graph_claim(verified[turn_id][0], citations)
        if claim == "recap":
            continue
        if isinstance(claim, str):
            return claim
        claims.append(claim)
    return _current_paragraph(conn, turn.world_id, claims, original_account=original_account,
                              previous_markdown=previous_markdown,
                              answer=turn.user_text if objective.awaiting_source == "cited" else None,
                              split_quote=objective.proposal.basis_quote if len(objective.citations) == 1 and (
                                  graph_by_turn or len(claims) == 1 and len(claims[0][1]) == 1) else None,
                              claim=next(iter(statements)) if len(statements) == 1 else None)


def exact_title(answer, titles):
    key = answer.strip().casefold()
    matches = [doc for doc, title in titles.items() if key and title and title.strip().casefold() == key]
    return matches[0] if len(matches) == 1 else None


def named_original(answer, titles):
    names = mentioned_pages(answer, titles)
    return next(iter(names)) if len(names) == 1 else None


def mentioned_pages(answer, titles):
    """Keep distinct mentions, including duplicate titles, but ignore nested matches."""
    import re
    answer = answer.casefold()
    matches = []
    for key, title in titles.items():
        title = (title or "").strip().casefold()
        if title:
            pattern = r"(?<!\w)" + re.escape(title) + r"(?!\w)"
            matches.extend((m.start(), m.end(), key) for m in re.finditer(pattern, answer))
    # Longest first at a common start. Equal spans on two pages stay ambiguous.
    names = set()
    previous = (-1, -1)
    for start, end, key in sorted(matches, key=lambda item: (item[0], -item[1])):
        if end > previous[1] or previous == (start, end):
            names.add(key)
            previous = (start, end)
    return names


def split_sentence_span(markdown, start, boundary, end):
    """Only two complete, plain root blocks separated inside a sentence."""
    raw = markdown.encode()
    if not 0 <= start < boundary < end <= len(raw):
        return False
    left = raw[start:boundary].rstrip(b"\r\n")
    stop = start + len(left)
    if not left or stop == boundary:
        return False
    return (cited_prose_span(markdown, [(start, stop)]) == (start, stop)
            and cited_prose_span(markdown, [(boundary, end)]) == (boundary, end)
            and left.decode()[-1].isalnum() and raw[boundary:end].decode()[0].islower())


def _split_sentence_lead(document_id, saved, witnesses, quote):
    """A unique literal bridge can nominate a split sentence for the existing comparison."""
    import json
    from itertools import pairwise
    from .source_quote_binding import unique_quote_span
    from .revision_discovery import MAX_COMPARISON_PROSE_BYTES

    raw = saved.markdown.encode()
    ranges = sorted(set(witnesses))
    if len(ranges) == 1:
        # A broad section is evidence only for the exact quoted sentence.
        # Require the quote itself to cover two whole blocks, never just a bridge.
        import re
        match = unique_quote_span(saved.markdown, quote)
        if not match:
            return None
        start = len(saved.markdown[:match[0]].encode())
        end = start + len(saved.markdown[match[0]:match[1]].encode())
        left, right = ranges[0]
        if (left, right) != (0, len(raw)):
            return None
        breaks = list(re.finditer(rb"(?:\r?\n){2,}", raw[start:end]))
        if len(breaks) != 1:
            return None
        gap, = breaks
        ranges = [(start, start + gap.start()), (start + gap.end(), end)]
    candidates = []
    for (start, stop), (boundary, end) in pairwise(ranges):
        if stop > boundary or raw[stop:boundary].strip(b"\r\n"):
            continue
        end = boundary + len(raw[boundary:end].rstrip(b"\r\n"))
        left, right = raw[start:stop].split(), raw[boundary:end].split()
        if min(len(left), len(right)) < 3:
            continue
        bridge = b" ".join(left[-3:] + right[:3]).decode()
        if unique_quote_span(quote, bridge) is None or unique_quote_span(saved.markdown, bridge) is None:
            continue
        if not split_sentence_span(saved.markdown, start, boundary, end):
            continue
        if len(json.dumps([saved.title, raw[start:end].decode()]).encode()) > MAX_COMPARISON_PROSE_BYTES:
            return "discovery_limit"
        digest = sha256(raw[start:end]).hexdigest()
        candidates.append(paragraph_identity(document_id, saved, start, end, digest).model_copy(
            update={"continuation_byte": boundary}))
    if len(candidates) == 1:
        return RevisionLeads(passages=tuple(candidates))


def _current_paragraph(conn, world_id, claims, *, original_account, claim=None, answer=None, split_quote=None,
                       previous_markdown=None, snapshots=None):
    from application_state.content import pages
    from .build_related_pages import PageReference

    candidates = {}
    for basis, reads in claims:
        try:
            document_id = UUID(str(basis.document_id))
        except ValueError:
            return "unavailable"
        if document_id not in candidates:
            saved = (snapshots or {}).get(document_id) or pages.saved_prose_snapshot(conn, document_id, world_id=world_id)
            if saved is None:
                return "unavailable"
            candidates[document_id] = (saved, [])
        saved, witnesses = candidates[document_id]
        if (getattr(basis, "visibility", saved.visibility_state) != saved.visibility_state
                or getattr(basis, "title", saved.title) != saved.title):
            return "stale"
        if saved.dirty:
            return "dirty"
        if saved.object_revision != basis.registry_revision:
            if not (type(basis) is PageReference and basis.world_id == world_id and basis.recap is None
                    and saved.object_revision > basis.registry_revision and saved.recap_session is None
                    and len(claims) == 1 and answer is None):
                return "stale"
        if basis.content_sha256 != saved.content_sha256:
            from application_state.content.markdown_source_blocks import unchanged_section_span

            if (saved.object_revision == basis.registry_revision or previous_markdown is None
                    or sha256(previous_markdown.encode()).hexdigest() != basis.content_sha256):
                return "stale"
            previous = paragraph_span(previous_markdown, reads, claim=claim)
            if isinstance(previous, str):
                return "stale"
            start, end, digest = previous
            current = unchanged_section_span(previous_markdown, saved.markdown, start, end)
            if current is None:
                return "stale"
            # A broad citation relied on a unique statement. Recheck that
            # statement across the new page, including any new siblings.
            from .source_quote_binding import unique_quote_span

            raw = previous_markdown.encode()
            for a, b in reads:
                if start <= a and b <= end and unique_quote_span(saved.markdown, raw[a:b].decode()) is None:
                    return "stale"
            if any(raw[a:start].strip() or raw[end:b].strip() for a, b in reads):
                whole = [(0, len(saved.markdown.encode()))]
                if paragraph_span(saved.markdown, whole, claim=claim) != (*current, digest):
                    return "stale"
            return paragraph_identity(document_id, saved, *current, digest)
        witnesses.append(reads)
    # A retelling can be the only cited evidence. It never identifies the
    # underlying account, even when the Graph origin is a workspace page.
    if answer is not None:
        named = named_original(answer, {key: saved.title for key, (saved, _) in candidates.items()})
        if named is None:
            return "competing"
        candidates = {named: candidates[named]}
    if len(candidates) > 1 and not original_account:
        return "competing"
    candidates = {key: pair for key, pair in candidates.items() if pair[0].recap_session is None}
    if not candidates:
        return "discovery_required"
    if len(candidates) != 1:
        return "competing"
    document_id, (saved, groups) = next(iter(candidates.items()))
    markdown = saved.markdown
    witnesses = []
    offsets = None
    source = markdown.encode()
    for reads in groups:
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
    span = paragraph_span(markdown, witnesses, claim=claim)
    if span == "unsupported":
        if split_quote and len(groups) == 1 and saved.recap_session is None:
            lead = _split_sentence_lead(document_id, saved, witnesses, split_quote)
            if lead is not None:
                return lead
        from .revision_discovery import cited_passage_leads
        return cited_passage_leads(document_id, saved, witnesses, claim)
    if isinstance(span, str):
        return span
    start, end, digest = span
    identity = paragraph_identity(document_id, saved, start, end, digest)
    if answer is not None:
        import json
        from .revision_discovery import MAX_COMPARISON_PROSE_BYTES
        if len(json.dumps([saved.title, source[start:end].decode()]).encode()) > MAX_COMPARISON_PROSE_BYTES:
            return "discovery_limit"
        return RevisionLeads(passages=(identity,))
    return identity


def paragraph_identity(document_id, saved, start, end, digest):
    return CitedParagraph(document_id=document_id, object_revision=saved.object_revision,
        work_revision_id=saved.work_revision_id, working_copy_revision=saved.working_copy_revision,
        content_sha256=saved.content_sha256, start_byte=start, end_byte=end, paragraph_sha256=digest)
