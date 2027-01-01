"""Owner-only qualified graph paths, separate from the cached display."""

from application_state.ingest.relation_reviews import current_snapshot
from application_state.unit_of_work import checked_unit_of_work
from graph_memory.extraction.corpus_reader.paths import paths
from . import native_graph_explorer as explorer
from . import native_graph_inspection as inspection
from .hosted_native_graph_access import HostedGuestGraphPrincipal
from ..models.native_graph_inspection import InspectionScope, InspectionPin
from . import native_graph_record_admission as admission
from dungeonmind.application.vnext.admission import AlwaysAdmitPolicy
from dungeonmind.application.vnext.errors import KnowledgeStaleParentRevisionError
from dungeonmind.infrastructure.postgres.record_facts import RecordFactQuery, read_visible_record_facts


_QUERY = RecordFactQuery(
    predicates=frozenset({"dnd5e:summary", "dnd5e:name", "dnd5e:associated_with"}),
    term_predicate="dnd5e:classification", terms=frozenset(),
    subjects=frozenset(), details=frozenset(),
    scope_axis="dungeonbuddy.scope:campaign", scope_output="multiple_scope_details",
)


def _catalogue(bound, principal, request, stale):
    context = admission.record_name_scope(bound, principal)
    if context is None:
        admitted, pin, _, assertions, _ = inspection.presentation_records(
            InspectionScope(managed_world_id=request.managed_world_id),
            principal, admitted_binding=bound,
        )
        if admitted != bound or pin.revision_id != request.revision_id:
            raise stale
        return pin, assertions, None
    if context.head.revision_id != request.revision_id:
        raise stale

    def authorize(_conn, query, projection):
        explorer._assert_binding(bound, principal, authorize_after_read=True)
        return query == _QUERY and projection == context.projection

    try:
        selected = read_visible_record_facts(
            context.database, query=_QUERY, request=context.projection,
            domain_contract=context.domain, semantic_profile=context.profile,
            domain_policy=AlwaysAdmitPolicy(policy_id=admission.DUNGEONBUDDY_POLICY_ID),
            source_projection=admission.project_current_document_sources,
            authorize=authorize,
        )
    except KnowledgeStaleParentRevisionError as exc:
        raise stale from exc
    if selected.head != context.head:
        raise stale
    return InspectionPin(**request.model_dump()), selected.assertions, selected.head


def _roles(binding):
    with checked_unit_of_work() as conn:
        return current_snapshot(
            conn,
            world=binding["managed_world_id"],
            native_world=binding["native_world_id"],
            version=binding["binding_version"],
        )


def read_paths(request, principal):
    explorer._require_gm(principal)
    if isinstance(principal, HostedGuestGraphPrincipal):
        raise explorer.NativeGraphExplorerError(
            "graph_owner_required", "Graph paths require World owner access.", 403
        )
    bound, _ = explorer._authorized_binding(request.managed_world_id, principal)
    stale = explorer.NativeGraphExplorerError(
        "graph_changed", "Refresh the graph to see current paths.", 409
    )
    if (request.native_world_id, request.binding_version) != (
        bound["native_world_id"],
        bound["binding_version"],
    ):
        raise stale
    # Always open the current revision. A browser pin is a precondition,
    # never permission to read an older version.
    pin, assertions, record_head = _catalogue(bound, principal, request, stale)
    graph, relations = _roles(bound)
    view = paths(graph, assertions, world=bound["managed_world_id"], relations=relations)
    if record_head is not None:
        latest = admission.record_name_scope(bound, principal)
        if latest is None or latest.head != record_head:
            raise stale
    else:
        head = explorer.native.read_repository().get_head(bound["native_world_id"])
        if head is None or head.head_revision_id != pin.revision_id:
            raise stale
    explorer._assert_binding(bound, principal, authorize_after_read=True)
    return {
        "schema": "dmb_native_graph_paths_v1",
        "scope": pin.model_dump(mode="json"),
        **view,
    }
