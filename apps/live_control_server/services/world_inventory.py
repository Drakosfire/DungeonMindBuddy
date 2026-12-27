"""GM-only name inventory. Never open individual page bodies or run discovery."""
from fastapi import HTTPException
import psycopg

from application_state.agent_conversation.native_retrieval import WorldInventory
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


def snapshot(adapter):
    world = adapter.request.owner_scope.world_id
    if not available(adapter) or adapter.authorize_saved_context(world) is not None:
        raise HTTPException(status_code=403)
    try:
        pages = tuple(p["title"] for p in build_related_pages.discover(adapter.request)
                      if p["world_id"] == world)
    except (WorkspaceDocumentRegistryError, psycopg.Error, OSError):
        pages = None
    try:
        sheets = tuple(name for name, _, _ in statblock_saved_revision.iter_saved_mechanics(
            statblock_data_root(adapter.root), world_id=world, optional_lookup=True) if name.strip())
    except (ApplicationStateError, ValueError, OSError, psycopg.Error, HTTPException):
        sheets = None
    return WorldInventory(world_id=world, pages=pages, statblocks=sheets)
