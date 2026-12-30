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
        if not destination.ok or (prefixes and not _MARKDOWN.normalizeLink(destination.str).lower().startswith(prefixes)):
            continue
        end = _WHITESPACE.match(text, destination.pos).end()
        if end > destination.pos and end < len(text) and text[end] != ")":
            title = _MARKDOWN.helpers.parseLinkTitle(text, end, len(text))
            if title.ok:
                end = _WHITESPACE.match(text, title.pos).end()
        if end < len(text) and text[end] == ")":
            last = end + 1
            yield opening.start(), last


def _blank_hidden(text: str) -> str:
    # Keep a space on hidden lines to avoid coalescing a CR and LF.
    return re.sub(r"[^\r\n]+", " ", text)


def corpus_source_lines(text: str) -> list[str]:
    """Keep the visible labels and physical lines of saved Markdown.

    A document's routing, import notes and link destinations are not narrative
    evidence. The durable passage still opens the unmodified original bytes.
    """
    text = re.sub(
        r"<!--.*?(?:-->|\Z)", lambda m: _blank_hidden(m[0]), text, flags=re.DOTALL
    )
    lines = re.split(r"\r\n?|\n", text)
    if lines[0].lstrip("\ufeff").strip() == "---":
        end = next((i for i, line in enumerate(lines[1:], 1) if line.strip() in ("---", "...")), None)
        from ingestion.frontmatter import DocumentMetadata

        fields = {line.partition(":")[0].strip() for line in lines[1:end] if ":" in line}
        if fields.intersection(DocumentMetadata.__annotations__):
            if end is None:
                raise ValueError("Unclosed source metadata")
            lines[:end + 1] = [""] * (end + 1)

    # CommonMark definitions can span lines and have duplicate IDs. They
    # leave no visible text of their own. Keep the labels at the use sites.
    text = "\n".join(lines)
    if "]:" in text:
        env = {}
        _MARKDOWN.parse(text, env)
        for item in (*env.get("references", {}).values(), *env.get("duplicate_refs", ())):
            start, stop = item["map"]
            lines[start:stop] = [""] * (stop - start)
        text = "\n".join(lines)

    chunks = []
    cursor = 0
    for start, end in _typed_destination_ranges(text, prefixes=()):
        chunks.append(text[cursor:start])
        chunks.append(_blank_hidden(text[start:end]))
        cursor = end
    chunks.append(text[cursor:])
    return "".join(chunks).split("\n")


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
