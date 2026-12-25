"""Check a new Graph Add or link against a registered record World.

Call only after ruling out an existing journal operation. A replay may have
advanced the head itself. This check neither reserves nor publishes.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dungeonmind.application.vnext.admission import AlwaysAdmitPolicy
from dungeonmind.application.vnext.errors import KnowledgeStaleParentRevisionError
from graph_memory.vnext.domain_runtime import (
    DUNGEONBUDDY_POLICY_ID,
    DungeonBuddyVNextProjectionInput,
    build_dungeonbuddy_projection_request,
    resolve_dungeonbuddy_descriptors,
)

from apps.live_control_server.integrations.dungeonmind.native_document_support import (
    project_current_document_sources,
)

from . import native_graph_explorer as graph

if TYPE_CHECKING:
    from dungeonmind.contracts.vnext import (
        DomainContractDescriptor,
        SemanticProfileDescriptorV2,
        SemanticProfileDescriptorV3,
    )
    from dungeonmind.infrastructure.postgres.record_head import RecordHead


@dataclass(frozen=True)
class RecordWriteContext:
    head: RecordHead
    domain: DomainContractDescriptor
    profile: SemanticProfileDescriptorV2 | SemanticProfileDescriptorV3


@dataclass(frozen=True)
class RecordCreateContext(RecordWriteContext):
    """A new standalone object with no existing endpoints."""


@dataclass(frozen=True)
class RecordLinkContext(RecordWriteContext):
    already_connected: bool


def _read_head(database, **kwargs):
    try:
        from dungeonmind.infrastructure.postgres.record_head import read_record_head
    except ModuleNotFoundError as exc:
        if exc.name != "dungeonmind.infrastructure.postgres.record_head":
            raise
        raise ValueError("record head support required") from exc
    return read_record_head(database, **kwargs)


def _inspect_head(request, principal, bound, database):
    graph._require_access(principal, request.managed_world_id)
    payload = graph._normalize_request(request)
    if (
        bound["managed_world_id"] != request.managed_world_id
        or bound["native_world_id"] != request.native_world_id
        or type(bound["binding_version"]) is not int
        or bound["binding_version"] != request.binding_version
        or graph._resolve_binding(request.managed_world_id) != bound
    ):
        raise graph.NativeGraphExplorerError(
            "binding_changed", "The selected World binding changed.", 409
        )

    def authorize(connection, space, revision):
        if space != request.native_world_id or revision != request.expected_revision_id:
            return False
        graph._assert_binding(bound, principal)
        return True

    try:
        head = _read_head(
            database,
            space_id=request.native_world_id,
            expected_revision_id=request.expected_revision_id,
            authorize=authorize,
        )
    except KnowledgeStaleParentRevisionError as exc:
        raise graph.NativeGraphExplorerError(
            "stale_revision",
            "The selected World graph changed. Refresh it and prepare a new review.",
            409,
        ) from exc
    finally:
        graph._assert_binding(bound, principal, authorize_after_read=True)
    if (
        head.space_id != request.native_world_id
        or head.revision_id != request.expected_revision_id
        or head.graph_schema
        not in ("dm_vnext_graph_v1", graph.NATIVE_AUDIENCE_GRAPH_SCHEMA)
    ):
        raise ValueError("Graph metadata differs from the requested record head")
    domain, profile = resolve_dungeonbuddy_descriptors(
        domain_ref=head.domain_contract_ref, profile_ref=head.semantic_profile_ref
    )
    return payload, head, domain, profile


def inspect_record_create(
    request: graph.NativeGraphExplorerCreateRequest,
    *,
    principal: graph.NativeGraphPrincipal,
    bound: dict,
    database,
) -> RecordCreateContext:
    """Check the exact requested head and profile before a new reservation."""
    graph._require_gm(principal)
    if not isinstance(request, graph.NativeGraphExplorerCreateRequest):
        raise ValueError("standalone Graph Add required")
    bound = dict(bound)
    payload, head, domain, profile = _inspect_head(request, principal, bound, database)
    graph._validate_write_capability(
        payload, {"graph": {"capabilities": graph._profile_capabilities(profile)}}
    )
    return RecordCreateContext(head, domain, profile)


def _read_endpoints(database, **kwargs):
    try:
        from dungeonmind.infrastructure.postgres.record_neighborhood import (
            read_visible_record_endpoints,
        )
    except ModuleNotFoundError as exc:
        if exc.name != "dungeonmind.infrastructure.postgres.record_neighborhood":
            raise
        raise ValueError("record endpoint support required") from exc
    return read_visible_record_endpoints(database, **kwargs)


def inspect_record_link(
    request: graph.NativeGraphExplorerConnectRequest,
    *,
    principal: graph.NativeGraphPrincipal,
    bound: dict,
    database,
) -> RecordLinkContext:
    """Admit only the two endpoints and check the exact direction and label."""
    graph._require_gm(principal)
    if not isinstance(request, graph.NativeGraphExplorerConnectRequest):
        raise ValueError("standalone Graph link required")
    bound = dict(bound)
    payload, head, domain, profile = _inspect_head(request, principal, bound, database)
    ids = frozenset((request.source_id, request.target_id))
    projection = build_dungeonbuddy_projection_request(
        DungeonBuddyVNextProjectionInput(
            world_id=head.space_id,
            revision_id=head.revision_id,
            scope_mode="world",
            role=principal.role,
        ),
        graph_schema=head.graph_schema,
    )
    if domain.admission_policy_id != DUNGEONBUDDY_POLICY_ID:
        raise ValueError("unsupported Graph admission policy")

    def authorize(connection, selected, scope):
        if selected != ids or scope != projection:
            return False
        graph._assert_binding(bound, principal)
        return True

    try:
        selection = _read_endpoints(
            database,
            entity_ids=ids,
            request=projection,
            domain_contract=domain,
            semantic_profile=profile,
            domain_policy=AlwaysAdmitPolicy(policy_id=DUNGEONBUDDY_POLICY_ID),
            source_projection=project_current_document_sources,
            authorize=authorize,
        )
    except KnowledgeStaleParentRevisionError as exc:
        raise graph.NativeGraphExplorerError(
            "stale_revision",
            "The selected World graph changed. Refresh it and prepare a new review.",
            409,
        ) from exc
    finally:
        graph._assert_binding(bound, principal, authorize_after_read=True)
    if selection.head != head or not selection.entity_ids.issubset(ids):
        raise ValueError("Graph endpoint selection changed")
    value = {
        "graph": {
            "capabilities": graph._profile_capabilities(profile),
            "nodes": [{"id": key} for key in selection.entity_ids],
            "edges": [
                {
                    "id": link.assertion_id,
                    "source_id": link.source_id,
                    "target_id": link.target_id,
                    "predicate": graph._edge_label(link.predicate),
                }
                for link in selection.links
            ],
        }
    }
    graph._validate_write_capability(payload, value)
    return RecordLinkContext(
        head, domain, profile, graph._existing_edge(payload, value)
    )
