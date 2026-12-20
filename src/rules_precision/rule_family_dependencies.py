from collections import Counter, defaultdict

from .core import dependency_index as graph
from .core import source
from .srd_dependency_index import words

family_members = defaultdict(dict)
for key, record in graph.claims.items():
    head, _, tail = key.partition("_")
    if tail and graph.refs[key] and record["node"]["type"] == "Rule":
        family_members[tail][head] = key
links = defaultdict(set)
for r in source["relations"]:
    edge = r["edge"]
    if edge.get("role") and graph.refs.get(edge["object"]):
        links[edge["subject"]].add(edge["object"])
families = {k: v for k, v in family_members.items() if 3 <= len(v) <= 20}


def follow(question, packet):
    present = packet
    query = set(words(question))
    owners = {n for p in present for n in graph.owners.get(p, ())}
    additions = {}
    for family, members in families.items():
        if len(query & members.keys()) < 2:
            continue
        active = {members[n] for n in query & members.keys()} & owners
        if not active:
            continue
        supports = Counter(n for member in members.values() for n in links[member])
        for target, frequency in sorted(supports.items()):
            if frequency < 2 or graph.lexical[target] & members.keys():
                continue
            for passage in sorted(graph.refs[target] - present):
                additions[passage] = dict(
                    family=family,
                    active=sorted(active),
                    target=target,
                    peer_references=frequency,
                )
    return additions
