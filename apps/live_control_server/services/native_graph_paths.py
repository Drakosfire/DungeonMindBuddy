"""Owner-only qualified graph paths, separate from the cached display."""

from application_state.ingest.relation_reviews import current_snapshot
from application_state.ingest.reviewed_facets import current_types
from application_state.unit_of_work import checked_unit_of_work
from graph_memory.extraction.corpus_reader.paths import paths, related_pairs
from graph_memory.extraction.corpus_reader.continuity import (
    Passage, candidate_evidence, continuity,
)
from dungeonmind.application.vnext.native_source_access import (
    MAX_NATIVE_TEXT_PASSAGE_BATCH_SPANS,
    list_admitted_native_text_sources,
    open_admitted_native_evidence_spans,
)
from dungeonmind.infrastructure.postgres.record_source_catalog import (
    open_record_source_catalog_if_active,
)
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
        graph, relations = current_snapshot(
            conn,
            world=binding["managed_world_id"],
            native_world=binding["native_world_id"],
            version=binding["binding_version"],
        )

        scope = binding["managed_world_id"], binding["native_world_id"], binding["binding_version"]
        return graph, relations, current_types(conn, scope, graph)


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
    graph, relations, types = _roles(bound)
    subjects = {}
    view = paths(graph, assertions, world=bound["managed_world_id"],
                 relations=relations, subjects=subjects)
    for claim in view["claims"]:
        facets = [(rid, types[rid]) for rid, _, _ in claim["roles"] if rid in types]
        if facets:
            claim["reviewed_facets"] = facets
    if record_head is not None:
        view["related"] = _related(graph, view["claims"], bound, principal, record_head, stale)
        _facets(view, subjects, bound, principal, record_head, stale)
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


def _related(graph, claims, bound, principal, head, stale):
    visible = {}
    sessions = {}
    for claim in claims:
        for rid, _, _ in claim["roles"]:
            link = visible[rid] = graph.roles[rid]
            o = link.endpoint.occurrence
            if o.campaign is not None:
                stamp = o.campaign, claim["session"]
                if sessions.setdefault(o.key.document, stamp) != stamp:
                    sessions[o.key.document] = (None, None)
    refs = tuple(sorted(candidate_evidence(graph, set(visible))))
    if not refs or len(refs) > MAX_NATIVE_TEXT_PASSAGE_BATCH_SPANS:
        return []
    passages = _passages(refs, bound, principal, head, stale)
    return related_pairs(visible, continuity(graph, passages, sessions))


def _passages(refs, bound, principal, head, stale):
    """Only open proof IDs from admitted paths. Never return source text."""
    native = explorer.native

    def authorize(_conn, space, revision):
        explorer._assert_binding(bound, principal, authorize_after_read=True)
        return (space, revision) == (head.space_id, head.revision_id)

    context = admission.record_name_scope(bound, principal)
    if context is None or context.head != head:
        raise stale
    access = open_record_source_catalog_if_active(
        native.read_repository(), space_id=head.space_id, revision_id=head.revision_id,
        domain_contract=context.domain, authorize=authorize,
        audience_labels=(native.GM_LABEL, native.PLAYER_LABEL), evidence_ref_ids=refs,
    )
    if access is None:
        raise stale
    catalog = list_admitted_native_text_sources(access, evidence_ref_ids=refs)
    if catalog.source_authority_epoch != head.source_epoch:
        raise stale
    docs = {}
    for source in catalog.sources:
        if source.origin is None:
            continue
        for key in source.evidence_ref_ids:
            if key in docs:
                raise stale
            docs[key] = source.origin.object_id
    batch = open_admitted_native_evidence_spans(access, refs)
    return {
        key: Passage(docs[key], span.text)
        for key, span in zip(refs, batch.passages, strict=True)
        if key in docs and span is not None and span.source_authority_epoch <= head.source_epoch
    }


def _facets(view, subjects, bound, principal, head, stale):
    keys = sorted({key for candidate in subjects.values() for key in candidate.refs})
    size = MAX_NATIVE_TEXT_PASSAGE_BATCH_SPANS
    passages = {}
    for i in range(0, min(len(keys), 4 * size), size):
        passages.update(_passages(tuple(keys[i:i + size]), bound, principal, head, stale))
    if len(passages) < len(keys):
        view["partial_facets"] = True
    for claim in view["claims"]:
        candidate = subjects.get(claim["id"])
        if candidate and candidate.supported(passages):
            claim["subject_facet"] = (candidate.role, candidate.facet)
