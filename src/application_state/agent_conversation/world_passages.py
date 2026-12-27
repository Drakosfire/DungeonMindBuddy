"""Local passage selection for authorized, unindexed World pages."""
from collections import Counter
from math import fsum
import re

from src.token_resolution.defaults import default_generic_defaults

from .native_source_catalog import PASSAGE_BYTES, recap_coverage_limit


FILLER = default_generic_defaults().query_signal_stopwords


def terms(text):
    return set(re.findall(r"\w+", text.casefold()))


def prior_terms(dialogue):
    """GM context can rank authorized sources. Assistant assertions cannot."""
    return {word for item in dialogue if item["role"] == "user"
            for word in terms(item["content"])}


def relevant_pages(question, pages, matches, *, dialogue=()):
    """Rank once against the original catalog. Never peel off weaker tiers on retry."""
    query = terms(question) - FILLER
    hits = {}
    for handle, page in pages.items():
        matched = matches.get((page.document_id, page.registry_revision), ())
        hits[handle] = query & (terms(page.title) | {word.casefold() for word in matched})
    # Compare the full frozen catalog each time. A generic term shared
    # by every recap must not cause an enumeration of the collection.
    # Match the actual adjacent session label, never unrelated numbers.
    tokens = re.findall(r"\w+", question.casefold())
    pairs = set(zip(tokens, tokens[1:]))
    titles = {handle for handle, page in pages.items() if page.recap and
              (("session", str(page.recap.session)) in pairs or
               (terms(page.title) and terms(page.title) <= terms(question) and
                not terms(page.title) <= {"session", str(page.recap.session)}))}
    if titles:
        return titles
    # Preserve the most recently named session as a navigation option
    # for elliptical follow-ups. It does not authorize reading that page.
    prior = set()
    for message in reversed(dialogue):
        if message["role"] != "user":
            continue
        words = re.findall(r"\w+", message["content"].casefold())
        pairs = set(zip(words, words[1:]))
        prior = {k for k, p in pages.items() if p.recap and
                 ("session", str(p.recap.session)) in pairs}
        if prior:
            break
    # Rank within this authorized catalog. Several common matches can
    # otherwise bury the only source naming a distinctive subject.
    counts = Counter(word for words in hits.values() for word in words)
    scores = {key: fsum(1 / counts[word] for word in words)
              for key, words in hits.items()
              if words and (pages[key].recap is None or not words <= terms(pages[key].title))}
    if not scores:
        return prior
    strongest = max(scores.values())
    eligible = {key for key, value in scores.items() if value == strongest}
    if len(eligible) > 1 and all(pages[key].recap for key in eligible) and (
            len({frozenset(hits[key]) for key in eligible}) == 1
            and len(eligible) == sum(page.recap is not None for page in pages.values())):
        return prior
    return eligible | prior


def passages(question, title, choices, *, recap, dialogue=()):
    """Select exact sentence IDs, preserving the original order and byte identity."""
    if not choices:
        return {}
    query = terms(question) - FILLER
    context = prior_terms(dialogue) - FILLER if recap else set()
    hits = {key: terms(text) & query for key, text in choices.items()}
    # Consult GM history only if the present question has no substantive
    # match. It must not displace explicit new subject matter.
    if not any(hits.values()):
        hits = {key: terms(text) & context for key, text in choices.items()}
        if not any(hits.values()):
            return {}
    # EvidenceSelection IDs contain the original line and sentence offset.
    # Keep adjacent qualifications on the same line together.
    lines = {}
    for key in choices:
        lines.setdefault(tuple(key.split(".")[:2]), []).append(key)
    line_hits = {line: set().union(*(hits[k] for k in keys)) for line, keys in lines.items()}
    frequency = Counter(word for words in line_hits.values() for word in words)

    def weight(words):
        return fsum(1 / frequency[word] for word in words)

    def relevance(line):
        heading = choices[lines[line][0]].lstrip().startswith("#")
        return weight(line_hits[line]), not heading

    first = max(lines, key=relevance)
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
    limit = recap_coverage_limit(total) if recap else PASSAGE_BYTES
    if sum(len(choices[k].encode()) for k in best) > limit:
        return {}
    selected = set(best)
    return {key: text for key, text in choices.items() if key in selected}
