import re
from collections import defaultdict
from math import log

from .core import chunks
from .core import dependency_index as graph
from .srd_dependency_index import words

articles = defaultdict(set)


def normalized(s):
    return " ".join(words(s))


for p, row in chunks.items():
    if not any(176 <= page < 192 for page in row["pages"]):
        continue
    label = normalized(re.sub(r"\s*\[[^]]+\]$", "", row["section"]))
    if label and row["unit_type"] != "table":
        articles[label].add(p)
for p, row in chunks.items():
    heading = normalized(re.sub(r"\s*\[[^]]+\]$", "", row["section"]))
    starts = normalized(row["content"]).startswith(heading + " ")
    if heading in articles and starts and row["unit_type"] != "table":
        articles[heading].add(p)
patterns = {a: re.compile(r"(?<!\w)" + re.escape(a) + r"(?!\w)") for a in articles}


def follow(question, packet):
    query = f" {normalized(question)} "
    owners = {n for p in packet for n in graph.owners.get(p, ())}
    candidates = {}
    for node in sorted(owners):
        claim = graph.claims[node]["node"].get("claim") or ""
        if ":" not in claim:
            continue
        name, body = claim.split(":", 1)
        name = normalized(name)
        if not name or len(name.split()) > 6 or f" {name} " not in query:
            continue
        body = normalized(body)
        for heading, pattern in patterns.items():
            if not pattern.search(body) or not articles[heading] - packet:
                continue
            specificity = sum(
                log((1 + len(graph.claims)) / (1 + graph.term_freq[w]))
                for w in words(heading)
            )
            query_terms = set(words(query))
            windows = [
                set(words(body[max(0, m.start() - 48) : m.end() + 48]))
                for m in pattern.finditer(body)
            ]
            shared = max(
                sum(
                    log((1 + len(graph.claims)) / (1 + graph.term_freq[w]))
                    for w in sorted(
                        (window & query_terms) - set(words(heading)) - set(words(name))
                    )
                )
                for window in windows
            )
            rank = (-shared, -specificity, heading, node)
            if heading not in candidates or rank < candidates[heading]:
                candidates[heading] = rank
    added = {}
    for _, _, heading, node in sorted(candidates.values())[:8]:
        for p in sorted(articles[heading] - packet):
            added[p] = dict(source=node, heading=heading)
    return added
