"""Degree-normalized ranking over saved SRD graph relations."""

import numpy as np


class PathRank:
    def __init__(self, graph, relations, claims, vectors):
        self.graph = graph
        self.names = sorted(
            {
                relation["edge"][key]
                for relation in relations
                for key in ("subject", "object")
            }
            | graph.refs.keys()
        )
        self.node_index = {name: idx for idx, name in enumerate(self.names)}
        self.claim_positions = [
            self.node_index[claim["node"]["id"]] for claim in claims
        ]
        self.vectors = vectors
        weights = {}
        for record in relations:
            edge = record["edge"]
            left, right = (self.node_index[edge[key]] for key in ("subject", "object"))
            forward = 3.0 if edge.get("role") else 1.0
            if edge["predicate"] != "uses_concept":
                forward = 4.0
            weights[left, right] = max(forward, weights.get((left, right), 0))
            weights[right, left] = max(forward / 4, weights.get((right, left), 0))
        self.left, self.right = np.array(list(weights)).T
        strengths = np.array(list(weights.values()))
        degrees = np.bincount(self.left, strengths, minlength=len(self.names))
        self.flow = strengths / np.maximum(degrees[self.left], 1)

    def follow(self, vector, packet, width=8):
        priors = np.zeros(len(self.names))
        priors[self.claim_positions] = np.maximum(0, self.vectors @ vector)
        owners = {
            node for passage in packet for node in self.graph.owners.get(passage, ())
        }
        seeds = [self.node_index[node] for node in owners]
        state = np.zeros(len(self.names))
        state[seeds] = np.maximum(0.01, priors[seeds]) ** 2
        accumulated = np.zeros(len(self.names))
        for hop in range(3):
            state = np.bincount(
                self.right, state[self.left] * self.flow, minlength=len(self.names)
            )
            accumulated += state * (0.65**hop)
        added = {}
        for idx in np.argsort(-accumulated, kind="stable"):
            if accumulated[idx] <= 0:
                break
            node = self.names[idx]
            for passage in sorted(
                self.graph.refs.get(node, set()) - packet - added.keys()
            ):
                added[passage] = node
            if len(added) >= width:
                break
        return added
