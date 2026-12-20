"""Protected source and claim retrieval. Preserve order and numeric precision."""

import os
import re
from collections import Counter, defaultdict
from functools import lru_cache
from math import log
from pathlib import Path
from time import perf_counter_ns
from types import SimpleNamespace

import numpy as np
import torch

from . import object_score as native
from .ettin_scorer import make_ettin
from .mpnet import load_encoder
from .passage import PassageIndex
from .snapshot import bundle, root
from .srd_dependency_index import DependencyIndex

torch.set_num_threads(2)
source = bundle["source"]
chunks = bundle["chunks"]
view = SimpleNamespace(
    objects={k: SimpleNamespace(**v) for k, v in bundle["objects"].items()}
)
supports = bundle["supports"]
owners = defaultdict(list, bundle["owners"])
adjacent = defaultdict(set, {k: set(v) for k, v in bundle["adjacent"].items()})
passage_vectors = np.load(root / "passage-vectors.npy")
loader = PassageIndex(list(chunks.values()), passage_vectors)
encoder = load_encoder()
ettin_score = make_ettin(Path(os.environ["PRECISION_ETTIN"]))
indexed = {c["node"]["id"]: c for c in source["claims"]}


def walk(question, ranking, extra):
    query_cf = question.casefold()
    tokens = native._tokenize(question)

    @lru_cache(maxsize=None)
    def score(node):
        return native._score_object(
            view.objects[node], query_cf=query_cf, tokens=tokens
        )[0]

    def best(nodes, count):
        return sorted(nodes, key=lambda node: (-score(node), node))[:count]

    top = ranking[:4]
    seeds = list(
        dict.fromkeys(node for identity in top for node in best(owners[identity], 2))
    )
    seeds = list(dict.fromkeys([*seeds, *extra]))
    visited = set(seeds)
    frontier = seeds
    possible = {}
    for depth in (1, 2):
        candidates = {
            other for node in frontier for other in best(adjacent[node] - visited, 4)
        }
        frontier = best(candidates, 12)
        visited.update(frontier)
        for node in frontier:
            relevance = score(node)
            if relevance <= 0:
                continue
            for identity in supports.get(node, ()):
                if identity in top:
                    continue
                priority = (-relevance / depth, depth, node, identity)
                if identity not in possible or priority < possible[identity]:
                    possible[identity] = priority
    return sorted(possible, key=possible.__getitem__), seeds


def tokenize(value):
    return tuple(re.findall(r"[a-z]+|[0-9]+", value.casefold()))


def phrases(words, lower=2, upper=5):
    return {
        words[i : i + n]
        for n in range(lower, min(len(words), upper) + 1)
        for i in range(len(words) - n + 1)
    }


names = defaultdict(set)
postings = defaultdict(set)
for node_id, node in view.objects.items():
    if not supports.get(node_id):
        continue
    words = tokenize(node.label)
    for phrase in (
        phrases(words, len(words), len(words)) if len(words) > 1 else (words,)
    ):
        if phrase:
            names[phrase].add(node_id)
    for token in set(words):
        postings[token].add(node_id)


def entries(question, mode):
    words = tokenize(question)
    words_set = set(words)
    exact = defaultdict(float)
    for phrase in phrases(words) | {(word,) for word in words_set}:
        matches = names.get(phrase, ())
        if matches and (len(phrase) > 1 or len(phrase[0]) >= 4):
            for node in matches:
                exact[node] += len(phrase) ** 2 / len(matches)
    scores = defaultdict(float, exact)
    if mode == "lexical":
        for word in words_set:
            matched = postings.get(word, ())
            if 0 < len(matched) <= 75 and len(word) >= 4:
                weight = log(len(view.objects) / len(matched))
                for node in matched:
                    scores[node] += weight
    return sorted(scores, key=lambda node: (-scores[node], node))[:6]


role_pattern = re.compile(
    r"condition|effect|require|grant|override|exception|trigger|terminat|restriction|immun|resistan|definition|precedes|ends|replac|reset|limit|resource"
)
causal = defaultdict(dict)
walk_source = bundle.get("walk_source", source)
for relation in walk_source["relations"]:
    edge = relation["edge"]
    a, b, kind = (edge[k] for k in ("subject", "object", "predicate"))
    role = edge.get("role") or ""
    if kind in {"has_rule", "defines"}:
        causal[a][b] = 2
        causal[b][a] = 2
    elif kind in {"requires", "exception_to", "precedes", "grants"}:
        causal[a][b] = 4
        if kind == "exception_to":
            causal[b][a] = 4
    elif (
        kind == "uses_concept"
        and role_pattern.search(role)
        and not role.startswith("listed")
    ):
        causal[a][b] = 3


field_routes = bundle.get("field_routes", {})
for origin, links in field_routes.items():
    for dest in links:
        causal[origin][dest] = 3


def values(obj):
    if isinstance(obj, dict):
        for value in obj.values():
            yield from values(value)
    elif isinstance(obj, list):
        for value in obj:
            yield from values(value)
    elif isinstance(obj, str):
        yield obj


for claim in walk_source["claims"]:
    node = claim["node"]
    for ref in values(node.get("mechanics", {})):
        if ref in view.objects and ref != node["id"]:
            causal[node["id"]][ref] = 5


def traverse(question, seeds, trace=None):
    from functools import lru_cache

    tokens = native._tokenize(question)
    query_cf = question.casefold()

    @lru_cache(maxsize=None)
    def score(node):
        return native._score_object(
            view.objects[node], query_cf=query_cf, tokens=tokens
        )[0]

    frontier = list(seeds)
    visited = set(frontier)
    reached = set(frontier)
    picked = list(frontier)
    for depth in (1, 2):
        via = {}
        candidates = defaultdict(int)
        for node in frontier:
            for target, weight in causal.get(node, {}).items():
                if target not in visited:
                    if trace is not None and weight > candidates[target]:
                        via[target] = (node, field_routes[node][target])
                    candidates[target] = max(candidates[target], weight)
        reached.update(candidates)
        frontier = sorted(candidates, key=lambda n: (-candidates[n], -score(n), n))[:12]
        if trace is not None:
            for target in frontier:
                parent, role = via[target]
                trace.append(dict(source=parent, target=target, role=role, depth=depth))
        visited.update(frontier)
        picked.extend(frontier)
    return picked, reached


def packet(ranking, nodes):
    return list(
        dict.fromkeys([*ranking, *(e for n in nodes for e in supports.get(n, ()))])
    )


def ranked(text, n):
    return [r["chunk"]["id"] for r in loader.retrieve_relevant_resources(text, n)]


def subqueries(question):
    sentences = re.split(r"(?<=[?.!])\s+(?=[A-Z])", question.strip())
    return list(
        dict.fromkeys(s for s in sentences if len(tokenize(s)) >= 5 and s != question)
    )


def words(text):
    return re.findall(r"[a-z0-9]+", text.casefold())


claims = [c for c in source["claims"] if c["support"]]
search_claims = bundle.get("search_claims", claims)
texts = [
    c["node"]["id"].replace("_", " ") + ". " + (c["node"].get("claim") or "")
    for c in search_claims
]
terms = [Counter(words(t)) for t in texts]
lengths = [sum(row.values()) for row in terms]
avg = sum(lengths) / len(terms)
claim_postings = defaultdict(list)
for i, row in enumerate(terms):
    for token, count in row.items():
        claim_postings[token].append((i, count))
n = len(search_claims)


def lexical(query):
    result = defaultdict(float)
    for token in set(words(query)):
        matches = claim_postings[token]
        idf = log(1 + (n - len(matches) + 0.5) / (len(matches) + 0.5))
        for i, count in matches:
            result[i] += (
                idf * count * 2.5 / (count + 1.5 * (0.25 + 0.75 * lengths[i] / avg))
            )
    return sorted(result, key=lambda i: (-result[i], i))


vectors = np.load(root / "claim-vectors-de2ab44.npy")
search_vectors = np.load(root / "search.npy") if "search_claims" in bundle else vectors
if vectors.shape != (len(claims), 768) or passage_vectors.shape != (len(chunks), 768):
    raise ValueError("Index cardinality mismatch")


def ranking(query, mode):
    scores = defaultdict(float)
    facets = [
        query,
        *[
            p
            for p in re.split(r"(?<=[?.!])\s+(?=[A-Z])", query)
            if p != query and len(words(p)) >= 5
        ],
    ]
    for part in facets:
        ranks = [lexical(part)[:128]]
        if mode == "mpnet_bm25":
            embedding = encoder.encode(part)
            ranks.append(np.argsort(-(search_vectors @ embedding), kind="stable")[:128])
        for ids in ranks:
            for j, i in enumerate(ids, 1):
                scores[int(i)] += 1 / (32 + j)
    return sorted(scores, key=lambda i: (-scores[i], i))


records = chunks
source_pages = {key: set(value["pages"]) for key, value in records.items()}
assert set(source_pages) == set(source["evidence"])
direct = {p for c in claims for p in (s["evidence_id"] for s in c["support"])}
page_index = defaultdict(set)
section_index = defaultdict(set)
for identity in sorted(direct):
    row = records[identity]
    for page in row["pages"]:
        page_index[page].add(identity)
    if row["section"]:
        section_index[row["section"]].add(identity)


def rank_neighbors(question, seeds, seen, mode):
    query = set(words(question))
    hits = defaultdict(float)
    for position, key in enumerate(seeds, 1):
        row = records[key]
        weight = 1 / (2 + position)
        if mode == "section":
            candidates = section_index.get(row["section"], set())
        else:
            steps = (0,) if mode == "page" else (-1, 0, 1)
            candidates = set().union(
                *(page_index[page + delta] for page in row["pages"] for delta in steps)
            )
        for candidate in candidates - seen:
            hits[candidate] += weight

    def sort_key(identity):
        common = query & set(words(records[identity]["content"]))
        lexical_score = sum(log((n + 1) / (1 + len(claim_postings[t]))) for t in common)
        return (-hits[identity] * (1 + lexical_score), identity)

    return sorted(hits, key=sort_key)


indexed = {row["node"]["id"]: row for row in claims}
indexed = {row["node"]["id"]: row for row in claims}
evidence_for = {
    node: {e["evidence_id"] for e in row["support"]} for node, row in indexed.items()
}
classes = set()
named = defaultdict(list)
if not (bundle.get("source_only") or bundle.get("without_srd_routes")):
    classes = {
        "barbarian",
        "bard",
        "cleric",
        "druid",
        "fighter",
        "monk",
        "paladin",
        "ranger",
        "rogue",
        "sorcerer",
        "warlock",
        "wizard",
    }
    for identity in indexed:
        if identity.startswith("equipment_weapon_"):
            label = identity.removeprefix("equipment_weapon_").replace("_", " ")
        elif identity.startswith("spell_") and re.match(
            r"^[A-Z].+ is a level [0-9]+", indexed[identity]["node"].get("claim") or ""
        ):
            label = identity.removeprefix("spell_").replace("_", " ")
        else:
            continue
        if len(label) > 2:
            named[label].append(identity)


dependency_index = DependencyIndex(source, chunks)
if bundle.get("index_fields"):
    dependency_index.index_fields(field_routes)


def retrieve(query):
    start = perf_counter_ns()
    whole = ranked(query, 160)
    initial = whole[:20]
    # The protected graph branches and typed walk do not consume judgments.
    terms = entries(query, "lexical")
    native._token_matches.cache_clear()
    native.compiled.cache_clear()
    first, first_seeds = walk(query, initial, [])
    second, seeds = walk(query, initial, terms)
    primary = packet(initial, first_seeds) + first
    expanded = packet(initial, seeds) + second
    field_trace = [] if field_routes else None
    typed, _ = traverse(query, seeds, field_trace)
    if field_trace is not None:
        seen = set(primary) | set(expanded)
        for route in field_trace:
            ids = supports[route["target"]]
            route["added_ids"] = sorted(set(ids) - seen)
            seen.update(ids)
    base = list(dict.fromkeys([*primary, *expanded, *packet(initial, typed)]))
    perf_counter_ns()
    rrf = defaultdict(float)
    for rankings in [whole, *[ranked(part, 48) for part in subqueries(query)]]:
        for idx, identity in enumerate(rankings, 1):
            rrf[identity] += 1 / (32 + idx)
    menu = sorted(set(rrf) - set(base), key=lambda key: (-rrf[key], key))[:64]
    candidate_end = perf_counter_ns()
    values = ettin_score(query, [chunks[key]["content"] for key in menu])
    scorer_ms = (perf_counter_ns() - candidate_end) / 1e6

    chosen = sorted(range(len(menu)), key=lambda idx: (-values[idx], idx))[:2]

    now = set(base) | {menu[i] for i in chosen}
    claim_rank = ranking(query, "mpnet_bm25")
    extra = []
    selected_claims = []
    for i in claim_rank:
        refs = list(
            dict.fromkeys(v["evidence_id"] for v in search_claims[i]["support"])
        )
        if any(e not in now for e in refs):
            extra.extend(refs)
            if len(selected_claims) == 1:
                break
            selected_claims.append(i)
    seeds = list(dict.fromkeys([*initial[:8], *extra]))
    now.update(extra)
    now.update(rank_neighbors(query, seeds, now, "section")[:4])

    trace = []
    normalized = " ".join(words(query))
    if classes and "spellcasting ability" in normalized:
        for title in sorted(classes & set(words(query))):
            target = title + "_spell_ability"
            if evidence_for.get(target, set()) - now:
                now.update(evidence_for[target])
                trace.append(
                    {
                        "source": "named class ability lookup",
                        "target": target,
                        "scope": title,
                    }
                )
    for label, targets in sorted(named.items()):
        if not re.search(r"\b" + re.escape(label) + r"\b", normalized):
            continue
        for target in targets:
            if evidence_for[target] - now:
                now.update(evidence_for[target])
                trace.append(
                    {"source": "named rule lookup", "target": target, "scope": label}
                )
    before_dependencies = sorted(now)
    if dependency_index is not None:
        now, generic_trace = dependency_index.follow(query, now, rank_sources=True)
        trace.extend(generic_trace)
    return {
        "ids": sorted(now),
        "elapsed_ms": (perf_counter_ns() - start) / 1e6,
        "routes": trace,
        **({"field_trace": field_trace} if field_trace is not None else {}),
        "before_dependencies": before_dependencies,
        "shortlist": menu,
        "scorer_ms": scorer_ms,
        "picked": [menu[i] for i in chosen],
    }
