"""GM-only name inventory. Never open individual page bodies or run discovery."""
from types import SimpleNamespace
from unicodedata import normalize

from fastapi import HTTPException
import psycopg

from application_state.agent_conversation.native_retrieval import WorldInventory
from application_state.agent_conversation.inventory_answer import InventoryMatches, InventoryQuery, InventoryResult
from .action_arguments import resolve_arguments
from application_state.errors import ApplicationStateError
from apps.live_control_server.routes.statblock_storage import statblock_data_root
from . import build_related_pages, statblock_saved_revision
from .workspace_document_registry import WorkspaceDocumentRegistryError


def available(adapter):
    principal = getattr(adapter, "native_principal", None)
    scope = getattr(adapter.request, "owner_scope", None)
    return (getattr(principal, "role", None) == "gm"
            and getattr(principal, "auth_method", None) in ("hosted_owner", "local_operator")
            and getattr(scope, "kind", None) == "world"
            and scope.world_id == adapter.request.graph_request.world_id
            and getattr(principal, "managed_world_id", scope.world_id) == scope.world_id
            and callable(getattr(adapter, "authorize_saved_context", None)))


def _authorize(adapter):
    world = adapter.request.owner_scope.world_id
    if not available(adapter) or adapter.authorize_saved_context(world) is not None:
        raise HTTPException(status_code=403)
    return world


def snapshot(adapter, records="both"):
    world = _authorize(adapter)
    pages = sheets = None
    if records != "statblocks":
        pages = _pages(adapter, world)
    if records != "pages":
        sheets = _sheets(adapter, world)
    return WorldInventory(world_id=world, pages=pages, statblocks=sheets)


def _pages(adapter, world):
    try:
        return tuple(p["title"] for p in build_related_pages.discover(adapter.request)
                     if p["world_id"] == world)
    except (WorkspaceDocumentRegistryError, psycopg.Error, OSError):
        return None


def _sheets(adapter, world):
    try:
        return tuple(name for name, _, _ in statblock_saved_revision.iter_saved_mechanics(
            statblock_data_root(adapter.root), world_id=world, optional_lookup=True) if name.strip())
    except (ApplicationStateError, ValueError, OSError, psycopg.Error, HTTPException):
        return None


def _fold(value):
    return " ".join(normalize("NFKC", value).casefold().split())


def execute(action, query, catalog):
    if action == "find" and not query.terms:
        return InventoryResult(world_id=catalog.world_id, query=query, results={})
    terms = tuple(map(_fold, query.terms))
    results = {}
    for kind in ("pages", "statblocks"):
        if query.records not in ("both", kind):
            continue
        records = getattr(catalog, kind)
        if records is None:
            results[kind] = None
            continue
        hits = [name for name in records if not terms or any(term in _fold(name) for term in terms)]
        results[kind] = InventoryMatches(searched=len(records), matched=len(hits),
            names=tuple(sorted(hits, key=_fold)))
    return InventoryResult(world_id=catalog.world_id, query=query, results=results)


def _binding_instructions(action):
    scope = {
        "find": (
            "Find the requested name. If a name is missing or a reference has competing possible meanings, "
            "return [] so Buddy asks which name. Search multiple targets only when requested."
        ),
        "list": (
            "List matching names. Keep any requested category, series or title qualifier as a literal "
            "filter, using its distinctive text rather than generic record words. "
            "Return [] only for the entire selected catalog."
        ),
    }[action]
    return (
        "Bind only the selected operation. Choose pages for saved page titles, statblocks for "
        "statblock names, or both for a search across kinds. "
        "Terms match literal substrings, case insensitive. Any one term matches, so keep phrases intact. "
        "Resolve references from dialogue. The latest correction replaces earlier wording. "
        "Include spelling variants still in scope, never invented aliases. "
        f"{scope} Buddy returns counts and names. Do not answer the question."
    )


async def lookup(adapter, dialogue, action, calls):
    from .conversation_document import _context

    def renew():
        adapter.fence.renewer.renew_now()
        _authorize(adapter)

    def validate(raw):
        return InventoryQuery.model_validate(raw), {}

    _authorize(adapter)
    state = _context(dialogue, adapter.request.message)
    query = await resolve_arguments(
        SimpleNamespace(renew=renew, calls=calls, trace=adapter.fence.trace,
                        observe=adapter.context_capture.observe if adapter.context_capture else None),
        dict(state, action=action), name="search_corpus_catalog", effort="low",
        document_writer=adapter.budget["providerRoles"]["writer"],
        instructions=_binding_instructions(action),
        schema=InventoryQuery.model_json_schema(), validate=validate)
    if action == "find" and not query.terms:
        return InventoryResult(world_id=_authorize(adapter), query=query, results={})
    return execute(action, query, snapshot(adapter, query.records))


def complete(adapter, result):
    from .agent_turn_service import _require_fresh_execution_append
    from .build_construction_stream import reply_sink

    adapter.turn = _require_fresh_execution_append(adapter.fence.commit(
        "complete_inventory", result=result, authorize_current_access=lambda world: _authorize(adapter) == world))
    sink = reply_sink.get()
    if sink is not None:
        sink(None)
        sink(adapter.turn.assistant_text)
    return adapter.turn
