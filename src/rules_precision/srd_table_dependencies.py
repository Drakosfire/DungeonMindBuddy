"""Resolve cited lookup tables from explicit input and output roles."""

from collections import defaultdict
from math import log

from .srd_dependency_index import words


class TableDependencies:
    def __init__(self, graph, relations, chunks):
        self.graph = graph
        self.refs = {
            node: {p for p in refs if chunks[p]["unit_type"] == "table"}
            for node, refs in graph.refs.items()
        }
        self.outputs = defaultdict(set)
        self.inputs = defaultdict(set)
        self.dependencies = defaultdict(set)
        for record in relations:
            edge = record["edge"]
            src, dst = edge["subject"], edge["object"]
            role = edge.get("role")
            if self.refs.get(src):
                if role == "output":
                    self.outputs[dst].add(src)
                if role == "input":
                    self.inputs[src].add(dst)
            if role not in {"input", "output"}:
                self.dependencies[src].add(dst)

    def follow(self, question, packet):
        query = set(words(question))
        nodes = {node for p in packet for node in self.graph.owners.get(p, ())}
        additions = {}
        for node in sorted(nodes):
            common = query & self.graph.lexical[node]
            if not common:
                continue
            relevance = sum(
                log((1 + len(self.graph.claims)) / (1 + self.graph.term_freq[w]))
                for w in sorted(common)
            )
            for concept in sorted(self.dependencies[node] & self.outputs.keys()):
                for table in sorted(self.outputs[concept]):
                    if self.inputs[table]:
                        for passage in sorted(self.refs[table] - packet):
                            entry = (relevance, node, concept, table)
                            if passage not in additions or entry > additions[passage]:
                                additions[passage] = entry
        return additions
