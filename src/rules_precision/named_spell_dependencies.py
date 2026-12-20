import re
from collections import defaultdict
from math import log

from .core import chunks, source as corpus
from .core import dependency_index as graph
from .srd_dependency_index import words

spells = {}
for p, r in chunks.items():
    title = r["section"]
    if title and re.match(
        re.escape(title) + r"\s*—\s*(?:Cantrip|Level\s+[1-9])\b", r["content"], re.I
    ):
        spells[title] = re.compile(r"(?<!\w)" + re.escape(title) + r"(?!\w)", re.I)
incoming = defaultdict(set)
edges = defaultdict(set)
for r in corpus["relations"]:
    e = r["edge"]
    a, b = e["subject"], e["object"]
    incoming[b].add(a)
    edges[a].add((b, e["predicate"]))
anchor_nodes = defaultdict(set)
for title in spells:
    key = "spell_" + "_".join(words(title))
    if key in graph.refs:
        anchor_nodes[title].add(key)
    for p, row in chunks.items():
        if row["section"] == title:
            anchor_nodes[title].update(o for o in graph.owners[p] if o.startswith(key))


def follow(question, packet):
    present = packet
    query_words = set(words(question))
    candidates = {}
    titles = {title for title, pattern in spells.items() if pattern.search(question)}
    for title in sorted(titles):
        for source in sorted(anchor_nodes[title]):
            for target, _ in sorted(edges[source]):
                queue = [(target, [source, target])]
                queue.extend(
                    (end, [source, target, end])
                    for end, pred in sorted(edges[target])
                    if pred in {"has_rule", "defines", "requires"}
                )
                for n, path in queue:
                    if not graph.refs.get(n, set()) - present or len(incoming[n]) < 2:
                        continue
                    overlap = sum(
                        log((len(graph.claims) + 1) / (1 + graph.term_freq[t]))
                        for t in sorted(query_words & graph.lexical[n])
                    )
                    priority = (
                        len(path) - 0.2 * overlap - 0.2 * log(len(incoming[n])),
                        n,
                        path,
                    )
                    if n not in candidates or priority < candidates[n]:
                        candidates[n] = priority
    added = {}
    for _, node, path in sorted(candidates.values())[:8]:
        for p in sorted(graph.refs[node] - present):
            added[p] = path
    return added
