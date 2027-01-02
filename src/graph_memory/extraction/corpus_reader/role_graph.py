"""Bidirectional identity links for one authorized snapshot of native roles.

Only active assignments belong in the identity index. Every endpoint remains
reachable from its claim, even when withdrawn or unresolved. Recompute after
changes in evidence, decisions, permissions or native binding.
"""

from collections import defaultdict
from dataclasses import dataclass, replace
from functools import cached_property
import re
from types import MappingProxyType
from typing import Mapping

from .role_candidates import RoleCandidate, candidates
from .identity import Assignment, Occurrence, SPAN_FIELDS, SUBJECT_FIELDS


@dataclass(frozen=True)
class Endpoint:
    claim: str
    role_object: str
    occurrence: Occurrence
    evidence: tuple[str, ...]
    text: str = ""


@dataclass(frozen=True)
class Link:
    endpoint: Endpoint
    assignment: Assignment


@dataclass(frozen=True)
class Mention:
    claim: str
    evidence: tuple[str, ...]
    assignment: Assignment


def mention_sources(endpoints):
    """Build a field index. Never interpret a textual match as a role."""
    sources = {}
    for e in endpoints:
        o = e.occurrence
        if o.key.role in SPAN_FIELDS:
            raise ValueError("Mention supplied as participant")
        for field, i, value in (
            (o.key.role, o.key.index, o.surface),
            ("text", 0, e.text),
            ("type", 0, e.text),
        ):
            key = replace(o.key, role="mention:" + field, index=i, start=0, end=0)
            source = (e.claim, e.evidence, value)
            if (
                sources.setdefault((o.world, o.campaign, o.fingerprint, key), source)
                != source
            ):
                raise ValueError("Inconsistent mention sources")
    return sources


@dataclass(frozen=True)
class RoleEndpoints:
    """One read's endpoints and the field evidence derived from them."""

    edges: tuple[Endpoint, ...]

    @cached_property
    def mentions(self):
        return MappingProxyType(mention_sources(self.edges))


def locate(sources, o):
    k = o.key
    if k.role not in SPAN_FIELDS:
        return None
    # The field supplies evidence. A separate explicit decision supplies
    # the subject relation, never inferred from a lexical mention.
    if k.role in SUBJECT_FIELDS:
        k = replace(k, role="mention:" + k.role.split(":", 1)[1])
    entry = sources.get(
        (o.world, o.campaign, o.fingerprint, replace(k, start=0, end=0))
    )
    if not entry:
        return None
    claim, evidence, text = entry
    if not (0 <= k.start < k.end <= len(text)) or text[k.start : k.end] != o.surface:
        return None
    if (k.start and text[k.start - 1].isalnum() and o.surface[0].isalnum()) or (
        k.end < len(text) and text[k.end].isalnum() and o.surface[-1].isalnum()
    ):
        return None
    return claim, evidence


@dataclass(frozen=True)
class Subject:
    claim: str
    evidence: tuple[str, ...]
    assignment: Assignment


@dataclass(frozen=True)
class RoleGraph:
    claims: Mapping[str, tuple[Link, ...]]
    roles: Mapping[str, Link]
    components: Mapping[str, tuple[Link, ...]]
    subjects: Mapping[str, tuple[Subject, ...]]
    subjects_by_identity: Mapping[tuple[str, str | None, str], tuple[Subject, ...]]
    mentions: Mapping[str, tuple[Mention, ...]]
    mentioned_by: Mapping[tuple[str, str | None, str], tuple[Mention, ...]]
    identities: Mapping[tuple[str, str | None, str], tuple[Link, ...]]

    # Exact whole-field text only. No identity, participant or World inference.
    surfaces: Mapping[tuple[str, str | None, str], tuple[Endpoint, ...]]

    review_candidates: Mapping[str, RoleCandidate]

    def world_role_pairs(self, *, campaign):
        """Explicit occurrence-only reviews within an authorized campaign.

        Each pair is the local link and its exact World witness. No peer
        expansion on either side. Legacy identity-wide reviews stay separate.
        """
        if not campaign:
            return ()
        witnesses = {
            (world, anchor, head): link
            for (world, scope, anchor), links in self.identities.items()
            if scope is None
            for link in links
            for head in link.assignment.active_decisions
        }
        pairs = []
        for (world, scope, _), links in self.identities.items():
            if scope != campaign:
                continue
            for link in links:
                a = link.assignment
                if a.world_anchor is None:
                    continue
                witness = witnesses.get((world, a.world_anchor, a.world_decision))
                if witness is not None:
                    pairs.append((link, witness))
        return tuple(pairs)

    def related_roles(self, identity, *, campaign):
        """One authorized campaign plus World roles. No transitive scope hops.

        Caller authorizes the snapshot and campaign. A matching anchor without
        a live reviewed reference never crosses the campaign boundary.
        """
        world, scope, anchor = identity
        if scope is not None and scope != campaign:
            return ()
        local = self.identities.get(identity, ())
        if not local or not campaign:
            return local
        left = self.identities.get((world, campaign, anchor), ())
        right = self.identities.get((world, None, anchor), ())
        if not any(
            link.assignment.world_decision and link.assignment.world_anchor is None
            for link in left
        ):
            return local
        return left + right


def parts(occurrence):
    """Candidate spans only. A separator never establishes a person's identity."""
    k = occurrence.key
    if k.start or k.end:
        raise ValueError("Expected whole occurrence")
    if k.role == "about":
        return
    text = occurrence.surface
    spans = []
    start = 0
    for m in re.finditer(r", (?:and )?| and ", text):
        spans.append((start, m.start()))
        start = m.end()
    if not spans:
        return
    spans.append((start, len(text)))
    for start, end in spans:
        label = text[start:end]
        if label.strip() and label != "?":
            yield replace(
                occurrence, key=replace(k, start=start, end=end), surface=label
            )


def reviewable(endpoints):
    for e in endpoints:
        yield e.occurrence
        yield from parts(e.occurrence)


def project(endpoints, assignments, *, recaps=None) -> RoleGraph:
    """Join by full occurrence proof, never by a role label or assignment order."""
    if not isinstance(endpoints, RoleEndpoints):
        endpoints = RoleEndpoints(tuple(endpoints))
    remaining = {}
    worlds = set()
    for a in assignments:
        if a.occurrence in remaining:
            raise ValueError("Duplicate assignment")
        remaining[a.occurrence] = a
        worlds.add(a.occurrence.world)
    if len(worlds) > 1:
        raise ValueError("Mixed worlds")
    claims, identities = defaultdict(list), defaultdict(list)
    surfaces = defaultdict(list)
    roles = {}
    components = defaultdict(list)
    claim_ids, sources = {}, {}
    for e in sorted(endpoints.edges, key=lambda e: e.role_object):
        o = e.occurrence
        source = (o.campaign, o.key.document, o.key.local_id, o.fingerprint)
        if (
            not e.claim
            or not e.role_object
            or not e.evidence
            or not all(e.evidence)
            or e.role_object in roles
            or o not in remaining
            or claim_ids.setdefault(source, e.claim) != e.claim
            or sources.setdefault(e.claim, (source, frozenset(e.evidence)))
            != (source, frozenset(e.evidence))
        ):
            raise ValueError("Invalid native role binding")
        a = remaining.pop(o)
        link = Link(e, a)
        surfaces[o.world, o.campaign, o.surface].append(e)
        roles[e.role_object] = link
        claims[e.claim].append(link)
        if a.identity is not None:
            if a.disposition != "assigned" or not a.active_decisions:
                raise ValueError("Missing assignment proof")
            identities[a.identity].append(link)
        for part in parts(o):
            decision = remaining.pop(part, None)
            if decision is None or decision.disposition == "unresolved":
                continue
            member = Link(e, decision)
            components[e.role_object].append(member)
            if decision.identity is not None:
                if decision.disposition != "assigned" or not decision.active_decisions:
                    raise ValueError("Missing component proof")
                identities[decision.identity].append(member)
    subjects, subjects_by_identity = defaultdict(list), defaultdict(list)
    mentions, mentioned_by = defaultdict(list), defaultdict(list)
    if remaining:
        mention_index = endpoints.mentions
        for o, a in list(remaining.items()):
            if o.key.role not in SPAN_FIELDS:
                continue
            source = locate(mention_index, o)
            if not source or not a.active_decisions:
                raise ValueError("Unverified mention")
            remaining.pop(o)
            claim, evidence = source
            if o.key.role in SUBJECT_FIELDS:
                subject = Subject(claim, evidence, a)
                subjects[claim].append(subject)
                if a.identity is not None:
                    if a.disposition != "assigned":
                        raise ValueError("Unverified subject identity")
                    subjects_by_identity[a.identity].append(subject)
                continue
            mention = Mention(claim, evidence, a)
            mentions[claim].append(mention)
            if a.identity is not None:
                if a.disposition != "assigned":
                    raise ValueError("Unverified mention identity")
                mentioned_by[a.identity].append(mention)
    if remaining or roles.keys() & claims.keys():
        raise ValueError("Incomplete or overlapping native endpoints")

    def freeze(mapping):
        return MappingProxyType({k: tuple(v) for k, v in mapping.items()})

    return RoleGraph(
        freeze(claims),
        MappingProxyType(roles),
        freeze(components),
        freeze(subjects),
        freeze(subjects_by_identity),
        freeze(mentions),
        freeze(mentioned_by),
        freeze(identities),
        freeze(surfaces),
        candidates(roles, recaps or {}),
    )
