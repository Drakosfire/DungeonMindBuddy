"""Project authorized reviewed edges without inferring identity from co-occurrence."""

from collections import defaultdict
from dataclasses import dataclass
from types import MappingProxyType

from .role_graph import RoleGraph

CONTEXT = frozenset({"episode_context", "table_context"})
ENTITY = frozenset(
    {"instance_of", "later_title", "member_of", "parts_of", "located_in"}
)


@dataclass(frozen=True)
class Proof:
    claim: str
    fingerprint: str
    evidence: tuple[str, ...]


@dataclass(frozen=True)
class Review:
    identifier: str
    world: str
    campaign: str | None
    source: str
    relation: str
    target: str
    basis: str
    witness: Proof
    # External claims support the target. Location reviews require one.
    external: tuple[Proof, ...] = ()


@dataclass(frozen=True)
class Relations:
    outgoing: MappingProxyType
    incoming: MappingProxyType
    by_claim: MappingProxyType
    held: MappingProxyType


def project_relations(graph: RoleGraph, reviews, withdrawn=()):
    """Recompute on every evidence or identity change. Inputs are trusted reviews.

    Node keys are (world, campaign, kind, id). Context nodes are never actors.
    An identifier denotes one immutable proof, not the logical edge.
    """
    proofs = {}
    for claim, links in graph.claims.items():
        e = links[0].endpoint
        o = e.occurrence
        proofs[claim] = (
            o.world,
            o.campaign,
            Proof(claim, o.fingerprint, tuple(sorted(e.evidence))),
        )
    references = defaultdict(set)
    for (_, _, anchor), links in graph.identities.items():
        for link in links:
            references[link.endpoint.claim].add(anchor)
    for index in (graph.mentioned_by, graph.subjects_by_identity):
        for (_, _, anchor), links in index.items():
            for link in links:
                references[link.claim].add(anchor)

    unique = {}
    for r in reviews:
        if not all((r.identifier, r.world, r.source, r.target, r.basis.strip())):
            raise ValueError("Incomplete relationship")
        if unique.setdefault(r.identifier, r) != r:
            raise ValueError("Review identifier reused")
        if r.relation not in ENTITY | CONTEXT | {"whole_of_actor"}:
            raise ValueError("Unknown relationship")
        if r.relation in ENTITY:
            if r.source == r.target:
                raise ValueError("Self relationship")
        elif r.source != r.witness.claim:
            raise ValueError("Wrong claim")
        if len({r.witness.claim, *(p.claim for p in r.external)}) != 1 + len(
            r.external
        ):
            raise ValueError("Duplicate relationship witness")
        if r.relation == "located_in" and len(r.external) != 1:
            raise ValueError("Location requires one external witness")
        if r.external and r.relation not in {
            "parts_of",
            "whole_of_actor",
            "located_in",
        }:
            raise ValueError("Unexpected external evidence")
    removed = set(withdrawn)
    if removed - unique.keys():
        raise ValueError("Unknown withdrawal")
    outgoing, incoming, by_claim = (defaultdict(list) for _ in range(3))
    held = {}
    for key, r in sorted(
        unique.items(), key=lambda item: (item[1].relation == "whole_of_actor", item[0])
    ):
        scope = (r.world, r.campaign)
        pins = (r.witness, *r.external)
        claim = r.witness.claim
        if key in removed:
            held[key] = "withdrawn"
        elif any(proofs.get(p.claim) != (*scope, p) for p in pins):
            held[key] = "missing or stale evidence"
        elif (
            r.relation == "located_in"
            and graph.claims[claim][0].endpoint.occurrence.key.document
            == graph.claims[r.external[0].claim][0].endpoint.occurrence.key.document
        ):
            held[key] = "location requires separate documents"
        elif r.relation in ENTITY and r.source not in references[claim]:
            held[key] = "missing source identity"
        elif r.relation not in CONTEXT and not all(
            r.target in references[p.claim] for p in (r.external or (r.witness,))
        ):
            held[key] = "missing target identity"
        elif r.relation == "whole_of_actor" and not any(
            edge.relation == "parts_of"
            and edge.witness == r.witness
            and edge.target == r.target
            and edge.external == r.external
            and any(
                link.assignment.anchor == edge.source
                and link.endpoint.occurrence.key.role == "actor"
                for link in graph.claims[claim]
            )
            for edge in by_claim.get(claim, ())
        ):
            held[key] = "missing actor part relationship"
        else:
            left = "entity" if r.relation in ENTITY else "claim"
            right = "context" if r.relation in CONTEXT else "entity"
            outgoing[(*scope, left, r.source)].append(r)
            incoming[(*scope, right, r.target)].append(r)
            for p in pins:
                by_claim[p.claim].append(r)

    def freeze(index):
        return MappingProxyType({k: tuple(v) for k, v in index.items()})

    return Relations(
        freeze(outgoing), freeze(incoming), freeze(by_claim), MappingProxyType(held)
    )
