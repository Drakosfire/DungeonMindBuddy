"""Owner-only qualified graph paths, separate from the cached display."""

from concurrent.futures import Future
from copy import deepcopy
from dataclasses import dataclass, replace
from hashlib import sha256
from threading import Lock
from time import monotonic
from uuid import uuid4

from application_state.cli import assert_connection_at_head
from application_state.graph_support import graph_support_generation
from application_state.ingest.relation_reviews import read_current_snapshot
from application_state.ingest.reviewed_facets import current_types
from application_state.ingest.role_read_cache import RoleGraphReadCache
from application_state.unit_of_work import unit_of_work
from pydantic_core import to_json
from graph_memory.extraction.corpus_reader.narrative_view import project_narrative
from graph_memory.extraction.corpus_reader.paths import (
    CORPUS_CONTEXT_SCHEMA, admitted_index, indexed_paths, related_pairs,
)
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
from dungeonmind.infrastructure.postgres.record_head import RecordHead
from dungeonmind.infrastructure.postgres.record_source_release import record_source_release_is_current


_QUERY = RecordFactQuery(
    predicates=frozenset({"dnd5e:summary", "dnd5e:name", "dnd5e:associated_with"}),
    term_predicate="dnd5e:classification", terms=frozenset(),
    subjects=frozenset(), details=frozenset(),
    scope_axis="dungeonbuddy.scope:campaign", scope_output="multiple_scope_details",
    root_metadata_schema=CORPUS_CONTEXT_SCHEMA,
    literal_text_predicates=frozenset({"dnd5e:name"}),
)
_SHARED_QUERY = replace(_QUERY, literal_text_predicates=frozenset({"dnd5e:name", "dnd5e:summary"}))
_RECENT_CLAIM_LIMIT = 96
_RECENT_SUBJECT_LIMIT = 768
_MAX_PRESENTATION_BYTES = 8 * 1024 * 1024
_MAX_PRESENTATION_REVIEWS = 4096


@dataclass(frozen=True, slots=True)
class _ViewProof:
    head: RecordHead
    roles_digest: bytes
    reviews_digest: bytes
    sessions: bool


@dataclass(frozen=True, slots=True)
class _RetainedView:
    proof: _ViewProof
    response: dict
    validator: str | None


@dataclass(frozen=True, slots=True)
class _ViewRead:
    body: dict | None
    validator: str | None = None


@dataclass(slots=True)
class _AdmittedIndex:
    entries: tuple
    labels: dict[str, set[str]] | None = None
    view: _RetainedView | None = None


class _LastIndex:
    """Keep separate qualified owner indexes for populated and empty subject sets."""

    def __init__(self):
        self.lock = Lock()
        self.slots = {}

    def reuse_ready(self, key, equivalent, *, empty=False):
        with self.lock:
            item = self.slots.get(empty)
            if item is None or not item[2].done():
                return None
        # The proof can open a database snapshot. Avoid holding the cache lock
        # and keep the original key so later checks still use the build epoch.
        if item[0] == key or equivalent(item[0]):
            return item[2].result()
        return None

    def read(self, key, build, *, empty=False):
        if key is None:
            return build(), monotonic()
        with self.lock:
            item = self.slots.get(empty)
            # The exact key fences completed data. Only an unfinished build
            # needs a deadline so a stuck leader cannot block future reads.
            if item and item[0] == key and (item[2].done() or monotonic() < item[1]):
                future = item[2]
                leader = False
            else:
                future = Future()
                self.slots[empty] = (key, monotonic() + 90, future)
                leader = True
        if not leader:
            return future.result(timeout=30)
        try:
            index = build()
        except BaseException as exc:
            with self.lock:
                item = self.slots.get(empty)
                if item and item[2] is future:
                    del self.slots[empty]
            future.set_exception(exc)
            raise
        ready = index, monotonic()
        future.set_result(ready)
        return ready


_retained = _LastIndex()
_retained_roles = RoleGraphReadCache()


def _support(bound):
    return graph_support_generation(
        bound["managed_world_id"], bound["native_world_id"], bound["binding_version"], exclude_world_purge=True,
    )


def _matches_record_head(pinned, observed):
    return observed == pinned or (
        observed.source_epoch > pinned.source_epoch
        and replace(observed, source_epoch=pinned.source_epoch) == pinned
    )


def _current_source_authority(database, head, observed_epoch):
    return observed_epoch == head.source_epoch or (
        observed_epoch > head.source_epoch
        and record_source_release_is_current(
            database, space_id=head.space_id, acquired_epoch=head.source_epoch,
        )
    )


def _catalogue(bound, principal, request, stale, *, sessions=False, allow_preview=False):
    from ..models.native_graph_explorer import NativeGraphPathsRequest

    context = admission.record_name_scope(bound, principal)
    if context is None:
        if sessions:
            raise stale
        admitted, pin, _, assertions, _ = inspection.presentation_records(
            InspectionScope(managed_world_id=request.managed_world_id),
            principal, admitted_binding=bound,
        )
        if admitted != bound or pin.revision_id != request.revision_id:
            raise stale
        return pin, _AdmittedIndex(admitted_index(assertions)), None, None, _roles(bound)
    head = context.head
    if sessions:
        request = NativeGraphPathsRequest(
            managed_world_id=request.managed_world_id, native_world_id=bound["native_world_id"],
            binding_version=bound["binding_version"], revision_id=head.revision_id,
        )
    if head.revision_id != request.revision_id:
        raise stale

    support = _support(bound)
    if sessions and support is None:
        raise stale
    def build(query_spec):
        def authorize(_conn, query, projection):
            explorer._assert_binding(bound, principal, authorize_after_read=True)
            return query == query_spec and projection == context.projection

        try:
            selected = read_visible_record_facts(
                context.database, query=query_spec, request=context.projection,
                domain_contract=context.domain, semantic_profile=context.profile,
                domain_policy=AlwaysAdmitPolicy(policy_id=admission.DUNGEONBUDDY_POLICY_ID),
                source_projection=admission.project_current_document_sources,
                authorize=authorize,
            )
        except KnowledgeStaleParentRevisionError as exc:
            raise stale from exc
        if not _matches_record_head(head, selected.head) or not _current_source_authority(
            context.database, head, selected.head.source_epoch,
        ):
            raise stale
        labels = {} if support is not None else None
        entries = admitted_index(selected.assertions, labels=labels)
        if support is not None and _support(bound) != support:
            raise stale
        return _AdmittedIndex(entries, labels)

    roles_started = monotonic()
    roles = _roles(bound)
    for _ in range(2):
        graph = roles[0]
        # Sessions needs all eligible predicates on these subjects to detect
        # conflicting admitted labels, including labels that match no role.
        root_subjects = frozenset(graph.claims.keys() | graph.roles.keys())
        query_spec = replace(_SHARED_QUERY if support is not None else _QUERY, root_subjects=root_subjects)
        reuse_scope = (
            principal, request.managed_world_id, request.native_world_id, request.binding_version,
            context.projection, support, query_spec,
        )
        key = None if support is None else (reuse_scope, head)

        def equivalent(previous):
            previous_scope, previous_head = previous
            return (
                previous_scope == reuse_scope
                and previous_head.source_epoch < head.source_epoch
                and _matches_record_head(previous_head, head)
                and _current_source_authority(context.database, previous_head, head.source_epoch)
            )

        empty = not root_subjects
        cached = _retained.reuse_ready(key, equivalent, empty=empty) if key is not None else None
        if cached is None:
            if allow_preview and support is not None and len(graph.claims) > _RECENT_CLAIM_LIMIT:
                preview = _recent_preview(bound, principal, request, head, support, roles, query_spec, build, stale)
                if preview is not None:
                    return preview
                allow_preview = False
            cached = _retained.read(key, lambda: build(query_spec), empty=empty)
        index, ready_at = cached
        if ready_at < roles_started:
            break
        # After waiting for facts, use the current App journal. If a subject
        # appeared during the read, qualify the expanded set under the same pin.
        roles_started = monotonic()
        roles = _roles(bound)
        current = roles[0]
        if current.claims.keys() <= root_subjects and current.roles.keys() <= root_subjects:
            break
    else:
        raise stale
    return InspectionPin(**request.model_dump()), index, head, support, roles


def _roles(binding):
    with unit_of_work() as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        assert_connection_at_head(conn)
        graph, relations = read_current_snapshot(
            conn,
            world=binding["managed_world_id"],
            native_world=binding["native_world_id"],
            version=binding["binding_version"],
            role_cache=_retained_roles,
        )

        scope = binding["managed_world_id"], binding["native_world_id"], binding["binding_version"]
        return graph, relations, current_types(conn, scope, graph)


def _visible_labels(claims, labels, stale):
    result = {}
    for claim in claims:
        for key in [claim["id"], *(rid for rid, _, _ in claim["roles"])]:
            values = labels.get(key, ())
            if len(values) != 1 or key in result:
                raise stale
            text = next(iter(values))
            if not text.strip():
                raise stale
            result[key] = text
    return result


def _recent_preview(bound, principal, request, head, support, roles, query, build, stale):
    world = bound["managed_world_id"]
    graph = roles[0]
    with unit_of_work() as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        documents = dict(conn.execute(
            """
            SELECT DISTINCT m.work_object_id::text, m.recap_session
            FROM content.page_metadata AS m
            JOIN ingest.current_document_ingest_input AS i ON i.source_id=m.work_object_id
            WHERE i.world_id=%s AND m.document_class='recap' AND m.recap_session>0
            ORDER BY m.recap_session DESC, m.work_object_id::text
            LIMIT 64
            """,
            (world,),
        ).fetchall())
    recap_claims = (
        (documents[doc], claim)
        for claim, links in graph.claims.items()
        if links and (doc := links[0].endpoint.occurrence.key.document) in documents
    )
    candidates = sorted(recap_claims, key=lambda pair: (-pair[0], pair[1]))[:_RECENT_CLAIM_LIMIT]
    sessions = {claim: session for session, claim in candidates}
    subjects = set(sessions)
    subjects.update(link.endpoint.role_object for claim in sessions for link in graph.claims[claim])
    if not subjects or len(subjects) > _RECENT_SUBJECT_LIMIT:
        return None

    index = build(replace(query, root_subjects=frozenset(subjects)))
    current_graph, relations, types = _roles(bound)
    if current_graph is not graph:
        return None
    view = indexed_paths(graph, index.entries, world=world, relations=relations)
    claims = [
        claim for claim in view["claims"]
        if claim["id"] in sessions and claim["session"] == sessions[claim["id"]]
    ]
    if not claims:
        return None
    _attach_reviewed_facets(claims, types)
    visible = _visible_labels(claims, index.labels, stale)
    _assert_current_record_view(bound, principal, head, support, stale)
    explorer._assert_binding(bound, principal, authorize_after_read=True)
    return {
        "schema": "dmb_native_sessions_preview_v1",
        "scope": InspectionPin(**request.model_dump()).model_dump(mode="json"),
        "claims": claims,
        "labels": visible,
        "groups": [],
        "related": [],
    }


def _attach_reviewed_facets(claims, types):
    for claim in claims:
        facets = [(rid, types[rid]) for rid, _, _ in claim["roles"] if rid in types]
        if facets:
            claim["reviewed_facets"] = facets


def _assert_current_record_view(bound, principal, head, support, stale):
    latest = admission.record_name_scope(bound, principal)
    if latest is None or not _matches_record_head(head, latest.head) or (
        support is not None and _support(bound) != support
    ):
        raise stale
    if not _current_source_authority(latest.database, head, latest.head.source_epoch):
        raise stale


def read_sessions(request, principal, *, allow_preview=False, validator=None):
    return _read_view(request, principal, sessions=True, allow_preview=allow_preview, validator=validator)


def read_paths(request, principal):
    return _read_view(request, principal).body


def _read_view(request, principal, *, sessions=False, allow_preview=False, validator=None):
    explorer._require_gm(principal)
    if isinstance(principal, HostedGuestGraphPrincipal):
        raise explorer.NativeGraphExplorerError(
            "graph_owner_required", "Graph paths require World owner access.", 403
        )
    bound, _ = explorer._authorized_binding(request.managed_world_id, principal)
    stale = explorer.NativeGraphExplorerError(
        "graph_changed", "Refresh the graph to see current paths.", 409
    )
    if not sessions and (request.native_world_id, request.binding_version) != (
        bound["native_world_id"],
        bound["binding_version"],
    ):
        raise stale
    # Always open the current revision. A browser pin is a precondition,
    # never permission to read an older version.
    catalogue = _catalogue(
        bound, principal, request, stale, sessions=sessions, allow_preview=allow_preview,
    )
    if isinstance(catalogue, dict):
        return _ViewRead(catalogue)
    pin, index, record_head, support, roles = catalogue
    graph, relations, types = roles
    proof = None
    if record_head is not None and support is not None:
        binding = bound["managed_world_id"], bound["native_world_id"], bound["binding_version"]
        digest = _retained_roles.retained_digest(binding, graph)
        if digest is not None:
            reviews = relations.by_claim if relations else {}
            if sum(map(len, reviews.values())) <= _MAX_PRESENTATION_REVIEWS:
                reviews_digest = sha256(to_json((sorted(reviews.items()), sorted(types.items())))).digest()
                proof = _ViewProof(record_head, digest, reviews_digest, sessions)
    retained = index.view
    if proof is not None and retained is not None and retained.proof == proof:
        unchanged = retained.validator is not None and retained.validator == validator
        response = None if unchanged else deepcopy(retained.response)
        _assert_current_record_view(bound, principal, record_head, support, stale)
        explorer._assert_binding(bound, principal, authorize_after_read=True)
        return _ViewRead(response, retained.validator)

    subjects = {}
    view = indexed_paths(graph, index.entries, world=bound["managed_world_id"],
                         relations=relations, subjects=subjects)
    if sessions:
        view["labels"] = _visible_labels(view["claims"], index.labels, stale)
    view["narrative"] = project_narrative(view["claims"], index.entries)
    _attach_reviewed_facets(view["claims"], types)
    complete = False
    if record_head is not None:
        view["related"], related_complete = _related(graph, view["claims"], bound, principal, record_head, stale)
        facets_complete = _facets(view, subjects, bound, principal, record_head, stale)
        complete = related_complete and facets_complete
    response = {
        "schema": "dmb_native_sessions_v1" if sessions else "dmb_native_graph_paths_v1",
        "scope": pin.model_dump(mode="json"),
        **view,
    }
    candidate = None
    if proof is not None and complete and view["claims"]:
        try:
            if len(to_json(response)) <= _MAX_PRESENTATION_BYTES:
                candidate = _RetainedView(proof, deepcopy(response), uuid4().hex if sessions else None)
        except (TypeError, ValueError):
            # The ordinary response encoder still owns compatibility.
            pass
    if record_head is not None:
        _assert_current_record_view(bound, principal, record_head, support, stale)
    else:
        head = explorer.native.read_repository().get_head(bound["native_world_id"])
        if head is None or head.head_revision_id != pin.revision_id:
            raise stale
    explorer._assert_binding(bound, principal, authorize_after_read=True)
    if candidate is not None:
        index.view = candidate
    return _ViewRead(response, candidate.validator if candidate is not None else None)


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
    if not refs:
        return [], True
    if len(refs) > MAX_NATIVE_TEXT_PASSAGE_BATCH_SPANS:
        return [], False
    passages = _passages(refs, bound, principal, head, stale)
    return related_pairs(visible, continuity(graph, passages, sessions)), len(passages) == len(refs)


def _passages(refs, bound, principal, head, stale):
    """Only open proof IDs from admitted paths. Never return source text."""
    native = explorer.native

    def authorize(_conn, space, revision):
        explorer._assert_binding(bound, principal, authorize_after_read=True)
        return (space, revision) == (head.space_id, head.revision_id)

    context = admission.record_name_scope(bound, principal)
    if context is None or not _matches_record_head(head, context.head):
        raise stale
    access = open_record_source_catalog_if_active(
        native.read_repository(), space_id=head.space_id, revision_id=head.revision_id,
        domain_contract=context.domain, authorize=authorize,
        audience_labels=(native.GM_LABEL, native.PLAYER_LABEL), evidence_ref_ids=refs,
    )
    if access is None:
        raise stale
    catalog = list_admitted_native_text_sources(access, evidence_ref_ids=refs)
    if catalog.source_authority_epoch < context.head.source_epoch or not _current_source_authority(
        context.database, head, catalog.source_authority_epoch,
    ):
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
    complete = len(passages) == len(keys)
    if not complete:
        view["partial_facets"] = True
    for claim in view["claims"]:
        candidate = subjects.get(claim["id"])
        if candidate and candidate.supported(passages):
            claim["subject_facet"] = (candidate.role, candidate.facet)
    return complete
