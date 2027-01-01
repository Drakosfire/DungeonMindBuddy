"""Trusted, read-only native corpus composition through existing Core access."""
from __future__ import annotations

from collections import defaultdict
from contextlib import ExitStack, nullcontext
from dataclasses import dataclass, replace
from functools import cached_property
from hashlib import sha256
from itertools import batched
from threading import Lock
import logging
import os
from types import MappingProxyType
from collections.abc import Callable, Mapping
from typing import Any

from dungeonmind.application.vnext import (
    NativeTextPassage,
    list_admitted_native_text_sources,
    open_admitted_native_evidence_spans,
    open_admitted_native_span,
    open_admitted_native_text,
    open_admitted_native_text_batch,
    open_native_text_source_access_context,
    refresh_native_text_source_access_context,
    refresh_native_text_source_access_scope,
    rank_native_span_matches,
    search_admitted_native_spans,
)
from dungeonmind.application.vnext.errors import KnowledgeReadContextIntegrityError
from dungeonmind.application.vnext.native_source_access import NativeParsedRevisionCache, NativeTextSourceMetadata
from dungeonmind.contracts.vnext.native_source import (
    MAX_NATIVE_SPAN_SEARCH_CANDIDATES, MAX_NATIVE_SPAN_SEARCH_TERMS,
    MAX_NATIVE_TEXT_PASSAGE_BATCH_BYTES, MAX_NATIVE_TEXT_PASSAGE_BATCH_SPANS,
    MAX_NATIVE_TEXT_BYTES, MAX_NATIVE_TEXT_PASSAGE_BYTES, MAX_NATIVE_TEXT_PASSAGE_WAVES, NativeTextSpanPin,
)
from dungeonmind.domain.errors import PersistenceIntegrityError, PersistenceUnavailableError
from dungeonmind.infrastructure.postgres.record_source_release import record_source_release_is_current
from dungeonmind.infrastructure.postgres.vnext_knowledge import VerifiedKnowledgeRevisionCache
from application_state.agent_conversation.native_statement_input import canonical
from application_state.agent_conversation.native_corpus import (
    NativeCorpusAuthorityV1,
    NativeCorpusCapture,
    NativeCorpusCatalogV1,
    NativeCorpusExcerptV1,
    NativeCorpusMemberV1,
    NativePublishedPassage,
    native_body_handle,
    published_recap_section_id,
    verify_native_source_body,
)
from application_state.agent_conversation.native_source_catalog import recap_coverage_limit
from application_state.world_catalog.service import reuse_world_read_connection
from graph_memory.vnext.domain_runtime import GM_LABEL, PLAYER_LABEL, resolve_dungeonbuddy_descriptors
from . import native_registry_source as native
from .build_recap_origin import is_build_recap, unavailable_pairs
from .native_recap_source_admission import ADJACENT_RECAP_PASSAGE, SECTION_TAIL_RECAP_PASSAGE, SUBSTANTIVE_EXTENT


# One exact immutable proof and parsed revision per worker. The source view is request-owned.
_turn_revision_proof = VerifiedKnowledgeRevisionCache(max_bytes=64 * 1024 * 1024)
_log = logging.getLogger(__name__)
turn_parsed_revision_cache = NativeParsedRevisionCache(
    retain_evicted_records=True, max_evicted_payload_bytes=16_000_000,
)


def turn_source_repository(*, read_only: bool = False):
    repository = native.read_repository if read_only else native.repository
    return repository(verification_cache=_turn_revision_proof)


@dataclass(frozen=True)
class NativeCorpusContext:
    """Host-only coherent access; opening it does not acquire source bodies."""
    authority: NativeCorpusAuthorityV1
    binding: Any
    access: Any
    resolve_identity: Callable
    principal: Any
    repository: Any
    selective_query: Any = None
    _selected_metadata: tuple[NativeTextSourceMetadata, ...] | None = None
    record_catalog: bool = False

    @cached_property
    def _core_metadata(self):
        """Offer metadata pinned to this context's Graph revision and source epoch."""
        if self._selected_metadata is not None:
            return self._selected_metadata
        if self.record_catalog:
            with self.access.source_view.read_scope() as source_view:
                return list_admitted_native_text_sources(replace(self.access, source_view=source_view)).sources
        return list_admitted_native_text_sources(self.access).sources

    @cached_property
    def admitted_source_metadata(self):
        # Only populated after _eligible_sources verifies this read's selected origins.
        if self._selected_metadata is not None:
            return self._selected_metadata
        omitted = unavailable_pairs(self.authority.native_world_id, self._core_metadata)
        return tuple(item for item in self._core_metadata
                     if (item.source_artifact.source_artifact_id, item.source_revision.source_revision_id)
                     not in omitted)

    def source_offer_metadata(self):
        """Prepare current source metadata with fresh transactions on borrowed transport."""
        from .native_source_coverage import _catalog, _page_passages_from_catalog, current_page_passages

        cache = vars(self)
        cached = cache.get("admitted_source_metadata")
        if cached is not None and not any(_registry_page(item) for item in cached):
            return cached

        with ExitStack() as connections:
            reuse = getattr(self.repository, "reuse_native_source_read_connection", None)
            if self.record_catalog and reuse is not None:
                try:
                    connections.enter_context(reuse())
                except PersistenceUnavailableError:
                    # Connection reuse is optional. Individual reads still own their failures.
                    pass

            with ExitStack() as source_scope:
                scoped = self
                catalog = None
                if (self.record_catalog and self._selected_metadata is None
                        and cached is None and "_core_metadata" not in cache):
                    view = source_scope.enter_context(self.access.source_view.read_scope())
                    scoped = replace(self, access=replace(self.access, source_view=view))
                    catalog = _catalog(scoped.access)
                    vars(scoped)["_core_metadata"] = catalog.sources

                items = scoped.admitted_source_metadata
                page_sources = tuple(item for item in items if _registry_page(item))
                available = {}
                if page_sources and self.record_catalog:
                    _reuse_record_checks(self, connections)
                    if catalog is None:
                        view = source_scope.enter_context(self.access.source_view.read_scope())
                        scoped = replace(self, access=replace(self.access, source_view=view))
                    if catalog is not None and catalog.complete:
                        # Reuse metadata for this pinned revision and source epoch.
                        # Coverage still checks current App origins and release.
                        available, _ = _page_passages_from_catalog(scoped, page_sources)
                    else:
                        pairs = {(item.source_artifact.source_artifact_id,
                                  item.source_revision.source_revision_id) for item in page_sources}
                        available, _ = current_page_passages(scoped, offered_pairs=pairs)

            if catalog is not None:
                cache.update(_core_metadata=catalog.sources, admitted_source_metadata=items)
            return tuple(item for item in items if not _registry_page(item) or (
                item.source_artifact.source_artifact_id, item.source_revision.source_revision_id
            ) in available)

    @cached_property
    def direct_source_index(self):
        """Index admitted metadata without reopening its catalog."""
        index = {}
        for item in self.admitted_source_metadata:
            key = (item.source_artifact.source_artifact_id, item.source_revision.source_revision_id,
                   item.source_revision.content_sha256)
            index.setdefault(key, item)
        return MappingProxyType(index)

    @cached_property
    def source_presentation(self):
        from ...services.native_source_display import captured_source_presentation
        return MappingProxyType(captured_source_presentation(
            self.admitted_source_metadata, self.authority))


def _ref(ref, family):
    return {"authority_id": getattr(ref, family + "_id"),
            "revision": getattr(ref, family + "_revision"),
            "descriptor_sha256": ref.descriptor_sha256}


class NativeSourceHeadUnavailable(ValueError):
    """The verified source owner has no current KnowledgeSpace revision."""


def _guest_access(principal, world_id):
    from ...services.hosted_native_graph_access import require_guest_read_access
    require_guest_read_access(principal, world_id)


def observe_build_source_pointer(*, managed_world_id, principal, revision_id=None,
                                 repository=None, resolve_identity=None, defer_head=False):
    """Observe Build identity without loading or verifying revision content.

    Buddy's caller owns current World/principal access. A head is only an
    observed pointer; neither it nor an explicit request grants source access.
    Missing binding/head remains usable for genuinely source-free work.
    """
    from application_state.agent_conversation.build_source_free import (
        BuildSourceBindingObservedV1, BuildSourceObservationV1,
    )
    from ...services.world_graph_projection import WorldGraphProjectionServiceError

    if principal is None or principal.role != "gm":
        raise ValueError("GM authority is required for Build source observation")
    if getattr(principal, "managed_world_id", managed_world_id) != managed_world_id:
        raise ValueError("Build source observation differs from principal World")
    if resolve_identity is None:
        from ...services.managed_world_graph_projection import resolve_managed_source_identity
        resolve_identity = resolve_managed_source_identity
    try:
        bound = resolve_identity(managed_world_id)
    except WorldGraphProjectionServiceError as exc:
        if exc.code not in {"native_graph_binding_missing", "native_graph_binding_inactive"}:
            raise
        return BuildSourceObservationV1(managed_world_id=managed_world_id,
            binding=None, requested_revision_id=revision_id, observed_head_revision_id=None)
    binding = BuildSourceBindingObservedV1(managed_world_id=bound.managed_world_id,
        native_world_id=bound.native_world_id, binding_version=bound.binding_version,
        provisioning_id=bound.provisioning_id)
    if binding.managed_world_id != managed_world_id:
        raise ValueError("Observed source binding belongs to another managed World")
    head_revision = None
    if revision_id is None and not defer_head:
        repo = repository if repository is not None else turn_source_repository(read_only=True)
        head = repo.get_head(binding.native_world_id)
        if head is not None:
            if head.space_id != binding.native_world_id:
                raise ValueError("Observed head belongs to another native World")
            head_revision = head.head_revision_id
        if resolve_identity(managed_world_id) != bound:
            raise ValueError("Build source ownership changed during observation")
    return BuildSourceObservationV1(managed_world_id=managed_world_id,
        binding=binding, requested_revision_id=revision_id,
        observed_head_revision_id=head_revision, deferred_head=defer_head and revision_id is None)


def prepare_native_source_context(*, managed_world_id, principal, revision_id=None,
                                  repository=None, resolve_identity=None, parsed_cache=None,
                                  open_access=None, retained_catalog=None,
                                  record_evidence_ref_ids=None, record_source_revision=None,
                                  discovery_stack: ExitStack | None = None):
    """Freeze membership in R and one coherent acquisition epoch, never latest IDs.

    Native source reads use Core's retained evidence catalog by default.
    Exact inspection can restrict that record membership by evidence or source revision.
    Explicit host openers keep their own path unless they opt into the
    catalog. Snapshot fallback and alternate repositories use the opener.
    Dependencies are trusted host/test seams. No request supplies a repository,
    binding record, provider data or body. Source ownership does not grant Graph
    authority. Missing heads and integrity failures propagate as unavailable;
    callers must not turn them into apparently complete empty membership.
    """
    if principal is None or principal.role != "gm":
        raise ValueError("GM authority is required for cross-campaign source inspection")
    _guest_access(principal, managed_world_id)
    if getattr(principal, 'managed_world_id', managed_world_id) != managed_world_id:
        raise ValueError('Native source World differs from principal World')
    if resolve_identity is None:
        from ...services.managed_world_graph_projection import resolve_managed_source_identity
        resolve_identity = resolve_managed_source_identity
    bound = resolve_identity(managed_world_id)
    if bound.managed_world_id != managed_world_id:
        raise ValueError("Native source ownership differs from requested World")
    repo = repository if repository is not None else native.repository()
    # Only a combined source and Graph preparation owns this synchronous scope.
    # Core starts a fresh transaction for every head, epoch and membership read.
    if discovery_stack is not None and type(repo) in (native._GraphRepository, native.GraphReadRepository):
        discovery_stack.enter_context(repo.record_database.reuse_record_read_connection())
    space = bound.native_world_id
    if revision_id is None:
        head = repo.get_head(space)
        if head is None:
            raise NativeSourceHeadUnavailable("Native source authority has no head")
        revision_id = head.head_revision_id
    def resolve_domain(domain_ref, profile_ref):
        domain, _ = resolve_dungeonbuddy_descriptors(domain_ref=domain_ref, profile_ref=profile_ref)
        return domain

    try:
        access = None
        if retained_catalog is None:
            retained_catalog = open_access is None
        if retained_catalog and type(repo) in (native._GraphRepository, native.GraphReadRepository):
            from dungeonmind.infrastructure.postgres.record_source_catalog import (
                open_record_source_catalog_if_active,
            )
            from ...services.hosted_native_graph_access import (
                HostedGuestGraphPrincipal, require_explorer_access, require_guest_read_access,
            )

            def authorize(_conn, selected, revision):
                check = (require_guest_read_access if isinstance(principal, HostedGuestGraphPrincipal)
                         else require_explorer_access)
                check(principal, managed_world_id)
                return ((selected, revision) == (space, revision_id)
                        and resolve_identity(managed_world_id) == bound)

            access = open_record_source_catalog_if_active(
                repo, space_id=space, revision_id=revision_id, authorize=authorize,
                domain_contract=resolve_domain, audience_labels=(GM_LABEL, PLAYER_LABEL),
                evidence_ref_ids=record_evidence_ref_ids, source_revision=record_source_revision,
            )
        record_catalog = access is not None
        if access is None:
            opener = open_access or open_native_text_source_access_context
            access = opener(repository=repo, space_id=space,
                revision_id=revision_id, domain_contract=resolve_domain,
                audience_labels=(GM_LABEL, PLAYER_LABEL), parsed_cache=parsed_cache,
                prefer_verified_source_rows=True)
    except PermissionError as exc:
        raise ValueError("Selected source authority is unavailable") from exc
    except KnowledgeReadContextIntegrityError as exc:
        if str(exc) not in {"native source context revision is missing", "missing retained graph revision"}:
            raise
        raise ValueError("Selected native World revision is missing") from exc
    authority = NativeCorpusAuthorityV1(managed_world_id=managed_world_id,
        native_world_id=space, binding_version=bound.binding_version,
        provisioning_id=bound.provisioning_id, revision_id=revision_id,
        domain_ref=_ref(access.parsed.domain_contract_ref, "domain"),
        profile_ref=_ref(access.parsed.semantic_profile_ref, "profile"),
        acquisition_epoch=access.source_view.epoch)
    if resolve_identity(managed_world_id) != bound:
        raise ValueError("Native source ownership changed during context preparation")
    _guest_access(principal, managed_world_id)
    return NativeCorpusContext(authority, bound, access, resolve_identity, principal, repo, record_catalog=record_catalog)


def check_record_source_release(context):
    """Keep the selected record grant current until the result leaves Buddy."""
    if not getattr(context, "record_catalog", False):
        return
    try:
        fresh = refresh_native_text_source_access_context(
            repository=context.repository, context=context.access,
        )
    except PermissionError as exc:
        raise ValueError("Selected source authority is unavailable") from exc
    authority = context.authority
    if fresh.source_view.epoch == authority.acquisition_epoch:
        return
    database = getattr(context.repository, "record_database", None)
    if (
        fresh.source_view.epoch > authority.acquisition_epoch
        and database is not None
        and record_source_release_is_current(
            database, space_id=authority.native_world_id, acquired_epoch=authority.acquisition_epoch,
        )
    ):
        return
    raise ValueError("Selected source authority changed during the read")


def open_native_corpus_member(prepared, evidence_ref_id):
    """Open one exact Core member from its pinned source view."""
    _guest_access(prepared.principal, prepared.authority.managed_world_id)
    access = prepared.access
    evidence = access.parsed.get_evidence(evidence_ref_id)
    if evidence is None or evidence.source_revision_id is None:
        return None
    opened = open_admitted_native_text(access, evidence_ref_id)
    if opened.status != "available":
        return None
    snapshot = access.source_view.get_provenance_snapshot(
        artifact_ids=[evidence.source_artifact_id], revision_ids=[evidence.source_revision_id])
    result = _build_native_corpus_member(prepared, evidence, opened, snapshot)
    if prepared.resolve_identity(prepared.authority.managed_world_id) != prepared.binding:
        raise ValueError("Native source ownership changed during opening")
    _guest_access(prepared.principal, prepared.authority.managed_world_id)
    return result


def _build_native_corpus_member(prepared, evidence, opened, snapshot):
    authority = prepared.authority
    pair = (evidence.source_artifact_id, evidence.source_revision_id)
    artifact, revision = snapshot.get_artifact(pair[0]), snapshot.get_revision(pair[1])
    if artifact is None or revision is None:
        raise ValueError("Authorized native corpus provenance is unavailable")
    if ((opened.source_artifact_id, opened.source_revision_id) != pair
            or artifact.source_artifact_id != pair[0]
            or (revision.source_artifact_id, revision.source_revision_id) != pair
            or opened.source_authority_epoch > authority.acquisition_epoch):
        raise ValueError("Native corpus access differs from its coherent selected source")
    verify_native_source_body(opened.body_text, content_sha256=revision.content_sha256,
        start_byte=opened.span_start_byte, end_byte=opened.span_end_byte, slice_sha256=opened.span_sha256)
    member = _captured_member(prepared, artifact, revision,
        evidence_ref_id=evidence.evidence_ref_id, span_id=evidence.source_span_ref_id,
        start=opened.span_start_byte, end=opened.span_end_byte, digest=opened.span_sha256,
        epoch=opened.source_authority_epoch)
    return member, opened.body_text


def _captured_member(prepared, artifact, revision, *, evidence_ref_id, span_id, start, end, digest, epoch):
    # Freeze optional naming only after verifying the exact body and interval.
    # It is not consulted again during replay or citation reconstruction.
    name, session, campaign = prepared.source_presentation.get(
        (artifact.source_artifact_id, revision.source_revision_id, revision.content_sha256),
        ('Source name unavailable', 'unestablished', None))
    return NativeCorpusMemberV1(artifact_json=canonical(artifact), revision_json=canonical(revision),
        evidence_ref_id=evidence_ref_id, access_span_id=span_id,
        access_start_byte=start, access_end_byte=end, access_slice_sha256=digest, proof_epoch=epoch,
        presentation_name=name, session_scope=session, registered_campaign_id=campaign)


def _recap_span_pin(artifact, revision, proof):
    return NativeTextSpanPin(evidence_ref_id=proof.evidence_ref_id, span_id=proof.span_id,
        source_artifact_id=artifact.source_artifact_id, source_revision_id=revision.source_revision_id,
        content_sha256=revision.content_sha256, start_byte=proof.start_byte, end_byte=proof.end_byte,
        slice_sha256=proof.slice_sha256)


def authored_recap_choices(prepared, opened):
    """List published selector identities for the already-open human preview."""
    access = prepared.access
    keys = {
        (evidence.source_artifact_id, evidence.source_revision_id, evidence.source_span_ref_id): ref
        for ref, evidence in access.parsed.evidence_by_id.items()
        if (evidence.source_artifact_id, evidence.source_revision_id) == (
            opened.source_artifact_id, opened.source_revision_id)
        and evidence.source_span_ref_id is not None and 'recap_passage' in _recap_context_types(access, ref)
    }
    if not keys:
        return ()
    admitted = list_admitted_native_text_sources(access, evidence_ref_ids=tuple(keys.values()))
    if not admitted.complete or len(admitted.sources) != 1:
        return ()
    source, = admitted.sources
    if not is_recap_artifact(source.source_artifact) or source.source_revision.content_sha256 != opened.body_sha256:
        return ()
    allowed_refs = set(source.evidence_ref_ids)
    selected_keys = tuple(key for key, ref in keys.items() if ref in allowed_refs)
    body_bytes = len(opened.body_text.encode())
    choices = []
    for key, record in zip(selected_keys, access.source_view.get_native_span_metadata(selected_keys), strict=True):
        if record is None or record.proof.evidence_ref_id != keys[key]:
            continue
        if (record.artifact.source_artifact_id, record.revision.source_revision_id, record.revision.content_sha256) != (
                opened.source_artifact_id, opened.source_revision_id, opened.body_sha256):
            raise ValueError('Published recap choice differs from the opened preview')
        proof = record.proof
        if record.body_size != body_bytes or not 0 <= proof.start_byte < proof.end_byte <= body_bytes:
            raise ValueError('Published recap choice exceeds the opened preview')
        width = proof.end_byte - proof.start_byte
        if width >= body_bytes or width > MAX_NATIVE_TEXT_PASSAGE_BYTES:
            continue
        pin = _recap_span_pin(record.artifact, record.revision, proof)
        choices.append(dict(evidence_ref_id=pin.evidence_ref_id, section_id=published_recap_section_id(pin),
            byte_start=pin.start_byte, byte_end=pin.end_byte))
    return tuple(sorted(choices, key=lambda row: (row['byte_start'], row['byte_end'], row['evidence_ref_id'])))


def read_authored_source(prepared, reference, *, reserve_transfer=None):
    """Current human input names an exact original selector; Core admits the read."""
    from dungeonmind.application.vnext import list_admitted_native_text_sources
    from application_state.agent_conversation.native_corpus import (
        build_native_body_catalog, select_native_full_document, select_native_body_excerpt,
    )
    authority = prepared.authority
    if (reference.managed_world_id, reference.native_world_id, reference.binding_version) != (
            authority.managed_world_id, authority.native_world_id, authority.binding_version):
        raise ValueError("Selected source World binding changed; choose it again")
    original = prepared
    if reference.knowledge_revision != authority.revision_id:
        original = prepare_native_source_context(managed_world_id=authority.managed_world_id,
            principal=prepared.principal, revision_id=reference.knowledge_revision,
            repository=prepared.repository, resolve_identity=prepared.resolve_identity)
    eligible = [row for row in list_admitted_native_text_sources(
        original.access, evidence_ref_ids=(reference.evidence_ref_id,),
    ).sources
        if row.source_artifact.source_artifact_id == reference.source_artifact_id
        and row.source_revision.source_revision_id == reference.source_revision_id
        and row.source_revision.content_sha256 == reference.content_sha256
        and reference.evidence_ref_id in row.evidence_ref_ids]
    if len(eligible) != 1 or unavailable_pairs(authority.native_world_id, eligible):
        raise ValueError("Selected source is absent from its original revision; choose it again")
    source, = eligible
    is_recap = is_recap_artifact(source.source_artifact)
    if is_recap and (reference.selection_kind != 'section'
            or 'recap_passage' not in _recap_context_types(original.access, reference.evidence_ref_id)):
        raise ValueError('Choose an exact published recap passage')
    if is_recap:
        with ExitStack() as scope:
            fresh = _refresh_native_context(prepared, authority=authority, principal=prepared.principal, scope=scope)
            return _read_authored_recap_passage(prepared, fresh, source, reference, reserve_transfer)
    fresh = prepare_native_source_context(managed_world_id=authority.managed_world_id,
        principal=prepared.principal, revision_id=authority.revision_id,
        repository=prepared.repository, resolve_identity=prepared.resolve_identity)
    if fresh.authority.model_dump(exclude={'acquisition_epoch'}) != authority.model_dump(exclude={'acquisition_epoch'}):
        raise ValueError("Selected source authority changed")
    result = open_native_corpus_member(fresh, reference.evidence_ref_id)
    if result is None:
        raise ValueError("The exact selected source is unavailable; no newer source was substituted")
    member, text = result
    if (member.artifact.source_artifact_id, member.revision.source_revision_id,
            member.revision.content_sha256) != (reference.source_artifact_id,
                reference.source_revision_id, reference.content_sha256):
        raise ValueError("Selected source opening returned a different exact version")
    catalog = build_native_body_catalog(authority, member, text)
    excerpt = (select_native_full_document(catalog, text) if reference.selection_kind == 'full_document'
               else select_native_body_excerpt(catalog, text, reference.section_id))
    _guest_access(prepared.principal, authority.managed_world_id)
    check_record_source_release(fresh)
    return catalog, excerpt


def _read_authored_recap_passage(prepared, fresh, source, reference, reserve_transfer):
    def reserve(artifact, revision, proof, body_size):
        pin = _recap_span_pin(artifact, revision, proof)
        return (pin.evidence_ref_id == reference.evidence_ref_id
            and pin.content_sha256 == reference.content_sha256
            and published_recap_section_id(pin) == reference.section_id
            and reserve_transfer(artifact, revision, proof, body_size))

    if reserve_transfer is None:
        raise ValueError('Attached recap passage requires the attempt transfer allowance')
    batch = open_admitted_native_evidence_spans(fresh.access, (reference.evidence_ref_id,),
        reserve_transfer=reserve)
    passage, = batch.passages
    if (passage is None or passage.pin.evidence_ref_id != reference.evidence_ref_id
            or published_recap_section_id(passage.pin) != reference.section_id):
        raise ValueError('The exact published recap passage is unavailable')
    if fresh.resolve_identity(fresh.authority.managed_world_id) != fresh.binding:
        raise ValueError('Native source ownership changed during passage opening')
    _guest_access(fresh.principal, fresh.authority.managed_world_id)
    check_record_source_release(fresh)
    return _registered_recap_passage(prepared, source, passage)


def _capture_event_passages(prepared, sources, source_order=()):
    from dungeonmind.application.vnext.admission import AlwaysAdmitPolicy
    from dungeonmind.application.vnext.event_passage_reads import (
        MAX_EVENT_PASSAGE_SOURCES, EventPassageRequest, EventPassageSourcePin, EventPassageTerms,
    )
    from dungeonmind.infrastructure.postgres.selective_query import read_selective_event_passages
    from graph_memory.vnext.domain_runtime import (
        DUNGEONBUDDY_POLICY_ID, DungeonBuddyVNextProjectionInput, build_dungeonbuddy_projection_request,
    )

    if not sources:
        return None
    partial_scope = len(sources) > MAX_EVENT_PASSAGE_SOURCES
    access = prepared.access
    identity = access.parsed.identity
    domain, profile = resolve_dungeonbuddy_descriptors(
        domain_ref=identity.domain_contract_ref, profile_ref=identity.semantic_profile_ref,
    )
    request = build_dungeonbuddy_projection_request(DungeonBuddyVNextProjectionInput(
        world_id=access.space_id, revision_id=access.revision_id, role="gm", scope_mode="world",
    ), graph_schema=identity.graph_schema)
    pins = tuple(
        EventPassageSourcePin(source_artifact_id=artifact.source_artifact_id,
            source_revision_id=revision.source_revision_id,
            content_sha256=revision.content_sha256) for artifact, revision in sources
    )
    pins_by_pair = {(pin.source_artifact_id, pin.source_revision_id): pin for pin in pins}
    priority = tuple(pins_by_pair[pair] for pair in source_order[:MAX_EVENT_PASSAGE_SOURCES])
    selected = pins
    if partial_scope:
        ranked = {pin.identity() for pin in priority}
        selected = (*priority, *(pin for pin in pins if pin.identity() not in ranked))[:MAX_EVENT_PASSAGE_SOURCES]
    passage_request = EventPassageRequest(graph_revision_id=access.revision_id,
        sources=selected, source_priority=priority,
        terms=EventPassageTerms(placement_predicate="dungeonbuddy.custom:on_timeline",
        label_predicate="dnd5e:name", observed_claim_mode="dungeonbuddy.claim:observed_event",
        temporal_schema="dungeonbuddy.time:fictional_anchor_v1"))
    try:
        result = read_selective_event_passages(prepared.repository, request=request,
            passage_request=passage_request, domain_contract=domain, semantic_profile=profile,
            domain_policy=AlwaysAdmitPolicy(policy_id=DUNGEONBUDDY_POLICY_ID),
            source_audience_labels=sorted(access.audience_labels))
        return replace(result, complete=False) if partial_scope and result.complete else result
    except (PersistenceUnavailableError, PersistenceIntegrityError, ValueError) as exc:
        _log.info("Event passage metadata unavailable: %s", type(exc).__name__)
        return None


def capture_native_sources(*, managed_world_id, principal, revision_id=None,
                           repository=None, resolve_identity=None, prepared=None, user_text=None,
                           source_scope_text=None, recap_session_cutoff=None, cutoff_balance_request=None,
                           reserve_transfer=None, page_basis=None):
    """Acquire lexical inputs after the caller has durably authorized search."""
    if principal is None or principal.role != "gm":
        raise ValueError("GM authority is required for cross-campaign source inspection")
    _guest_access(principal, managed_world_id)
    if prepared is None:
        prepared = prepare_native_source_context(managed_world_id=managed_world_id,
            principal=principal, revision_id=revision_id, repository=repository,
            resolve_identity=resolve_identity)
    authority, access = prepared.authority, prepared.access
    if authority.managed_world_id != managed_world_id:
        raise ValueError("Prepared native source authority differs from requested World")
    if revision_id is not None and authority.revision_id != revision_id:
        raise ValueError("Prepared native source authority differs from requested revision")
    selected_page = None
    if page_basis is not None:
        from .native_source_coverage import pinned_page_source
        if reserve_transfer is None:
            reserve_transfer = NativeRecapTransferBudget(lambda: access)
        if not isinstance(reserve_transfer, NativeRecapTransferBudget):
            raise ValueError("Scoped search requires the attempt transfer budget")
        selected_page = pinned_page_source(prepared, page_basis)
        if selected_page is None:
            check_record_source_release(prepared)
            return NativeCorpusCapture(authority, (), {}, 1, published_recaps_incomplete=True)
        selected_pair = (selected_page.source_artifact.source_artifact_id,
                         selected_page.source_revision.source_revision_id)
    # Include source-only admissions: an assertion supporter is not a condition
    # for source inspection. Unavailable pairs are not exposed as model labels.
    pairs = {}
    for evidence in access.parsed.evidence_by_id.values():
        if selected_page is not None and (
                evidence.source_artifact_id, evidence.source_revision_id) != selected_pair:
            continue
        if (evidence.source_revision_id is not None
                and evidence.source_span_ref_id is not None
                and evidence.can_open_source and evidence.can_highlight_span):
            pairs.setdefault((evidence.source_artifact_id, evidence.source_revision_id), []).append(evidence)
    from ...services.managed_world_graph_projection import resolve_managed_source_identity

    # Only the production catalog resolver uses the App connection.
    scope = (reuse_world_read_connection() if pairs and prepared.resolve_identity is resolve_managed_source_identity
             else nullcontext())
    event_offers_enabled = os.getenv("DMB_EVENT_PASSAGE_OFFERS_ENABLED") == "1"
    with scope:
        published_recaps = ()
        published_recaps_incomplete = False
        unavailable = 0
        if pairs and recap_session_cutoff is not None:
            # The existing capture metadata establishes a session only for an
            # exact App recap origin with the admitted revision and digest.
            for (artifact, revision, _), (_, session, _) in prepared.source_presentation.items():
                if isinstance(session, int) and session > recap_session_cutoff:
                    pairs.pop((artifact, revision), None)
        # Exclude obsolete Build recaps even when App edits precede the next Core epoch.
        if pairs and isinstance(prepared, NativeCorpusContext):
            cached = "admitted_source_metadata" in vars(prepared)
            admitted = {(item.source_artifact.source_artifact_id, item.source_revision.source_revision_id)
                        for item in prepared.admitted_source_metadata}
            stale = unavailable_pairs(authority.native_world_id, prepared.admitted_source_metadata) if cached else set()
            for pair in pairs.keys() - (admitted - stale):
                del pairs[pair]
                unavailable += 1
        selection_text = source_scope_text if source_scope_text is not None else user_text
        recaps, named_recaps, published_sources, section_tails = _recap_search_sources(prepared, pairs, selection_text)
        if selected_page is not None:
            event_offers_enabled = False
            named_recaps.clear()
        published_recaps_incomplete = bool(recaps.keys() - named_recaps.keys() - published_sources.keys())
        for pair in recaps:
            del pairs[pair]
        # Only current registered pages and separately admitted non-registry
        # supports can enter search. Neither path can fall back to the body.
        from .native_source_coverage import admitted_supports, current_page_passages
        from .native_world_source_admission import SOURCE_CLASSIFICATION

        registered, other = set(), {}
        for item in prepared.admitted_source_metadata:
            pair = item.source_artifact.source_artifact_id, item.source_revision.source_revision_id
            if pair not in pairs:
                continue
            if _registry_page(item):
                registered.add(pair)
            elif item.source_artifact.source_classification == SOURCE_CLASSIFICATION:
                other[pair] = item
        ordinary = [other[key] for key in sorted(other.keys() - registered)]
        supports = {}
        if user_text and (ordinary or registered) and prepared.record_catalog:
            # Borrow the search connection for metadata only. Each lookup still
            # opens a fresh transaction and the original view outlives this scope.
            with access.source_view.read_scope() as view:
                metadata_access = replace(access, source_view=view)
                if ordinary:
                    supports = admitted_supports(metadata_access, ordinary)
                if registered:
                    pages, complete = current_page_passages(
                        replace(prepared, access=metadata_access), selected_source=selected_page,
                    )
                    published_recaps_incomplete |= not complete
                    for pair in registered & pages.keys():
                        item, refs, size = pages[pair]
                        supports[pair] = item, refs, size, True
        elif ordinary and user_text:
            supports = admitted_supports(access, ordinary)
        unavailable += len(pairs.keys() - supports.keys())
        published_recaps_incomplete |= bool(unavailable)
        if supports:
            if reserve_transfer is None:
                reserve_transfer = NativeRecapTransferBudget(lambda: access)
            if not isinstance(reserve_transfer, NativeRecapTransferBudget):
                raise ValueError("Page search requires the attempt transfer budget")
            for pair in sorted(supports):
                item, refs, size, complete = supports[pair]
                if not reserve_transfer._register_page(item.source_artifact, item.source_revision, size):
                    raise ValueError("Unexpected Page classification")
                published_sources[pair] = (item, refs, complete)
        if named_recaps or published_sources:
            if prepared.resolve_identity(managed_world_id) != prepared.binding:
                raise ValueError("Native source ownership changed before capture")
            with access.source_view.read_scope() as source_view:
                scoped_access = replace(access, source_view=source_view)
                if named_recaps:
                    published_recaps, incomplete = _capture_named_recap_passages(
                        prepared, scoped_access, named_recaps, user_text, source_scope_text=selection_text,
                        reserve_transfer=reserve_transfer,
                    )
                    published_recaps_incomplete |= incomplete
                if published_sources:
                    balance_recap_window = False
                    if recap_session_cutoff is not None and cutoff_balance_request is not None:
                        from ...services.native_source_candidate_scope import has_source_scope_besides_cutoff

                        displays = {pin: {'label': name, 'campaign_id': campaign}
                            for pin, (name, _, campaign) in prepared.source_presentation.items()}
                        balance_recap_window = not any(has_source_scope_besides_cutoff(text, displays)
                            for text in {cutoff_balance_request, selection_text, user_text} if text is not None)
                    passages, incomplete = _search_published_recaps(
                        prepared, scoped_access, published_sources, user_text,
                        source_scope_text=selection_text, recap_session_cutoff=recap_session_cutoff,
                        balance_recap_window=balance_recap_window, section_tails=section_tails,
                        reserve_transfer=reserve_transfer,
                    )
                    published_recaps += passages
                    published_recaps_incomplete |= incomplete
        capture = NativeCorpusCapture(authority, (), {}, unavailable,
            published_recaps=published_recaps, published_recaps_incomplete=published_recaps_incomplete)
        if event_offers_enabled:
            source_order = ()
            if user_text is not None:
                from application_state.agent_conversation.native_reads import score_native_body_search

                catalogs, matches = score_native_body_search(capture, authority, user_text)
                pairs_by_catalog = {}
                for catalog in catalogs:
                    revision = catalog.source.revision
                    pairs_by_catalog[catalog.catalog_sha256] = (revision.source_artifact_id, revision.source_revision_id)
                ranked = sorted(
                    (match for match in matches if match.distinctiveness_rank is not None),
                    key=lambda match: match.distinctiveness_rank,
                )
                source_order = tuple(dict.fromkeys(
                    pairs_by_catalog[match.catalog_sha256] for match in ranked
                ))
                capture = replace(capture, lexical_search=(
                    sha256(user_text.encode()).hexdigest(), catalogs, matches,
                ))
            sources = [(item.source_artifact, item.source_revision) for item in ordinary]
            sources.extend((item.source_artifact, item.source_revision) for item in recaps.values())
            event_pairs = {(artifact.source_artifact_id, rev.source_revision_id) for artifact, rev in sources}
            events = _capture_event_passages(prepared, sources, tuple(key for key in source_order if key in event_pairs))
            if (events is not None and published_sources
                    and (events.graph_revision_id, events.source_authority_epoch)
                    == (authority.revision_id, authority.acquisition_epoch)):
                try:
                    event_recaps = _open_event_recap_passages(
                        prepared, published_sources, events, published_recaps,
                        reserve_transfer=reserve_transfer,
                    )
                except (PersistenceUnavailableError, PersistenceIntegrityError, ValueError) as exc:
                    _log.info("Event containing passage unavailable: %s", type(exc).__name__)
                    event_recaps = ()
                    events = replace(events, complete=False)
                if event_recaps:
                    if capture.lexical_search is not None:
                        query_sha, catalogs, matches = capture.lexical_search
                        capture = replace(capture, lexical_search=(
                            query_sha, catalogs + tuple(catalog for catalog, _ in event_recaps), matches,
                        ))
                    capture = replace(capture, published_recaps=published_recaps + event_recaps)
            capture = replace(capture, event_passages=events)
        if selected_page is not None and pinned_page_source(prepared, page_basis) != selected_page:
            capture = NativeCorpusCapture(authority, (), {}, 1, published_recaps_incomplete=True)
        if prepared.resolve_identity(managed_world_id) != prepared.binding:
            raise ValueError("Native source ownership changed during capture")
        _guest_access(principal, managed_world_id)
        check_record_source_release(prepared)
        return capture


def verify_native_corpus_member_access(*, authority, member, principal, prepared):
    """Check current access for a retained exact member without opening its body."""
    from dungeonmind.application.vnext import list_admitted_native_text_sources

    with ExitStack() as scope:
        fresh = _refresh_native_context(prepared, authority=authority, principal=principal, scope=scope)
        evidence = fresh.access.parsed.evidence_by_id.get(member.evidence_ref_id)
        if (evidence is None or evidence.source_artifact_id != member.artifact.source_artifact_id
                or evidence.source_revision_id != member.revision.source_revision_id
                or evidence.source_span_ref_id != member.access_span_id):
            raise ValueError("Retained source member differs from original revision membership")
        catalog = list_admitted_native_text_sources(fresh.access, evidence_ref_ids=(member.evidence_ref_id,))
        if (not catalog.complete or len(catalog.sources) != 1
                or unavailable_pairs(authority.native_world_id, catalog.sources, historical=True)):
            raise ValueError("Retained source member is no longer authorized")
        entry, = catalog.sources
        if (entry.evidence_ref_ids != (member.evidence_ref_id,)
                or entry.source_revision.content_sha256 != member.revision.content_sha256):
            raise ValueError("Retained source member differs from its exact admitted revision")
        if fresh.resolve_identity(authority.managed_world_id) != fresh.binding:
            raise ValueError("Native source ownership changed during access verification")
        _guest_access(principal, authority.managed_world_id)
        check_record_source_release(fresh)
        return entry


def cited_workspace_origin(world_id, principal, catalog):
    """Check a previously admitted member and its origin at the same current access epoch."""
    authority = catalog.authority
    member = catalog.source
    if authority.managed_world_id != world_id:
        return None
    prepared = prepare_native_source_context(managed_world_id=world_id, principal=principal,
        revision_id=authority.revision_id, repository=turn_source_repository(read_only=True))
    entry = verify_native_corpus_member_access(authority=authority, member=member, principal=principal,
                                              prepared=prepared)
    return workspace_page_basis(entry.origin, entry.source_artifact, entry.source_revision)


def verified_page_successor(principal, catalog, page, saved):
    """An old receipt proves identity only. Check the current publication or pending author save."""
    from dungeonmind.application.vnext import list_admitted_native_text_sources
    from .native_world_source_admission import ORIGIN_NAMESPACE, WHOLE_DOCUMENT_SPAN_REF, workspace_admission_id

    authority = catalog.authority
    world = page.world_id
    if authority.managed_world_id != world or page.content_sha256 != catalog.source.revision.content_sha256:
        return False
    if getattr(principal, "role", None) != "gm" or getattr(principal, "managed_world_id", world) != world:
        return False
    _guest_access(principal, world)
    repository = turn_source_repository(read_only=True)

    def admission(revision, digest):
        key = workspace_admission_id(authority, world, page.document_id, revision, digest)
        from .record_document_source import receipt as lookup

        receipt = lookup(repository, authority.native_world_id, key, lambda: _guest_access(principal, world))
        if receipt is None:
            return None
        publication = receipt.publication_receipt
        if (publication.space_id != authority.native_world_id or publication.publication_id != key
                or receipt.origin is None or receipt.origin.namespace != ORIGIN_NAMESPACE
                or receipt.origin.object_id != str(page.document_id)
                or receipt.origin.revision_id != f"registry-revision:{revision}"
                or len(receipt.bindings) != 1 or receipt.bindings[0].client_ref != WHOLE_DOCUMENT_SPAN_REF):
            raise ValueError("Workspace publication differs from the expected page revision")
        return receipt

    # A later passage extension can supply the selected evidence ID for
    # the same exact artifact and revision as the whole-document receipt.
    old = admission(page.registry_revision, page.content_sha256)
    if (old is None or old.source_artifact_id != catalog.source.artifact.source_artifact_id
            or old.source_revision_id != catalog.source.revision.source_revision_id):
        return False
    current = admission(saved.object_revision, saved.content_sha256)
    if current is None:
        # Only the independent Build read can authorize this route. A missing
        # index entry alone says nothing about current edit permission.
        from application_state.ingest.document_work import current_markdown_reader_work

        work = current_markdown_reader_work(world, page.document_id)
        current = admission(saved.object_revision, saved.content_sha256)
        if current is None and (work is None or work.completed or not work.authored_markdown or work.is_recap
                                or work.revision_id != saved.work_revision_id or work.content_sha256 != saved.content_sha256):
            return False

    # Read the head after the receipts so a concurrent publication is visible.
    context = prepare_native_source_context(managed_world_id=world, principal=principal,
                                            repository=repository)
    changing = {"revision_id", "acquisition_epoch"}
    if (context.authority.acquisition_epoch < authority.acquisition_epoch
            or context.authority.model_dump(exclude=changing) != authority.model_dump(exclude=changing)):
        return False

    if current is None:
        return True
    evidence = current.bindings[0].evidence_ref_id
    with ExitStack() as scope:
        fresh = _refresh_native_context(context, authority=context.authority, principal=principal, scope=scope)
        selected = list_admitted_native_text_sources(fresh.access, evidence_ref_ids=(evidence,))
        if not selected.complete or len(selected.sources) != 1:
            return False
        entry, = selected.sources
        if (entry.evidence_ref_ids != (evidence,) or entry.origin != current.origin
                or is_recap_artifact(entry.source_artifact)
                or entry.source_artifact.source_artifact_id != current.source_artifact_id
                or entry.source_revision.source_revision_id != current.source_revision_id
                or entry.source_revision.content_sha256 != saved.content_sha256
                or workspace_page_basis(entry.origin, entry.source_artifact, entry.source_revision) is None):
            return False
        _guest_access(principal, world)
        return context.resolve_identity(world) == context.binding


def workspace_page_basis(origin, artifact, revision):
    """Only a primary workspace Markdown revision can identify a saved page."""
    from .native_world_source_admission import ORIGIN_NAMESPACE, SOURCE_CLASSIFICATION
    from application_state.agent_conversation.revision_destination import NativePageBasis
    from application_state.ingest.document_support_work import document_origin_is_current

    if is_recap_artifact(artifact):
        return "recap"
    if artifact.source_classification != SOURCE_CLASSIFICATION or artifact.authority != "primary":
        return None
    if (origin is None or origin.namespace != ORIGIN_NAMESPACE or not origin.revision_id
            or not document_origin_is_current(origin.revision_id, 1)):
        return None
    number = int(origin.revision_id.removeprefix("registry-revision:"))
    if origin.revision_id != f"registry-revision:{number}":
        return None
    return NativePageBasis(origin.object_id, number, revision.content_sha256)


def read_native_corpus_member(*, authority, member, principal, prepared):
    """Refresh Core source access while reusing the prepared exact Graph revision."""
    with ExitStack() as scope:
        fresh = _refresh_native_context(prepared, authority=authority, principal=principal, scope=scope)
        evidence = fresh.access.parsed.evidence_by_id.get(member.evidence_ref_id)
        if (evidence is None or evidence.source_artifact_id != member.artifact.source_artifact_id
                or evidence.source_revision_id != member.revision.source_revision_id
                or evidence.source_span_ref_id != member.access_span_id):
            raise ValueError("Selected native source member differs from original revision membership")
        opened = open_admitted_native_text(fresh.access, member.evidence_ref_id)
        if fresh.resolve_identity(authority.managed_world_id) != fresh.binding:
            raise ValueError("Native source ownership changed during the selected read")
        if opened.status != "available":
            return None
        if (opened.source_artifact_id != member.artifact.source_artifact_id
                or opened.source_revision_id != member.revision.source_revision_id
                or opened.span_start_byte != member.access_start_byte
                or opened.span_end_byte != member.access_end_byte
                or opened.span_sha256 != member.access_slice_sha256
                or opened.source_authority_epoch > fresh.authority.acquisition_epoch):
            raise ValueError("Selected native source read differs from its original access proof")
        member.verify_body(opened.body_text)
        if fresh.resolve_identity(authority.managed_world_id) != fresh.binding:
            raise ValueError("Native source ownership changed during the selected read")
        _guest_access(principal, authority.managed_world_id)
        check_record_source_release(fresh)
        return opened.body_text


def _refresh_native_context(prepared, *, authority, principal, scope: ExitStack | None = None):
    """One freshness boundary for selected native source reads."""
    if principal is None or principal.role != "gm":
        raise ValueError("GM authority is required for cross-campaign source inspection")
    _guest_access(principal, authority.managed_world_id)
    original = authority.model_dump(mode="json", exclude={"acquisition_epoch"})
    if (prepared.principal != principal
            or prepared.authority.model_dump(mode="json", exclude={"acquisition_epoch"}) != original
            or prepared.resolve_identity(authority.managed_world_id) != prepared.binding):
        raise ValueError("Native source authority changed before the selected read")
    if scope is None:
        access = refresh_native_text_source_access_context(
            repository=prepared.repository, context=prepared.access)
    else:
        access = scope.enter_context(refresh_native_text_source_access_scope(
            repository=prepared.repository, context=prepared.access))
    if access.source_view.epoch < authority.acquisition_epoch:
        raise ValueError("Native source authority moved backwards before the selected read")
    fresh = replace(prepared, access=access, _selected_metadata=None, authority=authority.model_copy(
        update={"acquisition_epoch": access.source_view.epoch}))
    return fresh


def _registry_page(source):
    from .native_world_source_admission import ORIGIN_NAMESPACE

    return getattr(source, "origin", None) is not None and source.origin.namespace == ORIGIN_NAMESPACE


def is_recap_artifact(artifact):
    return artifact.source_classification == 'dungeonbuddy.source:session_recap'


class NativeRecapTransferBudget:
    """One shared substantive coverage allowance with a separate transfer count."""

    def __init__(self, access_for_recaps):
        self._access_for_recaps = access_for_recaps
        self._charged = {}
        self._covered = {}
        self._captured_ranges = {}
        self._lock = Lock()

    @cached_property
    def _extents(self):
        access = self._access_for_recaps()
        extents = {}
        if access is None:
            return extents
        for evidence in access.parsed.evidence_by_id.values():
            for tag in _recap_annotations(access, evidence.evidence_ref_id):
                if tag.get('context_type') != SUBSTANTIVE_EXTENT:
                    continue
                pair = evidence.source_artifact_id, evidence.source_revision_id
                digest, size, start = (tag.get(name) for name in (
                    'body_sha256', 'body_bytes', 'substantive_start_byte',
                ))
                extent = (digest, size, start) if (isinstance(digest, str) and type(size) is int
                    and type(start) is int and 0 <= start <= size <= MAX_NATIVE_TEXT_BYTES) else None
                if pair in extents and extents[pair] != extent:
                    extent = None
                extents[pair] = extent
        return extents

    def _register_page(self, artifact, revision, size):
        # Graph may precede lexical discovery. Use the size from Core's span
        # proof, never the length of the asserted text or a selected clause.
        from .native_world_source_admission import SOURCE_CLASSIFICATION

        if artifact.source_classification != SOURCE_CLASSIFICATION:
            return False
        pair = artifact.source_artifact_id, revision.source_revision_id
        extent = revision.content_sha256, size, 0
        with self._lock:
            if self._extents.setdefault(pair, extent) != extent:
                raise ValueError("Conflicting Graph Page extent")
        return True

    def _reservation(self, key, ranges, *, body_size=None, transfer=True, prior=None):
        extent = self._extents.get(key[:2])
        if extent is None or extent[0] != key[2]:
            return None
        _, size, substantive_start = extent
        if body_size is not None and body_size != size:
            return None
        limit = recap_coverage_limit(size - substantive_start)
        if any(not substantive_start <= start < end <= size or end - start > limit for start, end in ranges):
            return None
        charged, covered = prior if prior is not None else (self._charged.get(key, 0), self._covered.get(key, ()))
        if transfer:
            charged += sum(end - start for start, end in ranges)
            if charged >= size:
                return None
        union = []
        for low, high in sorted((*covered, *ranges)):
            if union and low <= union[-1][1]:
                union[-1] = union[-1][0], max(high, union[-1][1])
            else:
                union.append((low, high))
        return (charged, union) if sum(high - low for low, high in union) <= limit else None

    def allows_pin(self, pin):
        key = pin.source_artifact_id, pin.source_revision_id, pin.content_sha256
        with self._lock:
            return self._reservation(key, ((pin.start_byte, pin.end_byte),)) is not None

    def can_reuse_pin(self, pin):
        """Nomination only. Core must still authorize and verify the selected bytes."""
        key = pin.source_artifact_id, pin.source_revision_id, pin.content_sha256
        with self._lock:
            return self._cached_range(key, pin)

    def _cached_range(self, key, pin):
        return any(start <= pin.start_byte < pin.end_byte <= end
                   for start, end, _, _ in self._captured_ranges.get(key, ()))

    def covers_pin(self, pin):
        key = pin.source_artifact_id, pin.source_revision_id, pin.content_sha256
        with self._lock:
            return any(low <= pin.start_byte < pin.end_byte <= high for low, high in self._covered.get(key, ()))

    def remember_captured_passages(self, passages):
        """Keep verified, charged lexical passages for this retrieval attempt."""
        for catalog, excerpt in passages:
            self._remember_passage(catalog.span_pin, catalog.body_bytes, excerpt.text)

    def remember_graph_passage(self, passage):
        self._remember_passage(passage.pin, passage.source_body_size, passage.text)

    def _remember_passage(self, pin, size, text):
        """Later lexical observations must not discard charged Graph support."""
        if self.covers_pin(pin):
            key = pin.source_artifact_id, pin.source_revision_id, pin.content_sha256
            entry = pin.start_byte, pin.end_byte, size, text.encode("utf-8")
            with self._lock:
                rows = self._captured_ranges.setdefault(key, [])
                if entry not in rows:
                    rows.append(entry)

    @property
    def reuse_transfer(self):
        return self._reuse_captured_span if self._captured_ranges else None

    def _reuse_captured_span(self, artifact, revision, proof, body_size):
        """Core supplies and verifies the independently authorized target proof."""
        key = artifact.source_artifact_id, revision.source_revision_id, revision.content_sha256
        for start, end, size, body in self._captured_ranges.get(key, ()):
            if size == body_size and start <= proof.start_byte < proof.end_byte <= end:
                return body[proof.start_byte - start:proof.end_byte - start]
        return None

    def coverage_relation(self, pin):
        key = pin.source_artifact_id, pin.source_revision_id, pin.content_sha256
        with self._lock:
            covered = self._covered.get(key, ())
            overlaps = any(low < pin.end_byte and pin.start_byte < high for low, high in covered)
            touches = any(high == pin.start_byte or pin.end_byte == low for low, high in covered)
        return overlaps, touches

    def mostly_uncovered_prefix(self, pin):
        key = pin.source_artifact_id, pin.source_revision_id, pin.content_sha256
        with self._lock:
            return self._mostly_uncovered_prefix(key, pin.start_byte, pin.end_byte)

    def allows_adjacent_prefix(self, key, start, end):
        with self._lock:
            return (self._mostly_uncovered_prefix(key, start, end)
                    and self._reservation(key, ((start, end),)) is not None)

    def _mostly_uncovered_prefix(self, key, start, end):
        for low, high in self._covered.get(key, ()):
            if high > start:
                return low < end and 2 * (low - start) >= end - start
        return False

    def restore_checkpoint(self, execution):
        """Carry committed coverage across a reclaimed Turn without charging old transfers."""
        from application_state.agent_conversation.native_corpus import acquired_body_catalogs
        from application_state.agent_conversation.native_plan_assertions import selected_read_records as assertions
        from application_state.agent_conversation.native_plan_statements import selected_read_records as statements

        ranges = {}
        from application_state.agent_conversation.native_corpus import NativePublishedPageCatalogV1

        for catalog in acquired_body_catalogs(execution).values():
            source = catalog.source
            if (is_recap_artifact(source.artifact) or
                    isinstance(catalog, NativePublishedPageCatalogV1) and
                    self._register_page(source.artifact, source.revision, catalog.body_bytes)):
                revision = source.revision
                key = revision.source_artifact_id, revision.source_revision_id, revision.content_sha256
                ranges.setdefault(key, set()).add((source.access_start_byte, source.access_end_byte))
        supports = []
        for _, read in assertions(execution):
            for span in read.spans:
                if not hasattr(span, 'start_byte'):
                    continue
                pair = span.source_artifact_id, span.source_revision_id
                if pair in self._extents:
                    ranges.setdefault((*pair, span.body_sha256), set()).add((span.start_byte, span.end_byte))
                else:
                    supports.append((span, span.evidence_ref_id, None))
        for _, read in statements(execution):
            supports.append((read.support, read.support.payload['proof']['evidence_ref_id'], read.source_body_bytes))
        if supports:
            self._restore_graph_spans(supports, ranges)
        with self._lock:
            for key, spans in ranges.items():
                reservation = self._reservation(key, spans, transfer=False)
                if reservation is None:
                    raise ValueError('Committed source coverage exceeds the current substantive allowance')
                self._covered[key] = reservation[1]

    def _restore_graph_spans(self, supports, ranges):
        """Bind prior text reads to Core metadata without transferring any prose."""
        access = self._access_for_recaps()
        by_span = defaultdict(list)
        for support, identifier, size in supports:
            pair = support.source_artifact_id, support.source_revision_id
            evidence = access.parsed.get_evidence(identifier)
            if (evidence is None or (evidence.source_artifact_id, evidence.source_revision_id) != pair
                    or evidence.source_span_ref_id is None):
                raise ValueError('Committed Graph read lacks its exact source evidence')
            by_span[(*pair, evidence.source_span_ref_id)].append((support, identifier, size))
        records = access.source_view.get_native_span_metadata(tuple(by_span))
        for (key, reads), record in zip(by_span.items(), records, strict=True):
            if record is None or (record.artifact.source_artifact_id, record.revision.source_revision_id,
                    record.proof.span_id) != key or not 0 <= record.epoch <= access.source_view.epoch:
                raise ValueError('Committed Graph source span is unavailable')
            if not (is_recap_artifact(record.artifact) or self._register_page(
                    record.artifact, record.revision, record.body_size)):
                continue
            proof, digest = record.proof, record.revision.content_sha256
            for support, identifier, size in reads:
                if identifier != proof.evidence_ref_id:
                    raise ValueError('Committed Graph evidence differs from its transferred span')
                if size is None:
                    if (support.body_sha256 != digest or support.start_byte != proof.start_byte
                            or support.end_byte != proof.end_byte or support.span_sha256 != proof.slice_sha256):
                        raise ValueError('Committed assertion differs from its transferred span')
                elif (size != record.body_size or support.source_body_sha256 != digest
                        or not proof.start_byte <= support.clause_start_byte < support.clause_end_byte <= proof.end_byte):
                    raise ValueError('Committed statement differs from its transferred span')
            ranges.setdefault((*key[:2], digest), set()).add((proof.start_byte, proof.end_byte))

    def _project_coverage(self, key, pins, priority, matched_terms):
        """Compare sibling orders under the current reservation without charging either."""
        prior = None
        tiers, terms = [], set()
        for pin in pins:
            accepted = self._reservation(key, ((pin.start_byte, pin.end_byte),), prior=prior)
            if accepted is not None:
                prior = accepted
                tiers.append(pin.evidence_ref_id in priority)
                terms.update(matched_terms[pin.evidence_ref_id])
        return tiers, len(terms)

    def prioritize_shortlist(self, pins, *, priority, matched_terms):
        """Keep strong distinct matches when one selected group exceeds its allowance."""
        ordered = list(pins)
        groups = {}
        for index, pin in enumerate(ordered):
            key = pin.source_artifact_id, pin.source_revision_id, pin.content_sha256
            groups.setdefault(key, []).append(index)
        with self._lock:
            for key, indices in groups.items():
                if len(indices) < 2:
                    continue
                siblings = [ordered[index] for index in indices]
                if self._reservation(key, tuple((pin.start_byte, pin.end_byte) for pin in siblings)) is not None:
                    continue
                ranked = siblings.copy()
                siblings.sort(key=lambda pin: (pin.evidence_ref_id not in priority, pin.end_byte - pin.start_byte))
                if len(siblings) == 2:
                    leading, later = siblings
                    lead_id, later_id = leading.evidence_ref_id, later.evidence_ref_id
                    if ((lead_id in priority) == (later_id in priority) and leading.end_byte <= later.start_byte
                            and matched_terms[lead_id] < matched_terms[later_id]):
                        siblings.reverse()
                else:
                    # Prefer the original ranking only for more distinct terms
                    # with the same admitted count in each priority tier.
                    ranked.sort(key=lambda pin: pin.evidence_ref_id not in priority)
                    tiers, count = self._project_coverage(key, siblings, priority, matched_terms)
                    ranked_tiers, ranked_count = self._project_coverage(key, ranked, priority, matched_terms)
                    if ranked_tiers == tiers and ranked_count > count:
                        siblings = ranked
                for index, pin in zip(indices, siblings, strict=True):
                    ordered[index] = pin
        return tuple(ordered)

    def refill_shortlist(self, ordered, alternatives, *, priority=(), matched_terms=None):
        """Fill a slot that would be refused with a neighboring proof from its source."""
        from collections import Counter

        def source_key(pin):
            return pin.source_artifact_id, pin.source_revision_id, pin.content_sha256

        projected, refused = {}, []
        with self._lock:
            for pin in ordered:
                key = source_key(pin)
                extent = ((pin.start_byte, pin.end_byte),)
                # Already paid for on this attempt. Core still validates reuse at open.
                if self._cached_range(key, pin):
                    continue
                reservation = self._reservation(key, extent, prior=projected.get(key))
                if reservation is None:
                    refused.append(pin)
                else:
                    projected[key] = reservation
            if not refused:
                return ordered

            by_source = {source_key(pin): [] for pin in refused}
            for pin in alternatives:
                matches = by_source.get(source_key(pin))
                if matches is not None:
                    matches.append(pin)
            refused_refs = {pin.evidence_ref_id for pin in refused}
            represented = {key: Counter() for key in by_source} if matched_terms is not None else {}
            for pin in ordered:
                counts = represented.get(source_key(pin))
                if counts is not None and pin.evidence_ref_id not in refused_refs:
                    counts.update(matched_terms[pin.evidence_ref_id])
            for key, pins in by_source.items():
                if matched_terms is None:
                    pins.sort(key=lambda pin: pin.end_byte - pin.start_byte)
                else:
                    counts = represented[key]
                    pins.sort(key=lambda pin: (min(counts[term] for term in matched_terms[pin.evidence_ref_id]),
                                               pin.end_byte - pin.start_byte))

            replaced, replacements = set(), []
            for pin in refused:
                key = source_key(pin)
                prior = projected.get(key)
                covered = prior[1] if prior is not None else self._covered.get(key, ())
                tier = pin.evidence_ref_id in priority
                for candidate in by_source[key]:
                    if (candidate.evidence_ref_id in priority) != tier:
                        continue
                    start, end = candidate.start_byte, candidate.end_byte
                    if (not any(start == high or end == low for low, high in covered)
                            or any(low < end and start < high for low, high in covered)):
                        continue
                    reservation = self._reservation(key, ((start, end),), prior=prior)
                    if reservation is not None:
                        projected[key] = reservation
                        replaced.add(pin.evidence_ref_id)
                        replacements.append(candidate)
                        break
        if not replacements:
            return ordered
        return tuple(pin for pin in ordered if pin.evidence_ref_id not in replaced) + tuple(replacements)

    def prefer_continuation(self, ordered, alternatives, *, hits, priority, access):
        """Trade a redundant last hit for a shorter continuation of two distinct matches."""
        if len(ordered) < 3:
            return ordered
        last = ordered[-1]
        donor = hits[last.evidence_ref_id]
        if len(donor) != 1 or last.evidence_ref_id in priority:
            return ordered

        def source(pin):
            return pin.source_artifact_id, pin.source_revision_id, pin.content_sha256

        ends = {(source(p), p.end_byte): p for p in ordered[:-1] if len(hits[p.evidence_ref_id]) > 1}
        if len(ends) < 2:
            return ordered
        for pin in alternatives:
            key = source(pin)
            second = ends.get((key, pin.start_byte))
            first = second and ends.get((key, second.start_byte))
            if first is None or pin.end_byte - pin.start_byte >= last.end_byte - last.start_byte:
                continue
            left, right = hits[first.evidence_ref_id], hits[second.evidence_ref_id]
            if not (left - right and right - left and donor <= left | right
                    and hits[pin.evidence_ref_id] & left & right):
                continue
            if any(_recap_passage_planning(access, p) != 'outside_planning_section'
                   for p in (first, second, pin)):
                continue
            ranges = tuple((p.start_byte, p.end_byte) for p in ordered[:-1] if source(p) == key)
            with self._lock:
                if self._reservation(key, (*ranges, (pin.start_byte, pin.end_byte))) is not None:
                    return (*ordered[:-1], pin)
        return ordered

    def balance_window_shortlist(self, ordered, alternatives, *, matched_terms, source_frequencies, priority=()):
        """Use an existing slot for a new match when the same revision is at its byte limit."""
        from collections import Counter, defaultdict

        def source_key(pin):
            return pin.source_artifact_id, pin.source_revision_id, pin.content_sha256

        def bounds(pin):
            return pin.start_byte, pin.end_byte

        groups, candidates = defaultdict(list), defaultdict(list)
        for index, pin in enumerate(ordered):
            groups[source_key(pin)].append((index, pin))
        for pin in alternatives:
            candidates[source_key(pin)].append(pin)

        updated = list(ordered)
        with self._lock:
            for key, group in groups.items():
                if not candidates[key] or len(group) < 2:
                    continue
                signatures = [(pin.evidence_ref_id in priority, frozenset(matched_terms[pin.evidence_ref_id]))
                              for _, pin in group]
                tier_counts = defaultdict(Counter)
                for tier, terms in signatures:
                    tier_counts[tier].update(terms)
                # Keep every already-matched term in its original priority tier.
                replaceable = [(slot, tier) for (slot, _), (tier, terms) in zip(group, signatures, strict=True)
                    if all(tier_counts[tier][term] > 1 for term in terms)]
                ranges = tuple(bounds(pin) for _, pin in group)
                if not replaceable or self._reservation(key, ranges) is None:
                    continue
                represented = set().union(*(terms for _, terms in signatures))
                ranked = []
                for candidate in candidates[key]:
                    new_terms = matched_terms[candidate.evidence_ref_id] - represented
                    if new_terms:
                        ranked.append((min(source_frequencies[term] for term in new_terms), candidate))

                for _, candidate in sorted(ranked, key=lambda entry: entry[0]):
                    if self._reservation(key, (*ranges, bounds(candidate))) is not None:
                        continue
                    tier = candidate.evidence_ref_id in priority
                    for slot, slot_tier in reversed(replaceable):
                        if slot_tier != tier:
                            continue
                        replacement = tuple(bounds(candidate if index == slot else pin) for index, pin in group)
                        if self._reservation(key, replacement) is not None:
                            updated[slot] = candidate
                            break
                    else:
                        continue
                    break
        return tuple(updated)

    def coalesce_section_tails(self, ordered, tails, *, matched_terms, priority=()):
        """Replace two shortlisted adjacent ranges with their one published proof."""
        from collections import defaultdict

        groups = defaultdict(list)
        for index, pin in enumerate(ordered):
            groups[pin.source_artifact_id, pin.source_revision_id, pin.content_sha256].append((index, pin))
        updated, replacements = {}, {}
        with self._lock:
            for tail in tails:
                key = tail.source_artifact_id, tail.source_revision_id, tail.content_sha256
                group = groups.get(key, ())
                tier = tail.evidence_ref_id in priority
                sides = [(index, pin) for index, pin in group if index not in updated
                         and (pin.evidence_ref_id in priority) == tier
                         and tail.start_byte <= pin.start_byte < pin.end_byte <= tail.end_byte
                         and (pin.start_byte == tail.start_byte or pin.end_byte == tail.end_byte)]
                if len(sides) != 2:
                    continue
                (left_index, left), (right_index, right) = sorted(sides, key=lambda entry: entry[1].start_byte)
                if ((left.start_byte, left.end_byte, right.end_byte)
                        != (tail.start_byte, right.start_byte, tail.end_byte)
                        or not (matched_terms[left.evidence_ref_id] | matched_terms[right.evidence_ref_id])
                        <= matched_terms[tail.evidence_ref_id]):
                    continue
                ranges = [(tail.start_byte, tail.end_byte)]
                ranges.extend((pin.start_byte, pin.end_byte) for index, pin in group
                              if index not in (left_index, right_index))
                if self._reservation(key, ranges) is None:
                    continue
                first, second = sorted((left_index, right_index))
                updated[first], updated[second] = tail, None
                replacements[left.evidence_ref_id] = replacements[right.evidence_ref_id] = tail.evidence_ref_id
        result = (updated.get(index, pin) for index, pin in enumerate(ordered))
        return tuple(pin for pin in result if pin is not None), replacements

    def reserve(self, artifact, revision, proof, body_size) -> bool:
        return self._reserve(artifact, revision, proof, body_size, allow_replay=False) is True

    __call__ = reserve

    def reserve_with_replay(self, artifact, revision, proof, body_size) -> bool | None:
        """Reserve a transfer with room for replay. None requires a single read."""
        return self._reserve(artifact, revision, proof, body_size, allow_replay=True)

    def _reserve(self, artifact, revision, proof, body_size, *, allow_replay):
        if not is_recap_artifact(artifact) and not self._register_page(artifact, revision, body_size):
            return True
        key = artifact.source_artifact_id, revision.source_revision_id, revision.content_sha256
        width = proof.end_byte - proof.start_byte
        with self._lock:
            reservation = self._reservation(key, ((proof.start_byte, proof.end_byte),), body_size=body_size)
            if reservation is None:
                return False
            if allow_replay and reservation[0] + width >= body_size:
                return None
            self._charged[key], self._covered[key] = reservation
            return True


def is_registered_recap(item):
    return (is_recap_artifact(item.source_artifact)
            and item.origin is not None and item.origin.namespace == 'dungeonbuddy.app-recap-source.v1')


def _recap_search_sources(prepared, pairs, user_text):
    from collections import defaultdict
    from ...services.native_source_candidate_scope import explicit_source_pairs

    if not pairs:
        return {}, {}, {}, {}
    recaps, sources, displays, published, section_tails = {}, {}, {}, {}, defaultdict(list)
    for item in prepared.admitted_source_metadata:
        revision = item.source_revision
        pair = (item.source_artifact.source_artifact_id, revision.source_revision_id)
        if pair not in pairs or not is_recap_artifact(item.source_artifact):
            continue
        recaps[pair] = item
        if not user_text:
            continue
        passage_refs, publication_complete = [], None
        for ref in sorted(item.evidence_ref_ids):
            for metadata in _recap_annotations(prepared.access, ref):
                if metadata.get('context_type') == 'recap_passage':
                    passage_refs.append(ref)
                elif metadata.get('context_type') == SECTION_TAIL_RECAP_PASSAGE:
                    section_tails[pair].append(ref)
                elif metadata.get('context_type') == 'recap_passage_coverage':
                    publication_complete = metadata.get('complete') is True
        if publication_complete is not None or passage_refs:
            published[pair] = (item, tuple(dict.fromkeys(passage_refs)), publication_complete is True)
            continue
        if not is_registered_recap(item):
            continue
        name, session, campaign = prepared.source_presentation.get((*pair, revision.content_sha256), (None, None, None))
        if name and name != 'Source name unavailable' and isinstance(session, int) and campaign:
            sources[pair] = item
            displays[pair] = {'label': name}
    named = explicit_source_pairs(user_text, displays) if user_text else ()
    return recaps, {pair: sources[pair] for pair in sorted(named)}, published, section_tails


def _published_term_matches(access, candidates, tokens):
    """Page through Core pins in one read scope before selecting any prose."""
    waves = MAX_NATIVE_TEXT_PASSAGE_WAVES
    limit = MAX_NATIVE_SPAN_SEARCH_CANDIDATES * waves
    batches = batched(candidates, limit)
    first = search_admitted_native_spans(access, next(batches), tokens,
        transfer_waves=waves, max_matches=limit)
    if len(candidates) <= limit:
        return first.matches, first.complete

    matches = list(first.matches)
    complete = first.complete
    for batch in batches:
        result = search_admitted_native_spans(access, batch, tokens,
            transfer_waves=waves, max_matches=limit)
        if (result.graph_revision_id != first.graph_revision_id
                or result.source_authority_epoch != first.source_authority_epoch):
            raise ValueError("Core term search crossed a source snapshot")
        matches.extend(result.matches)
        complete &= result.complete
    # Preserve the default Core search order across batches for scoped navigation.
    matches.sort(key=lambda match: -len(match.matched_terms))
    return tuple(matches), complete


def _search_published_recaps(prepared, scoped_access, sources, user_text, *, source_scope_text=None,
                             recap_session_cutoff=None, balance_recap_window=False, section_tails=None,
                             reserve_transfer=None):
    """Choose proper Page and recap ranges using Core term hits before acquiring any text."""
    from collections import Counter
    from itertools import zip_longest
    from dungeonmind.contracts.vnext.native_source import (
        MAX_NATIVE_SPAN_SEARCH_MATCHES,
        MAX_NATIVE_SPAN_SEARCH_TERMS,
    )
    from application_state.agent_conversation.corpus_source_search import terms
    from ...services.native_source_candidate_scope import (
        as_of_passage_handles, chronological_passage_handles, opening_named_passages, rare_named_section_handles,
    )

    if not user_text:
        return (), True
    query = terms(user_text)
    tokens = tuple(term for term in query if len(term) <= 64)[:MAX_NATIVE_SPAN_SEARCH_TERMS]
    incomplete = len(tokens) != len(query)
    displays, positions, by_ref = {}, {}, {}
    for pair, (source, refs, complete) in sources.items():
        presentation = prepared.source_presentation.get((*pair, source.source_revision.content_sha256))
        if presentation is not None:
            _, session, campaign = presentation
            if isinstance(session, int) and campaign:
                positions[pair] = (campaign, session)
                displays[pair] = dict(kind='recap', status='available', origin_matches_current_metadata=True,
                                      campaign_id=campaign, session_id=f'session-{session}')
        by_ref.update((ref, source) for ref in refs)
        incomplete |= not complete or not refs
    if not tokens or not by_ref:
        return (), True
    ordered_sources = sorted(sources, key=lambda pair: (positions.get(pair, ('', -1)), pair))
    candidates = tuple(ref for wave in zip_longest(*(sources[pair][1] for pair in ordered_sources))
                       for ref in wave if ref is not None)
    matches, complete_search = _published_term_matches(scoped_access, candidates, tokens)
    hits = {match.pin.evidence_ref_id: set(match.matched_terms) for match in matches}
    addresses = {match.pin.evidence_ref_id: (match.pin.source_artifact_id, match.pin.source_revision_id)
                 for match in matches}
    scope_text = source_scope_text or user_text
    priority, explicit_route = chronological_passage_handles(scope_text, hits, addresses, displays)
    if not priority and not explicit_route and recap_session_cutoff is None:
        # Rank across all authorized batches before transfer constraints.
        matches = rank_native_span_matches(matches)
    budget = reserve_transfer if isinstance(reserve_transfer, NativeRecapTransferBudget) else None
    eligible = tuple(match for match in matches if budget.allows_pin(match.pin)
                     or budget.can_reuse_pin(match.pin)) if budget else matches
    over_limit = len(eligible) > MAX_NATIVE_SPAN_SEARCH_MATCHES
    if priority and over_limit and not explicit_route:
        # Inferred chronology breaks ties when the passage limit forces a choice.
        prioritized = sorted(eligible, key=lambda match: (
            -len(match.matched_terms), match.pin.evidence_ref_id not in priority,
        ))
        priority = ()
    else:
        if not priority and over_limit:
            priority = rare_named_section_handles(user_text, hits)
            if not explicit_route and recap_session_cutoff is None:
                priority |= opening_named_passages(scope_text, eligible, hits, addresses, displays)
        prioritized = (sorted(eligible, key=lambda match: match.pin.evidence_ref_id not in priority)
                       if priority else eligible)
    shortlist = tuple(match.pin for match in prioritized[:MAX_NATIVE_SPAN_SEARCH_MATCHES])
    fallback = {}
    if budget:
        sibling_priority = priority if over_limit or priority else rare_named_section_handles(user_text, hits)
        shortlist = budget.prioritize_shortlist(shortlist, priority=sibling_priority, matched_terms=hits)
        if over_limit:
            selected_refs = {pin.evidence_ref_id for pin in shortlist}
            shortlist = budget.refill_shortlist(shortlist,
                (match.pin for match in prioritized if match.pin.evidence_ref_id not in selected_refs),
                priority=priority, matched_terms=hits if recap_session_cutoff is not None else None)
            if not explicit_route and recap_session_cutoff is None:
                chosen = {p.evidence_ref_id for p in shortlist}
                extended = budget.prefer_continuation(shortlist,
                    (m.pin for m in prioritized if m.pin.evidence_ref_id not in chosen),
                    hits=hits, priority=priority, access=scoped_access)
                if extended != shortlist:
                    donor = shortlist[-1].evidence_ref_id
                    coverage = {p.evidence_ref_id for p in extended if hits[donor] <= hits[p.evidence_ref_id]}
                    fallback = {'continuation_fallback': (donor, coverage)}
                    shortlist = extended
            if balance_recap_window and recap_session_cutoff is not None and not explicit_route:
                window = as_of_passage_handles(scope_text, hits, addresses, displays)
                if window:
                    chosen = {pin.evidence_ref_id for pin in shortlist}
                    alternatives = tuple(match.pin for match in eligible
                        if match.pin.evidence_ref_id in window and match.pin.evidence_ref_id not in chosen)
                    frequencies = _source_match_counts(hits, addresses)
                    balanced = budget.balance_window_shortlist(shortlist, alternatives,
                        matched_terms=hits, source_frequencies=frequencies, priority=priority) if alternatives else shortlist
                    if balanced == shortlist and section_tails:
                        counts = Counter(addresses[pin.evidence_ref_id] for pin in shortlist)
                        pairs = {addresses[ref] for ref in window if counts[addresses[ref]] > 1}
                        tails = {ref: pair for pair in sorted(pairs & section_tails.keys()) for ref in section_tails[pair]}
                        if tails:
                            extra, complete = _search_window_section_tails(scoped_access, tokens, tails,
                                scope_text=scope_text, hits=hits, addresses=addresses, displays=displays)
                            incomplete |= not complete
                            for match in extra:
                                ref = match.pin.evidence_ref_id
                                pair = tails[ref]
                                by_ref[ref] = sources[pair][0]
                                hits[ref] = set(match.matched_terms)
                                addresses[ref] = pair
                            if extra:
                                tail_pins = tuple(match.pin for match in extra)
                                balanced = budget.balance_window_shortlist(shortlist, tail_pins,
                                    matched_terms=hits, source_frequencies=_source_match_counts(hits, addresses),
                                    priority=priority)
                                if balanced == shortlist:
                                    balanced, replacements = budget.coalesce_section_tails(shortlist, tail_pins,
                                        matched_terms=hits, priority=priority)
                                    if replacements:
                                        fallback = {'section_tail_fallback': (tuple(pin.evidence_ref_id for pin in shortlist), replacements)}
                    shortlist = balanced
    selected = tuple(pin.evidence_ref_id for pin in shortlist)
    incomplete |= not complete_search or len(selected) != len(matches)
    if not selected:
        return (), incomplete
    passages, complete = _open_recap_passages(prepared, scoped_access, by_ref, selected,
        reserve_transfer=reserve_transfer, **fallback)
    return passages, incomplete or not complete


def _source_match_counts(hits, addresses):
    from collections import defaultdict

    by_term = defaultdict(set)
    for ref, terms in hits.items():
        for term in terms:
            by_term[term].add(addresses[ref])
    return {term: len(pairs) for term, pairs in by_term.items()}


def _search_window_section_tails(access, tokens, offered_tails, *, scope_text, hits, addresses, displays):
    """Check up to one term wave against the window the primary search proved."""
    from dungeonmind.contracts.vnext.native_source import MAX_NATIVE_SPAN_SEARCH_CANDIDATES
    from ...services.native_source_candidate_scope import as_of_passage_handles

    requested = tuple(offered_tails)[:MAX_NATIVE_SPAN_SEARCH_CANDIDATES]
    try:
        result = search_admitted_native_spans(access, requested, tokens, max_matches=len(requested))
    except PersistenceUnavailableError:
        return (), False
    extra = {}
    for match in result.matches:
        pin = match.pin
        if offered_tails.get(pin.evidence_ref_id) != (pin.source_artifact_id, pin.source_revision_id):
            raise ValueError('Section tail nomination differs from its published source')
        extra[pin.evidence_ref_id] = set(match.matched_terms)
    confirmed = as_of_passage_handles(scope_text, hits, addresses | offered_tails, displays, additional_hits=extra)
    return (tuple(match for match in result.matches if match.pin.evidence_ref_id in confirmed),
            result.complete and len(requested) == len(offered_tails))


def _capture_named_recap_passages(prepared, scoped_access, sources, user_text, *,
                                  source_scope_text=None, reserve_transfer=None):
    # Explicit names establish scope only. Legacy supports have no publication
    # coverage proof, even when every matching passage was available.
    excluded = {SUBSTANTIVE_EXTENT, SECTION_TAIL_RECAP_PASSAGE, ADJACENT_RECAP_PASSAGE}
    candidates = {
        pair: (source, tuple(sorted(ref for ref in source.evidence_ref_ids
                                    if not _recap_context_types(scoped_access, ref) & excluded)), False)
        for pair, source in sources.items()
    }
    return _search_published_recaps(
        prepared, scoped_access, candidates, user_text, source_scope_text=source_scope_text,
        reserve_transfer=reserve_transfer,
    )


def _open_recap_passages(prepared, scoped_access, by_ref, order, *, reserve_transfer=None,
                         section_tail_fallback=None, continuation_fallback=None):
    reuse = getattr(reserve_transfer, "reuse_transfer", None)
    options = {"reuse_transfer": reuse} if reuse is not None else {}
    batch = open_admitted_native_evidence_spans(scoped_access, order, reserve_transfer=reserve_transfer, **options)
    opened = batch.passages
    if continuation_fallback:
        donor, coverage = continuation_fallback
        if opened[-1] is None or not any(ref in coverage and passage is not None
                                        for ref, passage in zip(order, opened, strict=True)):
            retry = open_admitted_native_evidence_spans(scoped_access, (donor,), reserve_transfer=reserve_transfer, **options)
            if retry.passages[0] is not None:
                opened = (*opened[:-1], retry.passages[0])
    if section_tail_fallback and any(passage is None for passage in opened):
        # Recover only the donors of an unavailable compound. Keep the original
        # offer order and let Core charge the same reservation on the retry.
        original_order, replacements = section_tail_fallback
        by_id = dict(zip(order, opened, strict=True))
        retry = tuple(ref for ref in original_order if ref in replacements and by_id[replacements[ref]] is None)
        if retry:
            recovered = open_admitted_native_evidence_spans(scoped_access, retry, reserve_transfer=reserve_transfer, **options)
            by_id.update(zip(retry, recovered.passages, strict=True))
            available = {ref: tail for ref, tail in replacements.items() if by_id[tail] is not None}
            effective_order = dict.fromkeys(available.get(ref, ref) for ref in original_order)
            opened = tuple(by_id.get(ref) for ref in effective_order)
    passages, extents = [], set()
    for passage in opened:
        if passage is None or not passage.text.strip():
            continue
        pin = passage.pin
        extent = (pin.source_artifact_id, pin.source_revision_id, pin.start_byte, pin.end_byte)
        if extent not in extents:
            extents.add(extent)
            passages.append(_registered_recap_passage(prepared, by_ref[pin.evidence_ref_id], passage))
    return tuple(passages), batch.complete and all(passage is not None for passage in batch.passages)


def _open_event_recap_passages(prepared, published, events, opened, *, reserve_transfer=None):
    """Find containing published proofs for Event hits absent from lexical results."""
    opened_by_source = {}
    for catalog, _ in opened:
        pin = catalog.span_pin
        opened_by_source.setdefault((pin.source_artifact_id, pin.source_revision_id), []).append(pin)
    pending = {}
    for event in events.passages:
        pair = event.source_artifact_id, event.source_revision_id
        if pair in published and not any(
            pin.start_byte <= event.start_byte < event.end_byte <= pin.end_byte
            for pin in opened_by_source.get(pair, ())
        ):
            pending.setdefault(pair, []).append(event)
    if not pending:
        return ()

    access = prepared.access
    keys, by_ref = [], {}
    limit = MAX_NATIVE_TEXT_PASSAGE_BATCH_SPANS * MAX_NATIVE_TEXT_PASSAGE_WAVES
    for pair in pending:
        source, refs, _ = published[pair]
        for ref in refs[:limit - len(keys)]:
            evidence = access.parsed.get_evidence(ref)
            keys.append((*pair, evidence.source_span_ref_id))
            by_ref[ref] = source
        if len(keys) == limit:
            break
    if not keys:
        return ()
    with access.source_view.read_scope() as view:
        load_proofs = getattr(view, 'get_native_span_metadata', None)
        if load_proofs is None:
            return ()
        selected = {}
        for key, record in zip(keys, load_proofs(keys), strict=True):
            if record is None:
                continue
            proof = record.proof
            width = proof.end_byte - proof.start_byte
            if not 0 < width < record.body_size:
                continue
            for event in pending[key[:2]]:
                if proof.start_byte <= event.start_byte < event.end_byte <= proof.end_byte:
                    choice = (width, proof.start_byte, proof.evidence_ref_id)
                    previous = selected.get(event)
                    if previous is None or choice < previous:
                        selected[event] = choice
        order = tuple(dict.fromkeys(selected[event][2] for event in events.passages if event in selected))
        if not order:
            return ()
        passages, _ = _open_recap_passages(
            prepared, replace(access, source_view=view), by_ref, order,
            reserve_transfer=reserve_transfer,
        )
        return passages


def _recap_annotations(access, evidence_ref_id):
    for entry in access.parsed.get_evidence(evidence_ref_id).domain_metadata:
        if (entry.schema_term == 'dungeonbuddy.domain_metadata:world_context_v1'
                and isinstance(entry.payload, Mapping)):
            yield entry.payload


def _recap_context_types(access, evidence_ref_id):
    return {kind for metadata in _recap_annotations(access, evidence_ref_id)
            if isinstance(kind := metadata.get('context_type'), str)}


def _recap_passage_planning(access, pin):
    for metadata in _recap_annotations(access, pin.evidence_ref_id):
        if (metadata.get('context_type') in ('recap_passage', ADJACENT_RECAP_PASSAGE, SECTION_TAIL_RECAP_PASSAGE)
                and isinstance(metadata.get('planned'), bool)):
            return 'planned' if metadata['planned'] else 'outside_planning_section'
    return 'unknown'


def _direct_recap_refs(fresh, source):
    published, legacy, adjacent = [], [], []
    has_extent = False
    for ref in sorted(source.evidence_ref_ids):
        kinds = _recap_context_types(fresh.access, ref)
        if SUBSTANTIVE_EXTENT in kinds:
            has_extent = True
            continue
        if SECTION_TAIL_RECAP_PASSAGE in kinds:
            continue
        if ADJACENT_RECAP_PASSAGE in kinds:
            adjacent.append(ref)
            continue
        if 'recap_passage' in kinds:
            published.append(ref)
        legacy.append(ref)
    # No support can be charged safely without a declared substantive extent.
    return published, legacy if has_extent else [], adjacent


def _direct_term_searches(access, references, token_batches):
    for refs in batched(references, MAX_NATIVE_SPAN_SEARCH_CANDIDATES):
        for tokens in token_batches:
            yield search_admitted_native_spans(access, refs, tokens, max_matches=len(refs))


def _direct_term_matches(access, references, token_batches):
    for search in _direct_term_searches(access, references, token_batches):
        yield from search.matches


def _nominate_adjacent_recap_prefix(access, adjacent, source_key, refused, token_batches, budget):
    candidates = {}
    for ref in adjacent:
        for tag in _recap_annotations(access, ref):
            if tag.get('context_type') != ADJACENT_RECAP_PASSAGE:
                continue
            parent = tag.get('parent_start_byte'), tag.get('parent_end_byte')
            start, end = tag.get('start_byte'), tag.get('end_byte')
            if (all(type(value) is int for value in (*parent, start, end)) and parent in refused
                    and budget.allows_adjacent_prefix(source_key, start, end)):
                candidates[ref] = start, end
                break
    best = None
    for match in _direct_term_matches(access, candidates, token_batches):
        pin = match.pin
        if (candidates.get(pin.evidence_ref_id) != (pin.start_byte, pin.end_byte)
                or (pin.source_artifact_id, pin.source_revision_id, pin.content_sha256) != source_key):
            raise ValueError('Adjacent recap nomination differs from its published geometry')
        rank = pin.end_byte - pin.start_byte, pin.start_byte, pin.evidence_ref_id
        if match.matched_terms and (best is None or rank < best[0]):
            best = rank, pin
    return None if best is None else best[1]


@dataclass(frozen=True)
class _DirectRecapNomination:
    pin: NativeTextSpanPin
    captured: NativeTextPassage | None
    fallback: NativeTextSpanPin | None = None

    def reusable_passage(self):
        if self.captured is not None and self.captured.pin == self.pin:
            return self.captured
        return None

    def resolve(self, opened):
        if opened is None:
            return self.captured
        if opened.pin != self.pin:
            raise ValueError('Direct recap passage differs from its exact nomination')
        return opened


def _open_direct_recap_nominations(access, nominations, *, reserve_transfer, budget, deferred_refs=frozenset()):
    refs = tuple(row.pin.evidence_ref_id for row in nominations)
    reuse = getattr(budget, "reuse_transfer", None)
    options = {"reuse_transfer": reuse} if reuse is not None else {}
    opened = open_admitted_native_evidence_spans(access, refs, reserve_transfer=reserve_transfer, **options).passages
    results, fallbacks = [], []
    for index, (row, passage) in enumerate(zip(nominations, opened, strict=True)):
        results.append(row.resolve(passage))
        if (passage is None and row.fallback is not None and refs[index] not in deferred_refs
                and budget.allows_pin(row.fallback)):
            fallbacks.append((index, row.fallback))
    if fallbacks:
        reopened = open_admitted_native_evidence_spans(access, tuple(pin.evidence_ref_id for _, pin in fallbacks),
            reserve_transfer=reserve_transfer, **options).passages
        for (index, pin), passage in zip(fallbacks, reopened, strict=True):
            results[index] = _DirectRecapNomination(pin, None).resolve(passage)
    return results


def _direct_recap_term_batches(fresh, source_key, query):
    _, session, _ = fresh.source_presentation.get(source_key, ('', 'unestablished', None))
    locator_terms = {'session', 'recap'} if isinstance(session, int) else set()
    if isinstance(session, int):
        locator_terms.add(str(session))
    tokens = tuple(sorted(query - locator_terms or query))
    if (not tokens or len(tokens) > MAX_NATIVE_SPAN_SEARCH_TERMS * MAX_NATIVE_TEXT_PASSAGE_WAVES
            or any(len(term) > 64 for term in tokens)):
        return ()
    return tuple(batched(tokens, MAX_NATIVE_SPAN_SEARCH_TERMS))


def _complete_recap_term_batch(access, term_batches, slots, *, trace):
    if len(slots) < 2:
        return {}
    owner = {ref: slot for slot, refs in slots for ref in refs}
    if len(owner) != sum(len(refs) for _, refs in slots):
        return {}
    refs = tuple(owner)
    matches = {slot: [] for slot, _ in slots}
    phase = getattr(trace, 'phase', None)
    with phase('native_direct_recap_term_group') if phase is not None else nullcontext() as span:
        requests = 0
        complete = False
        try:
            for terms in term_batches:
                requests += 1
                search = search_admitted_native_spans(access, refs, terms, max_matches=len(refs))
                if not search.complete or search.scanned_spans != len(refs):
                    return {}
                # Core's stable term rank preserves each recap's candidate order.
                for match in search.matches:
                    slot = owner.get(match.pin.evidence_ref_id)
                    if slot is None:
                        return {}
                    matches[slot].append(match)
            complete = True
            return matches
        except (PersistenceIntegrityError, ValueError):
            return {}  # Revisit each slot through the existing scoped search.
        finally:
            if span is not None:
                trace.complete_phase(span, status='ok' if complete else 'unavailable',
                    attributes={'source_count': len(slots), 'count': requests})


def _prefetch_direct_recap_matches(fresh, query, recaps, *, trace=None):
    by_terms = {}
    for index, key, _source, published, _adjacent in recaps:
        term_batches = _direct_recap_term_batches(fresh, key, query)
        # A partial prefetch would mask later matches. Larger sources
        # use the same paged nomination as an individual read.
        if term_batches and len(published) <= MAX_NATIVE_SPAN_SEARCH_CANDIDATES:
            by_terms.setdefault(term_batches, []).append((index, published))
    prefetched = {}
    for term_batches, slots in by_terms.items():
        wave, size = [], 0
        for entry in slots:
            width = len(entry[1])
            if size + width > MAX_NATIVE_SPAN_SEARCH_CANDIDATES:
                prefetched.update(_complete_recap_term_batch(fresh.access, term_batches, wave, trace=trace))
                wave, size = [], 0
            wave.append(entry)
            size += width
        prefetched.update(_complete_recap_term_batch(fresh.access, term_batches, wave, trace=trace))
    return prefetched


def _overview_nomination(access, source_key, published, budget):
    """After a complete topical miss, choose one bounded narrative span by metadata."""
    refs = {access.parsed.evidence_by_id[ref].source_span_ref_id: ref for ref in published}
    if None in refs or len(refs) != len(published):
        return None
    keys = [(*source_key[:2], span) for span in refs]
    choices = []
    for key, record in zip(keys, access.source_view.get_native_span_metadata(keys), strict=True):
        if record is None:
            continue
        proof = record.proof
        if (proof.evidence_ref_id != refs[key[2]] or proof.span_id != key[2]
                or (record.artifact.source_artifact_id, record.revision.source_revision_id,
                    record.revision.content_sha256) != source_key):
            raise ValueError('Overview passage differs from the selected recap')
        pin = _recap_span_pin(record.artifact, record.revision, proof)
        width = pin.end_byte - pin.start_byte
        if (0 <= pin.start_byte < pin.end_byte <= record.body_size
                and width < record.body_size and width <= MAX_NATIVE_TEXT_PASSAGE_BYTES
                and _recap_passage_planning(access, pin) == 'outside_planning_section'
                and budget.allows_pin(pin)):
            choices.append(pin)
    if not choices:
        return None
    # Favor substantial context over title fragments. Core reopens and verifies the exact pin.
    best = min(choices, key=lambda pin: (pin.start_byte - pin.end_byte, pin.start_byte, pin.evidence_ref_id))
    return _DirectRecapNomination(best, None)


def _nominate_direct_recap(fresh, source, query, published, *, budget=None, captured_passages=None,
                           pending_section_handles=frozenset(), adjacent=(), prefetched_matches=None,
                           fallback_query=None, overview_sessions=()):
    revision = source.source_revision
    source_key = source.source_artifact.source_artifact_id, revision.source_revision_id, revision.content_sha256
    term_batches = _direct_recap_term_batches(fresh, source_key, query)
    if not term_batches:
        return None
    if overview_sessions and isinstance(budget, NativeRecapTransferBudget) and is_registered_recap(source):
        _, session, campaign = fresh.source_presentation.get(source_key, (None, None, None))
        if campaign and session in overview_sessions:
            if prefetched_matches is None:
                searches = tuple(_direct_term_searches(fresh.access, published, term_batches))
                prefetched_matches = tuple(m for search in searches for m in search.matches)
                if (not all(search.complete for search in searches)
                        or sum(search.scanned_spans for search in searches) != len(published) * len(term_batches)):
                    if not prefetched_matches:
                        return None
            if not prefetched_matches:
                return _overview_nomination(fresh.access, source_key, published, budget)
    if prefetched_matches is None and fallback_query:
        searches = tuple(_direct_term_searches(fresh.access, published, term_batches))
        prefetched_matches = tuple(match for search in searches for match in search.matches)
        # A filtered or partial lookup is not a verified miss. Preserve any
        # original hits, including ones the transfer budget will later reject.
        all_scanned = sum(search.scanned_spans for search in searches) == len(published) * len(term_batches)
        if all_scanned and not prefetched_matches and all(search.complete for search in searches):
            fallback_batches = _direct_recap_term_batches(fresh, source_key, fallback_query)
            prefetched_matches = _direct_term_matches(fresh.access, published, fallback_batches)
    if prefetched_matches is None:
        prefetched_matches = _direct_term_matches(fresh.access, published, term_batches)
    pins = {}
    matched_terms = {}
    for match in prefetched_matches:
        key = match.pin.evidence_ref_id
        if pins.setdefault(key, match.pin) != match.pin:
            raise ValueError('Direct recap nomination changed between term batches')
        matched_terms.setdefault(key, set()).update(match.matched_terms)
    eligible = dict.fromkeys(key for key in matched_terms if budget is None or budget.allows_pin(pins[key])
        or (isinstance(budget, NativeRecapTransferBudget) and budget.can_reuse_pin(pins[key]))
        or (budget.covers_pin(pins[key]) and _captured_direct_recap_passage(fresh, pins[key], captured_passages) is not None))

    def rank(key):
        pin = pins[key]
        return len(matched_terms[key]), pin.end_byte - pin.start_byte, -pin.start_byte

    winner = max(eligible, key=rank, default=None)
    if winner is None:
        return None
    incumbent = pins[winner]
    captured = _captured_direct_recap_passage(fresh, incumbent, captured_passages)
    if captured is not None and budget is not None and not budget.covers_pin(incumbent):
        captured = None
    if budget is not None:
        if captured is not None and pending_section_handles:
            catalog, _ = captured_passages[winner]
            section, = catalog.sections
            if native_body_handle(catalog.catalog_sha256, section.section_id) in pending_section_handles:
                # The ballot still owns the exact incumbent section as a
                # separate read. Add nearby text with a new literal match.
                reused_terms = set().union(*(matched_terms[key] for key in eligible if budget.covers_pin(pins[key])
                    and _captured_direct_recap_passage(fresh, pins[key], captured_passages) is not None))
                alternatives = []
                for key in eligible:
                    novel = len(matched_terms[key] - reused_terms)
                    if novel and budget.coverage_relation(pins[key]) == (False, True):
                        count, width, start = rank(key)
                        alternatives.append((novel, count, -width, start, key))
                if alternatives:
                    return _DirectRecapNomination(pins[max(alternatives)[-1]], captured)

                # Preserve the qualified lead-in choices when the matches
                # add no new terms on the exact edge.
                winner = max((key for key in eligible if budget.mostly_uncovered_prefix(pins[key])),
                             key=rank, default=winner)
                if pins[winner] == incumbent and adjacent:
                    refused = {(pin.start_byte, pin.end_byte) for key, pin in pins.items() if key not in eligible}
                    if refused:
                        prefix = _nominate_adjacent_recap_prefix(fresh.access, adjacent, source_key,
                            refused, term_batches, budget)
                        if prefix is not None:
                            return _DirectRecapNomination(prefix, captured)
        elif captured is None:
            match_count, width, _ = rank(winner)
            alternative = winner
            if pending_section_handles and captured_passages:
                edges = set()
                for key in eligible:
                    pin = pins[key]
                    if (_captured_direct_recap_passage(fresh, pin, captured_passages) is not None
                            and budget.covers_pin(pin)):
                        catalog, _ = captured_passages[key]
                        section, = catalog.sections
                        if native_body_handle(catalog.catalog_sha256, section.section_id) in pending_section_handles:
                            edges.update((pin.start_byte, pin.end_byte))
                companions = (key for key in eligible if matched_terms[key] == matched_terms[winner]
                    and rank(key)[1] < width and (pins[key].start_byte in edges or pins[key].end_byte in edges)
                    and budget.coverage_relation(pins[key]) == (False, True))
                alternative = min(companions, key=lambda key: (rank(key)[1], pins[key].start_byte), default=winner)
            if alternative == winner and budget.coverage_relation(incumbent)[0]:
                disjoint = (key for key in eligible if len(matched_terms[key]) == match_count
                    and rank(key)[1] <= width and not budget.coverage_relation(pins[key])[0])
                alternative = min(disjoint, key=lambda key: (rank(key)[1], pins[key].start_byte), default=winner)
            if alternative != winner:
                return _DirectRecapNomination(pins[alternative], None, fallback=incumbent)
    return _DirectRecapNomination(pins[winner], captured)


def _captured_direct_recap_passage(fresh, pin, captured_passages):
    if not captured_passages:
        return None
    captured = captured_passages.get(pin.evidence_ref_id)
    if captured is None:
        return None
    catalog, text = captured
    if catalog.authority != fresh.authority or catalog.span_pin != pin:
        return None
    return NativeTextPassage(pin, text, catalog.source.proof_epoch, catalog.body_bytes)


def _ordinary_passages(fresh, sources, budget):
    from .native_source_coverage import admitted_supports

    if not isinstance(budget, NativeRecapTransferBudget):
        return {}
    supports = admitted_supports(fresh.access, sources)
    for item, _, size, _ in supports.values():
        if not budget._register_page(item.source_artifact, item.source_revision, size):
            raise ValueError("Unexpected ordinary source classification")
    return {key: row[1] for key, row in supports.items()}


def _read_selected_passage(fresh, source, user_text, *, reserve_transfer=None, captured_passages=None,
                           pending_section_handles=frozenset(), page_target=None):
    from application_state.agent_conversation.corpus_source_search import terms

    query = set(terms(user_text))
    if not query:
        return None
    fallback_query = None
    overview_sessions = ()
    if _registry_page(source):
        from .native_source_coverage import current_page_passages

        if not fresh.record_catalog or not isinstance(reserve_transfer, NativeRecapTransferBudget):
            return None
        pages, complete = current_page_passages(fresh, selected_source=source)
        if not complete:
            return None
        (_, candidates, size), = pages.values()
        if not reserve_transfer._register_page(source.source_artifact, source.source_revision, size):
            return None
        if page_target is not None and page_target.document_title.strip() and page_target.subject.strip():
            revision = source.source_revision
            key = source.source_artifact.source_artifact_id, revision.source_revision_id, revision.content_sha256
            title, _, _ = fresh.source_presentation.get(key, (None, None, None))
            if title and title != "Source name unavailable" and title.casefold() == page_target.document_title.strip().casefold():
                resolved = set(terms(f"{page_target.subject} {page_target.question}"))
                if resolved - query:
                    fallback_query = resolved
        adjacent = ()
    elif not is_recap_artifact(source.source_artifact):
        key = source.source_artifact.source_artifact_id, source.source_revision.source_revision_id
        candidates = _ordinary_passages(fresh, (source,), reserve_transfer).get(key, ())
        adjacent = ()
    else:
        published, legacy, adjacent = _direct_recap_refs(fresh, source)
        candidates = published or legacy
        if published and page_target is not None:
            overview_sessions = page_target.overview_sessions
    if not candidates:
        return None
    budget = reserve_transfer if isinstance(reserve_transfer, NativeRecapTransferBudget) else None
    nomination = _nominate_direct_recap(fresh, source, query, candidates, budget=budget,
        captured_passages=captured_passages, pending_section_handles=pending_section_handles,
        adjacent=adjacent, fallback_query=fallback_query, overview_sessions=overview_sessions)
    if nomination is None:
        return None
    passage = nomination.reusable_passage()
    if passage is None:
        passage, = _open_direct_recap_nominations(fresh.access, (nomination,),
            reserve_transfer=reserve_transfer, budget=budget)
    if passage is None:
        return None
    return _registered_recap_passage(fresh, source, passage)


def _registered_recap_passage(prepared, source, passage):
    from application_state.agent_conversation.native_corpus import build_published_recap_passage

    pin = passage.pin
    artifact, revision = source.source_artifact, source.source_revision
    if (pin.source_artifact_id, pin.source_revision_id, pin.content_sha256) != (
            artifact.source_artifact_id, revision.source_revision_id, revision.content_sha256):
        raise ValueError('Published recap passage changed its selected source')
    member = _captured_member(prepared, artifact, revision, evidence_ref_id=pin.evidence_ref_id,
        span_id=pin.span_id, start=pin.start_byte, end=pin.end_byte, digest=pin.slice_sha256,
        epoch=passage.source_authority_epoch)
    if not is_recap_artifact(artifact):
        from application_state.agent_conversation.native_corpus import build_published_page_passage

        return build_published_page_passage(prepared.authority, member, passage)
    return build_published_recap_passage(prepared.authority, member, passage,
        planning=_recap_passage_planning(prepared.access, pin))


@dataclass(frozen=True)
class _DirectSourceGroup:
    epoch: int
    results: tuple[tuple[NativeCorpusCatalogV1 | NativePublishedPassage, NativeCorpusExcerptV1] | None, ...]
    deferred_slots: frozenset[int] = frozenset()


def _reuse_record_checks(prepared, scope: ExitStack) -> None:
    if not getattr(prepared, "record_catalog", False):
        return
    database = getattr(prepared.repository, "record_database", None)
    if database is not None:
        # Catalog revalidation uses a separate read-only connection. Each
        # grant and release still gets a fresh authorized record snapshot.
        try:
            scope.enter_context(database.reuse_record_read_connection())
        except PersistenceUnavailableError:
            # Only setup is optional. Let each check open its own connection
            # inside the existing ordered read and recovery path.
            pass


class DirectNativeSourceBatch:
    """Resolve consecutive direct grants against the admitted source catalog."""

    # Even the widest allowed passage at every position must fit one Core wave.
    published_group_limit = min(MAX_NATIVE_TEXT_PASSAGE_BATCH_SPANS,
                                MAX_NATIVE_TEXT_PASSAGE_BATCH_BYTES // MAX_NATIVE_TEXT_PASSAGE_BYTES)
    worldbuilding_group_limit = published_group_limit

    def __init__(self, prepared, authority, scope, *, reserve_transfer=None, transfer_budget=None,
                 captured_passages=None, pending_section_handles=frozenset(), page_target=None):
        self.prepared = prepared
        self.authority = authority
        self.ordinary_budget = (transfer_budget or reserve_transfer or
                                NativeRecapTransferBudget(lambda: prepared.access))
        self.reserve_transfer = reserve_transfer
        self.transfer_budget = transfer_budget
        self.captured_passages = captured_passages
        self.pending_section_handles = pending_section_handles
        self.page_target = page_target
        reuse_connection = getattr(prepared.repository, "reuse_native_source_read_connection", None)
        if reuse_connection is not None:
            scope.enter_context(reuse_connection())
        _reuse_record_checks(prepared, scope)
        self.fresh_epoch = None

    def read(self, *, source_artifact_id, source_revision_id, content_sha256, user_text=''):
        with ExitStack() as read_scope:
            fresh = _refresh_native_context(
                self.prepared, authority=self.authority, principal=self.prepared.principal,
                scope=read_scope,
            )
            result = self._read_fresh(fresh, source_artifact_id, source_revision_id, content_sha256, user_text)
            check_record_source_release(fresh)
            return result

    def _eligible_source(self, fresh, key):
        return self._eligible_sources(fresh, (key,))[0]

    def _eligible_sources(self, fresh, keys):
        original_index = self.prepared.direct_source_index
        if any(key not in original_index for key in keys):
            raise ValueError("Direct source choice is absent from its original admitted catalogue")
        epoch = fresh.access.source_view.epoch
        if epoch == self.prepared.access.source_view.epoch:
            index = original_index
        else:
            if epoch != self.fresh_epoch:
                self.fresh_index = fresh.direct_source_index
                self.fresh_epoch = epoch
            index = self.fresh_index
        selected = tuple(index.get(key) for key in keys)
        # App edits can precede Core publication. Recheck the selected origins together.
        if not any(is_build_recap(getattr(item, "origin", None)) for item in selected):
            return selected
        denied = unavailable_pairs(fresh.authority.native_world_id, selected)
        return tuple(None if key[:2] in denied else item for key, item in zip(keys, selected, strict=True))

    def group_kind(self, key):
        source = self.prepared.direct_source_index.get(key)
        if source is None:
            return None
        if _registry_page(source):
            return None
        if source.source_artifact.source_classification == 'dungeonbuddy.source:worldbuilding':
            return 'worldbuilding'
        if is_registered_recap(source) and (self.reserve_transfer is None or self.transfer_budget is not None):
            return 'published_recap'
        return None

    def read_worldbuilding_group(self, keys, *, user_text='', trace=None) -> _DirectSourceGroup | None:
        if not 2 <= len(keys) <= self.worldbuilding_group_limit:
            raise ValueError('Direct Worldbuilding group exceeds its single-wave limit')
        try:
            return self._read_published_group(keys, user_text, trace=trace, ordinary=True)
        except (PersistenceIntegrityError, ValueError):
            return None  # Retry ordered passage reads with fresh access.

    def read_published_group(self, keys, *, user_text, trace=None) -> _DirectSourceGroup | None:
        """Read replayable slots together and leave single-only slots for fresh reads."""
        if not 2 <= len(keys) <= self.published_group_limit:
            raise ValueError("Direct recap group exceeds its single-wave limit")
        try:
            return self._read_published_group(keys, user_text, trace=trace)
        except (PersistenceIntegrityError, ValueError):
            # Replay in source order so earlier sources can settle even when
            # a later nomination or passage read fails.
            return None

    def _read_published_group(self, keys, user_text, *, trace, ordinary=False) -> _DirectSourceGroup | None:
        from application_state.agent_conversation.corpus_source_search import terms

        budget = self.ordinary_budget if ordinary else self.transfer_budget
        query = set(terms(user_text))
        result = [None] * len(keys)
        deferred_slots: set[int] = set()

        with ExitStack() as scope:
            fresh = _refresh_native_context(
                self.prepared, authority=self.authority, principal=self.prepared.principal, scope=scope,
            )
            recaps = []
            sources = self._eligible_sources(fresh, keys)
            if ordinary:
                if not query or any(source is None or _registry_page(source) or
                        source.source_artifact.source_classification != 'dungeonbuddy.source:worldbuilding'
                        for source in sources):
                    return None
                supports = _ordinary_passages(fresh, sources, budget)
            for index, (key, source) in enumerate(zip(keys, sources, strict=True)):
                if ordinary:
                    if key[:2] in supports:
                        recaps.append((index, key, source, supports[key[:2]], ()))
                    continue
                if source is None:
                    continue
                if not is_registered_recap(source):
                    return None
                published, _, adjacent = _direct_recap_refs(fresh, source)
                if not published:
                    return None  # Preserve the single-source legacy nomination.
                recaps.append((index, key, source, published, adjacent))
            selected_context = replace(fresh, _selected_metadata=tuple(row[2] for row in recaps))
            prefetched = _prefetch_direct_recap_matches(selected_context, query, recaps, trace=trace)
            selected = []
            for index, _, source, published, adjacent in recaps:
                nomination = _nominate_direct_recap(selected_context, source, query, published,
                    budget=budget, captured_passages=self.captured_passages,
                    pending_section_handles=self.pending_section_handles, adjacent=adjacent,
                    prefetched_matches=prefetched.get(index),
                    overview_sessions=self.page_target.overview_sessions if not ordinary and self.page_target else ())
                if nomination is not None:
                    passage = nomination.reusable_passage()
                    if passage is None:
                        selected.append((index, source, selected_context, nomination))
                    else:
                        result[index] = _registered_recap_passage(selected_context, source, passage)
            positions = {pin.evidence_ref_id: index for index, _, _, row in selected
                         for pin in (row.pin, row.fallback) if pin is not None}
            if len(positions) != len(selected) + sum(row.fallback is not None for _, _, _, row in selected):
                return None
            if selected:
                deferred_refs = set()

                def reserve_replayable(artifact, revision, proof, body_size):
                    reserved = budget.reserve_with_replay(artifact, revision, proof, body_size)
                    if reserved is None:
                        deferred_refs.add(proof.evidence_ref_id)
                    return reserved is True

                passages = _open_direct_recap_nominations(
                    fresh.access, tuple(row for _, _, _, row in selected),
                    reserve_transfer=reserve_replayable if budget is not None else None,
                    budget=budget, deferred_refs=deferred_refs,
                )
                deferred_slots.update(positions[ref] for ref in deferred_refs)
                for (index, source, selected_context, _), passage in zip(selected, passages, strict=True):
                    if index not in deferred_slots and passage is not None:
                        result[index] = _registered_recap_passage(selected_context, source, passage)
        # A single fresh epoch brackets the whole group. Never settle a result
        # produced across a binding or authority change.
        epoch = fresh.access.source_view.epoch
        if not self.group_is_current(epoch):
            return None
        return _DirectSourceGroup(epoch, tuple(result), frozenset(deferred_slots))

    def group_is_current(self, epoch: int) -> bool:
        with refresh_native_text_source_access_scope(
            repository=self.prepared.repository, context=self.prepared.access,
        ) as current:
            if current.source_view.epoch != epoch:
                return False
        if self.prepared.resolve_identity(self.authority.managed_world_id) != self.prepared.binding:
            raise ValueError('Native source ownership changed during the selected source read')
        _guest_access(self.prepared.principal, self.authority.managed_world_id)
        return True

    def _read_fresh(self, fresh, source_artifact_id, source_revision_id, content_sha256, user_text):
        key = (source_artifact_id, source_revision_id, content_sha256)
        eligible = self._eligible_source(fresh, key)
        if eligible is None:
            return None  # Revoked or unavailable; never substitute a different source.
        # Nomination and citation naming need metadata for this exact source only.
        fresh = replace(fresh, _selected_metadata=(eligible,))
        budget = (self.reserve_transfer if _registry_page(eligible) or is_recap_artifact(eligible.source_artifact)
                  else self.ordinary_budget)
        result = _read_selected_passage(fresh, eligible, user_text, reserve_transfer=budget,
            captured_passages=self.captured_passages, pending_section_handles=self.pending_section_handles,
            page_target=self.page_target)
        if fresh.resolve_identity(self.authority.managed_world_id) != fresh.binding:
            raise ValueError('Native source ownership changed during the selected passage read')
        _guest_access(self.prepared.principal, self.authority.managed_world_id)
        return result


def read_direct_native_source(prepared, *, authority, source_artifact_id, source_revision_id, content_sha256,
                              user_text=''):
    """Read one explicit original catalogue choice through refreshed Core access."""
    with ExitStack() as scope:
        return DirectNativeSourceBatch(prepared, authority, scope).read(
            source_artifact_id=source_artifact_id, source_revision_id=source_revision_id,
            content_sha256=content_sha256, user_text=user_text,
        )


def _accessible_recap_refs(fresh, catalogs, *, historical=False):
    refs = tuple(row.span_pin.evidence_ref_id for row in catalogs)
    if not refs:
        return set()
    items = list_admitted_native_text_sources(fresh.access, evidence_ref_ids=refs).sources
    denied = unavailable_pairs(fresh.authority.native_world_id, items, historical=historical)
    if not historical:
        from .native_source_coverage import current_page_sources
        from .native_world_source_admission import ORIGIN_NAMESPACE

        current, _ = current_page_sources(fresh, items)
        current_pairs = {(row.source_artifact.source_artifact_id, row.source_revision.source_revision_id)
                         for row in current}
        denied.update((row.source_artifact.source_artifact_id, row.source_revision.source_revision_id)
                      for row in items if row.origin and row.origin.namespace == ORIGIN_NAMESPACE
                      and (row.source_artifact.source_artifact_id, row.source_revision.source_revision_id)
                      not in current_pairs)
    return {ref for item in items
            if (item.source_artifact.source_artifact_id, item.source_revision.source_revision_id) not in denied
            for ref in item.evidence_ref_ids}


def reopen_published_recap_passage(prepared, *, authority, catalog, principal):
    """Read only the published bytes behind the saved citation."""
    with ExitStack() as scope:
        fresh = _refresh_native_context(prepared, authority=authority, principal=principal, scope=scope)
        if catalog.span_pin.evidence_ref_id not in _accessible_recap_refs(fresh, [catalog], historical=True):
            return None
        opened = open_admitted_native_span(fresh.access, catalog.span_pin)
        if fresh.resolve_identity(authority.managed_world_id) != fresh.binding:
            raise ValueError('Native source ownership changed during passage reopening')
        _guest_access(principal, authority.managed_world_id)
        if opened is None:
            return None
        if opened.source_body_size != catalog.body_bytes:
            raise ValueError('Published recap source size changed during reopening')
        check_record_source_release(fresh)
        return opened.text


def reopen_published_recap_passages(prepared, *, authority, catalogs, principal, reserve_transfer=None,
                                  captured_passages=None):
    """Resolve committed selections under one fresh, ordered Core scope."""
    with ExitStack() as scope:
        _reuse_record_checks(prepared, scope)
        fresh = _refresh_native_context(prepared, authority=authority, principal=principal, scope=scope)
        allowed = _accessible_recap_refs(fresh, catalogs)
        texts = [None] * len(catalogs)
        misses = []
        budget = reserve_transfer if isinstance(reserve_transfer, NativeRecapTransferBudget) else None
        for index, catalog in enumerate(catalogs):
            if catalog.span_pin.evidence_ref_id not in allowed:
                continue
            captured = (captured_passages or {}).get(catalog.source.evidence_ref_id)
            if (captured is not None and captured[0] == catalog and catalog.authority == fresh.authority
                    and (budget is None or budget.covers_pin(catalog.span_pin))):
                texts[index] = captured[1]
            else:
                misses.append((index, catalog))
        if misses:
            batch = open_admitted_native_evidence_spans(
                fresh.access, tuple(catalog.span_pin.evidence_ref_id for _, catalog in misses),
                reserve_transfer=reserve_transfer,
            )
            for (index, catalog), opened in zip(misses, batch.passages, strict=True):
                if opened is not None:
                    if opened.pin != catalog.span_pin or opened.source_body_size != catalog.body_bytes:
                        raise ValueError('Published recap batch changed a selected span')
                    texts[index] = opened.text
        if fresh.resolve_identity(authority.managed_world_id) != fresh.binding:
            raise ValueError('Native source ownership changed during passage reopening')
        _guest_access(principal, authority.managed_world_id)
        check_record_source_release(fresh)
        return tuple(texts)
