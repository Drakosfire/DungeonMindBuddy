"""Keep authored Graph link destinations out of model-visible source text."""

import re

from graph_memory.anchor_quotes import find_anchor_quote_matches

_TYPED_DESTINATION = re.compile(
    r"(?<=\])\(\s*(?:"
    r"<(?:#dmb-ref:graph-node:|dmb-node:)[^\s>]+>"
    r"|(?:#dmb-ref:graph-node:|dmb-node:)[^\s)]+"
    r")\s*\)"
)


def mask_graph_reference_destinations(text: str) -> str:
    return _TYPED_DESTINATION.sub("", text)


def restore_graph_reference_quote(source: str, quote: str) -> str | None:
    """Translate a uniquely matched projected quote back to exact original source."""
    destinations = tuple(_TYPED_DESTINATION.finditer(source))
    if not destinations:
        return quote
    matches = find_anchor_quote_matches(mask_graph_reference_destinations(source), [quote])
    if len(matches) != 1:
        return None
    start, end = matches[0].char_start, matches[0].char_end
    removed = 0
    raw_start, raw_end = start, end
    for destination in destinations:
        visible_offset = destination.start() - removed
        width = destination.end() - destination.start()
        if visible_offset <= start:
            raw_start += width
        if visible_offset < end:
            raw_end += width
        removed += width
    return source[raw_start:raw_end]
