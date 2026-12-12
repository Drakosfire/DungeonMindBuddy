"""Resolve an exact map reading conservatively against admitted place identities."""

from dataclasses import dataclass

from apps.live_control_server.services.automatic_markdown_identity import PublicationIdentity
from graph_memory.anchor_quotes import normalize_for_match
from graph_memory.identity_resolution import node_type_class


@dataclass(frozen=True, slots=True)
class MapPlaceMatch:
    entity_id: str
    label: str


def match_map_label(
    label: str,
    identities: tuple[PublicationIdentity, ...],
    *,
    selected_place_id: str,
) -> MapPlaceMatch | None:
    """An explicit depiction anchors identity when the exact visible label agrees."""
    normalized = normalize_for_match(label)
    if not normalized:
        return None
    matched = {
        row.entity_id for row in identities
        if node_type_class(row.node_type) == "place"
        and any(normalize_for_match(name) == normalized for name in row.names)
    }
    world_place = any(
        row.entity_id == selected_place_id and row.campaign_id is None
        and node_type_class(row.node_type) == "place"
        and any(normalize_for_match(name) == normalized for name in row.names)
        for row in identities
    )
    if world_place and matched == {selected_place_id}:
        return MapPlaceMatch(selected_place_id, label)
    return None
