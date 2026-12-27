"""Exact source spans shared by content presentation and authored evidence.

Offsets are UTF-8 byte positions, not editor identities. No normalization occurs.
"""

import re
from markdown_it import MarkdownIt


def source_block_spans(text: str) -> tuple[tuple[int, int], ...]:
    return _partition(text)[0]


def placement_spans(text: str) -> tuple[tuple[int, int], ...]:
    """Root blocks and whole sibling list items, only for editing and moves.

    Markdown merges adjacent lists of the same kind even across a blank
    line. A direct child of a root list still starts an independent item.
    Leave nested items, callouts and source citation blocks intact.
    """
    protected = set()
    # Preserve the first real block boundary for insertion and move proofs.
    # Source citations still attach leading blank lines to the first block.
    spans, offsets, tokens = _partition(text, protected_lines=protected, keep_leading_gap=True)
    if not spans:
        return ()
    starts = {a for a, _ in spans}
    for token in tokens:
        if token.type == "list_item_open" and token.level == 1 and token.map:
            line = token.map[0]
            if line not in protected:
                starts.add(offsets[line])
    boundaries = sorted(starts) + [spans[-1][1]]
    return tuple(zip(boundaries, boundaries[1:]))


def _partition(text, *, protected_lines=None, keep_leading_gap=False):
    if not isinstance(text, str):
        raise ValueError("Authored body must be exact text")
    if not text:
        return (), (), ()
    # Match parser line boundaries without normalizing the frozen raw bytes.
    raw_lines = re.findall(r".*?(?:\r\n|\n|\r|$)", text, flags=re.S)
    raw_lines = [line for line in raw_lines if line]
    offsets = [0]
    for line in raw_lines:
        offsets.append(offsets[-1] + len(line.encode("utf-8")))
    tokens = MarkdownIt("commonmark", {"html": True, "store_labels": True}).enable("table").parse(text)
    spans = [
        (token.map[0], token.map[1])
        for token in tokens
        if token.level == 0 and token.map
    ]
    fences = [
        token.map
        for token in tokens
        if token.type in {"fence", "code_block"} and token.map
    ]
    stack = []
    for index, line in enumerate(raw_lines):
        if any(start <= index < end for start, end in fences):
            continue
        marker = re.match(r"^ {0,3}:::[ \t]*(.*?)[\r\n]*$", line)
        if not marker:
            continue
        if marker.group(1).strip():
            stack.append(index)
        elif stack:
            start = stack.pop()
            if not stack:
                spans.append((start, index + 1))
                if protected_lines is not None:
                    protected_lines.update(range(start, index + 1))
    if stack:
        spans.append((stack[0], len(raw_lines)))
        if protected_lines is not None:
            protected_lines.update(range(stack[0], len(raw_lines)))
    starts = {0, len(raw_lines)} | {start for start, _ in spans}
    starts = sorted(
        start
        for start in starts
        if not any(left < start < right for left, right in spans)
    )
    encoded = text.encode("utf-8")
    if not keep_leading_gap and len(starts) > 2 and not encoded[: offsets[starts[1]]].strip():
        starts.pop(1)
    result = tuple(
        (offsets[first], offsets[last])
        for first, last in zip(starts, starts[1:])
        if offsets[first] != offsets[last]
    )
    if b"".join(encoded[left:right] for left, right in result) != encoded:
        raise ValueError("Authored block partition changed frozen text")
    return result, offsets, tokens


def _graph_reference_row(inline) -> bool:
    """Only standalone Graph links with a plain label can accompany prose."""
    parts = inline.children or ()
    if len(parts) == 4 and parts[0].type == "text" and re.fullmatch(
        r"(?:relevant|related|context|tags?|references?):[ \t]+", parts[0].content, re.I
    ):
        parts = parts[1:]
    if [t.type for t in parts] != ["link_open", "text", "link_close"]:
        return False
    link, label, _ = parts
    if link.markup == "autolink" or "label" in link.meta:
        return False
    return bool(label.content.strip() and link.attrGet("title") is None and re.fullmatch(
        r"(?:#dmb-ref:graph-node:|dmb-node:)[a-zA-Z0-9][a-zA-Z0-9_.:-]*", link.attrGet("href") or ""
    ))


def cited_prose_span(text: str, ranges: list[tuple[int, int]], *, covering_reads=()) -> tuple[int, int] | None:
    """Require each witness to cover the same plain paragraph, parsing Markdown once."""
    return _prose_span(text.encode(), _partition(text), ranges, covering_reads)


def _section_path(raw, parsed, position):
    """Keep the preamble and each enclosing heading's own prose, excluding siblings."""
    blocks, offsets, tokens = parsed
    roots = {left for left, _ in blocks}
    headings = [(int(t.tag[1:]), offsets[t.map[0]], tokens[i + 1].content)
                for i, t in enumerate(tokens)
                if t.type == "heading_open" and t.level == 0 and offsets[t.map[0]] in roots]
    path, seen, repeated = [], set(), set()
    sections = [(0, 0, ""), *headings]
    for (depth, left, title), (_, right, _) in zip(sections, [*headings, (0, len(raw), "")]):
        while path and path[-1][0] >= depth:
            path.pop()
        path.append((depth, " ".join(title.casefold().split()), left, right))
        key = tuple(row[:2] for row in path)
        if key in seen:
            repeated.add(key)
        seen.add(key)
        if left <= position < right:
            selected = key
            context = [raw[a:b].rstrip(b"\r\n") for _, _, a, b in path]
    if any(selected[:i] in repeated for i in range(1, len(selected) + 1)):
        return None
    return selected, context


def unchanged_section_span(previous, current, start, end):
    """Relocate unique plain prose only across edits outside its heading path."""
    old, new = previous.encode(), current.encode()
    fragment = old[start:end]
    at = new.find(fragment)
    if at < 0 or old.find(fragment) != start or old.find(fragment, start + 1) >= 0 or new.find(fragment, at + 1) >= 0:
        return None
    parsed = _partition(current)
    span = at, at + len(fragment)
    if _prose_span(new, parsed, [span], ()) != span:
        return None
    original = _section_path(old, _partition(previous), start)
    if original is None or original != _section_path(new, parsed, at):
        return None
    return span


def matching_prose_spans(text, sections, terms):
    """Only complete eligible paragraphs inside the selected sections."""
    raw = text.encode()
    parsed = _partition(text)
    for left, right in parsed[0]:
        end = left + len(raw[left:right].rstrip())
        if end <= left:
            continue
        covering = [(b, words) for a, b, words in sections if a <= left and end <= b]
        if not covering:
            continue
        hits = set(terms(raw[left:end].decode()))
        limits = [b for b, words in covering if not hits.isdisjoint(words)]
        if limits:
            span = _prose_span(raw, parsed, [(left, end)], ())
            if span is not None and left <= span[0] and span[1] <= max(limits):
                yield span


def _prose_span(raw, parsed, ranges, covering_reads):
    blocks, offsets, tokens = parsed
    if covering_reads:
        # A quote inside a broad read must not hide clipped blocks at its edges.
        starts, ends = set(), set()
        for left, right in blocks:
            block = raw[left:right]
            starts.add(right - len(block.lstrip()))
            ends.add(left + len(block.rstrip()))
        if any(a not in starts or b not in ends for a, b in covering_reads):
            return None
    start = min(a for a, _ in ranges)
    end = max(b for _, b in ranges)
    paragraphs = iter(
        (offsets[t.map[0]], offsets[t.map[1]], tokens[i + 1])
        for i, t in enumerate(tokens) if t.level == 0 and t.type == "paragraph_open"
    )
    current = next(paragraphs, None)
    result = None
    for left, right in blocks:
        if left >= end or right <= start:
            continue
        while current and current[0] < left:
            current = next(paragraphs, None)
        if not current or current[1] > right:
            return None
        first, last, inline = current
        if inline.type != "inline" or any(
            line.lstrip().startswith(b":::") for line in raw[left:right].splitlines()
        ):
            return None
        if raw[max(left, start):first].strip() or raw[last:min(right, end)].strip():
            return None
        if _graph_reference_row(inline):
            # A wider read must never mask a clipped link in another read.
            limit = first + len(raw[first:last].rstrip())
            if any(a < right and b > left and (a > first or b < limit) for a, b in ranges):
                return None
            continue
        if result is not None or any(t.type not in {"text", "softbreak"} for t in inline.children):
            return None
        result = first, first + len(raw[first:last].rstrip(b"\r\n"))
    return result
