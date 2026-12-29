"""Current GM catalog, limited to saved Pages with exact Core membership."""
from application_state.ingest.document_coverage import saved_coordinates, has_committed_pages
from ..integrations.dungeonmind.native_corpus_source import NativeSourceHeadUnavailable
from ..integrations.dungeonmind.build_recap_origin import verified_links
from ..integrations.dungeonmind.native_source_coverage import membership
from ..models.native_graph_inspection import InspectionScope
from .document_coverage import current_page_refs
from .native_source_inspection import _pinned, _response
from .page_search_backfill import reconcile_page_search


def current_titles(root, world, principal, authorize_world):
    progress = reconcile_page_search(root, world_id=world, authorize_world=authorize_world)
    if progress.pending:
        return None

    try:
        context, pin = _pinned(InspectionScope(managed_world_id=world), principal)
    except NativeSourceHeadUnavailable:
        # A brand-new World may not yet have a Core revision.
        return None if has_committed_pages(world) else ()
    catalog = membership(context.access)
    pages, links = saved_coordinates(world, pin.native_world_id, catalog=True)
    refs = current_page_refs(pages, verified_links(world, pin.native_world_id, links), catalog)
    if refs is None:
        return None
    _response(context, pin)
    return tuple(page["catalog_title"] for page in pages if page["document_id"] in refs)
