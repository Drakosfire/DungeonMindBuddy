"""GM-only name inventory. Never open individual page bodies or run discovery."""
import asyncio
from threading import Event
from typing import Literal

from pydantic import BaseModel, ConfigDict
from dungeonmind.domain.errors import PersistenceUnavailableError
from types import SimpleNamespace
from unicodedata import normalize

from fastapi import HTTPException
import psycopg

from application_state.agent_conversation.native_retrieval import WorldInventory
from application_state.agent_conversation.inventory_answer import InventoryMatches, InventoryQuery, InventoryResult
from .action_arguments import resolve_arguments
from application_state.errors import ApplicationStateError
from apps.live_control_server.routes.statblock_storage import statblock_data_root
from . import statblock_saved_revision
from .core_page_catalog import current_titles


def available(adapter):
    return authorized_scope(adapter.request, getattr(adapter, "native_principal", None),
                            getattr(adapter, "authorize_saved_context", None))


def authorized_scope(request, principal, authorize, *, plan_world=None):
    scope = getattr(request, "owner_scope", None)
    return (getattr(principal, "role", None) == "gm"
            and getattr(principal, "auth_method", None) in ("hosted_owner", "local_operator")
            and getattr(scope, "kind", None) == "world"
            and scope.world_id == getattr(request.graph_request, 'world_id', plan_world)
            and getattr(principal, "managed_world_id", scope.world_id) == scope.world_id
            and callable(authorize))


def _authorize(adapter):
    world = adapter.request.owner_scope.world_id
    if not available(adapter) or adapter.authorize_saved_context(world) is not None:
        raise HTTPException(status_code=403)
    return world


def snapshot(adapter, records="both", cancelled=None):
    world = _authorize(adapter)
    pages = sheets = None
    if records != "statblocks":
        pages = _pages(adapter, world, cancelled)
    if records != "pages":
        sheets = _sheets(adapter, world)
    return WorldInventory(world_id=world, pages=pages, statblocks=sheets)


def _pages(adapter, world, cancelled):
    def check(selected):
        if cancelled is not None and cancelled.is_set():
            raise PermissionError("Catalog turn cancelled")
        if selected != world or _authorize(adapter) != selected:
            raise PermissionError("Catalog World changed")

    try:
        titles = current_titles(adapter.root, world, adapter.native_principal, check)
        _authorize(adapter)
        return titles
    except (ApplicationStateError, PersistenceUnavailableError, ValueError, psycopg.Error, OSError):
        _authorize(adapter)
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


class FindArguments(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    target: Literal["unresolved", "one", "explicit_set"]
    query: InventoryQuery

    def resolved_query(self):
        if self.target == "unresolved":
            return InventoryQuery(records=self.query.records, terms=())
        return self.query


async def lookup(adapter, dialogue, action, calls):
    from .conversation_document import _context

    def renew():
        adapter.fence.renewer.renew_now()
        _authorize(adapter)

    def validate(raw):
        if action == "find":
            return FindArguments.model_validate(raw).resolved_query(), {}
        return InventoryQuery.model_validate(raw), {}

    _authorize(adapter)
    state = _context(dialogue, adapter.request.message)
    query = await resolve_arguments(
        SimpleNamespace(renew=renew, calls=calls, trace=adapter.fence.trace,
                        observe=adapter.context_capture.observe if adapter.context_capture else None),
        dict(state, action=action), name="search_corpus_catalog", effort="low",
        document_writer=adapter.budget["providerRoles"]["writer"],
        instructions="Bind the selected Find or List operation on saved page titles and statblock names only. Resolve references and corrections from dialogue. "
                     "Choose pages, statblocks or both as requested. Terms are alternative literal substrings "
                     "of titles or names, including relevant spelling variants from the conversation. "
                     "Never invent aliases. Use [] for unfiltered List or unresolved Find. Buddy returns counts and names. "
                     "Do not answer the question."
                     + (" For Find, bind target before writing query terms. A singular reference that could "
                        "mean different objects is unresolved, even if earlier messages name each alternative. "
                        "Do not combine guesses. Return an empty terms list for unresolved targets. "
                        "Use explicit_set only when asked to search multiple distinct targets together. "
                        "Use one for a single identified target, including alternate spellings of that same "
                        "name. A correction replaces the earlier target." if action == "find" else ""),
        schema=(FindArguments if action == "find" else InventoryQuery).model_json_schema(), validate=validate)
    return await typed_lookup(adapter, action, query)


async def typed_lookup(adapter, action, query):
    _authorize(adapter)
    if action == "find" and not query.terms:
        return InventoryResult(world_id=_authorize(adapter), query=query, results={})
    cancelled = Event()
    try:
        catalog = await asyncio.to_thread(snapshot, adapter, query.records, cancelled)
    finally:
        cancelled.set()
    _authorize(adapter)
    return execute(action, query, catalog)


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
