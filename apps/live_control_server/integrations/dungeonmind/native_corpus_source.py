"""Trusted, read-only native corpus composition through existing Core access."""
from __future__ import annotations

from collections import Counter, defaultdict
from contextlib import ExitStack, nullcontext
from dataclasses import dataclass, replace
from functools import cached_property
from hashlib import sha256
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
    search_admitted_native_spans,
)
from dungeonmind.application.vnext.errors import KnowledgeReadContextIntegrityError
from dungeonmind.application.vnext.native_source_access import NativeParsedRevisionCache
from dungeonmind.contracts.vnext.native_source import (
    MAX_NATIVE_TEXT_PASSAGE_BATCH_SPANS, MAX_NATIVE_TEXT_PASSAGE_WAVES,
)
from dungeonmind.domain.errors import PersistenceIntegrityError, PersistenceUnavailableError
from dungeonmind.infrastructure.postgres.vnext_knowledge import VerifiedKnowledgeRevisionCache
from application_state.agent_conversation.native_statement_input import canonical
from application_state.agent_conversation.native_corpus import (
    NativeCorpusAuthorityV1,
    NativeCorpusCapture,
    NativeCorpusMemberV1,
    NativeRecapNoLiteralMatchV1,
    verify_native_source_body,
)
from application_state.agent_conversation.native_source_catalog import recap_coverage_limit
from application_state.world_catalog.service import reuse_world_read_connection
from graph_memory.vnext.domain_runtime import GM_LABEL, PLAYER_LABEL, resolve_dungeonbuddy_descriptors
from . import native_registry_source as native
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

    @cached_property
    def admitted_source_metadata(self):
        """Offer metadata pinned to this context's Graph revision and source epoch."""
        return list_admitted_native_text_sources(self.access).sources

    @cached_property
    def source_presentation(self):
        from ...services.native_source_display import captured_source_presentation
        return MappingProxyType(captured_source_presentation(
            self.admitted_source_metadata, self.authority.managed_world_id))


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
                                  open_access=None):
    """Freeze membership in R and one coherent acquisition epoch, never latest IDs.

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
        opener = open_access or open_native_text_source_access_context
        access = opener(repository=repo, space_id=space,
            revision_id=revision_id, domain_contract=resolve_domain,
            audience_labels=(GM_LABEL, PLAYER_LABEL), parsed_cache=parsed_cache,
            prefer_verified_source_rows=True)
    except KnowledgeReadContextIntegrityError as exc:
        if str(exc) != "native source context revision is missing":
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
    return NativeCorpusContext(authority, bound, access, resolve_identity, principal, repo)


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


def read_authored_source(prepared, reference):
    """Current human input names an exact original selector; Core admits the read."""
    from dungeonmind.application.vnext import list_admitted_native_text_sources
    from application_state.agent_conversation.native_corpus import (
        build_native_body_catalog, select_native_full_document, select_native_body_excerpt,
    )
    authority = prepared.authority
    if (reference.managed_world_id, reference.native_world_id, reference.binding_version) != (
            authority.managed_world_id, authority.native_world_id, authority.binding_version):
        raise ValueError("Selected source World binding changed; choose it again")
    original = prepare_native_source_context(managed_world_id=authority.managed_world_id,
        principal=prepared.principal, revision_id=reference.knowledge_revision,
        repository=prepared.repository, resolve_identity=prepared.resolve_identity)
    eligible = [row for row in list_admitted_native_text_sources(original.access).sources
        if row.source_artifact.source_artifact_id == reference.source_artifact_id
        and row.source_revision.source_revision_id == reference.source_revision_id
        and row.source_revision.content_sha256 == reference.content_sha256
        and reference.evidence_ref_id in row.evidence_ref_ids]
    if len(eligible) != 1:
        raise ValueError("Selected source is absent from its original revision; choose it again")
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
    return catalog, excerpt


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
                           reserve_transfer=None):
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
    # Include source-only admissions: an assertion supporter is not a condition
    # for source inspection. Unavailable pairs are not exposed as model labels.
    pairs = {}
    for evidence in access.parsed.evidence_by_id.values():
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
        opened_members = []
        published_recaps = ()
        published_recaps_incomplete = False
        unavailable = 0
        selection_text = source_scope_text if source_scope_text is not None else user_text
        if pairs and recap_session_cutoff is not None:
            # The existing capture metadata establishes a session only for an
            # exact App recap origin with the admitted revision and digest.
            for (artifact, revision, _), (_, session, _) in prepared.source_presentation.items():
                if isinstance(session, int) and session > recap_session_cutoff:
                    pairs.pop((artifact, revision), None)
        recaps, named_recaps, published_sources, section_tails = _recap_search_sources(prepared, pairs, selection_text)
        published_recaps_incomplete = bool(recaps.keys() - named_recaps.keys() - published_sources.keys())
        for pair in recaps:
            del pairs[pair]
        if pairs or named_recaps or published_sources:
            if prepared.resolve_identity(managed_world_id) != prepared.binding:
                raise ValueError("Native source ownership changed before capture")
            with access.source_view.read_scope() as source_view:
                scoped_access = replace(access, source_view=source_view)
                if named_recaps:
                    published_recaps, incomplete = _capture_named_recap_passages(
                        prepared, scoped_access, named_recaps, reserve_transfer=reserve_transfer,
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
                        balance_recap_window=balance_recap_window,
                        reserve_transfer=reserve_transfer, section_tails=section_tails,
                    )
                    published_recaps += passages
                    published_recaps_incomplete |= incomplete
                ordered = [(pair, sorted(candidates, key=lambda row: row.evidence_ref_id))
                           for pair, candidates in sorted(pairs.items())]
                first_reads = (open_admitted_native_text_batch(scoped_access,
                    [candidates[0].evidence_ref_id for _, candidates in ordered]) if ordered else ())
                for (pair, candidates), opened in zip(ordered, first_reads, strict=True):
                    evidence = candidates[0]
                    for fallback in candidates[1:]:
                        if opened.status == "available":
                            break
                        evidence = fallback
                        opened = open_admitted_native_text(scoped_access, evidence.evidence_ref_id)
                    if opened.status == "available":
                        opened_members.append((pair, evidence, opened))
                    else:
                        unavailable += 1
                if opened_members:
                    snapshot = source_view.get_provenance_snapshot(
                        artifact_ids=sorted({pair[0] for pair, _, _ in opened_members}),
                        revision_ids=sorted({pair[1] for pair, _, _ in opened_members}),
                    )
        members, bodies = [], {}
        for pair, evidence, opened in opened_members:
            member, text = _build_native_corpus_member(prepared, evidence, opened, snapshot)
            members.append(member)
            bodies[pair] = text
        capture = NativeCorpusCapture(authority, tuple(members), bodies, unavailable,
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
            sources = [(member.artifact, member.revision) for member in members]
            sources.extend((item.source_artifact, item.source_revision) for item in recaps.values())
            events = _capture_event_passages(prepared, sources, source_order)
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
        if prepared.resolve_identity(managed_world_id) != prepared.binding:
            raise ValueError("Native source ownership changed during capture")
        _guest_access(principal, managed_world_id)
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
        if not catalog.complete or len(catalog.sources) != 1:
            raise ValueError("Retained source member is no longer authorized")
        entry, = catalog.sources
        if (entry.evidence_ref_ids != (member.evidence_ref_id,)
                or entry.source_revision.content_sha256 != member.revision.content_sha256):
            raise ValueError("Retained source member differs from its exact admitted revision")
        if fresh.resolve_identity(authority.managed_world_id) != fresh.binding:
            raise ValueError("Native source ownership changed during access verification")
        _guest_access(principal, authority.managed_world_id)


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
    fresh = replace(prepared, access=access, authority=authority.model_copy(
        update={"acquisition_epoch": access.source_view.epoch}))
    return fresh


def _direct_source_index(access):
    index = {}
    for item in list_admitted_native_text_sources(access).sources:
        key = (item.source_artifact.source_artifact_id, item.source_revision.source_revision_id,
               item.source_revision.content_sha256)
        index.setdefault(key, item)
    return index


def is_recap_artifact(artifact):
    return artifact.source_classification == 'dungeonbuddy.source:session_recap'


def _adjoins_covered_range(start, end, covered):
    return (any(start == high or end == low for low, high in covered)
            and not any(low < end and start < high for low, high in covered))


class NativeRecapTransferBudget:
    """Reserve substantive coverage and physical bytes for one ordinary attempt."""

    def __init__(self, access_for_recaps):
        self._access_for_recaps = access_for_recaps
        self._charged = {}
        self._covered = {}
        self._lock = Lock()

    @cached_property
    def _extents(self):
        access = self._access_for_recaps()
        if access is None:
            return {}
        extents = {}
        for evidence in access.parsed.evidence_by_id.values():
            for entry in evidence.domain_metadata:
                tag = entry.payload
                if (entry.schema_term != 'dungeonbuddy.domain_metadata:world_context_v1'
                        or not isinstance(tag, Mapping) or tag.get('context_type') != SUBSTANTIVE_EXTENT):
                    continue
                pair = evidence.source_artifact_id, evidence.source_revision_id
                digest, size, start = (tag.get(name) for name in (
                    'body_sha256', 'body_bytes', 'substantive_start_byte',
                ))
                extent = None
                if (isinstance(digest, str) and type(size) is int and type(start) is int
                        and 0 <= start < size):
                    extent = digest, size, start
                if pair in extents and extents[pair] != extent:
                    extent = None
                extents[pair] = extent
        return extents

    def _reservation(self, key, ranges, body_size=None, *, prior=None):
        extent = self._extents.get(key[:2])
        if extent is None or extent[0] != key[2]:
            return None
        _, size, substantive_start = extent
        limit = recap_coverage_limit(size - substantive_start)
        if ((body_size is not None and body_size != size)
                or any(not substantive_start <= start < end <= size or end - start > limit
                       for start, end in ranges)):
            return None
        if prior is None:
            prior = self._charged.get(key, 0), self._covered.get(key, ())
        charged, covered = prior
        total = charged + sum(end - start for start, end in ranges)
        if total >= size:
            return None
        merged = []
        for low, high in sorted((*covered, *ranges)):
            if merged and low <= merged[-1][1]:
                merged[-1] = merged[-1][0], max(high, merged[-1][1])
            else:
                merged.append((low, high))
        if sum(high - low for low, high in merged) > limit:
            return None
        return total, merged

    def allows_pin(self, pin):
        """Check a shortlisted recap pin before ranking it for a text read."""
        key = pin.source_artifact_id, pin.source_revision_id, pin.content_sha256
        with self._lock:
            return self._reservation(key, ((pin.start_byte, pin.end_byte),)) is not None

    def prioritize_shortlist(self, pins, *, priority=(), matched_terms=None):
        """Order competing ranges before committing their shared allowance."""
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
                extents = tuple((pin.start_byte, pin.end_byte) for pin in siblings)
                if self._reservation(key, extents) is None:
                    siblings.sort(key=lambda pin: (
                        pin.evidence_ref_id not in priority, pin.end_byte - pin.start_byte,
                    ))
                    if matched_terms and len(siblings) == 2:
                        leading, later = siblings
                        same_tier = (leading.evidence_ref_id in priority) == (later.evidence_ref_id in priority)
                        if (same_tier and leading.end_byte <= later.start_byte
                                and matched_terms[leading.evidence_ref_id] < matched_terms[later.evidence_ref_id]):
                            # The leading range adds no literal match. Keep the
                            # stronger following match when this pair cannot fit.
                            siblings.reverse()
                    for index, pin in zip(indices, siblings, strict=True):
                        ordered[index] = pin
        return tuple(ordered)

    def refill_shortlist(self, ordered, alternatives, *, priority=(), matched_terms=None):
        """Use slots that the attempt budget would refuse for adjacent same-revision matches."""
        def source_key(pin):
            return pin.source_artifact_id, pin.source_revision_id, pin.content_sha256

        projected = {}
        refused = []
        with self._lock:
            for pin in ordered:
                key = source_key(pin)
                reservation = self._reservation(key, ((pin.start_byte, pin.end_byte),),
                                                prior=projected.get(key))
                if reservation is None:
                    refused.append(pin)
                else:
                    projected[key] = reservation
            if not refused:
                return ordered

            refused_keys = {source_key(pin) for pin in refused}
            by_source = {key: [] for key in refused_keys}
            for pin in alternatives:
                matches = by_source.get(source_key(pin))
                if matches is not None:
                    matches.append(pin)
            admitted_terms = {key: Counter() for key in refused_keys} if matched_terms is not None else {}
            if admitted_terms:
                refused_refs = {pin.evidence_ref_id for pin in refused}
                for pin in ordered:
                    terms = admitted_terms.get(source_key(pin))
                    if terms is not None and pin.evidence_ref_id not in refused_refs:
                        terms.update(matched_terms[pin.evidence_ref_id])
            for key, matches in by_source.items():
                if matched_terms is None:
                    matches.sort(key=lambda pin: pin.end_byte - pin.start_byte)
                    continue
                counts = admitted_terms[key]
                # Use the refused slot to extend a less-covered part of the query.
                matches.sort(key=lambda pin: (min(counts[term] for term in matched_terms[pin.evidence_ref_id]),
                                              pin.end_byte - pin.start_byte))

            replaced, replacements = set(), []
            for pin in refused:
                key = source_key(pin)
                prior = projected.get(key)
                covered = prior[1] if prior is not None else self._covered.get(key, ())
                priority_slot = pin.evidence_ref_id in priority
                for candidate in by_source[key]:
                    if (candidate.evidence_ref_id in priority) != priority_slot:
                        continue
                    start, end = candidate.start_byte, candidate.end_byte
                    if not _adjoins_covered_range(start, end, covered):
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

    def balance_window_shortlist(self, ordered, alternatives, *, matched_terms, source_frequencies, priority=()):
        """Use an existing slot for a new match when the same revision is at its byte limit."""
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

    def covers_pin(self, pin):
        """Prove that replaying captured bytes adds no new coverage."""
        key = pin.source_artifact_id, pin.source_revision_id, pin.content_sha256
        with self._lock:
            return any(lo <= pin.start_byte < pin.end_byte <= hi for lo, hi in self._covered.get(key, ()))

    def overlaps_covered_pin(self, pin):
        key = pin.source_artifact_id, pin.source_revision_id, pin.content_sha256
        with self._lock:
            return any(lo < pin.end_byte and pin.start_byte < hi for lo, hi in self._covered.get(key, ()))

    def adjoins_covered_pin(self, pin):
        """Test adjacency to the attempt's existing coverage of this exact revision."""
        key = pin.source_artifact_id, pin.source_revision_id, pin.content_sha256
        with self._lock:
            return _adjoins_covered_range(pin.start_byte, pin.end_byte, self._covered.get(key, ()))

    def mostly_uncovered_prefix(self, pin):
        """Prefer a missing lead-in when at least half of the read precedes coverage."""
        key = pin.source_artifact_id, pin.source_revision_id, pin.content_sha256
        with self._lock:
            return self._mostly_uncovered_prefix(key, pin.start_byte, pin.end_byte)

    def _mostly_uncovered_prefix(self, key, start, end):
        for low, high in self._covered.get(key, ()):
            if high > start:
                return low < end and 2 * (low - start) >= end - start
        return False

    def allows_adjacent_passage(self, key, start, end):
        with self._lock:
            return (self._mostly_uncovered_prefix(key, start, end)
                    and self._reservation(key, ((start, end),)) is not None)

    def reserve(self, artifact, revision, proof, body_size):
        if not is_recap_artifact(artifact):
            return True
        key = artifact.source_artifact_id, revision.source_revision_id, revision.content_sha256
        with self._lock:
            reservation = self._reservation(key, ((proof.start_byte, proof.end_byte),), body_size)
            if reservation is None:
                return False
            self._charged[key], self._covered[key] = reservation
            return True

    __call__ = reserve


def is_registered_recap(item):
    return (is_recap_artifact(item.source_artifact)
            and item.origin is not None and item.origin.namespace == 'dungeonbuddy.app-recap-source.v1')


def _recap_search_sources(prepared, pairs, user_text):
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


def _source_match_counts(hits, addresses):
    source_terms = defaultdict(set)
    for ref, matched in hits.items():
        source_terms[addresses[ref]].update(matched)
    return Counter(term for matched in source_terms.values() for term in matched)


def _search_published_recaps(prepared, scoped_access, sources, user_text, *,
                             source_scope_text=None, recap_session_cutoff=None, balance_recap_window=False,
                             reserve_transfer=None, section_tails=None):
    """Choose proper recap ranges using Core term hits before acquiring any text."""
    from itertools import zip_longest
    from math import fsum
    from dungeonmind.contracts.vnext.native_source import (
        MAX_NATIVE_SPAN_SEARCH_CANDIDATES, MAX_NATIVE_SPAN_SEARCH_MATCHES,
        MAX_NATIVE_SPAN_SEARCH_TERMS, MAX_NATIVE_TEXT_PASSAGE_WAVES,
    )
    from application_state.agent_conversation.corpus_source_search import terms
    from ...services.native_source_candidate_scope import (
        as_of_passage_handles, chronological_passage_handles, rare_named_section_handles,
    )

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
    waves = MAX_NATIVE_TEXT_PASSAGE_WAVES
    result = search_admitted_native_spans(scoped_access, candidates, tokens, transfer_waves=waves,
        max_matches=MAX_NATIVE_SPAN_SEARCH_CANDIDATES * waves)
    hits = {match.pin.evidence_ref_id: set(match.matched_terms) for match in result.matches}
    pins = {match.pin.evidence_ref_id: match.pin for match in result.matches}
    addresses = {ref: (pin.source_artifact_id, pin.source_revision_id) for ref, pin in pins.items()}
    scope_text = source_scope_text if source_scope_text is not None else user_text
    chronology, explicit_route = chronological_passage_handles(scope_text, hits, addresses, displays)
    allows_pin = getattr(reserve_transfer, 'allows_pin', None)
    eligible = [ref for ref, pin in pins.items() if allows_pin is None or allows_pin(pin)]
    limit = MAX_NATIVE_SPAN_SEARCH_MATCHES
    priority = chronology
    if len(eligible) > limit:
        if chronology and not explicit_route:
            # Inferred chronology breaks admission ties. It doesn't protect a
            # wider range when sibling passages compete for transfer bytes.
            eligible.sort(key=lambda ref: (-len(hits[ref]), ref not in chronology))
            priority = ()
        elif not chronology:
            if not explicit_route and recap_session_cutoff is None:
                # Publication can split a recap into more ranges. Count each
                # matched term once per exact revision when ranking its rarity.
                frequency = _source_match_counts(hits, addresses)
                weights = {term: 1 / count for term, count in frequency.items()}
                eligible.sort(key=lambda ref: -fsum(weights[term] for term in hits[ref]))
            # An explicit cutoff already scopes corpus breadth. Preserve the
            # Core match order within that scope unless a named hint applies.
            priority = rare_named_section_handles(user_text, hits)
    if priority:
        eligible.sort(key=lambda ref: ref not in priority)
    selected = tuple(eligible[:limit])
    incomplete |= not result.complete or len(selected) != len(result.matches)
    if not selected:
        return (), incomplete
    fallback = {}
    if isinstance(reserve_transfer, NativeRecapTransferBudget):
        prioritized = reserve_transfer.prioritize_shortlist(
            (pins[ref] for ref in selected), priority=priority, matched_terms=hits,
        )
        if len(eligible) > len(selected):
            # One Core wave can hold all 32 budget-qualified spans, at most 4 KiB each.
            # The attempt budget also subsumes Core's same-source byte bound.
            selected_refs = set(selected)
            refilled = reserve_transfer.refill_shortlist(prioritized,
                (pins[ref] for ref in eligible if ref not in selected_refs), priority=priority,
                matched_terms=hits if recap_session_cutoff is not None else None)
            incomplete |= refilled != prioritized
            prioritized = refilled
            if balance_recap_window and recap_session_cutoff is not None and not explicit_route:
                window = as_of_passage_handles(scope_text, hits, addresses, displays)
                chosen = {pin.evidence_ref_id for pin in prioritized}
                alternatives = tuple(pins[ref] for ref in eligible if ref in window and ref not in chosen)
                balanced = prioritized
                if alternatives:
                    balanced = reserve_transfer.balance_window_shortlist(prioritized, alternatives,
                        matched_terms=hits, source_frequencies=_source_match_counts(hits, addresses), priority=priority)
                if balanced == prioritized and section_tails and window:
                    same_source = Counter(addresses[pin.evidence_ref_id] for pin in prioritized)
                    pairs = {addresses[ref] for ref in window if same_source[addresses[ref]] > 1}
                    offered_tails = {ref: pair for pair in sorted(pairs & section_tails.keys())
                        for ref in section_tails[pair]}
                    if offered_tails:
                        tail_matches, tail_complete = _search_window_section_tails(scoped_access, tokens, offered_tails,
                            scope_text=scope_text, hits=hits, addresses=addresses, displays=displays)
                        incomplete |= not tail_complete
                        if tail_matches:
                            for match in tail_matches:
                                ref = match.pin.evidence_ref_id
                                pair = offered_tails[ref]
                                by_ref[ref] = sources[pair][0]
                                hits[ref] = set(match.matched_terms)
                                addresses[ref] = pair
                            tail_pins = tuple(match.pin for match in tail_matches)
                            balanced = reserve_transfer.balance_window_shortlist(prioritized,
                                tail_pins, matched_terms=hits,
                                source_frequencies=_source_match_counts(hits, addresses), priority=priority)
                            if balanced == prioritized:
                                balanced, replacements = reserve_transfer.coalesce_section_tails(prioritized, tail_pins,
                                    matched_terms=hits, priority=priority)
                                if replacements:
                                    fallback['section_tail_fallback'] = (tuple(pin.evidence_ref_id for pin in prioritized),
                                                                         replacements)
                prioritized = balanced
        selected = tuple(pin.evidence_ref_id for pin in prioritized)
    passages, complete = _open_recap_passages(
        prepared, scoped_access, by_ref, selected, reserve_transfer=reserve_transfer, **fallback,
    )
    return passages, incomplete or not complete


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


def _capture_named_recap_passages(prepared, scoped_access, sources, *, reserve_transfer=None):
    from itertools import islice, zip_longest
    from dungeonmind.contracts.vnext.native_source import MAX_NATIVE_TEXT_PASSAGE_BATCH_SPANS

    groups = [sorted(ref for ref in source.evidence_ref_ids
                     if not _recap_context_types(scoped_access, ref) & {SUBSTANTIVE_EXTENT, SECTION_TAIL_RECAP_PASSAGE})
              for source in sources.values()]
    by_ref = {ref: source for source, refs in zip(sources.values(), groups, strict=True) for ref in refs}
    interleaved = zip_longest(*groups)
    order = tuple(islice((ref for row in interleaved for ref in row if ref is not None),
                         MAX_NATIVE_TEXT_PASSAGE_BATCH_SPANS))
    passages, complete = _open_recap_passages(
        prepared, scoped_access, by_ref, order, reserve_transfer=reserve_transfer,
    )
    return passages, not complete or len(order) != len(by_ref) or not passages


def _open_recap_passages(prepared, scoped_access, by_ref, order, *, reserve_transfer=None,
                         section_tail_fallback=None):
    batch = open_admitted_native_evidence_spans(scoped_access, order, reserve_transfer=reserve_transfer)
    opened = batch.passages
    if section_tail_fallback and any(passage is None for passage in opened):
        # Recover only the donors of an unavailable compound. Keep the original
        # offer order and let Core charge the same reservation on the retry.
        original_order, replacements = section_tail_fallback
        by_id = dict(zip(order, opened, strict=True))
        retry = tuple(ref for ref in original_order if ref in replacements and by_id[replacements[ref]] is None)
        if retry:
            recovered = open_admitted_native_evidence_spans(scoped_access, retry, reserve_transfer=reserve_transfer)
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


def _nominate_adjacent_passage(access, refs, source_key, refused, token_batches, reserve_transfer):
    """Search shorter proofs only for term matches refused by the current budget."""
    from dungeonmind.contracts.vnext.native_source import MAX_NATIVE_SPAN_SEARCH_CANDIDATES

    candidates = {}
    for ref in refs:
        for tag in _recap_annotations(access, ref):
            if tag.get('context_type') != ADJACENT_RECAP_PASSAGE:
                continue
            parent = tag.get('parent_start_byte'), tag.get('parent_end_byte')
            start, end = tag.get('start_byte'), tag.get('end_byte')
            if (all(type(value) is int for value in (*parent, start, end)) and parent in refused
                    and reserve_transfer.allows_adjacent_passage(source_key, start, end)):
                candidates[ref] = start, end
                break

    requested = tuple(candidates)[:MAX_NATIVE_SPAN_SEARCH_CANDIDATES]
    if not requested:
        return None
    best = None
    for tokens in token_batches:
        result = search_admitted_native_spans(access, requested, tokens, max_matches=len(requested))
        for match in result.matches:
            pin = match.pin
            if (candidates.get(pin.evidence_ref_id) != (pin.start_byte, pin.end_byte)
                    or (pin.source_artifact_id, pin.source_revision_id, pin.content_sha256) != source_key):
                raise ValueError('Adjacent recap nomination differs from its published geometry')
            order = pin.end_byte - pin.start_byte, pin.start_byte, pin.evidence_ref_id
            if match.matched_terms and (best is None or order < best[0]):
                best = order, pin
    return best[1] if best is not None else None


def _read_recap_passage(fresh, source, user_text, *, reserve_transfer=None, captured_passages=None,
                       pending_section_handles=()):
    from collections import Counter
    from itertools import batched
    import re
    from dungeonmind.contracts.vnext.native_source import MAX_NATIVE_SPAN_SEARCH_CANDIDATES, MAX_NATIVE_SPAN_SEARCH_TERMS
    from application_state.agent_conversation.corpus_source_search import terms
    from application_state.agent_conversation.native_corpus import native_body_handle
    from application_state.agent_conversation.native_reads import score_source_match

    query = set(terms(user_text))
    if not query:
        return None
    published, legacy, adjacent = [], [], []
    publication_coverage = set()
    for ref in sorted(source.evidence_ref_ids):
        kinds = _recap_context_types(fresh.access, ref)
        if 'recap_passage_coverage' in kinds:
            publication_coverage.update(entry.get('complete') is True
                for entry in _recap_annotations(fresh.access, ref)
                if entry.get('context_type') == 'recap_passage_coverage')
        if SUBSTANTIVE_EXTENT in kinds or SECTION_TAIL_RECAP_PASSAGE in kinds:
            continue
        if ADJACENT_RECAP_PASSAGE in kinds:
            adjacent.append(ref)
            continue
        if 'recap_passage' in kinds:
            published.append(ref)
        legacy.append(ref)
    if published:
        revision = source.source_revision
        source_key = source.source_artifact.source_artifact_id, revision.source_revision_id, revision.content_sha256
        _, session, _ = fresh.source_presentation.get(source_key, ('', 'unestablished', None))
        locator_terms = {'session', 'recap'}
        if isinstance(session, int):
            locator_terms.add(str(session))
        tokens = tuple(sorted(query - locator_terms or query))
        if (len(tokens) > MAX_NATIVE_SPAN_SEARCH_TERMS * MAX_NATIVE_TEXT_PASSAGE_WAVES
                or any(len(term) > 64 for term in tokens)):
            return None
        candidates = published[:MAX_NATIVE_SPAN_SEARCH_CANDIDATES]
        pins = {}
        matched_terms = {}
        token_batches = tuple(batched(tokens, MAX_NATIVE_SPAN_SEARCH_TERMS))
        exhaustive = publication_coverage == {True} and len(candidates) == len(published)
        for token_batch in token_batches:
            search = search_admitted_native_spans(
                fresh.access, candidates, token_batch, max_matches=len(candidates),
            )
            if not search.matches:
                exhaustive = exhaustive and (
                    search.complete and search.scanned_spans == len(candidates)
                    and search.graph_revision_id == fresh.authority.revision_id
                    and search.source_authority_epoch == fresh.authority.acquisition_epoch
                )
            for match in search.matches:
                key = match.pin.evidence_ref_id
                if pins.setdefault(key, match.pin) != match.pin:
                    raise ValueError('Direct recap nomination changed between term batches')
                matched_terms.setdefault(key, set()).update(match.matched_terms)
        if not matched_terms:
            return NativeRecapNoLiteralMatchV1(
                authority=fresh.authority, source_artifact_id=source_key[0], source_revision_id=source_key[1],
                content_sha256=source_key[2], query_sha256=sha256(user_text.encode()).hexdigest(),
                scanned_passages=len(candidates),
            ) if exhaustive else None
        allows_pin = getattr(reserve_transfer, 'allows_pin', None)
        covers_pin = getattr(reserve_transfer, 'covers_pin', None)
        reusable, eligible = {}, []
        for key in matched_terms:
            pin = pins[key]
            captured = captured_passages.get(key) if captured_passages else None
            if (covers_pin is not None and captured is not None
                    and captured[0].authority == fresh.authority and captured[0].span_pin == pin
                    and covers_pin(pin)):
                reusable[key] = captured
                eligible.append(key)
            elif allows_pin is None or allows_pin(pin):
                eligible.append(key)
        def rank(key):
            pin = pins[key]
            return len(matched_terms[key]), pin.end_byte - pin.start_byte, -pin.start_byte

        winner = max(eligible, key=rank, default=None)
        if winner is None:
            return None
        cached_winner = winner if winner in reusable else None
        direct_fallback = None
        if cached_winner is not None and isinstance(reserve_transfer, NativeRecapTransferBudget):
            catalog, _ = reusable[cached_winner]
            section, = catalog.sections
            if native_body_handle(catalog.catalog_sha256, section.section_id) in pending_section_handles:
                # The same ballot separately selected the cached winner's exact
                # section. Its pending body grant can use the captured bytes.
                cached_terms = set().union(*(matched_terms[key] for key in reusable))
                alternatives = []
                for key in eligible:
                    pin = pins[key]
                    new_terms = len(matched_terms[key] - cached_terms)
                    if new_terms and reserve_transfer.adjoins_covered_pin(pin):
                        alternatives.append((new_terms, len(matched_terms[key]),
                                             pin.start_byte - pin.end_byte, -pin.start_byte, key))
                if alternatives:
                    winner = max(alternatives)[-1]
                else:
                    # Complete earlier context while the exact incumbent still
                    # has its own selected body handle. Avoid mostly repeated reads.
                    winner = max((key for key in eligible if key not in reusable
                                  and reserve_transfer.mostly_uncovered_prefix(pins[key])),
                                 key=rank, default=cached_winner)
                if winner == cached_winner and adjacent:
                    refused = {(pin.start_byte, pin.end_byte) for key, pin in pins.items() if key not in eligible}
                    next_pin = _nominate_adjacent_passage(
                        fresh.access, adjacent, source_key, refused, token_batches, reserve_transfer,
                    ) if refused else None
                    if next_pin is not None:
                        winner = next_pin.evidence_ref_id
                        pins[winner] = next_pin
        elif isinstance(reserve_transfer, NativeRecapTransferBudget):
            incumbent = winner
            match_count, incumbent_width, _ = rank(incumbent)
            if pending_section_handles and reusable:
                # Prefer an equally matched, shorter extension of a captured
                # section that the same ballot already selected.
                edges = {edge for catalog, _ in reusable.values()
                         if native_body_handle(catalog.catalog_sha256, catalog.sections[0].section_id)
                         in pending_section_handles
                         for edge in (catalog.span_pin.start_byte, catalog.span_pin.end_byte)}
                companions = (key for key in eligible if key not in reusable
                              and matched_terms[key] == matched_terms[incumbent]
                              and rank(key)[1] < incumbent_width
                              and (pins[key].start_byte in edges or pins[key].end_byte in edges)
                              and reserve_transfer.adjoins_covered_pin(pins[key]))
                winner = min(companions, key=lambda key: (rank(key)[1], pins[key].start_byte), default=incumbent)
            if winner == incumbent and reserve_transfer.overlaps_covered_pin(pins[incumbent]):
                # Keep the match count and avoid paying for overlapping text.
                disjoint = (key for key in eligible if key not in reusable
                            and len(matched_terms[key]) == match_count and rank(key)[1] <= incumbent_width
                            and not reserve_transfer.overlaps_covered_pin(pins[key]))
                winner = min(disjoint, key=lambda key: (rank(key)[1], pins[key].start_byte), default=incumbent)
            if winner != incumbent:
                direct_fallback = incumbent

        passage = None
        if winner not in reusable:
            passage, = open_admitted_native_evidence_spans(
                fresh.access, (pins[winner].evidence_ref_id,), reserve_transfer=reserve_transfer,
            ).passages
            if passage is None and direct_fallback is not None and reserve_transfer.allows_pin(pins[direct_fallback]):
                # A failed open may have reserved bytes. The original
                # nomination can still serve if it fits the remaining budget.
                winner = direct_fallback
                passage, = open_admitted_native_evidence_spans(
                    fresh.access, (pins[winner].evidence_ref_id,), reserve_transfer=reserve_transfer,
                ).passages
            if passage is None:
                winner = cached_winner
        if winner in reusable:
            catalog, text = reusable[winner]
            passage = NativeTextPassage(pins[winner], text, catalog.source.proof_epoch, catalog.body_bytes)
        if passage is None:
            return None
        if passage.pin != pins[winner]:
            raise ValueError('Direct recap passage differs from its exact nomination')
        return _registered_recap_passage(fresh, source, passage)

    batch = open_admitted_native_evidence_spans(
        fresh.access, tuple(legacy[:MAX_NATIVE_TEXT_PASSAGE_BATCH_SPANS]),
        reserve_transfer=reserve_transfer,
    )
    hits = []
    frequency = Counter()
    eligible_count = 0
    for passage in batch.passages:
        if passage is None:
            continue
        eligible_count += 1
        words = Counter(re.findall(r'\w+', passage.text.casefold()))
        matches = sorted(query & words.keys())
        if matches:
            hits.append((passage, words, matches))
            frequency.update(matches)
    if not hits:
        return None
    passage, _, _ = max(hits, key=lambda hit: (
        score_source_match(hit[1], hit[2], frequency, eligible_count), -hit[0].pin.start_byte,
    ))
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
    return build_published_recap_passage(prepared.authority, member, passage,
        planning=_recap_passage_planning(prepared.access, pin))


class DirectNativeSourceBatch:
    """Resolve consecutive direct grants using one original and one fresh catalog."""

    def __init__(self, prepared, authority, scope, *, reserve_transfer=None, captured_passages=None,
                 pending_section_handles=()):
        self.prepared = prepared
        self.authority = authority
        self.reserve_transfer = reserve_transfer
        self.captured_passages = captured_passages
        self.pending_section_handles = pending_section_handles
        reuse_connection = getattr(prepared.repository, "reuse_native_source_read_connection", None)
        if reuse_connection is not None:
            scope.enter_context(reuse_connection())
        self.original_index = None
        self.fresh_epoch = None

    def read(self, *, source_artifact_id, source_revision_id, content_sha256, user_text=''):
        with ExitStack() as read_scope:
            fresh = _refresh_native_context(
                self.prepared, authority=self.authority, principal=self.prepared.principal,
                scope=read_scope,
            )
            return self._read_fresh(fresh, source_artifact_id, source_revision_id, content_sha256, user_text)

    def _read_fresh(self, fresh, source_artifact_id, source_revision_id, content_sha256, user_text):
        from application_state.agent_conversation.native_corpus import build_native_full_document

        if self.original_index is None:
            self.original_index = _direct_source_index(self.prepared.access)
        if fresh.access.source_view.epoch != self.fresh_epoch:
            self.fresh_index = _direct_source_index(fresh.access)
            self.fresh_epoch = fresh.access.source_view.epoch
        key = (source_artifact_id, source_revision_id, content_sha256)
        if key not in self.original_index:
            raise ValueError("Direct source choice is absent from its original admitted catalogue")
        eligible = self.fresh_index.get(key)
        if eligible is None:
            return None  # Revoked or unavailable; never substitute a different source.
        if is_recap_artifact(eligible.source_artifact):
            result = _read_recap_passage(fresh, eligible, user_text, reserve_transfer=self.reserve_transfer,
                                        captured_passages=self.captured_passages,
                                        pending_section_handles=self.pending_section_handles)
            if fresh.resolve_identity(self.authority.managed_world_id) != fresh.binding:
                raise ValueError('Native source ownership changed during the selected recap read')
            _guest_access(self.prepared.principal, self.authority.managed_world_id)
            if type(result) is NativeRecapNoLiteralMatchV1 and fresh.authority != self.authority:
                return None  # A refreshed subset cannot prove the granted snapshot was examined.
            return result
        for evidence_ref_id in sorted(eligible.evidence_ref_ids):
            result = open_native_corpus_member(fresh, evidence_ref_id)
            if result is None:
                continue
            member, body = result
            if (member.artifact.source_artifact_id, member.revision.source_revision_id,
                    member.revision.content_sha256) != key:
                raise ValueError("Direct source opening changed the exact selected revision")
            result = build_native_full_document(fresh.authority, member, body)
            _guest_access(self.prepared.principal, self.authority.managed_world_id)
            return result
        return None


def read_direct_native_source(prepared, *, authority, source_artifact_id, source_revision_id, content_sha256,
                              user_text=''):
    """Read one explicit original catalogue choice through refreshed Core access."""
    with ExitStack() as scope:
        return DirectNativeSourceBatch(prepared, authority, scope).read(
            source_artifact_id=source_artifact_id, source_revision_id=source_revision_id,
            content_sha256=content_sha256, user_text=user_text,
        )


def reopen_published_recap_passage(prepared, *, authority, catalog, principal):
    """Read only the published bytes behind the saved citation."""
    with ExitStack() as scope:
        fresh = _refresh_native_context(prepared, authority=authority, principal=principal, scope=scope)
        opened = open_admitted_native_span(fresh.access, catalog.span_pin)
        if fresh.resolve_identity(authority.managed_world_id) != fresh.binding:
            raise ValueError('Native source ownership changed during passage reopening')
        _guest_access(principal, authority.managed_world_id)
        if opened is None:
            return None
        if opened.source_body_size != catalog.body_bytes:
            raise ValueError('Published recap source size changed during reopening')
        return opened.text


def reopen_published_recap_passages(prepared, *, authority, catalogs, principal, reserve_transfer=None,
                                  captured_passages=None):
    """Resolve committed selections under one fresh, ordered Core scope."""
    with ExitStack() as scope:
        fresh = _refresh_native_context(prepared, authority=authority, principal=principal, scope=scope)
        texts = [None] * len(catalogs)
        misses = []
        for index, catalog in enumerate(catalogs):
            captured = (captured_passages or {}).get(catalog.source.evidence_ref_id)
            if captured is not None and captured[0] == catalog and catalog.authority == fresh.authority:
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
        return tuple(texts)
