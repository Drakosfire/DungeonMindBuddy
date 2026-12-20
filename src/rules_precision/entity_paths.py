"""Diagnostic closure from named graph entities and their cited rules."""

from collections import defaultdict

from .section_replay import terms


def contains(text, phrase):
    return bool(phrase) and any(
        text[i : i + len(phrase)] == phrase for i in range(len(text) - len(phrase) + 1)
    )


class EntityPaths:
    def __init__(self, source, chunks):
        self.chunks = chunks
        self.nodes = {}
        self.refs = {}
        self.edges = defaultdict(set)
        self.parents = defaultdict(set)
        for claim in source["claims"]:
            node = claim["node"]
            name = node["id"]
            self.nodes[name] = node
            self.refs[name] = {item["evidence_id"] for item in claim["support"]}
        for item in source["relations"]:
            edge = item["edge"]
            if edge["predicate"] == "uses_concept" and edge["object"] in self.nodes:
                self.edges[edge["subject"]].add(edge["object"])
                self.parents[edge["object"]].add(edge["subject"])

        self.names = {
            key: tuple(t for t in terms(key.replace("_", " ")) if not t.isdecimal())
            for key in self.nodes
        }

    def follow(self, question, packet):
        query = terms(question)
        names = self.names
        matched = {node for node, label in names.items() if contains(query, label)}
        anchors = {
            node
            for node in matched
            if self.refs[node] & packet
            or any(
                self.refs.get(parent, set()) & packet for parent in self.parents[node]
            )
        }
        routes = {}
        for node in sorted(anchors):
            for passage in self.refs[node] - packet:
                routes.setdefault(passage, (node,))
            source_terms = set(terms(self.nodes[node].get("claim", "")))
            for child in sorted(self.edges[node]):
                family = set(names[node]) <= set(names[child])
                is_table = any(
                    self.chunks[p]["unit_type"] == "table" for p in self.refs[child]
                )
                definition_terms = set(names[child]) & source_terms
                linked_definition = (
                    not family
                    and bool(definition_terms)
                    and not self.refs[node] & packet
                )
                if child in matched or (family and is_table) or linked_definition:
                    for passage in self.refs[child] - packet:
                        routes.setdefault(passage, (node, child))
        return routes
