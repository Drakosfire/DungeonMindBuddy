"""Display-only sample assembled from already admitted, revision-pinned reads."""
from dungeonmind.application.vnext.records import ParsedEntityRefValue

from apps.live_control_server.integrations.dungeonmind.vnext_complete_object import world_object_display_values

MAX_SAMPLE_NODES = 24
MAX_SAMPLE_LINKS = 32


def sample_admitted_neighborhood(*, world_id, revision_id, entities, roots, hops):
    """Keep only real links touching a crawl root with two admitted endpoints."""
    if not roots:
        return None

    admitted = {
        node_id: entity for node_id, entity in entities.items()
        if entity.found and entity.completeness.status == 'complete'
        and entity.identity.entity_id == node_id
        and entity.identity.revision_id == revision_id
        and entity.identity.space_id == world_id
    }
    roots = set(roots) & admitted.keys()
    walked = {hop.relationship_id for hop in hops}
    candidates = {}
    display_claims = {}
    for node_id, entity in admitted.items():
        claims = []
        for assertion in entity.assertions:
            source = assertion.subject_entity_id
            if source == node_id and assertion.predicate in ('dnd5e:name', 'dnd5e:classification'):
                claims.append(assertion)
            if not isinstance(assertion.value, ParsedEntityRefValue):
                continue
            target = assertion.value.entity_id
            if (assertion.assertion_id not in walked and source != target
                    and source in admitted and target in admitted and (source in roots or target in roots)):
                candidates[assertion.assertion_id] = (source, target)
        display_claims[node_id] = tuple(claims)
    nodes = {}
    links = []
    for assertion_id, (source, target) in sorted(candidates.items()):
        if len(nodes.keys() | {source, target}) > MAX_SAMPLE_NODES:
            continue
        for identity in (source, target):
            if identity not in nodes:
                label, kind, _ = world_object_display_values(display_claims[identity], identity, allow_multiple=True)
                nodes[identity] = {'node_id': identity, 'label': label[:128], 'kind': kind[:64]}
        links.append({'relationship_id': assertion_id, 'source_node_id': source, 'target_node_id': target})
        if len(links) == MAX_SAMPLE_LINKS:
            break
    if not links:
        return None
    return {'revision_id': revision_id, 'nodes': list(nodes.values()), 'links': links}
