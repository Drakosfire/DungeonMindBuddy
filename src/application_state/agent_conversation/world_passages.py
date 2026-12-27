"""Local passage selection for authorized, unindexed World pages."""
import re

from .native_source_catalog import recap_coverage_limit


def terms(text):
    return set(re.findall(r"\w+", text.casefold()))


def _qualification(text):
    # This is source continuity, never a classifier over a GM request.
    return text.lstrip(" #*-_>").casefold().startswith((
        "correction:", "update:", "erratum:", "actually,", "however,", "but ",
        "that was ", "that report ", "instead,", "except ", "clarification:",
    ))


def passages(question, title, choices, *, recap):
    """Select exact sentence IDs, preserving the original order and byte identity."""
    if not choices:
        return {}
    query = terms(question)
    hits = {key: terms(text) & query for key, text in choices.items()}
    # EvidenceSelection IDs contain the original line and sentence offset.
    # Keep the strongest line together, including adjacent corrections within
    # that line. Do not expand a tie into every paragraph of the document.
    lines = {}
    for key in choices:
        lines.setdefault(tuple(key.split(".")[:2]), []).append(key)
    groups = []
    for keys in lines.values():
        if groups and _qualification(choices[keys[0]]):
            groups[-1].extend(keys)
        else:
            groups.append(list(keys))
    best = max(groups, key=lambda keys: len(set().union(*(hits[k] for k in keys))))
    if len(best) == len(choices) > 1:
        # A merged correction and its original occupy the entire page.
        # Splitting either line could invert the meaning of the evidence.
        if len(lines) > 1:
            return {}
        # A single-line page still needs a proper excerpt. Keep the strongest
        # hit with attached qualifications, or report a gap if
        # that would disclose the entire page.
        anchor = max(range(len(best)), key=lambda i: len(hits[best[i]]))
        if not hits[best[anchor]]:
            return {}
        # An explicit correction must not be detached from the original.
        left = anchor
        while left and _qualification(choices[best[left]]):
            left -= 1
        right = anchor + 2
        while right < len(best) and _qualification(choices[best[right]]):
            right += 1
        best = best[left:right]
        if len(best) == len(choices):
            return {}
    total = sum(len(text.encode()) for text in choices.values())
    if recap and sum(len(choices[k].encode()) for k in best) > recap_coverage_limit(total):
        return {}
    return {key: choices[key] for key in best}
