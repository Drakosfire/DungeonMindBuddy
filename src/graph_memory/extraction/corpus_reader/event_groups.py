"""Join an already authorized event catalogue to reviewed whole roles."""

from collections import defaultdict
from collections.abc import Mapping


def event_groups(graph, assertions):
    """Return compact role and event IDs only. No unadmitted IDs or anchor names.

    Callers must supply the same world and binding for both inputs. Require
    independently visible event, role name and directed role edge witnesses.
    """
    events, names, edges = set(), set(), set()
    for a in assertions:
        m = a.metadata
        if m.claim_mode != "dungeonbuddy.claim:observed_event" or len(m.scope) != 1:
            continue
        scope = m.scope[0]
        if scope.axis != "dungeonbuddy.scope:campaign" or not scope.value:
            continue
        pin = scope.value, tuple(sorted(m.evidence_ref_ids))
        key = a.subject_entity_id, pin
        if (
            a.predicate == "dnd5e:classification"
            and a.value.kind == "term_ref"
            and a.value.term == "dnd5e:event"
        ):
            events.add(key)
        elif (
            a.predicate == "dnd5e:name"
            and a.value.kind == "literal"
            and isinstance(a.value.value, str)
        ):
            names.add((key, a.value.value))
        elif a.predicate == "dnd5e:associated_with" and a.value.kind == "entity_ref":
            for meta in m.domain_metadata:
                p = meta.payload
                if (
                    isinstance(p, Mapping)
                    and p.get("schema") == "dmb_corpus_topology_v1"
                    and p.get("kind") == "role"
                ):
                    if (
                        p.get("role") in ("actor", "target")
                        and type(p.get("index")) is int
                    ):
                        edges.add((key, a.value.entity_id, p["role"], p["index"]))

    groups = defaultdict(lambda: (set(), set()))
    for rid, link in graph.roles.items():
        a = link.assignment
        o = a.occurrence
        if not a.identity or not o.campaign or o.key.role not in ("actor", "target"):
            continue
        pin = o.campaign, tuple(sorted(link.endpoint.evidence))
        event = link.endpoint.claim
        if (
            (event, pin) not in events
            or ((rid, pin), o.surface) not in names
            or ((event, pin), rid, o.key.role, o.key.index) not in edges
        ):
            continue
        roles, claims = groups[a.identity]
        roles.add(rid)
        claims.add(event)
    return sorted(
        (sorted(roles), sorted(claims))
        for roles, claims in groups.values()
        if len(claims) > 1
    )
