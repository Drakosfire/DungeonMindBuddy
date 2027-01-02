"""Shared UTF-8 geometry for publishing Core evidence at save time."""
import re
from itertools import chain

MAX_PARAGRAPH_GROUP_BYTES = 1024


def _paragraph_groups(body, start, end, limit):
    """Keep nearby short paragraphs together without consuming the full allowance."""
    # Leave space for several useful selections from one document even when
    # an oversized section contains many small paragraphs.
    target = min(MAX_PARAGRAPH_GROUP_BYTES, max(1, limit // 3))
    origin = start
    boundaries = (origin + match.end() for match in re.finditer(rb"\n\s*\n", body[origin:end]))
    previous = start
    for stop in chain(boundaries, (end,)):
        if start < previous and stop - start > target:
            yield start, previous
            start = previous
        previous = stop
    if start < end:
        yield start, end


def _prefer_word_boundary(body, start, stop, end):
    # Literal term search uses Unicode word tokens. Prefer moving an
    # intersected word into the next passage when this one can still advance.
    following = body[stop:min(end, stop + 4)].decode("utf-8", errors="ignore")
    if not re.match(r"\w", following):
        return stop
    prefix = body[start:stop].decode("utf-8")
    partial = re.search(r"(?<!\w)\w+\Z", prefix)
    if partial is None or partial.start() == 0:
        return stop
    return start + len(prefix[:partial.start()].encode("utf-8"))


def passage_ranges(body, start, end, limit, *, preserve_words=False):
    """Split an oversized section at existing paragraph boundaries first."""
    if end - start <= limit:
        yield start, end
        return
    for start, paragraph_end in _paragraph_groups(body, start, end, limit):
        while start < paragraph_end:
            stop = min(paragraph_end, start + limit)
            if stop < paragraph_end:
                line_end = body.rfind(b"\n", start + limit // 2, stop)
                if line_end != -1:
                    stop = line_end + 1
                else:
                    while body[stop] & 0xC0 == 0x80:
                        stop -= 1
                    if body[stop - 1:stop + 1] == b"\r\n":
                        stop -= 1
                    if preserve_words and stop > start:
                        stop = _prefer_word_boundary(body, start, stop, paragraph_end)
            if stop <= start:
                # No proper UTF-8 range fits this very short document.
                return
            yield start, stop
            start = stop
