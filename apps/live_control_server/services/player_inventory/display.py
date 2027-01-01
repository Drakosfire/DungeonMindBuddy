"""Reuse only the admitted World facts behind a sheet, never a character view."""

from threading import Lock
from weakref import WeakValueDictionary

from dungeonmind.application.vnext.admission import AlwaysAdmitPolicy
from dungeonmind.infrastructure.postgres.record_facts import (
    RecordFactQuery,
    read_visible_record_facts,
)
from fastapi import HTTPException
from graph_memory.vnext.domain_runtime import (
    DUNGEONBUDDY_POLICY_ID,
    DungeonBuddyVNextProjectionInput,
    build_dungeonbuddy_projection_request,
)

from ...integrations.dungeonmind.native_document_support import (
    project_current_document_sources,
)
from .dependencies import inventory_query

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


def _read_facts(base, query, *, stale):
    pin, schema = base
    domain, profile = graph.native.resolve_dungeonbuddy_descriptors(
        domain_ref=pin.domain,
        profile_ref=pin.profile,
    )
    if domain.admission_policy_id != DUNGEONBUDDY_POLICY_ID:
        raise ValueError("Unsupported Graph admission policy")
    request = build_dungeonbuddy_projection_request(
        DungeonBuddyVNextProjectionInput(
            world_id=pin.native,
            revision_id=pin.revision,
            scope_mode="world",
            role=pin.principal.role,
        ),
        graph_schema=schema,
    )
    repo = graph.native.read_repository()
    if not graph.native.allows_direct_record_metadata(repo):
        raise ValueError("Record reader changed")
    selected = read_visible_record_facts(
        repo.record_database,
        query=query,
        request=request,
        domain_contract=domain,
        semantic_profile=profile,
        domain_policy=AlwaysAdmitPolicy(policy_id=DUNGEONBUDDY_POLICY_ID),
        source_projection=project_current_document_sources,
        authorize=lambda _conn, asked, projection: (
            asked == query and projection == request
        ),
    )
    h = selected.head
    if (
        h.space_id,
        h.revision_id,
        h.source_epoch,
        h.graph_schema,
        h.domain_contract_ref,
        h.semantic_profile_ref,
    ) != (
        pin.native,
        pin.revision,
        pin.epoch,
        schema,
        pin.domain,
        pin.profile,
    ):
        raise HTTPException(409, stale)
    rows = tuple(graph.native.assertion_contract(a) for a in selected.assertions)
    return profile, rows, tuple(sorted(selected.scopes))


def _select(base, subjects):
    _, rows, scopes = _read_facts(
        base, inventory_query(subjects), stale="World changed. Refresh inventory."
    )
    return base[0].revision, rows, scopes


def placement_facts(scope, version, principal, query):
    """Resolve a fresh placement catalog for the dialog and again on submit."""
    from ..hosted_native_graph_access import HostedOwnerGraphPrincipal

    if not isinstance(principal, HostedOwnerGraphPrincipal):
        return None
    try:
        graph._require_gm(principal)
        base = _base(scope, version, principal)
        if base is None:
            return None
        stale = "World changed. Reopen Event and fictional time."
        _, rows, scopes = _read_facts(base, query, stale=stale)
        if _base(scope, version, principal) != base:
            raise HTTPException(409, stale)
        return base[0].revision, rows, scopes
    except (HTTPException, graph.NativeGraphExplorerError):
        raise
    except Exception:
        raise HTTPException(
            503, "World timelines unavailable. Reopen Event and fictional time."
        ) from None


def editor_catalog(scope, version, principal):
    """Project only the characters offered in Players. Never authorize a write."""
    from ..hosted_native_graph_access import HostedOwnerGraphPrincipal

    if not isinstance(principal, HostedOwnerGraphPrincipal):
        return None
    try:
        graph._require_gm(principal)
        base = _base(scope, version, principal)
        if base is None:
            return None
        term = "dnd5e:player_character"
        query = RecordFactQuery(
            predicates=frozenset(),
            term_predicate="dnd5e:classification",
            terms=frozenset({term}),
            details=frozenset({"dnd5e:name", "dnd5e:classification"}),
            subjects=frozenset(),
            scope_axis=inventory_query().scope_axis,
        )
        profile, rows, _ = _read_facts(
            base, query, stale="World changed. Reopen Players."
        )
        names, types = {}, {}
        for row in rows:
            key, value = row.subject_entity_id, row.value
            if row.predicate == query.term_predicate and value.kind == "term_ref":
                types.setdefault(key, set()).add(value.term)
            elif (
                row.predicate == "dnd5e:name"
                and value.kind == "literal"
                and isinstance(value.value, str)
            ):
                names.setdefault(key, set()).add(value.value)
        characters = [
            dict(id=key, name=graph._display_name(key, names.get(key, set())))
            for key, labels in types.items()
            if labels == {term}
        ]
        if _base(scope, version, principal) != base:
            raise HTTPException(409, "World changed. Reopen Players.")
        return dict(
            native_world_id=scope.native_world_id,
            binding_version=version,
            graph_revision=base[0].revision,
            can_create=graph._profile_capabilities(profile)["create_pc"],
            characters=sorted(
                characters, key=lambda item: (item["name"].casefold(), item["id"])
            ),
        )
    except (HTTPException, graph.NativeGraphExplorerError):
        raise
    except Exception:
        raise HTTPException(
            503, "Unable to load World characters. Reopen Players."
        ) from None


def sheet_facts(scope, version, principal, placement=None):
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
            subjects = (
                frozenset(key for key in (placement.event, placement.location) if key)
                if placement
                else frozenset()
            )
            if previous is not None and previous[0] == base and subjects <= previous[2]:
                result, subjects = previous[1:]
            else:
                result = _select(base, subjects)
            if (
                result[0] != base[0].revision
                or _base(scope, version, principal) != base
            ):
                raise HTTPException(409, "World changed. Refresh inventory.")
            with _guard:
                _last = base, result, subjects
            return result
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            503, "World evidence unavailable. Your sheet is unchanged."
        ) from None
