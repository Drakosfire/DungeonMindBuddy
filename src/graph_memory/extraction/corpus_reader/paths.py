"""Project a caller-authorized catalogue into qualified claim and participant paths.

The journal is internal. This projection only returns native IDs independently
present in the catalogue. No generated IDs, persisted decisions or graph edits.
"""

from collections import defaultdict
from collections.abc import Mapping

from .claim_relations import Argument, interpret
from .role_graph import RoleGraph
from .subject_facets import subject

CORPUS_CONTEXT_SCHEMA = "dungeonbuddy.domain_metadata:world_context_v1"


def _pin(meta):
    if len(meta.scope) > 1 or not meta.evidence_ref_ids:
        return None
    scope = None
    if meta.scope:
        axis = meta.scope[0]
        if axis.axis != "dungeonbuddy.scope:campaign" or not axis.value:
            return None
        scope = axis.value
    return (
        scope,
        tuple(sorted(meta.evidence_ref_ids)),
        meta.claim_mode,
        meta.epistemic_basis,
    )


def admitted_index(assertions, *, labels=None):
    summaries = defaultdict(list)
    names = set()
    edges = set()
    for a in assertions:
        m = a.metadata
        pin = _pin(m)
        if pin is None:
            continue
        for extension in m.domain_metadata:
            p = extension.payload
            if extension.schema_term != CORPUS_CONTEXT_SCHEMA or not isinstance(p, Mapping):
                continue
            subject = a.subject_entity_id
            if p.get("schema") == "dmb_corpus_claim_v1":
                if a.predicate == "dnd5e:summary" and a.value.kind == "literal":
                    summaries[subject].append((pin, p))
                    if labels is not None and isinstance(a.value.value, str):
                        labels.setdefault(subject, set()).add(" ".join(a.value.value.split()))
                continue
            if p.get("schema") != "dmb_corpus_topology_v1":
                continue
            role, index = p.get("role"), p.get("index")
            if not isinstance(role, str) or type(index) is not int:
                continue
            if (
                p.get("kind") == "occurrence"
                and a.predicate == "dnd5e:name"
                and a.value.kind == "literal"
                and isinstance(a.value.value, str)
                and p.get("surface") == a.value.value
            ):
                names.add((subject, pin, role, index, a.value.value))
                if labels is not None:
                    labels.setdefault(subject, set()).add(a.value.value)
            if (
                p.get("kind") == "role"
                and a.predicate == "dnd5e:associated_with"
                and a.value.kind == "entity_ref"
            ):
                edges.add((subject, a.value.entity_id, pin, role, index))
    return summaries, names, edges


def reviewed_labels(graph, claim, record, roles, reviews):
    """Show local reviewed links only where both labels are independently visible.

    A journal anchor, explanation, or external support never substitutes for
    admitted text. Text mentions remain mentions, not event participants.
    """
    if not reviews:
        return []
    labels = defaultdict(set)
    for rid, _, _ in roles:
        for link in (graph.roles[rid], *graph.components.get(rid, ())):
            decision = link.assignment
            if decision.identity:
                labels[decision.identity].add(decision.occurrence.surface)
    text = record.get("text") or record.get("proposition")
    for mention in graph.mentions.get(claim, ()):
        decision = mention.assignment
        o = decision.occurrence
        if (
            decision.identity
            and o.key.role == "mention:text"
            and isinstance(text, str)
            and text[o.key.start : o.key.end] == o.surface
        ):
            labels[decision.identity].add(o.surface)
    found = set()
    for review in reviews:
        if (
            review.witness.claim != claim
            or review.external
            or review.relation not in {"later_title", "member_of"}
        ):
            continue
        left = labels[review.world, review.campaign, review.source]
        right = labels[review.world, review.campaign, review.target]
        if len(left) == len(right) == 1 and left != right:
            found.add((next(iter(left)), review.relation, next(iter(right))))
    return sorted(found)


def paths(graph: RoleGraph, assertions, *, world: str, continuity=None, relations=None, subjects=None):
    """Use a single binding and revision. Caller checks access before and after.

    Group only reviewed whole roles in the same scope. Keep evidence matches
    as separate navigation links, never as assignments. Preserve compound
    arguments intact and never distribute the predicate across participants.
    """
    return indexed_paths(graph, admitted_index(assertions), world=world, continuity=continuity,
                         relations=relations, subjects=subjects)


def indexed_paths(graph, entries, *, world, continuity=None, relations=None, subjects=None):
    """Use only under the same authorization as the admitted index."""
    summaries, names, edges = entries
    claims = []
    groups = defaultdict(list)
    visible = {}
    for claim, links in sorted(graph.claims.items()):
        if len(summaries.get(claim, ())) != 1:
            continue
        pin, p = summaries[claim][0]
        record = p.get("record")
        kind = p.get("kind")
        if not isinstance(record, Mapping) or kind not in (
            "reference",
            "event",
            "link",
        ):
            continue
        if kind != "reference" and (record.get("kind") != kind or not pin[0]):
            continue
        roles = []
        for link in links:
            e = link.endpoint
            o = e.occurrence
            role, index = o.key.role, o.key.index
            rid = e.role_object
            if (
                o.world != world
                or o.key.document != p.get("document")
                or o.key.local_id != p.get("local_id")
                or (o.campaign, tuple(sorted(e.evidence))) != pin[:2]
                or (rid, pin, role, index, o.surface) not in names
                or (claim, rid, pin, role, index) not in edges
            ):
                continue
            if role == "about":
                entities = record.get("entities")
                if (
                    kind != "reference"
                    or not isinstance(entities, (list, tuple))
                    or not 0 <= index < len(entities)
                    or entities[index] != o.surface
                ):
                    continue
            elif (
                kind == "reference"
                or role not in ("actor", "target", "audience", "reporter")
                or index != 0
                or record.get(role) != o.surface
            ):
                continue
            roles.append((rid, role, index))
            visible[rid] = link
            if link.assignment.identity:
                groups[link.assignment.identity].append(rid)
        if roles:
            arguments = [
                Argument(rid, role, visible[rid].endpoint.occurrence.surface)
                for rid, role, _ in roles
                if role in {"actor", "target", "about"}
            ]
            assigned = [visible[a.identifier].assignment for a in arguments]
            identities = [a.identity for a in assigned if a.identity]
            if (
                len(set(identities)) != len(identities)
                or any(
                    a.disposition not in ("assigned", "unresolved") for a in assigned
                )
                or any(graph.components.get(a.identifier) for a in arguments)
            ):
                semantic = dict(rule="review_boundary", edges=[], facets=[])
            else:
                semantic = interpret(kind, record, arguments)
            if subjects is not None and kind == "reference":
                candidate = subject(record, roles, graph)
                if candidate:
                    subjects[claim] = candidate
            claims.append(
                dict(
                    id=claim,
                    kind=kind,
                    session=p.get("session"),
                    mode=pin[2],
                    basis=pin[3],
                    standing=record.get("standing"),
                    modality=record.get("modality"),
                    uncertainty=record.get("uncertainty"),
                    predicate=record.get("predicate"),
                    category=record.get("category"),
                    roles=sorted(roles),
                    semantic=semantic,
                    reviewed=reviewed_labels(
                        graph,
                        claim,
                        record,
                        roles,
                        relations.by_claim.get(claim, ()) if relations else (),
                    ),
                )
            )
    return dict(
        claims=claims,
        groups=sorted(sorted(v) for v in groups.values() if len(v) > 1),
        related=related_pairs(visible, continuity),
    )


def related_pairs(visible, continuity):
    related = set()
    for rid, match in (continuity or {}).items():
        if rid not in visible or visible[rid].assignment.disposition != "unresolved":
            continue
        for support in match.support:
            prior = visible.get(support.reviewed_role)
            if (
                prior
                and prior.assignment.identity == match.identity
                and support.evidence in prior.endpoint.evidence
                and support.evidence in visible[rid].endpoint.evidence
            ):
                related.add((rid, support.reviewed_role))
    return sorted(related)
