"""Follow outcome labels from a cited dice table to their source-backed rules."""

import re
from collections import defaultdict

from .definition_specificity import bundle, chunks
from .table_followup import NUMBER, ROLL, numeric_match
from .table_structure import rows, term_sequence

DICE_HEADER = re.compile(r"^\d+d(\d+)\b", re.I)


class OutcomeFollowup:
    def __init__(self):
        refs = defaultdict(set)
        tables = defaultdict(set)
        for rec in bundle["source"]["claims"]:
            node = rec["node"]["id"]
            for support in rec["support"]:
                identity = support["evidence_id"]
                if chunks[identity]["unit_type"] == "table":
                    tables[node].add(identity)
                else:
                    refs[node].add(identity)
        edges = defaultdict(set)
        for entry in bundle["source"]["relations"]:
            edge = entry["edge"]
            if edge["predicate"] in {"has_rule", "uses_concept", "defines"}:
                edges[edge["subject"]].add(edge["object"])
        self.tables = defaultdict(list)
        for node, identities in tables.items():
            child_labels = defaultdict(set)
            for child in edges[node]:
                for identity in refs[child]:
                    text = chunks[identity]["content"]
                    first = re.split(r"\.(?:\s|$)| — ", text, maxsplit=1)[0]
                    label = term_sequence(first)
                    if 1 <= len(label) <= 8:
                        child_labels[label].add(identity)
            if not child_labels:
                continue
            for identity in identities:
                roll_columns = {}
                vocabulary = set(term_sequence(chunks[identity]["section"]))
                for index, row in enumerate(rows(chunks[identity]["content"]), 1):
                    cells = [c["text"] for c in row["cells"]]
                    headers = {
                        i: int(match[1])
                        for i, value in enumerate(cells)
                        if (match := DICE_HEADER.match(value))
                    }
                    if headers:
                        roll_columns = headers
                        vocabulary = set(term_sequence(" ".join(cells))) | vocabulary
                        continue
                    bounds = [
                        (value, roll_columns[i])
                        for i, value in enumerate(cells)
                        if i in roll_columns and NUMBER.fullmatch(value)
                    ]
                    targets = {
                        p for value in cells for p in child_labels[term_sequence(value)]
                    }
                    if bounds and targets:
                        self.tables[identity].append(
                            (index, bounds, vocabulary.copy(), targets)
                        )

    def follow(self, question, packet, limit=6):
        rolls = {int(value) for value in ROLL.findall(question)}
        if not rolls:
            return {}
        words = set(term_sequence(question))
        proposed = {}
        for table in sorted(packet & self.tables.keys()):
            for index, bounds, vocabulary, targets in self.tables[table]:
                matches = {
                    token
                    for token in vocabulary & words
                    if len(token) > 2 and token.isalpha()
                }
                if not matches:
                    continue
                eligible = sorted(
                    value
                    for value in rolls
                    if any(
                        0 < value <= sides and numeric_match(value, cell, sides)
                        for cell, sides in bounds
                    )
                )
                if not eligible:
                    continue
                for identity in sorted(targets - packet):
                    rank = (-len(matches), table, index, identity)
                    previous = proposed.get(identity)
                    if previous is None or rank < previous[0]:
                        proposed[identity] = (
                            rank,
                            dict(
                                table=table,
                                row=index,
                                rolls=eligible,
                                cues=sorted(matches),
                            ),
                        )
        keys = sorted(proposed, key=lambda identity: proposed[identity][0])[:limit]
        return {key: proposed[key][1] for key in keys}
