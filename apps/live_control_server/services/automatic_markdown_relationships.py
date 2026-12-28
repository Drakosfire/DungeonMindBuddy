"""Qualify one automatic relationship against the pinned World vocabulary."""

from worldkeeper.application import contracts as wk

from apps.live_control_server.integrations.dungeonmind.assertion_qualification import (
    QualificationTarget,
    resolve_buddy_predicate_mapping_v4,
)
from graph_memory.candidate_graph_preview import CandidateEdge
from graph_memory.vnext.world_vocabulary import ReviewRequired, classification, qualify
from graph_memory.predicate_catalog import SOURCE_PRECEDENCE_PREDICATE, source_precedence_endpoints_admitted


_HIERARCHIES = {
    "dnd5e:located_in": ("location", False),
    "dnd5e:part_of": ("part", False),
    "dnd5e:contains": ("part", True),
    "dnd5e:parent_of": ("parent", False),
}


def contradicts_admitted_relationship(operation: wk.CreateRelationship, assertions) -> bool:
    """Detect an opposed directed hierarchy at the current scoped read pin."""
    mapping = _HIERARCHIES.get(operation.predicate)
    if mapping is None:
        return False
    family, reverse = mapping
    endpoints = (operation.source.durable_object_id, operation.target.durable_object_id)
    ordered = endpoints[::-1] if reverse else endpoints
    for assertion in assertions:
        other = _HIERARCHIES.get(assertion.predicate)
        if other is None or other[0] != family or assertion.value.kind != "entity_ref":
            continue
        pair = (assertion.subject_entity_id, assertion.value.entity_id)
        if (pair[::-1] if other[1] else pair) == ordered[::-1]:
            return True
    return False


def automatic_relationship_operation(
    edge: CandidateEdge,
    endpoints: dict[str, tuple[str, str]],
    metadata: wk.AssertionMetadata | wk.AudienceAssertionMetadata,
    *,
    target: QualificationTarget,
) -> wk.CreateRelationship:
    """Resolve independently published endpoints and enforce native direction and kinds."""
    if edge.relationship_type == "belongs_to":
        raise ValueError("ownership_or_membership")
    source = endpoints.get(edge.from_node_id)
    destination = endpoints.get(edge.to_node_id)
    if source is None or destination is None or source[0] == destination[0]:
        raise ValueError("relationship_endpoint_unavailable")
    mapping = resolve_buddy_predicate_mapping_v4(edge.relationship_type, target=target)
    if mapping is None or mapping[0] is None:
        raise ValueError("unmapped_predicate")
    predicate, reverse = mapping
    if not any(rule.term == predicate for rule in target.world_object_loader().predicates):
        raise ValueError("vocabulary_missing_predicate")
    try:
        rule = qualify(edge.relationship_type, classification(source[1]), classification(destination[1]))
    except ReviewRequired as exc:
        raise ValueError("endpoint_kind_not_admitted") from exc
    if (rule.term, rule.reverse) != mapping:
        raise ValueError("unmapped_predicate")
    subject, obj = (destination, source) if reverse else (source, destination)
    return wk.CreateRelationship(
        edge.edge_id, wk.DurableObjectRef(subject[0]), predicate, wk.DurableObjectRef(obj[0]), metadata,
    )


def recap_precedence_operation(edge, endpoints, metadata, assertions):
    """Add only a cited, direct ordering between admitted played occurrences."""
    source = endpoints.get(edge.from_node_id)
    destination = endpoints.get(edge.to_node_id)
    if source is None or destination is None or source[0] == destination[0]:
        raise ValueError("relationship_endpoint_unavailable")
    if not source_precedence_endpoints_admitted(source[1], destination[1]):
        raise ValueError("precedence_requires_event_occurrences")
    predicate = f"dungeonbuddy.custom:{SOURCE_PRECEDENCE_PREDICATE}"
    successors = {}
    for assertion in assertions:
        if assertion.predicate == predicate and assertion.value.kind == "entity_ref":
            successors.setdefault(assertion.subject_entity_id, set()).add(assertion.value.entity_id)
    pending, seen = [destination[0]], set()
    while pending:
        endpoint = pending.pop()
        if endpoint == source[0]:
            raise ValueError("precedence_would_create_cycle")
        if endpoint not in seen:
            seen.add(endpoint)
            pending.extend(successors.get(endpoint, ()))
    return wk.CreateRelationship(
        edge.edge_id, wk.DurableObjectRef(source[0]), predicate, wk.DurableObjectRef(destination[0]), metadata,
    )


def relationship_predicate_is_declared(profile, predicate: str) -> bool:
    declaration = next((entry for entry in profile.predicates if entry.term == predicate), None)
    if declaration is not None:
        return "entity_ref" in declaration.allowed_value_kinds
    namespace = predicate.split(":", 1)[0]
    return any(
        rule.namespace == namespace and "entity_ref" in rule.allowed_value_kinds
        for rule in getattr(profile, "open_predicate_namespaces", ())
    )
