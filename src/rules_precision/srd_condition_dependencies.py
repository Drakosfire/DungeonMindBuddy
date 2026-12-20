"""Compose declared condition consequences with an explicitly scoped effect."""

from collections import defaultdict

from .srd_dependency_index import words


def terms(text):
    return " ".join(words(text))


class ConditionDependencies:
    def __init__(self, graph, relations, chunks):
        self.graph = graph
        self.entails = defaultdict(set)
        self.describes = defaultdict(set)
        self.consequences = defaultdict(set)
        self.scopes = {}
        for record in relations:
            edge = record["edge"]
            key = edge["subject"]
            concept = terms(edge["object"])
            if edge.get("role") == "entailed_condition":
                self.entails[key].add(concept)
            elif edge.get("role") == "condition":
                self.describes[key].add(concept)
        for node, record in graph.claims.items():
            for event in record["node"].get("mechanics", {}).get("end_events", []):
                if isinstance(event, str):
                    self.consequences[terms(event)].add(node)
            self.scopes[node] = {
                terms(chunks[p]["section"])
                for p in graph.refs[node]
                if terms(chunks[p]["section"])
            }

    def follow(self, question, packet):
        query = f" {terms(question)} "
        owners = {node for p in packet for node in self.graph.owners.get(p, ())}
        owner_terms = {terms(node) for node in owners}
        additions = {}
        for producer, outputs in sorted(self.entails.items()):
            active = producer in owners or any(
                c in owner_terms or f" {c} " in query for c in self.describes[producer]
            )
            if not active:
                continue
            targets = {
                n
                for event in outputs
                for n in self.consequences[event]
                if any(f" {label} " in query for label in self.scopes[n])
            }
            if not targets:
                continue
            for target in sorted(targets | {producer}):
                for passage in sorted(self.graph.refs.get(target, set()) - packet):
                    additions[passage] = dict(
                        producer=producer, consumer=target, conditions=sorted(outputs)
                    )
        return additions
