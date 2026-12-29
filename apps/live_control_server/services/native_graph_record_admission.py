"""Check a new Graph Add or link against a registered record World.

Check the journal before admission. An interrupted source may have advanced
the head itself. This check neither reserves nor publishes.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dungeonmind.application.vnext.admission import AlwaysAdmitPolicy
from dungeonmind.application.vnext.errors import KnowledgeStaleParentRevisionError
from dungeonmind.infrastructure.postgres.record_head import read_record_head_if_active
from dungeonmind.infrastructure.postgres.record_matches import (
    RecordMatchQuery,
    read_visible_record_matches,
)
from dungeonmind.infrastructure.postgres.record_neighborhood import (
    read_visible_record_literal,
)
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
    from dungeonmind.contracts.vnext.projection import (
        ProjectionRequest,
        ProjectionRequestV2,
    )
    from dungeonmind.infrastructure.postgres.database import PostgresDatabase
    from dungeonmind.infrastructure.postgres.record_head import RecordHead


ENDPOINT_WITNESS_PREDICATE = "dnd5e:name"


@dataclass(frozen=True)
class RecordWriteContext:
    head: RecordHead
    domain: DomainContractDescriptor
    profile: SemanticProfileDescriptorV2 | SemanticProfileDescriptorV3


@dataclass(frozen=True)
class RecordCreateContext(RecordWriteContext):
    """A new standalone object with no existing endpoints."""


@dataclass(frozen=True)
class RecordConnectedContext(RecordWriteContext):
    """A new object linked to one existing, visible endpoint."""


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


def _inspect_head(request, principal, bound, database, *, resuming=False):
    current, _ = graph._authorized_binding(request.managed_world_id, principal)
    payload = graph._normalize_request(request)
    if (
        bound["managed_world_id"] != request.managed_world_id
        or bound["native_world_id"] != request.native_world_id
        or type(bound["binding_version"]) is not int
        or bound["binding_version"] != request.binding_version
        or current != bound
    ):
        raise graph.NativeGraphExplorerError(
            "binding_changed", "The selected World binding changed.", 409
        )

    # An interrupted admission may have advanced the head. Its original
    # expected parent stays on the source command and is checked on dispatch.
    expected = None if resuming else request.expected_revision_id

    def authorize(connection, space, revision):
        if space != request.native_world_id or revision != expected:
            return False
        graph._assert_binding(bound, principal)
        return True

    try:
        head = _read_head(
            database,
            space_id=request.native_world_id,
            expected_revision_id=expected,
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
        or (expected is not None and head.revision_id != expected)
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
    resuming: bool = False,
) -> RecordCreateContext:
    """Check the requested head for a new Add, or current metadata for source recovery."""
    graph._require_gm(principal)
    if not isinstance(request, graph.NativeGraphExplorerCreateRequest):
        raise ValueError("standalone Graph Add required")
    bound = dict(bound)
    payload, head, domain, profile = _inspect_head(
        request, principal, bound, database, resuming=resuming
    )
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
    resuming: bool = False,
    context: RecordWriteContext | None = None,
) -> RecordLinkContext:
    """Admit only the two endpoints and check the exact direction and label."""
    graph._require_gm(principal)
    if not isinstance(request, graph.NativeGraphExplorerConnectRequest):
        raise ValueError("standalone Graph link required")
    head, domain, profile, payload, value = _inspect_endpoints(
        request,
        principal,
        bound,
        database,
        resuming=resuming,
        ids=frozenset((request.source_id, request.target_id)),
        context=context,
    )
    return RecordLinkContext(
        head, domain, profile, graph._existing_edge(payload, value)
    )


def inspect_record_connected(
    request: graph.NativeGraphExplorerCreateAndConnectRequest,
    *,
    principal: graph.NativeGraphPrincipal,
    bound: dict,
    database,
    resuming: bool = False,
    context: RecordWriteContext | None = None,
) -> RecordConnectedContext:
    """Check the object kind and the existing endpoints of the requested changes."""
    graph._require_gm(principal)
    ids = {request.existing_id}
    followup = None
    if type(request) is graph.ChainedCreation:
        from .native_graph_record_recovery import checked_followup

        identity = graph.NativeGraphExplorerOperationRequest(
            managed_world_id=request.managed_world_id, operation_id=request.operation_id
        )
        followup = checked_followup(request, identity)
        ids.add(followup.existing_id)
    elif type(request) is not graph.NativeGraphExplorerCreateAndConnectRequest:
        raise ValueError("connected creation required")
    head, domain, profile, _, value = _inspect_endpoints(
        request, principal, bound, database, resuming=resuming, ids=frozenset(ids), context=context
    )
    if followup is not None:
        graph._validate_write_capability(graph._normalize_request(followup), value)
    return RecordConnectedContext(head, domain, profile)


def _inspect_endpoints(request, principal, bound, database, *, resuming, ids, context=None):
    bound = dict(bound)
    if context is None:
        payload, head, domain, profile = _inspect_head(
            request, principal, bound, database, resuming=resuming
        )
        revision = head.revision_id
    else:
        # A review already resolved these descriptors. The scoped read checks
        # the exact current revision and admits facts under its own source epoch.
        payload = graph._normalize_request(request)
        head, domain, profile = context.head, context.domain, context.profile
        revision = request.expected_revision_id
    projection = build_dungeonbuddy_projection_request(
        DungeonBuddyVNextProjectionInput(
            world_id=head.space_id,
            revision_id=revision,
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
            visibility_witness_predicate=ENDPOINT_WITNESS_PREDICATE,
        )
    except KnowledgeStaleParentRevisionError as exc:
        raise graph.NativeGraphExplorerError(
            "stale_revision",
            "The selected World graph changed. Refresh it and prepare a new review.",
            409,
        ) from exc
    finally:
        graph._assert_binding(bound, principal, authorize_after_read=True)
    selected_head = selection.head
    if context is None:
        same_head = selected_head == head
    else:
        same_head = (
            selected_head.space_id == head.space_id
            and selected_head.revision_id == revision
            and selected_head.graph_schema == head.graph_schema
            and selected_head.domain_contract_ref == head.domain_contract_ref
            and selected_head.semantic_profile_ref == head.semantic_profile_ref
        )
    if not same_head or not selection.entity_ids.issubset(ids):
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
    return selected_head, domain, profile, payload, value


@dataclass(frozen=True)
class ResolvedNameCheck:
    native_world_id: str
    binding_version: int
    revision_id: str
    capabilities: dict
    matched: bool


def _active_head(db, bound, principal):
    space = bound["native_world_id"]

    def allow_head(connection, selected, revision):
        if selected != space or revision is not None:
            return False
        graph._assert_binding(bound, principal)
        return True

    head = read_record_head_if_active(
        db, space_id=space, expected_revision_id=None, authorize=allow_head
    )
    if head is not None and head.space_id != space:
        raise ValueError("unexpected Graph head")
    return head


@dataclass(frozen=True)
class RecordNameScope(RecordWriteContext):
    database: PostgresDatabase
    projection: ProjectionRequest | ProjectionRequestV2


def record_name_scope(bound, principal) -> RecordNameScope | None:
    repo = graph.native.read_repository()
    if not isinstance(repo, graph.native.GraphReadRepository):
        return None
    db = repo.record_database
    head = _active_head(db, bound, principal)
    if head is None:
        return None
    domain, profile = resolve_dungeonbuddy_descriptors(
        domain_ref=head.domain_contract_ref, profile_ref=head.semantic_profile_ref
    )
    if domain.admission_policy_id != DUNGEONBUDDY_POLICY_ID:
        raise ValueError("unsupported Graph admission policy")
    scope = build_dungeonbuddy_projection_request(
        DungeonBuddyVNextProjectionInput(
            world_id=head.space_id,
            revision_id=head.revision_id,
            scope_mode="world",
            role=principal.role,
        ),
        graph_schema=head.graph_schema,
    )

    return RecordNameScope(head, domain, profile, db, scope)


def action_matches(context: RecordNameScope, bound, principal, message, namesakes):
    head, scope = context.head, context.projection
    query = RecordMatchQuery(
        message, "dnd5e:name", "dnd5e:classification", "dnd5e:summary"
    )

    def authorize(connection, selected, projection):
        graph._assert_binding(bound, principal)
        return selected == query and projection == scope

    try:
        result = read_visible_record_matches(
            context.database,
            query=query,
            request=scope,
            domain_contract=context.domain,
            semantic_profile=context.profile,
            domain_policy=AlwaysAdmitPolicy(policy_id=DUNGEONBUDDY_POLICY_ID),
            source_projection=project_current_document_sources,
            authorize=authorize,
            detail_subjects=namesakes,
        )
    except KnowledgeStaleParentRevisionError as exc:
        raise graph.NativeGraphExplorerError(
            "stale_revision", "The Graph changed. Refresh and retry.", 409
        ) from exc
    # Withdrawal can advance the source epoch without changing the revision.
    if result.head != head or _active_head(context.database, bound, principal) != head:
        raise graph.NativeGraphExplorerError(
            "stale_revision", "The Graph changed. Refresh and retry.", 409
        )
    return result


def check_resolved_name(
    world_id: str,
    principal: graph.NativeGraphPrincipal,
    name: str,
) -> ResolvedNameCheck | None:
    """Check a typed standalone Add. A snapshot still needs the general lookup."""
    graph._require_gm(principal)
    graph._require_access(principal, world_id)
    bound = graph._resolve_binding(world_id)
    try:
        context = record_name_scope(bound, principal)
        if context is None:
            return None
        head, scope = context.head, context.projection

        def allow_name(connection, predicate, value, projection):
            if predicate != "dnd5e:name" or value != name or projection != scope:
                return False
            graph._assert_binding(bound, principal)
            return True

        result = read_visible_record_literal(
            context.database,
            predicate="dnd5e:name",
            value=name,
            request=scope,
            domain_contract=context.domain,
            semantic_profile=context.profile,
            domain_policy=AlwaysAdmitPolicy(policy_id=DUNGEONBUDDY_POLICY_ID),
            source_projection=project_current_document_sources,
            authorize=allow_name,
        )
        if result.head != head or type(result.matched) is not bool:
            raise ValueError("Graph name selection changed")
        return ResolvedNameCheck(
            head.space_id,
            bound["binding_version"],
            head.revision_id,
            graph._profile_capabilities(context.profile),
            result.matched,
        )
    except graph.NativeGraphExplorerError:
        raise
    except KnowledgeStaleParentRevisionError as exc:
        raise graph.NativeGraphExplorerError(
            "stale_revision",
            "The selected World graph changed. Refresh and retry.",
            409,
        ) from exc
    except Exception as exc:
        raise graph.NativeGraphExplorerError(
            "native_graph_unavailable", "Graph name lookup unavailable.", 503
        ) from exc
    finally:
        graph._assert_binding(bound, principal, authorize_after_read=True)
