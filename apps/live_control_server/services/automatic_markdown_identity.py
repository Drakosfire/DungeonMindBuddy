"""Resolve one candidate against identities visible at the publication pin."""

from dataclasses import dataclass
from typing import Literal

from graph_memory.anchor_quotes import normalize_for_match
from graph_memory.candidate_graph_preview import CandidateNode
from graph_memory.identity_resolution import node_type_class


@dataclass(frozen=True)
class PublicationIdentity:
    entity_id: str
    campaign_id: str | None
    node_type: str
    names: tuple[str, ...]
    summaries: tuple[str, ...] = ()
    observed_sessions: frozenset[int] = frozenset()
    occurrence_supports: tuple[tuple[str, ...], ...] = ()
    endpoint_kind: str | None = None


@dataclass(frozen=True)
class IdentityDisposition:
    state: Literal["create", "reuse", "defer"]
    reason: str
    entity_id: str | None = None


def resolve_automatic_identity(
    node: CandidateNode,
    visible_identities: tuple[PublicationIdentity, ...],
    *,
    campaign_id: str | None,
    explicit_id: str | None,
    corroborated_ids: frozenset[str],
) -> IdentityDisposition:
    """An exact name can locate a candidate. Reuse requires independent corroboration."""
    scoped = [row for row in visible_identities if row.campaign_id in (None, campaign_id)]
    name = normalize_for_match(node.label)
    if not name or not node.node_type.strip():
        return IdentityDisposition("defer", "missing_candidate_identity")
    kind = node_type_class(node.node_type)
    if explicit_id is not None:
        entity = next((row for row in scoped if row.entity_id == explicit_id), None)
        if entity is None or node_type_class(entity.node_type) != kind:
            return IdentityDisposition("defer", "explicit_identity_unavailable")
        return IdentityDisposition("reuse", "explicit_identity", entity.entity_id)

    matches = [row for row in scoped if any(normalize_for_match(label) == name for label in row.names)]
    if not matches:
        return IdentityDisposition("create", "new_identity")

    summary = normalize_for_match(node.description or "")
    confirmed = {
        row.entity_id for row in matches if node_type_class(row.node_type) == kind and (
            row.entity_id in corroborated_ids
            or (summary and any(normalize_for_match(text) == summary for text in row.summaries))
        )
    }
    if len(confirmed) == 1:
        return IdentityDisposition("reuse", "corroborated_identity", next(iter(confirmed)))
    return IdentityDisposition("defer", "ambiguous_identity")
