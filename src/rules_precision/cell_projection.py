"""Emit bounded cell coordinates and source headers from retrieved tables."""

from collections import Counter

from .table_grid import column_headers, grid, row_variant
from .table_structure import term_sequence


def tokens(s):
    return tuple(w.removesuffix("s") if len(w) > 3 else w for w in term_sequence(s))


def contains(haystack, needle):
    return bool(needle) and any(
        haystack[i : i + len(needle)] == needle
        for i in range(len(haystack) - len(needle) + 1)
    )


class CellProjection:
    def __init__(self, chunks):
        self.catalog = {}
        frequency = Counter()
        for identity, chunk in chunks.items():
            if chunk["unit_type"] != "table":
                continue
            title = tokens(chunk["section"])
            props = []
            for number, cells in grid(chunk["content"]).items():
                variant = ""
                for row in sorted({i for i, j in cells if i > 0}):
                    positions = sorted(j for i, j in cells if i == row)
                    actual = [
                        cells[row, j] for j in positions if cells[row, j].row == row
                    ]
                    distinct = list(dict.fromkeys(actual))
                    if (
                        len(distinct) == 1
                        and distinct[0].header
                        and distinct[0].colspan > 1
                    ):
                        variant = distinct[0].text
                        continue
                    if not distinct or all(c.header for c in distinct):
                        continue
                    variant = row_variant(cells, row)
                    first = cells.get((0, 0))
                    for col in positions:
                        cell = cells[row, col]
                        if cell.column != col or cell.row != row or not cell.text:
                            continue
                        label_col = max(
                            (
                                j
                                for j in range(col)
                                if first
                                and (h := cells.get((0, j)))
                                and tokens(h.text) == tokens(first.text)
                            ),
                            default=0,
                        )
                        label = cells.get((row, label_col))
                        if (
                            col <= label_col
                            or not label
                            or label.row != row
                            or not label.text
                        ):
                            continue
                        headers = [h.text for h in column_headers(cells, row, col)]
                        if not headers:
                            continue
                        props.append(
                            dict(
                                passage=identity,
                                table=number,
                                row=row,
                                column=col,
                                row_label=label.text,
                                value=cell.text,
                                headers=headers,
                                variant=variant,
                                section=chunk["section"],
                                pages=chunk["pages"],
                            )
                        )
            self.catalog[identity] = (title, props)
            frequency.update(
                set(title) | {w for p in props for w in tokens(p["row_label"])}
            )
        self.frequency = frequency

    def select(self, question, packet, limit=12):
        query = tokens(question)
        words = set(query)
        choices = []
        for identity in sorted(packet & self.catalog.keys()):
            title, props = self.catalog[identity]
            meaningful_title = {w for w in title if len(w) > 2 and w.isalpha()}
            context = sum(
                1 / (self.frequency[w] or 1) ** 0.5
                for w in sorted(meaningful_title & words)
            )
            for prop in props:
                label = tokens(prop["row_label"])
                matched = {w for w in label if len(w) > 2 and w.isalpha()} & words
                exact = contains(query, label)
                if not exact and not matched:
                    continue
                header = tokens(prop["headers"][-1])
                parents = {w for h in prop["headers"][:-1] for w in tokens(h)}
                head_words = {w for w in header if w.isalpha() and len(w) > 2}
                h = len(head_words & words)
                numeric_header = len(header) == 1 and header[0].isdigit()
                if numeric_header and header[0] in words and parents & words:
                    h += 2
                value_hits = len(
                    {w for w in tokens(prop["value"]) if w.isalpha() and len(w) > 3}
                    & words
                )
                title_exact = contains(query, title)
                anchored_level = bool(
                    label
                    and all(w.isdigit() for w in label)
                    and any(
                        contains(query, (term, *label))
                        for term in meaningful_title
                        if term in words
                    )
                )
                if (
                    len(label) == 1
                    and label[0].isdigit()
                    and not anchored_level
                    and context < 0.45
                ):
                    continue
                score = (
                    3 * exact
                    + min(3, len(matched)) * 1.25
                    + context
                    + 3 * title_exact
                    + 2 * h
                    + value_hits
                    + 8 * anchored_level
                )
                if score and (matched or exact):
                    choices.append(
                        (-score, identity, prop["row"], prop["column"], prop)
                    )
        picked = []
        counts = Counter()
        for _, key, row, col, prop in sorted(choices, key=lambda x: x[:4]):
            row_key = (key, prop["table"], row, prop["row_label"])
            if counts[row_key] >= 3:
                continue
            counts[row_key] += 1
            picked.append(prop)
            if len(picked) == limit:
                break
        return picked
