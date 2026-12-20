"""Query native physical tables without claim bindings or inferred ancestry."""

from collections import Counter
from math import log
import re
import unicodedata


def terms(text):
    words = re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", text).casefold())
    return frozenset(
        w.removesuffix("s") if len(w) > 4 else w
        for w in words
        if len(w) > 2 and w.isalpha()
    )


def bounds(cell):
    span = tuple(
        cell[f"{side}_{axis}_offset_idx"]
        for axis in ("row", "col")
        for side in ("start", "end")
    )
    r, end, c, right = span
    if (
        any(type(v) is not int or v < 0 for v in span)
        or r >= end
        or c >= right
        or end - r != cell["row_span"]
        or right - c != cell["col_span"]
    ):
        raise ValueError("Invalid physical span")
    return span


class GridLookup:
    """Rank whole tables. Matched cell IDs describe cues, never an answer."""

    def __init__(self, native, passages, *, header_first=False):
        self.header_first = header_first
        self.tables = {}
        self.cells = {}
        frequencies = Counter()
        for unit, row in passages.items():
            source = row["refs"][0].split("::")[0]
            table = native["tables"].get(source)
            if table is None:
                continue
            page = native["items"][source]["page"]
            if source != table["source"] or page != row["page"]:
                raise ValueError("Wrong table source or page")
            cells = table["cells"]
            expected = {f"{source}::{i}" for i in range(len(cells))}
            if (
                not expected
                or expected != set(row["refs"])
                or len(expected) != len(row["refs"])
            ):
                raise ValueError("Incomplete cell binding")
            title = terms(row["heading"])
            cues = {}
            for i, cell in enumerate(cells):
                ref = f"{source}::{i}"
                if ref in self.cells:
                    raise ValueError("Duplicate physical cell")
                self.cells[ref] = (unit, page, bounds(cell), cell["column_header"])
                if header_first and not cell["column_header"]:
                    continue
                for word in terms(cell["text"]):
                    # Prefer a column or first-column cue over a body mention.
                    weight = (
                        2
                        if cell["column_header"] or not cell["start_col_offset_idx"]
                        else 1
                    )
                    if word not in cues or weight > cues[word][0]:
                        cues[word] = (weight, ref)
            self.tables[unit] = (page, title, cues)
            frequencies.update(title | cues.keys())
        self.idf = {
            k: log((1 + len(self.tables)) / (1 + n)) for k, n in frequencies.items()
        }

    def lookup(self, question):
        query = terms(question)
        ranked = []
        for key, (page, title, cues) in self.tables.items():
            labels = sorted(title & query)
            words = sorted(query & cues.keys())
            if self.header_first:
                words = sorted(set(words) - title)
                if not labels or not words:
                    continue
            elif not labels and len(words) < 2:
                continue
            score = sum(3 * self.idf[w] for w in labels) + sum(
                cues[w][0] * self.idf[w] for w in words
            )
            if score <= 0:
                continue
            refs = sorted({cues[w][1] for w in words})
            ranked.append((-score, key, dict(page=page, title=labels, cells=refs)))
        return {key: trace for _, key, trace in sorted(ranked)[:2]}
