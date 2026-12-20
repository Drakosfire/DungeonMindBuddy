"""Measure a source-phrase bridge to glossary definitions and their direct constraints."""

import re
from collections import Counter, defaultdict
from math import log

from .snapshot import bundle


def words(value):
    return tuple(
        t.removesuffix("s") if len(t) > 4 else t
        for t in re.findall("[a-z]+", value.casefold())
    )


def phrases(tokens, size):
    return {tokens[i : i + size] for i in range(len(tokens) - size + 1)}


chunks = bundle["chunks"]
refs = defaultdict(set)
edges = defaultdict(set)
definitions = defaultdict(set)
for claim in bundle["source"]["claims"]:
    node = claim["node"]["id"]
    for item in claim["support"]:
        p = item["evidence_id"]
        refs[node].add(p)
        if any("glossary" in path.casefold() for path in item.get("binding_files", [])):
            phrase = words(chunks[p]["section"].split("[", 1)[0])
            if 1 <= len(phrase) <= 4:
                definitions[phrase].add(node)
for rel in bundle["source"]["relations"]:
    edge = rel["edge"]
    if edge["predicate"] in {"defines", "uses_concept", "has_rule"}:
        edges[edge["subject"]].add(edge["object"])

vocab = {p: set(words(row["content"])) for p, row in chunks.items()}
freq = Counter(t for v in vocab.values() for t in v)
idf = {t: log((1 + len(chunks)) / (1 + n)) for t, n in freq.items()}

hits = {}
for passage, chunk in chunks.items():
    tokens = words(chunk["content"])
    found = {
        phrase
        for size in (1, 2, 3, 4)
        for phrase in phrases(tokens, size)
        if phrase in definitions
    }
    if found:
        hits[passage] = sorted(found)


def follow(question, packet, width):
    q = set(words(question))
    candidates = {}
    for source in sorted(packet):
        matches = q & vocab[source]
        if not matches:
            continue
        anchor_score = sum(idf[t] for t in sorted(matches))
        for phrase in hits.get(source, ()):
            score = (
                anchor_score
                + sum(idf.get(t, 0) for t in phrase)
                + 3 * len(set(phrase) & q)
            )
            for definition in sorted(definitions[phrase]):
                for node in sorted({definition} | edges[definition]):
                    for target in refs[node] - packet:
                        rank = (-score, source, phrase, definition, node)
                        if target not in candidates or rank < candidates[target]:
                            candidates[target] = rank
    return {
        p: candidates[p]
        for p in sorted(candidates, key=lambda k: (candidates[k], k))[:width]
    }
