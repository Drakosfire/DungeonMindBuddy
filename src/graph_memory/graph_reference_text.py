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


def _blank_hidden(text: str) -> str:
    # Keep a space on hidden lines to avoid coalescing a CR and LF.
    return re.sub(r"[^\r\n]+", " ", text)


def _corpus_markdown():
    """Capture the exact hidden suffix of links after CommonMark resolves references."""
    from markdown_it.rules_inline.autolink import autolink
    from markdown_it.rules_inline.image import image
    from markdown_it.rules_inline.link import link

    parser = MarkdownIt("commonmark")

    def capture(rule, picture):
        def wrapped(state, silent):
            start, count = state.pos, len(state.tokens)
            accepted = rule(state, silent)
            if accepted and not silent:
                end = state.md.helpers.parseLinkLabel(state, start + int(picture), not picture)
                if end < 0:
                    raise ValueError("Cannot locate Markdown label")
                kind = "image" if picture else "link_open"
                token = next(t for t in state.tokens[count:] if t.type == kind)
                token.meta["corpus_span"] = (start, end + 1, state.pos)
            return accepted
        return wrapped

    def automatic(state, silent):
        start = state.pos
        accepted = autolink(state, silent)
        if accepted and not silent:
            destination = state.src[start + 1:state.pos - 1].lower()
            if destination.startswith(("dmb-", "https://buddy.dungeonmind.net/")):
                state.tokens[-1].meta["corpus_span"] = (start, start, state.pos)
        return accepted

    parser.inline.ruler.at("autolink", automatic)
    parser.inline.ruler.at("link", capture(link, False))
    parser.inline.ruler.at("image", capture(image, True))
    return parser


_CORPUS_MARKDOWN = _corpus_markdown()


def _hidden_ranges(lines):
    env = {}
    tokens = _CORPUS_MARKDOWN.parse("\n".join(lines), env)
    for item in (*env.get("references", {}).values(), *env.get("duplicate_refs", ())):
        start, stop = item["map"]
        for line in range(start, stop):
            yield line, 0, len(lines[line])
    for token in tokens:
        if token.type != "inline" or not token.map:
            continue

        def collect(children, base=0):
            for child in children:
                if "corpus_span" not in child.meta:
                    continue
                opening, start, end = child.meta["corpus_span"]
                if child.type == "image":
                    yield from collect(child.children or (), base + opening + 2)
                if start < end:
                    yield base + start, base + end

        for start, end in collect(token.children or ()):
            # Inline parsing removes list and quote markers. Map offsets back
            # to the physical source without ever changing a line number.
            offset = 0
            for i, part in enumerate(token.content.split("\n"), token.map[0]):
                left, right = max(0, start - offset), min(len(part), end - offset)
                if left < right:
                    column = lines[i].find(part)
                    if column < 0:
                        raise ValueError("Cannot locate Markdown destination")
                    yield i, column + left, column + right
                offset += len(part) + 1
                if offset >= end:
                    break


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

    if "[" in text or "<" in text:
        for i, left, right in sorted(_hidden_ranges(lines), reverse=True):
            lines[i] = lines[i][:left] + " " + lines[i][right:]
    return lines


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
