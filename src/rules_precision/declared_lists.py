"""Follow a definition's explicitly introduced, bounded list of rule effects."""

import re
from collections import defaultdict

from .definition_specificity import chunks


class DeclaredLists:
    def __init__(self):
        sections = defaultdict(set)
        heads = {}
        for identity, row in chunks.items():
            section = row["section"]
            if not section or len(row["pages"]) != 1:
                continue
            scope = (row["pages"][0], section)
            sections[scope].add(identity)
            lead, sep, body = row["content"].partition(" — ")
            if (
                sep
                and lead == section
                and re.search(r"\b(?:following|listed below)\b", body, re.I)
            ):
                heads[identity] = scope
        self.children = {
            anchor: tuple(sorted(sections[scope] - {anchor}))
            for anchor, scope in heads.items()
            if len(sections[scope]) <= 8
        }

    def follow(self, packet, limit=12):
        additions = {}
        for anchor in sorted(packet & self.children.keys()):
            for identity in self.children[anchor]:
                if identity not in packet:
                    additions.setdefault(identity, anchor)
                    if len(additions) == limit:
                        return additions
        return additions
