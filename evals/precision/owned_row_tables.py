"""Recover a cited owner's table when the query identifies a row value."""

import re
from collections import defaultdict

from .definition_specificity import bundle, chunks


def words(value):
    return tuple(re.findall(r"[^\W_]+", value.casefold()))


def phrases(tokens, max_width):
    return {
        tokens[i:j]
        for i in range(len(tokens))
        for j in range(i + 1, min(i + max_width + 1, len(tokens) + 1))
    }


class OwnedRowTables:
    def __init__(self):
        records = {r["node"]["id"]: r for r in bundle["source"]["claims"]}
        tables = defaultdict(set)
        for record in records.values():
            node = record["node"]
            for row in node.get("rows", ()):
                if isinstance(row, list):
                    tables[node["id"]].update(
                        words(cell) for cell in row if isinstance(cell, str)
                    )
        self.by_anchor = defaultdict(list)
        for relation in bundle["source"]["relations"]:
            edge = relation["edge"]
            owner = records.get(edge["subject"])
            child = edge["object"]
            if edge["predicate"] != "has_rule" or not owner or not tables.get(child):
                continue
            values = {
                v
                for v in tables[child]
                if 1 <= len(v) <= 5
                and any(any(ch.isalpha() for ch in token) for token in v)
            }
            targets = sorted(
                r["evidence_id"]
                for r in records[child]["support"]
                if chunks[r["evidence_id"]]["unit_type"] == "table"
            )
            for item in owner["support"]:
                anchor = item["evidence_id"]
                row = chunks[anchor]
                head, sep, _ = row["content"].partition(" — ")
                label = words(head if sep and len(head) <= 80 else row["section"])
                if not 2 <= len(label) <= 7:
                    continue
                fields = values - phrases(label, 5)
                if targets and fields:
                    self.by_anchor[anchor].append((label, fields, targets))

    def follow(self, question, packet, limit=6):
        candidates = phrases(words(question), 7)
        found = {}
        for anchor in sorted(packet & self.by_anchor.keys()):
            for label, fields, targets in self.by_anchor[anchor]:
                matches = sorted(fields & candidates)
                if label not in candidates or not matches:
                    continue
                for target in targets:
                    if target not in packet:
                        found.setdefault(target, (anchor, label, matches))
                        if len(found) == limit:
                            return found
        return found
