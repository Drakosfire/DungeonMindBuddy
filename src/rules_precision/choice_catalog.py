"""Expand a retrieved rule's source choice list on an explicit choice question."""

import re

from .definition_specificity import words
from .direct_constraints import bundle, edges, owners, refs

chunks = bundle["chunks"]
asked = re.compile(r"\b(?:what|which)\s+([a-z]+)\b", re.I)
cells = re.compile(r"<t[dh][^>]*>([^<>]+)</t[dh]>", re.I)


def follow(question, packet):
    types = {tuple(words(match.group(1))) for match in asked.finditer(question)}
    additions = {}
    for anchor in sorted(packet):
        passage = chunks[anchor]
        if tuple(words(passage["section"].split("[", 1)[0])) not in types:
            continue
        choices = {tuple(words(label)) for label in cells.findall(passage["content"])}
        if len(choices) < 2:
            continue
        for owner in sorted(owners[anchor]):
            for child in sorted(edges[owner]):
                for target in sorted(refs[child] - packet):
                    label = tuple(words(chunks[target]["section"].split("[", 1)[0]))
                    if label in choices:
                        additions.setdefault(target, (anchor, owner, child))
    return additions
