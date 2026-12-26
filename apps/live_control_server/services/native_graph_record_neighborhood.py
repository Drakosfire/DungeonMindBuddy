"""Resolve a bounded neighborhood for both authorized inspection routes."""

from dataclasses import dataclass

from dungeonmind.application.vnext.neighborhood import NeighborhoodResult
from dungeonmind.infrastructure.postgres.record_traversal import (
    open_record_neighborhood_if_active,
)

from graph_memory.retrieval.models import (
    WorldGraphRetrievalAttribute,
    WorldGraphRetrievalNode,
    WorldGraphRetrievalRelationship,
)

from apps.live_control_server.integrations.dungeonmind import (
    native_registry_source as native,
)
from apps.live_control_server.integrations.dungeonmind.vnext_neighborhood import (
    BoundedNeighborhood,
    bound_neighborhood,
    map_entity_result,
    map_nodes,
    map_relationships,
    map_relationships_from_sources,
    read_neighborhood,
)

from .native_graph_inspection import InspectionUnavailable, _pinned
from .native_graph_record_assertion import _check_entity, _options


@dataclass(frozen=True)
class NeighborhoodRows:
    result: NeighborhoodResult
    bounded: BoundedNeighborhood
    nodes: list[WorldGraphRetrievalNode]
    edges: list[WorldGraphRetrievalRelationship]
    attributes: list[WorldGraphRetrievalAttribute]


def resolve_neighborhood(
    bound, pin, principal, seeds, depth, bounds, *, include_attributes, reuse_revision
):
    attributes = [] if include_attributes else None
    keys = tuple(seeds)
    repo = native.read_repository()
    if type(repo) is native.GraphReadRepository:
        options = _options(bound, pin, principal, keys)
        check = options.pop("authorize")

        def authorize(conn, space, revision, selected, hops):
            return hops == depth and check(conn, space, revision, selected)

        def select_display(result):
            return bound_neighborhood(result, seeds, bounds).node_ids

        with open_record_neighborhood_if_active(
            repo.record_database,
            seed_ids=keys,
            depth=depth,
            authorize=authorize,
            select_display=select_display,
            **options,
        ) as selected:
            if selected is not None:
                result = selected.result
                identity = result.identity
                bounded = bound_neighborhood(result, seeds, bounds)
                if (
                    (identity.space_id, identity.revision_id)
                    != (pin.native_world_id, pin.revision_id)
                    or result.requested_depth != depth
                    or result.requested_seed_entity_ids != tuple(sorted(set(keys)))
                    or result.completeness.status != "complete"
                    or len(selected.display) != len(bounded.node_ids)
                ):
                    raise InspectionUnavailable(
                        "native_inspection_neighborhood_unavailable"
                    )
                nodes = []
                for key, entity in zip(bounded.node_ids, selected.display, strict=True):
                    _check_entity(pin, key, entity)
                    if not entity.found:
                        raise InspectionUnavailable(
                            "native_inspection_entity_unavailable"
                        )
                    nodes.append(
                        map_entity_result(
                            entity, key, attributes=attributes, allow_multiple=True
                        )
                    )
                edges = map_relationships_from_sources(
                    selected.source_reader, result, bounded
                )
                return NeighborhoodRows(result, bounded, nodes, edges, attributes or [])

    current, read, _, _, _ = _pinned(pin, principal, reuse_revision=reuse_revision)
    if current != bound:
        raise InspectionUnavailable("native_inspection_binding_changed")
    result, bounded = read_neighborhood(read, seeds, depth, bounds)
    nodes = map_nodes(read, bounded, attributes=attributes, allow_multiple=True)
    edges = map_relationships(read, result, bounded)
    return NeighborhoodRows(result, bounded, nodes, edges, attributes or [])
