"""Owner-only qualified graph paths, separate from the cached display."""

from application_state.ingest.role_publication import current_graph
from application_state.unit_of_work import checked_unit_of_work
from graph_memory.extraction.corpus_reader.paths import paths
from . import native_graph_explorer as explorer
from . import native_graph_inspection as inspection
from .hosted_native_graph_access import HostedGuestGraphPrincipal
from ..models.native_graph_inspection import InspectionScope


def _roles(binding):
    with checked_unit_of_work() as conn:
        return current_graph(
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
    admitted, pin, _, assertions, _ = inspection.presentation_records(
        InspectionScope(managed_world_id=request.managed_world_id),
        principal,
        admitted_binding=bound,
    )
    if admitted != bound or pin.revision_id != request.revision_id:
        raise stale
    graph = _roles(bound)
    view = paths(graph, assertions, world=bound["managed_world_id"])
    head = explorer.native.read_repository().get_head(bound["native_world_id"])
    explorer._assert_binding(bound, principal, authorize_after_read=True)
    if head is None or head.head_revision_id != pin.revision_id:
        raise stale
    return {
        "schema": "dmb_native_graph_paths_v1",
        "scope": pin.model_dump(mode="json"),
        **view,
    }
