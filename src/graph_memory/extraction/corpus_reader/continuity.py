"""Derived, evidence-scoped joins for a single authorized graph snapshot.

Never write these to the decision journal. The caller must supply visible,
current evidence and a complete graph for the authorized scope. Each result
names both endpoints and the shared passage. Rebuild on any dependency change.
"""

from collections import defaultdict
from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping

from .role_graph import RoleGraph


@dataclass(frozen=True)
class Passage:
    document: str
    text: str


@dataclass(frozen=True, order=True)
class Support:
    reviewed_role: str
    evidence: str


@dataclass(frozen=True)
class Continuity:
    identity: tuple[str, str | None, str]
    support: tuple[Support, ...]


def _literal(text, name):
    offset = text.find(name)
    while offset >= 0:
        end = offset + len(name)
        if (not offset or not text[offset - 1].isalnum()) and (
            end == len(text) or not text[end].isalnum()
        ):
            return True
        offset = text.find(name, offset + 1)
    return False


def continuity(
    graph: RoleGraph,
    passages: Mapping[str, Passage],
    recaps: Mapping[str, tuple[str, int]],
) -> Mapping[str, Continuity]:
    """Find whole roles referring back to the same reviewed passage.

    World references can only cite another World reference. Recaps can
    only cite earlier sessions in the same campaign. No suggestion chains.
    """
    blocked = set()
    anchors = defaultdict(set)
    witnesses = defaultdict(list)
    eligible = {}
    for key, link in graph.roles.items():
        o = link.endpoint.occurrence
        decision = link.assignment
        group = o.world, o.campaign, o.surface
        if decision.disposition in {"withdrawn", "conflict"}:
            blocked.add(group)
        if decision.identity:
            anchors[group].add(decision.identity)
        if (
            o.key.role not in {"about", "actor", "target"}
            or key in graph.components
            or not o.surface.istitle()
            or not link.endpoint.evidence
            or any(ref not in passages for ref in link.endpoint.evidence)
        ):
            continue
        doc = o.key.document
        session = 0
        if o.campaign is None:
            if o.key.role != "about" or doc in recaps:
                continue
        else:
            campaign, session = recaps.get(doc, (None, None))
            if campaign != o.campaign or type(session) is not int or session < 1:
                continue
        if not any(passages[r].document == doc for r in link.endpoint.evidence):
            continue
        if decision.identity:
            for ref in link.endpoint.evidence:
                passage = passages[ref]
                if passage.document == doc and _literal(passage.text, o.surface):
                    witnesses[group, ref].append((session, key))
        elif decision.disposition == "unresolved":
            eligible[key] = group, doc, session, link.endpoint.evidence

    result = {}
    for key, (group, doc, session, refs) in eligible.items():
        if group in blocked or len(anchors[group]) != 1:
            continue
        proofs = {
            Support(prior, ref)
            for ref in refs
            if passages[ref].document != doc
            for number, prior in witnesses.get((group, ref), ())
            if not session or number < session
        }
        if proofs:
            result[key] = Continuity(next(iter(anchors[group])), tuple(sorted(proofs)))
    return MappingProxyType(result)


def candidate_evidence(graph: RoleGraph, visible: set[str]) -> frozenset[str]:
    """Bound passage reads to visible role pairs that could share proof.

    This is an overestimate, never a decision. Both endpoints need all
    their references. Run continuity with the full graph for conflict checks.
    """
    reviewed = defaultdict(list)
    pending = defaultdict(list)
    for key in visible:
        link = graph.roles[key]
        o = link.endpoint.occurrence
        if (
            o.key.role not in {"about", "actor", "target"}
            or key in graph.components
            or not o.surface.istitle()
        ):
            continue
        if link.assignment.identity:
            index = reviewed
        elif link.assignment.disposition == "unresolved":
            index = pending
        else:
            continue
        for ref in link.endpoint.evidence:
            index[o.world, o.campaign, o.surface, ref].append(link.endpoint)

    wanted = set()
    for group in reviewed.keys() & pending.keys():
        for endpoints, others in (
            (reviewed[group], pending[group]),
            (pending[group], reviewed[group]),
        ):
            docs = {e.occurrence.key.document for e in others}
            for e in endpoints:
                if len(docs) > 1 or e.occurrence.key.document not in docs:
                    wanted.update(e.evidence)
    return frozenset(wanted)
