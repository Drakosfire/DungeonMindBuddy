from collections import defaultdict

from .core import chunks, source
from .core import dependency_index as graph
from .srd_dependency_index import words


def entity(text):
    return " ".join(words(text))


def conditions(value):
    if isinstance(value, dict):
        for k, v in value.items():
            if k in {"condition", "conditions"}:
                for name in v if isinstance(v, list) else [v]:
                    if isinstance(name, str):
                        yield entity(name)
            else:
                yield from conditions(v)


rules = {}
for node, record in graph.claims.items():
    item = record["node"]
    condition = set(conditions(item.get("mechanics", {})))
    claim = item.get("claim") or ""
    action = entity(claim.split(":", 1)[0]) if ":" in claim else ""
    if condition and action and len(action.split()) <= 5:
        rules[node] = (action, condition)
definitions = defaultdict(set)
for p, row in chunks.items():
    title = row["section"]
    if title.endswith(" [Condition]"):
        definitions[entity(title.removesuffix(" [Condition]"))].add(p)
parents = defaultdict(set)
for row in source["relations"]:
    e = row["edge"]
    if e["subject"] not in rules or e["object"] not in graph.claims:
        continue
    claim = graph.claims[e["object"]]["node"].get("claim") or ""
    name = entity(claim.split(":", 1)[0]) if ":" in claim else ""
    if name and len(name.split()) <= 5:
        parents[e["subject"]].add(name)
    for passage in graph.refs[e["object"]]:
        title = entity(chunks[passage]["section"])
        if title and len(title.split()) <= 5:
            parents[e["subject"]].add(title)


def variants(action):
    bits = action.split()
    for tail in ("", "s", "ed", "ing"):
        yield " ".join(bits[:-1] + [bits[-1] + tail])


def follow(question, packet):
    q = f" {entity(question)} "
    extra = {}
    for node in sorted(
        {n for p in packet for n in graph.owners.get(p, ())} & rules.keys()
    ):
        action, declared = rules[node]
        if not any(f" {name} " in q for name in parents[node]):
            continue
        if not any(f" {variation} " in q for variation in variants(action)):
            continue
        for condition in sorted(declared):
            for p in sorted(definitions[condition] - packet):
                extra[p] = dict(action=node, condition=condition)
    return extra
