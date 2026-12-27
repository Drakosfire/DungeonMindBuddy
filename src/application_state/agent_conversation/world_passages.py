"""Local passage selection for authorized, unindexed World pages."""
from collections import Counter
from math import fsum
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
    # Rank within this authorized catalog. Several common matches can
    # otherwise bury the only source naming a distinctive subject.
    counts = Counter(word for words in hits.values() for word in words)
    scores = {key: fsum(1 / counts[word] for word in words)
              for key, words in hits.items()
              if words and (pages[key].recap is None or not words <= terms(pages[key].title))}
    if not scores:
        return set()
    strongest = max(scores.values())
    eligible = {key for key, value in scores.items() if value == strongest}
    if len(eligible) > 1 and all(pages[key].recap for key in eligible) and (
            len({frozenset(hits[key]) for key in eligible}) == 1
            and len(eligible) == sum(page.recap is not None for page in pages.values())):
        return set()
    return eligible


def passages(question, title, choices, *, recap):
    """Select exact sentence IDs, preserving the original order and byte identity."""
    if not choices:
        return {}
    query = terms(question) - terms(title)
    hits = {key: terms(text) & query for key, text in choices.items()}
    # EvidenceSelection IDs contain the original line and sentence offset.
    # Keep adjacent qualifications on the same line together.
    lines = {}
    for key in choices:
        lines.setdefault(tuple(key.split(".")[:2]), []).append(key)
    line_hits = {line: set().union(*(hits[k] for k in keys)) for line, keys in lines.items()}
    frequency = Counter(word for words in line_hits.values() for word in words)

    def weight(words):
        return fsum(1 / frequency[word] for word in words)

    first = max(lines, key=lambda line: weight(line_hits[line]))
    best = list(lines[first])
    covered = set(line_hits[first])
    # Include independent details located elsewhere. Require corroborating
    # overlap so a stray common word cannot pull in an unrelated paragraph.
    for line in sorted(lines, key=lambda line: -weight(line_hits[line])):
        if len(line_hits[line] - covered) < 2:
            continue
        if len(best) + len(lines[line]) == len(choices):
            continue
        best.extend(lines[line])
        covered.update(line_hits[line])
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
    selected = set(best)
    return {key: text for key, text in choices.items() if key in selected}
