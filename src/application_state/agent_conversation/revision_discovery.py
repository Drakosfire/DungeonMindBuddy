"""Follow the cited answer and the offer's authorized search, never the open page."""
from hashlib import sha256
import json
from uuid import UUID

from application_state.content import pages
from application_state.content.markdown_source_blocks import matching_prose_spans
from .corpus_source_search import terms
from .revision_destination import MAX_REVISION_LEADS, RevisionLeads, paragraph_identity


# Keep the complete comparison small enough for the shared World/Build
# decision alongside the correction, offer, questions and provider envelope.
MAX_COMPARISON_PROSE_BYTES = 16_384


def prior_search_leads(conn, turn, objective, rows, native_origin):
    from .dialogue_projection import prior_base
    from .native_corpus import NativeBodySearchObservedV1, NativeCorpusCatalogV1
    from .repository import get_turn

    objective.require_scope(turn.world_id, turn.conversation_id, turn.sequence)
    searches = {}
    # A preview may have pushed the offer outside the opening history.
    for key in dict.fromkeys([objective.offer_turn_id, *(ref.turn_id for ref in objective.citations)]):
        stored = rows[key] if key in rows else get_turn(conn, turn.world_id, key)
        if stored is None:
            return "unavailable"
        envelope, prior, _ = prior_base(stored)
        if (prior is None or envelope.turn_id != key or envelope.world_id != turn.world_id
                or envelope.conversation_id != turn.conversation_id or envelope.sequence > objective.offer_sequence
                or (key == objective.offer_turn_id and envelope.sequence != objective.offer_sequence)):
            return "unavailable"
        for event in getattr(prior.graph_context_execution, "events", ()):
            if not isinstance(event, NativeBodySearchObservedV1):
                continue
            catalogs = {c.catalog_sha256: c for c in event.catalogs if isinstance(c, NativeCorpusCatalogV1)}
            for hit in event.matches:
                catalog = catalogs.get(hit.catalog_sha256)
                if catalog is None:
                    continue  # Published recap passages have no editable workspace origin.
                if catalog.authority.managed_world_id != turn.world_id:
                    return "unavailable"
                _, hits = searches.setdefault(hit.catalog_sha256, (catalog, {}))
                hits.setdefault(hit.section_id, set()).update(hit.matched_terms)
    return _passages(conn, turn.world_id, searches, native_origin)


def _passages(conn, world_id, searches, native_origin):
    # Allow one snapshot per source in each of the answer and offer searches.
    # Check both grants if their epochs differ. Count actual pages after grouping.
    if len(searches) > 2 * MAX_REVISION_LEADS:
        return "discovery_limit"
    sources = {}
    for catalog, hits in searches.values():
        try:
            basis = native_origin(world_id, catalog)
            if basis is None or basis == "recap":
                continue
            document_id = UUID(basis.document_id)
        except ValueError:
            return "unavailable"
        if basis.content_sha256 != catalog.source.revision.content_sha256:
            return "unavailable"
        previous, sections = sources.setdefault(document_id, (basis, {}))
        if previous != basis:
            return "stale"
        if not hits.keys() <= {section.section_id for section in catalog.sections}:
            return "unavailable"
        for section in catalog.sections:
            if section.section_id in hits:
                sections.setdefault((section.byte_start, section.byte_end), set()).update(hits[section.section_id])

    if len(sources) > MAX_REVISION_LEADS:
        return "discovery_limit"
    matches = []
    for document_id, (basis, sections) in sources.items():
        saved = pages.saved_prose_snapshot(conn, document_id, world_id=world_id)
        if saved is None:
            return "unavailable"
        if saved.object_revision != basis.registry_revision or saved.content_sha256 != basis.content_sha256:
            return "stale"
        if saved.recap_session is not None:
            continue
        if saved.dirty:
            return "dirty"
        matches.append((document_id, saved, [(a, b, words) for (a, b), words in sections.items()]))
    return _leads(matches)


def redirect_title(answer):
    """Bound the title span after the redirect vote. Never search inside a longer name."""
    import re
    # A complex instruction needs a fresh, unambiguous target. In particular,
    # don't treat the excluded page in "not X" as the requested page.
    if re.search(r"\b(?:no|not|never|except|without|rather than|instead of)\b|n['’]t\b", answer, re.I):
        return None
    match = re.fullmatch(
        r"(?:instead[, ]+)?(?:please\s+)?"
        r"(?:(?:change|revise|edit|update)\s+(?:it|(?:the|that|this)\s+(?:passage|account|paragraph|story))\s+(?:in|on)\s+|"
        r"(?:use|revise|edit|update|change|target)\s+|"
        r"(?:apply|make|put|do|save|write|move|switch)\s+"
        r"(?:[^,;.!?\n]+?\s+)??(?:to|in|on|into)\s+)"
        r"(?P<title>.+?)(?:\s+instead)?[.!]?", answer.strip(), re.I)
    if not match:
        return None
    title = match['title'].strip()
    if title and (title[0], title[-1]) in {('"', '"'), ('“', '”'), ("'", "'"), ('‘', '’')}:
        title = title[1:-1].strip()
    return title or None


def redirected_page_leads(conn, world_id, proposal, answer):
    """A redirect replaces the destination. Never fall back to the offered page."""
    return titled_page_leads(conn, world_id, proposal, redirect_title(answer))


def titled_page_leads(conn, world_id, proposal, title, *, clarification=False):
    from .revision_destination import exact_title
    if not title:
        return "unavailable"
    titles = pages.saved_prose_titles(conn, world_id)
    if clarification:
        # A whole title and a directive may name different pages. Never pick by order.
        names = {name.strip().casefold() for name in (title, redirect_title(title)) if name}
        matches = [key for key, name in titles.items() if name and name.strip().casefold() in names]
        if len(matches) != 1:
            return "competing"
        document, = matches
    else:
        document = exact_title(title, titles)
        if document is None:
            return "unavailable"
    saved = pages.saved_prose_snapshot(conn, document, world_id=world_id)
    if saved is None or saved.recap_session is not None or saved.title != titles[document]:
        return "stale"
    if saved.dirty:
        return "dirty"
    words = set(terms(proposal.basis_quote + " " + proposal.author_quote))
    if not words:
        return "passage_required"
    return _leads([(document, saved, [(0, len(saved.markdown.encode()), words)])])


def title_labels(titles):
    """Search readable title text only. Keep the stored titles for snapshot checks."""
    from markdown_it import MarkdownIt

    parser = MarkdownIt("commonmark")
    labels = {}
    for key, title in titles.items():
        if not title:
            continue
        parts = []
        for token in parser.parseInline(title)[0].children:
            if token.type in ("text", "code_inline"):
                parts.append(token.content)
            elif token.type in ("image", "softbreak", "hardbreak"):
                parts.append(" ")
        label = " ".join("".join(parts).split())
        if label:
            labels[key] = label
    return labels


def matching_page_ids(conn, world_id, title):
    """Treat the full answer as one title. Visible and stored spellings compete."""
    titles = pages.saved_prose_titles(conn, world_id, direct=True)
    labels = title_labels(titles)
    name = " ".join(title.casefold().split())
    return {key for key, raw in titles.items() if name and
            name in (" ".join((raw or "").casefold().split()), labels.get(key, "").casefold())}


def named_original_leads(conn, world_id, title, document_id):
    if matching_page_ids(conn, world_id, title) != {document_id}:
        return "stale"
    saved = pages.saved_prose_snapshot(conn, document_id, world_id=world_id, direct=True)
    if not saved or saved.recap_session is not None:
        return "stale"
    leads = _leads([(document_id, saved, [(0, len(saved.markdown.encode()), set(terms(saved.markdown)))])])
    if isinstance(leads, RevisionLeads):
        return leads.model_copy(update={"page_catalog_sha256": pages.prose_catalog_digest(conn, world_id, direct=True)})
    return leads


def direct_page_leads(conn, world_id, search):
    """Titles and prose can each nominate passages. Neither can authorize a change."""
    words = set(terms(" ".join(search)))
    if not words:
        return "discovery_required"
    if len(words) > 1024:
        return "discovery_limit"
    titles = pages.saved_prose_titles(conn, world_id, direct=True)
    named = {key for key, label in title_labels(titles).items() if not words.isdisjoint(terms(label))}
    if len(named) > MAX_REVISION_LEADS:
        return "discovery_limit"
    matches = pages.search_saved_prose(conn, world_id, words, tokenize=terms, limit=MAX_REVISION_LEADS, direct=True)
    if matches is None:
        return "discovery_limit"
    candidates = dict(matches)
    if len(named | candidates.keys()) > MAX_REVISION_LEADS:
        return "discovery_limit"
    for key in sorted(named - candidates.keys()):
        saved = pages.saved_prose_snapshot(conn, key, world_id=world_id, direct=True)
        if not saved or saved.title != titles[key] or saved.recap_session is not None:
            return "stale"
        candidates[key] = saved
    # A title match supplies no evidence about which paragraph to edit.
    leads = _leads((key, saved, [(0, len(saved.markdown.encode()),
                     set(terms(saved.markdown)) if key in named else words)])
                   for key, saved in candidates.items())
    if isinstance(leads, RevisionLeads):
        return leads.model_copy(update={"page_catalog_sha256": pages.prose_catalog_digest(conn, world_id, direct=True)})
    return leads


def saved_page_leads(conn, world_id, proposal, *, retained=None):
    """Use both accounts, never the acceptance text, cursor, or current tab."""
    words = set(terms(proposal.basis_quote + " " + proposal.author_quote))
    if not words:
        return "discovery_required"
    catalog = pages.prose_catalog_digest(conn, world_id)
    if retained is not None:
        # Only the locked, persisted opening may supply these locations.
        # current_passages still checks each actual paragraph and draft revision.
        return retained if retained.page_catalog_sha256 == catalog else "stale"
    matches = pages.search_saved_prose(conn, world_id, words, tokenize=terms, limit=MAX_REVISION_LEADS)
    if matches is None:
        return "discovery_limit"
    leads = _leads((key, saved, [(0, len(saved.markdown.encode()), words)]) for key, saved in matches)
    if isinstance(leads, RevisionLeads):
        return leads.model_copy(update={"page_catalog_sha256": catalog})
    return leads


def cited_passage_leads(document_id, saved, witnesses, claim):
    """A paraphrase can nominate complete paragraphs inside one verified read, never select one."""
    if not claim or len(set(claim.casefold().split())) < 4 or len(set(witnesses)) != 1:
        return "unsupported"
    words = set(terms(claim))
    if not words:
        return "unsupported"
    start, end = witnesses[0]
    raw = saved.markdown.encode()
    if not 0 <= start < end <= len(raw):
        return "unsupported"
    if start or end != len(raw):
        from application_state.content.markdown_source_blocks import source_block_spans
        for left, right in source_block_spans(saved.markdown):
            # Preserve indentation and trailing spaces, which belong to the saved
            # paragraph. A clipped competitor must not disappear from comparison.
            if left >= end or right <= start:
                continue
            if raw[left:start].strip(b"\r\n") or raw[end:right].strip(b"\r\n"):
                return "unsupported"
            # The parser attaches initial blank lines to the first block.
            # Include only that line-break prefix so its prose stays in the vote.
            start = min(start, left)
    leads = _leads([(document_id, saved, [(start, end, words)])])
    # Empty results must not trigger a broader World search.
    return "unsupported" if leads == "discovery_required" else leads


def _leads(matches):
    leads = []
    remaining = MAX_COMPARISON_PROSE_BYTES
    for document_id, saved, ranges in matches:
        raw = saved.markdown.encode()
        for start, end in matching_prose_spans(saved.markdown, ranges, terms):
            if saved.dirty:
                return "dirty"
            if end - start > remaining or len(leads) == MAX_REVISION_LEADS:
                return "discovery_limit"
            remaining -= len(json.dumps([saved.title, raw[start:end].decode()]).encode())
            if remaining < 0:
                return "discovery_limit"
            digest = sha256(raw[start:end]).hexdigest()
            leads.append(paragraph_identity(document_id, saved, start, end, digest))
    return RevisionLeads(passages=tuple(leads)) if leads else "discovery_required"
