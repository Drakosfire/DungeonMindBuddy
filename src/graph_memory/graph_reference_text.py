"""Keep authored Graph link destinations out of model-visible source text."""

import re

from markdown_it import MarkdownIt

from graph_memory.anchor_quotes import find_anchor_quote_matches

_MARKDOWN = MarkdownIt("commonmark")
_INLINE_DESTINATION_START = re.compile(r"(?<=\])\([ \t\n\r]*")
_WHITESPACE = re.compile(r"[ \t\n\r]*")


def _typed_destination_ranges(text: str, *, prefixes=("#dmb-ref:graph-node:", "dmb-node:")):
    last = 0
    for opening in _INLINE_DESTINATION_START.finditer(text):
        if opening.start() < last:
            continue
        destination = _MARKDOWN.helpers.parseLinkDestination(text, opening.end(), len(text))
        if not destination.ok or not _MARKDOWN.normalizeLink(destination.str).lower().startswith(prefixes):
            continue
        end = _WHITESPACE.match(text, destination.pos).end()
        if end > destination.pos and end < len(text) and text[end] != ")":
            title = _MARKDOWN.helpers.parseLinkTitle(text, end, len(text))
            if title.ok:
                end = _WHITESPACE.match(text, title.pos).end()
        if end < len(text) and text[end] == ")":
            last = end + 1
            yield opening.start(), last


def corpus_source_lines(text: str) -> list[str]:
    """Project host links as labels without shifting physical line IDs."""
    chunks = []
    cursor = 0
    for start, end in _typed_destination_ranges(text, prefixes=("#dmb-ref:", "dmb-")):
        chunks.append(text[cursor:start])
        # Keep a space on hidden lines to avoid coalescing a CR and LF.
        chunks.append(re.sub(r"[^\r\n]+", " ", text[start:end]))
        cursor = end
    chunks.append(text[cursor:])
    return re.split(r"\r\n?|\n", "".join(chunks))


def _mask_ranges(text, destinations):
    parts = []
    cursor = 0
    for start, end in destinations:
        parts.append(text[cursor:start])
        cursor = end
    return "".join([*parts, text[cursor:]])


def mask_graph_reference_destinations(text: str) -> str:
    return _mask_ranges(text, _typed_destination_ranges(text))


def restore_graph_reference_quote(source: str, quote: str) -> str | None:
    """Translate a uniquely matched projected quote back to exact original source."""
    destinations = tuple(_typed_destination_ranges(source))
    if not destinations:
        return quote
    matches = find_anchor_quote_matches(_mask_ranges(source, destinations), [quote])
    if len(matches) != 1:
        return None
    start, end = matches[0].char_start, matches[0].char_end
    removed = 0
    raw_start, raw_end = start, end
    for destination_start, destination_end in destinations:
        visible_offset = destination_start - removed
        width = destination_end - destination_start
        if visible_offset <= start:
            raw_start += width
        if visible_offset < end:
            raw_end += width
        removed += width
    return source[raw_start:raw_end]
