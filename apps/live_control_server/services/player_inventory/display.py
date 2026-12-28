"""Reuse only the admitted World facts behind a sheet, never a character view."""

from threading import Lock
from weakref import WeakValueDictionary

from fastapi import HTTPException

from .. import native_graph_display as display
from .. import native_graph_explorer as graph
from . import service

# Coalesce reconnects while a slow listing is still running. No database
# connection or application transaction is held while waiting for the owner.
_guard = Lock()
_loads = WeakValueDictionary()
_last = None


def _base(scope, version, principal):
    bound, support = graph._authorized_binding(
        scope.world_id, principal, include_graph_support=True
    )
    if (bound["native_world_id"], bound["binding_version"]) != (
        scope.native_world_id,
        version,
    ):
        raise HTTPException(409, "World changed. Reopen the sheet.")
    if support is None:
        return None
    repo = graph.native.read_repository()
    if not graph.native.allows_direct_record_metadata(repo):
        return None
    space = scope.native_world_id
    head = graph.read_record_head_if_active(
        repo.record_database,
        space_id=space,
        expected_revision_id=None,
        authorize=lambda _conn, selected, revision: (
            selected == space and revision is None
        ),
    )
    if head is None or head.graph_schema not in (
        graph.NATIVE_VNEXT_GRAPH_SCHEMA,
        graph.NATIVE_AUDIENCE_GRAPH_SCHEMA,
    ):
        return None
    graph.native.resolve_dungeonbuddy_descriptors(
        domain_ref=head.domain_contract_ref,
        profile_ref=head.semantic_profile_ref,
    )
    return display.current_base(principal, bound, head, support), head.graph_schema


def sheet_facts(scope, version, principal):
    """Use Graph's record-head and support generations on owner display reads only."""
    global _last
    from ..hosted_native_graph_access import HostedOwnerGraphPrincipal

    if not isinstance(principal, HostedOwnerGraphPrincipal):
        return service.admitted(scope, version, principal)
    try:
        graph._require_gm(principal)
        with _guard:
            lock = _loads.setdefault((principal, *scope.params(), version), Lock())
        with lock:
            # Read after any wait. A dropped request may already have finished
            # under an older revision or access policy.
            base = _base(scope, version, principal)
            if base is None:
                return service.admitted(scope, version, principal)
            with _guard:
                previous = _last
            if previous is not None and previous[0] == base:
                result = previous[1]
            else:
                revision, rows, campaigns = service.admitted(scope, version, principal)
                result = revision, tuple(rows), tuple(campaigns)
            if (
                result[0] != base[0].revision
                or _base(scope, version, principal) != base
            ):
                raise HTTPException(409, "World changed. Refresh inventory.")
            with _guard:
                _last = base, result
            return result
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            503, "World evidence unavailable. Your sheet is unchanged."
        ) from None
