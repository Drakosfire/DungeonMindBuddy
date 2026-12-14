"""Exact source spans shared by content presentation and authored evidence.

Offsets are UTF-8 byte positions, not editor identities. No normalization occurs.
"""

import re
from markdown_it import MarkdownIt


def source_block_spans(text: str) -> tuple[tuple[int, int], ...]:
    return _partition(text)[0]


def _partition(text):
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
    tokens = MarkdownIt("commonmark", {"html": True}).enable("table").parse(text)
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
    if stack:
        spans.append((stack[0], len(raw_lines)))
    starts = {0, len(raw_lines)} | {start for start, _ in spans}
    starts = sorted(
        start
        for start in starts
        if not any(left < start < right for left, right in spans)
    )
    encoded = text.encode("utf-8")
    if len(starts) > 2 and not encoded[: offsets[starts[1]]].strip():
        starts.pop(1)
    result = tuple(
        (offsets[first], offsets[last])
        for first, last in zip(starts, starts[1:])
        if offsets[first] != offsets[last]
    )
    if b"".join(encoded[left:right] for left, right in result) != encoded:
        raise ValueError("Authored block partition changed frozen text")
    return result, offsets, tokens


def _graph_reference_row(raw: bytes) -> bool:
    """A standalone Graph reference, optionally introduced by a context label."""
    return re.fullmatch(
        r"(?:(?i:relevant|related|context|tags?|references?):[ \t]+)?\[[^\[\]\r\n]+\]\((?:#dmb-ref:graph-node:|dmb-node:)[a-zA-Z0-9][a-zA-Z0-9_.:-]*\)",
        raw.rstrip(b"\r\n").decode(),
    ) is not None


def cited_prose_span(text: str, start: int, end: int) -> tuple[int, int] | None:
    """Keep a plain root paragraph inside one block using document-wide link resolution."""
    blocks, offsets, tokens = _partition(text)
    block = next(((a, b) for a, b in blocks if a <= start < end <= b), None)
    raw = text.encode()
    if block is None:
        # A whole-page read can include standalone Graph references beside
        # the only prose. Never discard a partial row or other Markdown.
        candidates = []
        for a, b in blocks:
            if a >= end or b <= start:
                continue
            if start <= a and end >= a + len(raw[a:b].rstrip()) and _graph_reference_row(raw[a:b]):
                continue
            candidates.append((a, b))
        if len(candidates) != 1:
            return None
        block, = candidates
        start = max(start, block[0])
        end = min(end, block[0] + len(raw[block[0]:block[1]].rstrip()))
    if any(line.lstrip().startswith(b":::") for line in raw[block[0]:block[1]].splitlines()):
        return None
    for i, token in enumerate(tokens):
        if token.level != 0 or token.type != "paragraph_open":
            continue
        left, right = (offsets[line] for line in token.map)
        if not block[0] <= left <= start < end <= right <= block[1]:
            continue
        inline = tokens[i+1]
        if inline.type != "inline" or any(child.type not in {"text", "softbreak"} for child in inline.children):
            return None
        return left, left + len(raw[left:right].rstrip(b"\r\n"))
    return None
