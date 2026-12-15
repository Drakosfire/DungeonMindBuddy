"""Complete a node's cited support when a packet already carries part of it."""

from collections import defaultdict

from .definition_specificity import bundle, idf, words

index = defaultdict(list)
for item in bundle["source"]["claims"]:
    node = item["node"]
    support = {r["evidence_id"] for r in item["support"]}
    if len(support) > 1:
        for p in support:
            index[p].append((node["id"], node.get("claim", ""), support))


def follow_support(question, packet, width):
    q = set(words(question))
    candidates = {}
    for anchor in sorted(packet & index.keys()):
        for node, claim, support in index[anchor]:
            matches = q & set(words(claim))
            if matches:
                for target in sorted(support - packet):
                    rank = (-sum(idf.get(t, 0) for t in sorted(matches)), node, anchor)
                    if target not in candidates or rank < candidates[target]:
                        candidates[target] = rank
    return {
        p: candidates[p]
        for p in sorted(candidates, key=lambda k: (candidates[k], k))[:width]
    }
