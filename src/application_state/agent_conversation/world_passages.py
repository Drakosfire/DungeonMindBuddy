"""Local passage selection for authorized, unindexed World pages."""
import re

from .native_source_catalog import recap_coverage_limit


def terms(text):
    return set(re.findall(r"\w+", text.casefold()))


def relevant_pages(question, pages, matches):
    """Rank once against the original catalog. Never peel off weaker tiers on retry."""
    query = terms(question)
    hits = {}
    for handle, page in pages.items():
        matched = matches.get((page.document_id, page.registry_revision), ())
        hits[handle] = query & (terms(page.title) | {word.casefold() for word in matched})
    # Compare the full frozen catalog each time. A generic term shared
    # by every recap must not cause an enumeration of the collection.
    titles = {handle for handle, page in pages.items()
              if (terms(page.title) and terms(page.title) <= query)
              or (page.recap and terms(f"Session {page.recap.session}") <= query)}
    if titles:
        return titles
    strongest = max(map(len, hits.values()), default=0)
    if not strongest:
        return set()
    eligible = {handle for handle, words in hits.items() if len(words) == strongest
                and (pages[handle].recap is None or not words <= terms(pages[handle].title))}
    if len(eligible) == len(pages) > 1 and strongest == 1:
        # A match on the same lone term across unrelated subjects gives no
        # ranking signal. Retain named subject lookups in small tied corpora.
        if len({frozenset(words) for words in hits.values()}) == 1 and all(
                page.recap for page in pages.values()):
            return set()
    return eligible


def passages(question, title, choices, *, recap):
    """Select exact sentence IDs, preserving the original order and byte identity."""
    if not choices:
        return {}
    query = terms(question) - terms(title)
    hits = {key: terms(text) & query for key, text in choices.items()}
    # EvidenceSelection IDs contain the original line and sentence offset.
    # Keep the strongest line together, including adjacent corrections within
    # that line. Do not expand a tie into every paragraph of the document.
    lines = {}
    for key in choices:
        lines.setdefault(tuple(key.split(".")[:2]), []).append(key)
    best = max(lines.values(), key=lambda keys: len(set().union(*(hits[k] for k in keys))))
    if len(best) == len(choices) > 1:
        # A single-line page still needs a proper excerpt. Keep the strongest
        # hit and a following sentence for qualification, or report a gap if
        # that would disclose the entire page.
        anchor = max(range(len(best)), key=lambda i: len(hits[best[i]]))
        if not hits[best[anchor]]:
            return {}
        best = best[anchor:anchor + 2]
        if len(best) == len(choices):
            return {}
    total = sum(len(text.encode()) for text in choices.values())
    if recap and sum(len(choices[k].encode()) for k in best) > recap_coverage_limit(total):
        return {}
    return {key: choices[key] for key in best}
