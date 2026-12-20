"""Preserve a shortlist clause together with the table it explicitly references."""

import re
from collections import Counter, defaultdict
from math import log

from .definition_specificity import chunks
from .table_structure import rows, term_sequence


class ExplicitTableRefs:
    def __init__(self):
        labels = defaultdict(set)
        for key, row in chunks.items():
            section = term_sequence(row["section"])
            if (
                row["unit_type"] == "table"
                and " / " not in row["section"]
                and 1 <= len(section) <= 7
            ):
                labels[" ".join(section)].add(key)
        self.cells = {
            key: [
                [set(term_sequence(c["text"])) for c in row["cells"]]
                for row in rows(chunk["content"])
            ]
            for group in labels.values()
            for key in group
            for chunk in (chunks[key],)
        }
        self.links = {}
        self.words = {}
        frequency = Counter()
        pattern = re.compile(
            r"\b("
            + "|".join(re.escape(k) for k in sorted(labels, key=lambda k: (-len(k), k)))
            + r") table\b"
        )
        for key, row in chunks.items():
            terms = term_sequence(row["content"])
            words = {word for word in terms if len(word) >= 2 and word.isalpha()}
            frequency.update(words)
            self.words[key] = words
            if row["unit_type"] != "table" and "table" in terms:
                refs = pattern.findall(" ".join(terms))
                targets = {target for ref in refs for target in labels[ref]}
                if targets:
                    self.links[key] = targets
        self.idf = {
            word: log((len(chunks) + 1) / (count + 1))
            for word, count in frequency.items()
        }
        self.specific = {
            word for word, count in frequency.items() if count <= len(chunks) * 0.08
        }

    def follow(self, question, packet, shortlist, limit=2):
        query = set(term_sequence(question)) & self.specific
        proposed = []
        for index, anchor in enumerate(shortlist):
            refs = self.links.get(anchor, ())
            if not refs:
                continue
            words = self.words[anchor]
            matched = sorted(words & query)
            for target in sorted(set(refs) - packet):
                supported = []
                for row_index, cells in enumerate(self.cells[target], 1):
                    if row_index == 1:
                        continue
                    hits = [sorted(cell & query) for cell in cells]
                    distinct = {term for cell in hits for term in cell}
                    if len(distinct) < 2 or sum(bool(cell) for cell in hits) < 2:
                        continue
                    weight = sum(self.idf.get(w, 0) for w in sorted(distinct))
                    supported.append((weight, row_index, sorted(distinct)))
                if supported:
                    weight = max(item[0] for item in supported)
                    best_rows = [
                        (row, markers)
                        for score, row, markers in supported
                        if score == weight
                    ]
                    proposed.append(
                        (-weight, index, anchor, target, matched, best_rows)
                    )
        routes = {}
        seen = set()
        for relevance, index, anchor, target, matched, best_rows in sorted(proposed):
            if target in seen:
                continue
            seen.add(target)
            route = dict(
                anchor=anchor,
                table=target,
                shortlist_rank=index + 1,
                shared_terms=matched,
                score=-relevance,
                matching_rows=best_rows,
            )
            routes[target] = route
            if anchor not in packet:
                routes[anchor] = route
            if len(seen) == limit:
                break
        return routes
