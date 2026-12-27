"""Local passage selection for authorized, unindexed World pages."""
from .native_source_catalog import recap_coverage_limit
import re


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
              if terms(page.title) and terms(page.title) <= query}
    if titles:
        return titles
    strongest = max(map(len, hits.values()), default=0)
    if not strongest:
        return set()
    return {handle for handle, words in hits.items() if len(words) == strongest
            and (page_session(pages[handle]) is None or
                 not words <= terms(pages[handle].title) or
                 str(page_session(pages[handle])) in query)}


def page_session(page):
    return page.recap.session if page.recap is not None else None


def passages(question, title, choices, *, recap):
    """Select exact sentence IDs, preserving the original order and byte identity."""
    if not choices:
        return {}
    query = terms(question) - terms(title)
    hits = {key: terms(text) & query for key, text in choices.items()}
    # Prefer passages covering more of the question. Keep a title-only
    # lookup useful by showing the first substantive passage.
    ranked = sorted(choices, key=lambda k: -len(hits[k]))
    total = sum(len(text.encode()) for text in choices.values())
    remaining = recap_coverage_limit(total) if recap else total
    keep = set()
    for key in ranked:
        if keep and (len(hits[key]) < len(hits[ranked[0]]) or not hits[key]):
            continue
        size = len(choices[key].encode())
        if size > remaining:
            continue
        remaining -= size
        keep.add(key)
    return {key: text for key, text in choices.items() if key in keep}
