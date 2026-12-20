from collections import defaultdict

from .core import dependency_index as graph
from .core import source
from .srd_dependency_index import phrases, words


def normal(text):
    return tuple(
        word[:-1] if len(word) > 4 and word.endswith("s") else word
        for word in words(text)
    )


aliases = defaultdict(set)
for key, record in graph.claims.items():
    node = record["node"]
    if node["type"] == "Concept":
        for alias in (node.get("label"), key):
            if alias:
                label = normal(alias)
                if 2 <= len(label) <= 5:
                    aliases[label].add(key)
incoming = defaultdict(set)
rules = defaultdict(set)
for r in source["relations"]:
    e = r["edge"]
    a, b = e["subject"], e["object"]
    if b not in graph.claims and 2 <= len(normal(b)) <= 5:
        aliases[normal(b)].add(b)
    if e.get("role"):
        incoming[b].add(a)
    if graph.refs.get(a):
        rules[b].add(a)


def follow(question, packet):
    names = phrases(normal(question), 5) & aliases.keys()
    extras = {}
    for label in sorted(names):
        for concept in sorted(aliases[label]):
            ranked = sorted(
                (
                    (len(incoming[n]), n)
                    for n in rules[concept]
                    if graph.claims[n]["node"]["type"] == "Rule"
                    and len(incoming[n]) >= 3
                ),
                key=lambda x: (-x[0], x[1]),
            )
            for frequency, node in ranked[:4]:
                for key in sorted(graph.refs[node] - packet):
                    extras[key] = dict(concept=concept, rule=node, link_count=frequency)
    return extras
