"""Build retrieval edges from the existing SRD source export and gold graph."""

import re
from collections import defaultdict
from math import log

WORD = re.compile(r"[a-z0-9]+")
REFERENCE = re.compile(r"\b(see|consult|refer|table|listed|shown)\b")


def words(text):
    return tuple(WORD.findall(text.casefold()))


def phrases(tokens, max_length=7):
    return {
        tokens[i : i + n]
        for i in range(len(tokens))
        for n in range(1, min(max_length, len(tokens) - i) + 1)
    }


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from strings(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from strings(item)


class DependencyIndex:
    def __init__(self, source, chunks):
        self.claims = {c["node"]["id"]: c for c in source["claims"]}
        self.refs = {
            n: {a["evidence_id"] for a in c["support"]} for n, c in self.claims.items()
        }
        self.owners = defaultdict(set)
        self.edges = defaultdict(set)
        self.lexical = {}
        terms = defaultdict(set)
        tables = defaultdict(set)
        sections = defaultdict(set)
        for node, record in self.claims.items():
            claim = record["node"]
            label = claim.get("claim") or node.replace("_", " ")
            if (
                claim.get("term")
                and 1 <= len(words(claim["term"])) <= 5
                and len(claim["term"]) >= 4
            ):
                terms[words(claim["term"])].add(node)
            self.lexical[node] = set(words(label)) | set(words(node))
            for passage in self.refs[node]:
                self.owners[passage].add(node)
                row = chunks[passage]
                section = row["section"]
                if section:
                    sections[section].add(node)
                if node.startswith("glossary_") and section:
                    title = words(re.sub(r"\s*\[[^]]+\]\s*", " ", section))
                    if 1 <= len(title) <= 5 and len("".join(title)) >= 4:
                        terms[title].add(node)
                if row["unit_type"] == "table" and section:
                    title = words(section.split(":", 1)[0])
                    if 2 <= len(title) <= 6:
                        tables[title].add(node)

        automatic_terms = any(c["node"].get("term") for c in self.claims.values())
        # Generic suffix aliases, e.g. teleportation -> teleport, with a
        # uniqueness check so collisions do not create a guessed destination.
        aliases = defaultdict(set)
        for term, nodes in terms.items():
            if len(term) == 1 and term[0].endswith("ation") and len(term[0]) >= 10:
                aliases[(term[0][:-5],)].update(nodes)
        for alias, destinations in aliases.items():
            if alias not in terms:
                terms[alias].update(destinations)
        if automatic_terms:
            terms = {key: ids for key, ids in terms.items() if len(ids) <= 6}

        for node, record in self.claims.items():
            claim = record["node"]
            prose = claim.get("claim") or ""
            mechanics = claim.get("mechanics", {})
            explicit = {words(value) for value in strings(mechanics)}
            for term in phrases(words(prose)) | explicit:
                for target in terms.get(term, ()):
                    self.edges[node].add(
                        (
                            target,
                            "mechanics term" if term in explicit else "glossary term",
                        )
                    )
            if REFERENCE.search(prose.casefold()):
                for term in phrases(words(prose), 6):
                    for target in tables.get(term, ()):
                        self.edges[node].add((target, "named table"))
        for relation in source["relations"]:
            edge = relation["edge"]
            left, right, kind = (edge[k] for k in ("subject", "object", "predicate"))
            if left not in self.refs or right not in self.refs:
                continue
            if kind in {"has_rule", "defines", "requires", "exception_to", "precedes"}:
                self.edges[left].add((right, kind))
                if kind in {"has_rule", "defines", "exception_to"}:
                    self.edges[right].add((left, kind))
        for section, nodes in sections.items():
            if 1 < len(nodes) <= 8 and len(words(section)) >= 2:
                for left in nodes:
                    self.edges[left].update(
                        (right, "section sibling") for right in nodes if right != left
                    )
        self.term_freq = defaultdict(int)
        for vocabulary in self.lexical.values():
            for word in vocabulary:
                self.term_freq[word] += 1

        self._link_named_sections(chunks)

    def _link_named_sections(self, chunks):
        """Follow short printed names only when the possible destinations are bounded."""
        headings = defaultdict(set)
        for node, passages in self.refs.items():
            for passage in passages:
                title = words(chunks[passage]["section"])
                if 2 <= len(title) <= 5:
                    headings[title].add(node)
        for node, record in self.claims.items():
            for phrase in phrases(words(record["node"].get("claim") or ""), 5):
                targets = headings.get(phrase, set())
                if 0 < len(targets) <= 6 and node not in targets:
                    self.edges[node].update(
                        (target, "glossary term") for target in targets
                    )

    def index_fields(self, routes):
        for node, links in routes.items():
            for dest, role in links.items():
                if self.refs[dest] - self.refs[node]:
                    self.edges[node].add((dest, "field " + role))

    def follow(self, query, packet, rank_sources=False):
        current = set(packet)
        frontier = {
            owner for passage in current for owner in self.owners.get(passage, ())
        }
        trace = []
        query_words = set(words(query))
        priority = {
            "field references": 5,
            "field object": 4,
            "named table": 6,
            "requires": 6,
            "mechanics term": 5,
            "defines": 5,
            "exception_to": 5,
            "glossary term": 4,
            "has_rule": 3,
            "precedes": 3,
            "section sibling": 2,
        }

        def relevance(node):
            overlap = self.lexical[node] & query_words
            return sum(
                log((1 + len(self.claims)) / (1 + self.term_freq[w]))
                for w in sorted(overlap)
            )

        for depth in range(1, 3):
            candidates = {}
            for endpoint in sorted(frontier):
                for target, kind in sorted(self.edges[endpoint]):
                    if target == endpoint or not self.refs[target] - current:
                        continue
                    overlap = self.lexical[target] & query_words
                    if not overlap and kind in {
                        "has_rule",
                        "section sibling",
                        "precedes",
                    }:
                        continue
                    source_score = relevance(endpoint) / 4 if rank_sources else 0
                    key = (
                        -(priority[kind] + relevance(target) / 4 + source_score),
                        target,
                        endpoint,
                        kind,
                    )
                    if target not in candidates or key < candidates[target]:
                        candidates[target] = key
            chosen = sorted(candidates.values())[:12]
            frontier = set()
            for _, target, endpoint, kind in chosen:
                additions = self.refs[target] - current
                if additions:
                    current.update(additions)
                    frontier.add(target)
                    trace.append(
                        {
                            "source": endpoint,
                            "target": target,
                            "kind": kind,
                            "depth": depth,
                            "added_ids": sorted(additions),
                        }
                    )
        return current, trace
