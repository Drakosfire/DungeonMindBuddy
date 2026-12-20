import numpy as np
import re
from collections import Counter, defaultdict
from math import log

from .core import chunks, encoder, root, source
from .core import dependency_index as graph
from .srd_dependency_index import words

data = {
    key: Counter(words(p["section"] + " " + p["content"])) for key, p in chunks.items()
}
avg = sum(map(lambda text: sum(text.values()), data.values())) / len(data)
postings = defaultdict(dict)
for key, tokens in data.items():
    length = sum(tokens.values())
    for token, frequency in tokens.items():
        postings[token][key] = (
            frequency * 2.2 / (frequency + 1.2 * (0.25 + 0.75 * length / avg))
        )
idf = {
    token: log(1 + (len(data) - len(hits) + 0.5) / (len(hits) + 0.5))
    for token, hits in postings.items()
}


def bm25(query, skip):
    scores = defaultdict(float)
    for word, weight in sorted(query.items()):
        for key, tf in postings[word].items():
            if key not in skip:
                scores[key] += weight * idf[word] * tf
    return sorted(scores, key=lambda key: (-scores[key], key))


bundle_dir = root
passage_ids = list(chunks)
passage_vectors = np.load(bundle_dir / "passage-vectors.npy", mmap_mode="r")
claim_vectors = np.load(bundle_dir / "claim-vectors-de2ab44.npy", mmap_mode="r")
claim_ids = [c["node"]["id"] for c in source["claims"] if c["support"]]
assert len(claim_ids) == len(claim_vectors) and len(passage_ids) == len(passage_vectors)
claim_index = {key: i for i, key in enumerate(claim_ids)}
assert len(claim_index) == len(claim_ids)


def fusion_expand(question, pre, current):
    query = set(words(question)) & idf.keys()
    owners = {node for key in pre for node in graph.owners.get(key, ())}
    by_label = {}
    for node in sorted(owners):
        common = graph.lexical[node] & query
        if not common:
            continue
        label = tuple(sorted({chunks[p]["section"] for p in graph.refs[node]}))
        rank = (-sum(idf[w] for w in sorted(common)), node)
        if label not in by_label or rank < by_label[label]:
            by_label[label] = rank
    additions = {}
    for _, node in sorted(by_label.values())[:4]:
        novel = graph.lexical[node] - query
        terms = sorted(novel & idf.keys(), key=lambda token: (-idf[token], token))[:6]
        if not terms:
            continue
        weights = dict.fromkeys(query, 0.35)
        weights.update(dict.fromkeys(terms, 1))
        skip = current | additions.keys()
        lexical = bm25(weights, skip)[:32]
        similarities = passage_vectors @ claim_vectors[claim_index[node]]
        dense_order = sorted(
            np.argpartition(-similarities, 127)[:128],
            key=lambda i: (-similarities[i], passage_ids[i]),
        )
        dense = [passage_ids[i] for i in dense_order if passage_ids[i] not in skip][:32]
        fusion = defaultdict(float)
        for ranking in (lexical, dense):
            for rank, key in enumerate(ranking, 1):
                fusion[key] += 1 / (60 + rank)
        found = sorted(fusion, key=lambda key: (-fusion[key], key))
        for key in found[:2]:
            additions[key] = {
                "seed": node,
                "terms": terms,
                "section": chunks[key]["section"],
            }
    return additions


def lexical_expand(question, pre, current):
    query = set(words(question)) & idf.keys()
    owners = {node for key in pre for node in graph.owners.get(key, ())}
    by_label = {}
    for node in sorted(owners):
        common = graph.lexical[node] & query
        if not common:
            continue
        label = tuple(sorted({chunks[p]["section"] for p in graph.refs[node]}))
        rank = (-sum(idf[w] for w in sorted(common)), node)
        if label not in by_label or rank < by_label[label]:
            by_label[label] = rank
    additions = {}
    for _, node in sorted(by_label.values())[:4]:
        novel = graph.lexical[node] - query
        terms = sorted(novel & idf.keys(), key=lambda token: (-idf[token], token))[:6]
        if not terms:
            continue
        weights = dict.fromkeys(query, 0.35)
        weights.update(dict.fromkeys(terms, 1))
        found = bm25(weights, current | additions.keys())
        for key in found[:2]:
            additions[key] = {
                "seed": node,
                "terms": terms,
                "section": chunks[key]["section"],
            }
    return additions


relations = defaultdict(list)
for r in source["relations"]:
    e = r["edge"]
    a, b = e["subject"], e["object"]
    if (
        e["predicate"] != "uses_concept"
        or not graph.refs.get(a)
        or not graph.refs.get(b)
    ):
        continue
    relations[a].append((b, e.get("role") or "", 1))
    relations[b].append((a, e.get("role") or "", 0))


def expand_roles(question, pool, include_unlabeled, include_reverse):
    current = set(pool)
    terms = set(words(question))
    similarity = claim_vectors @ encoder.encode(question)

    def relevance(tokens):
        return sum(
            log((1 + len(graph.claims)) / (1 + graph.term_freq[w]))
            for w in sorted(tokens & terms)
        )

    frontier = {o for p in current for o in graph.owners.get(p, ())}
    traces = []
    for hop in (1, 2):
        ranked = {}
        for node in sorted(frontier):
            for target, role, forward in relations[node]:
                if not forward and not include_reverse:
                    continue
                if not role and not include_unlabeled:
                    continue
                added = graph.refs[target] - current
                if not added:
                    continue
                role_score = relevance(set(words(role)))
                dest_score = relevance(graph.lexical[target])
                if not role_score and not dest_score:
                    continue
                strength = (
                    dest_score
                    + role_score
                    + relevance(graph.lexical[node]) / 3
                    + int(bool(role))
                    + forward
                )
                strength += 64 * float(similarity[claim_index[target]])
                entry = (-strength, target, node, role, forward)
                if target not in ranked or entry < ranked[target]:
                    ranked[target] = entry
        frontier = set()
        for _, target, node, role, forward in sorted(ranked.values())[:8]:
            additions = graph.refs[target] - current
            if additions:
                frontier.add(target)
                current.update(additions)
                traces.append(
                    dict(
                        source=node,
                        target=target,
                        role=role,
                        forward=bool(forward),
                        hop=hop,
                        added_ids=sorted(additions),
                    )
                )
    return current, traces


def sentence_followup(question, packet):
    selected = {}
    for sentence in dict.fromkeys(re.split(r"(?<=[?!.;])\s+", question)):
        terms = set(words(sentence))
        if sentence == question or len(terms) < 5:
            continue
        lexical = bm25(dict.fromkeys(terms & idf.keys(), 1), packet)[:50]
        matrix = passage_vectors
        ids = passage_ids
        similarities = matrix @ encoder.encode(sentence)
        nearest = np.argpartition(-similarities, 149)[:150]
        ranked = sorted(nearest, key=lambda i: (-similarities[i], ids[i]))
        dense = [ids[i] for i in ranked if ids[i] not in packet][:50]
        weights = {}
        for ranking in (lexical, dense):
            for idx, passage in enumerate(ranking, 1):
                weights[passage] = weights.get(passage, 0) + 1 / (20 + idx)
        for passage in sorted(weights, key=lambda p: (-weights[p], p))[:2]:
            selected[passage] = sentence
    return dict(list(selected.items())[:10])
