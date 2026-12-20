"""Replay missing direct dependencies from already retrieved rule nodes."""

from collections import defaultdict

from .definition_specificity import bundle, idf, words

owners = defaultdict(set)
refs = defaultdict(set)
labels = {}
edges = defaultdict(set)
for record in bundle["source"]["claims"]:
    node = record["node"]
    key = node["id"]
    labels[key] = set(words(node.get("claim", ""))) | set(words(key))
    for entry in record["support"]:
        refs[key].add(entry["evidence_id"])
        owners[entry["evidence_id"]].add(key)
for record in bundle["source"]["relations"]:
    relation = record["edge"]
    if relation["predicate"] in {"requires", "defines", "has_rule", "uses_concept"}:
        edges[relation["subject"]].add(relation["object"])


def rank(question, packet):
    query = set(words(question))
    scores = {
        node: sum(idf.get(t, 0) for t in sorted(query & terms))
        for node, terms in labels.items()
    }
    candidates = {}
    for passage in sorted(packet):
        for node in sorted(owners[passage]):
            for target in sorted(edges[node]):
                for evidence in sorted(refs[target] - packet):
                    relevance = scores[node] + scores.get(target, 0)
                    weight = relevance / (1 + len(edges[node]) ** 0.5)
                    route = (-weight, node, target, passage)
                    if evidence not in candidates or route < candidates[evidence]:
                        candidates[evidence] = route
    return {
        key: candidates[key]
        for key in sorted(candidates, key=lambda k: (candidates[k], k))
    }
