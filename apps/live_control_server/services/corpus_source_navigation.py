"""One explicitly selected corpus scan; no prose is added to model context."""
from hashlib import sha256
from contextlib import ExitStack, closing, contextmanager, nullcontext
from collections import Counter, defaultdict
from dataclasses import dataclass
from functools import cached_property, partial
from itertools import batched, groupby, takewhile
from types import SimpleNamespace
from application_state.agent_conversation.hybrid_action import memory_lens
from uuid import uuid4
from application_state.agent_conversation import types as t
from application_state.agent_conversation.corpus_source_search import action_handle, enabled, terms, SourceRevisionIdentity
from application_state.agent_conversation.jev_retrieval_contract import DIRECT_PAGE_PASSAGE_KIND, DIRECT_RECAP_PASSAGE_KIND, DIRECT_SOURCE_PASSAGE_KIND, RetrievalCandidate
from application_state.source.naming import registered_source_name
from .native_source_display import source_display_name
from dungeonmind.domain.canonical import canonical_json
from dungeonmind.domain.errors import PersistenceUnavailableError


class CorpusSourceNavigation:
    def __init__(self, owner):
        self.owner = owner
        self.attempted = False
        self.observation = None
        self.members = {}

    def hydrate(self):
        """Recover navigation from this execution's durable receipts, without source IO."""
        owner = self.owner
        execution = owner.adapter.fence.turn.graph_context_execution
        if not enabled(execution.policy):
            return
        grant = next((e for e in execution.events if isinstance(e, t.CorpusSourceSearchAuthorizedV1)), None)
        if grant is None:
            return
        observation = next((e for e in execution.events if isinstance(e, t.CorpusSourceSearchObservedV1)
                            and e.search_id == grant.search_id), None)
        self.attempted = True
        if observation is None or self.observation is not None:
            return
        from application_state.agent_conversation.corpus_source_search import view, registry_origin
        members = {(m['artifact']['source_artifact_id'], m['revision']['source_revision_id']): m
                   for m in view(grant)['members']}
        navs = {e.navigation_id: e for e in execution.events
                if isinstance(e, t.NativeSourceNavigationAuthorizedV1)}
        for catalog in execution.events:
            if not isinstance(catalog, t.NativeSourceCatalogObservedV1) or catalog.event_id not in observation.catalog_event_ids:
                continue
            key = (catalog.source_artifact_id, catalog.native_source_revision_id)
            member = members[key]
            nav = navs[catalog.navigation_id]
            if isinstance(nav, t.NativeSourceNavigationAuthorizedV2):
                body, _, identity = registry_origin(nav)
                if body['search_event_id'] != str(grant.event_id):
                    raise ValueError('Recovered catalog differs from its corpus grant')
                handle = 'corpus-source:' + t.canonical_sha256(
                    {'search': str(grant.event_id), 'artifact': key[0], 'revision': key[1]})
                name = registered_source_name(member['artifact'])
                owner.sources[handle] = (grant, identity, name.strip())
            else:
                handle = next(h for h, e in owner.sources.items()
                              if (e[1].source_artifact_id, e[1].source_revision_id) == key)
                name = owner.sources[handle][2]
            self.members[handle] = member
            owner.catalogs[handle] = catalog
            owner.catalog_names[handle] = name.strip()
            owner.attempted_sources.add(handle)
            hits = {h.section_id: h.matched_terms for h in observation.matches
                    if h.catalog_event_id == catalog.event_id}
            frequency = Counter(term for matched in hits.values() for term in matched)
            for section in catalog.sections:
                if section.section_id in hits:
                    address = 'native-section:' + section.section_id
                    owner.sections[address] = (handle, section, name.strip())
                    owner.query_matches[address] = sorted(hits[section.section_id],
                        key=lambda term: (frequency[term], term))
            for event in execution.events:
                if isinstance(event, t.NativeSourceSectionAuthorizedV1) and event.catalog_event_id == catalog.event_id:
                    owner.attempted_sections.add('native-section:' + event.section.section_id)
                if isinstance(event, t.NativeSourceSectionObservedV1) and event.catalog_event_id == catalog.event_id:
                    owner.reads['native-section:' + event.section.section_id] = event
        self.observation = observation

    def offered(self):
        adapter = self.owner.adapter
        if adapter.fence is None:
            # Plan's first catalog precedes its durable claim. This address is
            # navigation only; the selected action must still pass the actual
            # frozen capability/submission guard after authorization.
            if adapter.request.surface.surface_id != 'plan':
                return ()
            turn = SimpleNamespace(world_id=adapter.world_id, user_text=adapter.request.message)
        else:
            turn = adapter.fence.turn
            if not enabled(turn.graph_context_execution.policy):
                return ()
        if self.attempted or not terms(turn.user_text):
            return ()
        return (RetrievalCandidate(handle=action_handle(turn),
            label='Search retained source sections for the current request',
            kind='Corpus lexical navigation, independent of Graph connections; matches are not evidence'),)

    def examined(self):
        if not self.attempted:
            return ()
        turn = self.owner.adapter.fence.turn
        status = self.observation.coverage if self.observation is not None else 'unavailable'
        return (RetrievalCandidate(handle=action_handle(turn), label='Retained source search',
            kind=status + '; coverage of enumerated membership only, not global or semantic completeness'),)

    def revision_metadata(self, handle):
        member = self.members.get(handle)
        if member is None:
            return None
        current = member['artifact'].get('current_revision_id')
        revision = member['revision']
        return {'status_at_capture': ('unknown' if current is None else
                'current' if current == revision['source_revision_id'] else 'historical'),
            'recorded_at': revision['created_at'],
            'campaign_id': member['artifact'].get('campaign_id'),
            'session_id': member['artifact'].get('session_id')}

    def access(self, handle):
        grant, identity, _ = self.owner.sources[handle]
        member = self.members[handle]
        authority = self.owner._bound_authority()
        proof = {'schema': 'dmb_registry_source_origin_v1', 'search_event_id': str(grant.event_id),
            'source_view_sha256': grant.source_view_sha256,
            'artifact': member['artifact'], 'revision': member['revision']}
        from ..integrations.dungeonmind.corpus_source_inventory import verify_registry_source_origin
        from ..integrations.dungeonmind.world_graph_reads import direct_services_from_config

        return verify_registry_source_origin(direct_services_from_config(authority.native_world_id),
            native_world_id=authority.native_world_id, proof=proof)

    def search(self, *, plan=False):
        owner, a = self.owner, self.owner.adapter
        turn = a.fence.turn
        handle = action_handle(turn)
        if not enabled(turn.graph_context_execution.policy) or not terms(turn.user_text):
            raise ValueError('corpus_search_unavailable')
        if plan:
            owner._plan_selection([handle])
        if self.attempted:
            if self.observation is None:
                raise ValueError('corpus_search_unavailable')
            owner._bound_authority()
            return {'schema': 'dmb_corpus_source_search_result_v1',
                'coverage': self.observation.coverage, 'global_completeness': 'not_established',
                'reused_search': True, 'sections': [],
                'reused_section_handles': ['native-section:' + hit.section_id for hit in self.observation.matches]}
        self.attempted = True  # consume before any IO; no automatic retry
        authority = owner._bound_authority()
        from ..integrations.dungeonmind.corpus_source_inventory import collect_source_view
        from ..integrations.dungeonmind.world_graph_reads import direct_services_from_config

        source_view = collect_source_view(direct_services_from_config(authority.native_world_id),
            native_world_id=authority.native_world_id)
        with a.fence.renewer._lock:
            turn = a.fence.renewer._turn
            execution = turn.graph_context_execution
            provider = next(e for e in reversed(execution.events) if isinstance(e, t.ProviderAttemptAuthorizedEventV1))
            grant = t.CorpusSourceSearchAuthorizedV1(kind='corpus_source_search_authorized_v1',
                event_id=uuid4(), sequence=len(execution.events), search_id=uuid4(),
                provider_attempt_id=provider.provider_attempt_id,
                context_receipt_sha256=execution.context_receipt_sha256,
                execution_policy_sha256=execution.execution_policy_sha256,
                world_id=turn.world_id, native_world_id=authority.native_world_id,
                binding_version=authority.binding_version, conversation_id=turn.conversation_id,
                turn_id=turn.turn_id, attempt=turn.attempt, action_handle=handle,
                query_sha256=sha256(turn.user_text.encode()).hexdigest(), query_terms=terms(turn.user_text),
                source_view_json=canonical_json(source_view), source_view_sha256=t.canonical_sha256(source_view))
            owner._commit('authorize_corpus_source_search', authorization=grant)
        matches, catalogs, failed = [], [], False
        from .native_source_navigation import section_query_terms
        from application_state.errors import ApplicationStateValidationError
        for member in source_view['members']:
            artifact, revision = member['artifact'], member['revision']
            key = (artifact['source_artifact_id'], revision['source_revision_id'])
            existing = next((h for h, e in owner.sources.items()
                if (e[1].source_artifact_id, e[1].source_revision_id) == key), None)
            source_handle = existing or ('corpus-source:' + t.canonical_sha256(
                {'search': str(grant.event_id), 'artifact': key[0], 'revision': key[1]}))
            if existing is None:
                name = registered_source_name(artifact)
                if name is None:
                    failed = True
                    continue
                owner.sources[source_handle] = (grant, SourceRevisionIdentity(
                    source_artifact_id=key[0], source_revision_id=key[1]), name.strip())
                self.members[source_handle] = member
            self.members[source_handle] = member
            prior_sections = set(owner.sections)
            try:
                owner.browse(source_handle)
                catalog = owner.catalogs[source_handle]
                catalogs.append(catalog.event_id)
                material = owner.materials.get(catalog.event_id)
                if material is None:
                    failed = True
                    continue
                hits = section_query_terms(material.markdown, catalog.sections, turn.user_text)
                for section in catalog.sections:
                    section_handle = 'native-section:' + section.section_id
                    if hits[section.section_id]:
                        matches.append(t.CorpusSourceSectionMatchV1(catalog_event_id=catalog.event_id,
                            section_id=section.section_id, matched_terms=sorted(hits[section.section_id])))
                    elif section_handle not in prior_sections:
                        owner.sections.pop(section_handle, None)
                        owner.query_matches.pop(section_handle, None)
            except (ValueError, ApplicationStateValidationError):
                failed = True
                catalog = owner.catalogs.get(source_handle)
                if catalog is not None and catalog.event_id not in catalogs:
                    catalogs.append(catalog.event_id)
                owner.unavailable('corpus_source_unavailable')
            finally:
                # Do not retain whole-corpus host material. Graph-origin cache
                # behavior remains unchanged; registry selections reacquire
                # exact bytes at the existing APP reader boundary.
                catalog = owner.catalogs.get(source_handle)
                if isinstance(owner.sources[source_handle][0], t.CorpusSourceSearchAuthorizedV1) and catalog is not None:
                    owner.materials.pop(catalog.event_id, None)
        turn = a.fence.renewer._turn
        event = t.CorpusSourceSearchObservedV1(kind='corpus_source_search_observed_v1',
            event_id=uuid4(), sequence=len(turn.graph_context_execution.events), search_id=grant.search_id,
            query_sha256=grant.query_sha256, source_view_sha256=grant.source_view_sha256,
            catalog_event_ids=catalogs, matches=matches,
            coverage=('partial' if failed or source_view['gaps'] or len(catalogs) != len(source_view['members'])
                      else 'enumerated_membership_scanned'),
            failure_code='corpus_source_unavailable' if failed else None)
        owner._commit('record_corpus_source_search', observation=event)
        self.observation = event
        return {'schema': 'dmb_corpus_source_search_result_v1', 'coverage': event.coverage,
            'global_completeness': 'not_established', 'sections': [
                {'section_handle': 'native-section:' + hit.section_id,
                 'source_name': owner.catalog_names[next(h for h, c in owner.catalogs.items() if c.event_id == hit.catalog_event_id)],
                 'title': next(s.label for c in owner.catalogs.values() if c.event_id == hit.catalog_event_id
                               for s in c.sections if s.section_id == hit.section_id),
                 'matched_query_terms': owner.query_matches['native-section:' + hit.section_id],
                 'source_revision': self.revision_metadata(next(h for h,c in owner.catalogs.items() if c.event_id == hit.catalog_event_id))} for hit in matches]}


@dataclass(frozen=True)
class _NativeSourceView:
    """One Turn snapshot for a single projection or selection check."""

    turn: t.Turn
    authority: object
    query: object = None
    scope_sha256: str | None = None
    admitted_execution: t.SurfaceNativeExecutionV1 | t.BuildPendingExecutionV1 | None = None

    @cached_property
    def events(self):
        from application_state.agent_conversation.native_corpus import (
            NativeBodyReadAuthorizedV1, NativeBodyReadObservedV1, NativeBodySearchAuthorizedV1,
            NativeBodySearchObservedV1, NativeDirectSourceAuthorizedV1, NativeInitialSourceSearchAuthorizedV1,
            NativePlanRequestSearchAuthorizedV1,
        )
        events = self.turn.graph_context_execution.events
        grant = next((e for e in events if isinstance(e,
            (NativeBodySearchAuthorizedV1, NativeInitialSourceSearchAuthorizedV1, NativePlanRequestSearchAuthorizedV1))), None)
        search = next((e for e in events if isinstance(e, NativeBodySearchObservedV1)), None)
        auths = [e for e in events if isinstance(e, (NativeBodyReadAuthorizedV1, NativeDirectSourceAuthorizedV1))]
        reads = {e.authorization_event_id: e for e in events if isinstance(e, NativeBodyReadObservedV1)}
        return grant, search, auths, reads

    @cached_property
    def acquired(self):
        from application_state.agent_conversation.native_corpus import acquired_body_reads, acquired_body_catalogs

        execution = self.turn.graph_context_execution
        catalogs = acquired_body_catalogs(execution)
        return tuple((read, catalogs[read.excerpt.catalog_sha256]) for read in acquired_body_reads(execution))


def _navigation_view(turn, *, fence=None):
    from application_state.agent_conversation.native_execution import uses_build_source_observation

    if uses_build_source_observation(turn.graph_context_execution):
        from application_state.agent_conversation.build_pending_native import pending_native_owner
        from application_state.agent_conversation.native_retrieval import _scope_digest, _source_pins

        matches_checkpoint = getattr(fence, "matches_pending_retrieval_checkpoint", None)
        verified_detached_turn = matches_checkpoint is not None and matches_checkpoint(turn)
        measure = getattr(getattr(fence, "trace", None), "measure_host_work", nullcontext)
        phase = "native_navigation_admitted_projection" if verified_detached_turn else "native_navigation_turn_codec"
        with measure(phase):
            receipt, execution, settlement = pending_native_owner(turn,
                reuse_locked_turn=verified_detached_turn, allow_saved_page_ballot=True)
            authority, query = (settlement.source_authority, settlement.native_query) if settlement else (None, None)
            return _NativeSourceView(turn, authority, query,
                _scope_digest(turn, receipt, execution, _source_pins(authority, query)), execution)
    from application_state.agent_conversation.native_plan_graph_need import effective_plan_source_authority
    return _NativeSourceView(turn, effective_plan_source_authority(
        turn.graph_context_receipt, turn.graph_context_execution.events))


def _navigation_source_context_matches(turn, context, authority):
    from application_state.agent_conversation.native_execution import uses_build_source_observation
    if turn is not None and uses_build_source_observation(turn.graph_context_execution):
        return (context.authority.model_dump(mode='json', exclude={'acquisition_epoch'})
                == authority.model_dump(mode='json', exclude={'acquisition_epoch'})
                and context.authority.acquisition_epoch >= authority.acquisition_epoch)
    return context.authority == authority


def _navigation_query(turn):
    from application_state.agent_conversation.native_context import NativePlayWorldPendingV1
    from application_state.agent_conversation.native_execution import effective_native_query, uses_build_source_observation

    if (type(turn.graph_context_receipt.native_query) is NativePlayWorldPendingV1
            or uses_build_source_observation(turn.graph_context_execution)):
        return effective_native_query(turn.graph_context_receipt, turn.graph_context_execution)
    return turn.graph_context_receipt.native_query


@contextmanager
def _direct_transport(source_session, *, retain_for_search):
    with ExitStack() as direct:
        yield direct
        if retain_for_search:
            # Only idle Core connections survive the direct group. The next
            # search still needs its committed grant and fresh transactions.
            source_session.callback(direct.pop_all().close)


class NativeBodyNavigation:
    """Native source navigation over committed choices and verified passages."""
    def __init__(self, adapter, *, view=None):
        from application_state.agent_conversation.native_corpus import NativeCorpusAuthorityV1
        from ..integrations.dungeonmind.native_corpus_source import NativeCorpusContext
        self.adapter = adapter
        view = self.projection_view(view=view)
        turn = view.turn if view is not None else None
        authority = view.authority if view is not None else adapter.native_source_authority
        context = getattr(adapter, "native_corpus_context", None)
        if isinstance(authority, NativeCorpusAuthorityV1) and (
                not isinstance(context, NativeCorpusContext)
                or not _navigation_source_context_matches(turn, context, authority)):
            raise ValueError("Native navigation requires its original trusted source context")
        self._source_choice_context = None
        self._focused_pair = None
        self._creative_pair = None
        self._page_handles = set()
        self._source_display = None
        self._direct_sources = None
        self._recap_handles = set()
        self._captured_recap_passages = {}

    def _page_basis(self):
        from application_state.agent_conversation.build_source_free import scoped_core_page

        turn = getattr(getattr(self.adapter, "fence", None), "turn", None)
        from application_state.agent_conversation.native_play_source_settlement import world_page_only
        if getattr(turn, "graph_context_execution", None) is not None and world_page_only(turn.graph_context_execution):
            return turn.graph_context_execution.policy.action.intent
        if turn is not None and scoped_core_page(getattr(turn, "graph_context_execution", None)):
            return turn.graph_context_receipt.work_context.source_basis
        return None

    def _source_choices(self):
        if self._page_basis() is not None:
            self._source_display = {}
            return {}
        # Existing Core catalogue is metadata only. Source bodies require the
        # later explicit, durable controller selection and refreshed Core read.
        context = self.adapter.native_corpus_context
        if self._source_choice_context is not context:
            from application_state.agent_conversation.native_corpus import native_direct_source_handle
            from ..integrations.dungeonmind.native_corpus_source import is_recap_artifact
            from .native_source_display import source_display_metadata
            from ..integrations.dungeonmind.native_corpus_source import _registry_page

            items = context.source_offer_metadata()
            self._page_handles = set()
            labels = source_display_metadata(items, context.authority)
            from application_state.agent_conversation.build_source_free import page_producer_digest
            from application_state.agent_conversation.native_play_source_settlement import (
                NativePlaySourceSettledV1, is_comparison_page,
            )
            turn = getattr(getattr(self.adapter, "fence", None), "turn", None)
            self._focused_pair = None
            execution = getattr(turn, "graph_context_execution", None)
            pin = next((e.creative_page_sha256 for e in getattr(execution, "events", ())
                        if type(e) is NativePlaySourceSettledV1), None)
            self._creative_pair = None
            self._source_display, self._direct_sources = {}, {}
            self._recap_handles = set()
            for item, label in zip(items, labels):
                pair = (item.source_artifact.source_artifact_id, item.source_revision.source_revision_id)
                self._source_display[pair] = label
                if getattr(turn, "graph_context_execution", None) is not None and is_comparison_page(
                        turn.graph_context_execution, item.source_artifact, item.source_revision):
                    self._focused_pair = pair
                if pin and pin == page_producer_digest(
                        execution.policy.action.intent, item.source_artifact, item.source_revision):
                    self._creative_pair = pair
                recap = is_recap_artifact(item.source_artifact)
                handle = native_direct_source_handle(
                    context.authority, *pair, item.source_revision.content_sha256, passage_only=True,
                )
                self._direct_sources[handle] = (pair, item.source_revision.content_sha256, label)
                if recap:
                    self._recap_handles.add(handle)
                elif _registry_page(item):
                    self._page_handles.add(handle)
            self._source_choice_context = context
        return self._direct_sources

    def _bind_page_target_title(self, target):
        """Resolve a typed Page qualifier against the current admitted offers."""
        if target is None:
            return None
        supplied = target.document_title.strip().casefold()
        titles = [
            display["label"] for handle in self._page_handles
            if (display := self._direct_sources[handle][2])["origin_matches_current_metadata"] is True
            and display["label"]
        ]
        if any(title.casefold() == supplied for title in titles):
            return target
        qualified = [title for title in titles if f"Page {title}".casefold() == supplied]
        if len(qualified) == 1:
            return target.model_copy(update={"document_title": qualified[0]})
        return target

    def legacy_passage_sources(self, selection, *, eligible=None):
        """Recover an older selected passage handle without offering it on a new ballot."""
        from application_state.agent_conversation.native_corpus import (
            native_direct_source_handle,
        )

        choices = self._source_choices()
        if selection is None:
            return {}
        missing = {h for h in selection.selected_handles if h.startswith("native-direct-source:")} - choices.keys()
        if not missing:
            return {}
        recovered = {}
        for marked in self._recap_handles | self._page_handles:
            if eligible is not None and marked not in eligible:
                continue
            pair, digest, _ = choices[marked]
            legacy = native_direct_source_handle(self.adapter.native_corpus_context.authority, *pair, digest)
            if legacy in missing:
                recovered[legacy] = choices[marked]
        return recovered

    def _direct_source_offer(self, handle, display):
        name = source_display_name(display, 'Admitted source')
        # Only a comparison can expand a filtered menu. Creative context labels existing entries.
        if self._direct_sources[handle][0] in (self._focused_pair, self._creative_pair):
            name = "Current Build Page · " + name
        if handle in self._page_handles:
            return RetrievalCandidate(handle=handle, label="Read saved page passage: " + name,
                                      kind=DIRECT_PAGE_PASSAGE_KIND)
        if handle in self._recap_handles:
            return RetrievalCandidate(handle=handle, label='Read recap passage: ' + name,
                kind=DIRECT_RECAP_PASSAGE_KIND)
        return RetrievalCandidate(handle=handle, label='Read source passage: ' + name, kind=DIRECT_SOURCE_PASSAGE_KIND)

    def _source_name(self, catalog):
        self._source_choices()
        source = catalog.source
        display = self._source_display.get((source.artifact.source_artifact_id, source.revision.source_revision_id))
        name = source_display_name(display, catalog.sections[0].label)
        if self._focused_pair == (source.artifact.source_artifact_id, source.revision.source_revision_id):
            return "Current Build Page · " + name
        return name

    def _read_label(self, catalog, section_id=None):
        name = self._source_name(catalog)
        if section_id is None:
            return name
        section = next(row for row in catalog.sections if row.section_id == section_id)
        return f"{name} · {section.label} · lines {section.line_start}–{section.line_end}"

    def _events(self, turn=None):
        return _NativeSourceView(turn if turn is not None else self.adapter.fence.turn, None).events

    @staticmethod
    def _handle(auth):
        from application_state.agent_conversation.native_corpus import (
            native_body_handle, native_full_document_handle, NativeDirectSourceAuthorizedV1)
        if isinstance(auth, NativeDirectSourceAuthorizedV1):
            return auth.selected_handle()
        return (native_full_document_handle(auth.catalog_sha256) if auth.retrieval_kind == "full_document"
            else native_body_handle(auth.catalog_sha256, auth.section_id))

    def _keyword_catalog(self, view=None):
        from application_state.agent_conversation.native_retrieval import scope_digest
        from application_state.agent_conversation.native_source_keywords import keyword_catalog_for_turn
        turn = view.turn if view is not None else self.adapter.fence.turn
        scope = view.scope_sha256 if view is not None else None
        return keyword_catalog_for_turn(turn, scope if scope is not None else scope_digest(turn))

    def _keyword_offers(self, view):
        from application_state.agent_conversation.native_retrieval import eligible_offer_sha256, native_selection_types
        from application_state.agent_conversation.native_source_keywords import KEYWORD_KIND
        turn = view.turn
        # Discovery with actual choices counts as a ballot. The empty
        # opening before source preparation could not have offered hints.
        empty_discovery = eligible_offer_sha256((), ("discover_more", "finish_retrieval"))
        selections = native_selection_types()
        if (type(turn.graph_context_receipt) not in (t.SurfaceNativeContextReceiptV1, t.BuildPendingContextReceiptV1)
                or view.acquired or any(type(e) in selections and not (
                    e.operation == "discover_more" and getattr(e, "eligible_offer_sha256", None) == empty_discovery)
                    for e in turn.graph_context_execution.events)):
            return ()
        return tuple(RetrievalCandidate(handle=handle, label=repr(word), kind=KEYWORD_KIND)
            for handle, word in self._keyword_catalog(view).items())

    def _selected_keywords(self, view):
        from application_state.agent_conversation.native_source_keywords import acknowledged_keyword_catalog
        return set(acknowledged_keyword_catalog(view.turn, scope_sha256=view.scope_sha256).values())

    def expansion_handle(self, view=None):
        from application_state.agent_conversation.native_retrieval import source_expansion_handle
        if view is None:
            return source_expansion_handle(self.adapter.fence.turn)
        return source_expansion_handle(view.turn, scope_sha256=view.scope_sha256)

    def _expanded(self, view):
        from application_state.agent_conversation.native_retrieval import source_expansion_selected
        return source_expansion_selected(view.turn, scope_sha256=view.scope_sha256)

    def _scoped_offers(self, rows, search, *, view, event_nominations=frozenset()):
        if memory_lens(view.turn.graph_context_execution) is not None:
            if search is None:
                return tuple(rows)
            return tuple(row for row in rows if row.kind == "Exact source section")
        if self._page_basis() is not None:
            return tuple(row for row in rows if row.kind == "Exact source section")
        turn = view.turn
        if type(turn.graph_context_receipt) not in (t.SurfaceNativeContextReceiptV1, t.BuildPendingContextReceiptV1):
            return tuple(rows)
        from .native_source_candidate_scope import (
            explicit_source_pairs, opening_session_end, post_named_recap_source_pairs, preferred_source_pairs, recap_pairs_after,
        )
        self._source_choices()
        from application_state.agent_conversation.native_corpus import (
            NativeAuthoredSourceReadV1, contextual_source_request, lexical_session_cutoff,
        )
        contextual = contextual_source_request(turn.graph_context_execution, turn.user_text)
        scope_text = contextual.query if contextual is not None else turn.user_text
        references = set()
        if search is None or opening_session_end(scope_text) is not None:
            references = {(read.catalog.source.artifact.source_artifact_id, read.catalog.source.revision.source_revision_id)
                for read in turn.graph_context_execution.events if isinstance(read, NativeAuthoredSourceReadV1)}
        pairs = preferred_source_pairs(scope_text, self._source_display, opened_reference_pairs=references)
        if pairs is not None and self._focused_pair is not None:
            pairs = set(pairs) | {self._focused_pair}
        keywords = self._selected_keywords(view) if search is not None else set()
        query = view.query if view.query is not None else _navigation_query(turn)
        cutoff = lexical_session_cutoff(turn.graph_context_execution, turn.user_text)
        excluded = recap_pairs_after(cutoff, self._source_display) if cutoff is not None else set()
        excluded |= post_named_recap_source_pairs(
            getattr(query, "named_recap_bound", None),
            self._source_display,
        )
        focus = (getattr(query, "episode_campaign_focus", None)
                 if search is not None else None)
        if pairs is None and not keywords and cutoff is None and not excluded and focus is None:
            return tuple(rows)
        addresses = {handle: pair for handle, (pair, _, _) in self._direct_sources.items()}
        if search is not None:
            from application_state.agent_conversation.native_corpus import (
                native_body_handle, native_full_document_handle,
            )
            for catalog in search.catalogs:
                pair = (catalog.source.artifact.source_artifact_id, catalog.source.revision.source_revision_id)
                addresses[native_full_document_handle(catalog.catalog_sha256)] = pair
                for section in catalog.sections:
                    handle = native_body_handle(catalog.catalog_sha256, section.section_id)
                    addresses[handle] = pair
        if excluded:
            rows = [row for row in rows if addresses.get(row.handle) not in excluded]
        if self._expanded(view):
            return tuple(rows)
        known = set(self._source_display)
        narrowed = [row for row in rows if pairs is None or row.handle not in addresses or
            addresses[row.handle] not in known or addresses[row.handle] in pairs]
        if search is not None:
            from application_state.agent_conversation.native_corpus import native_body_handle
            from .native_source_candidate_scope import as_of_passage_handles, has_source_scope_besides_cutoff
            hits = {native_body_handle(hit.catalog_sha256, hit.section_id): set(hit.matched_terms)
                for hit in search.matches}
            # A positive hit can prioritize known sections. Unknown metadata and
            # all full-document/Graph/Rules choices remain reachable. No literal
            # match is not semantic absence, so retain the current view then.
            if keywords and any(keywords & hits.get(row.handle, set()) for row in narrowed):
                explicit = (explicit_source_pairs(scope_text,self._source_display,references)
                    if opening_session_end(scope_text) is not None else set())
                narrowed = [row for row in narrowed if row.handle not in hits
                    or keywords & hits[row.handle] or addresses.get(row.handle) in explicit]
            if cutoff is not None and (not keywords or not any(
                    has_source_scope_besides_cutoff(text, self._source_display)
                    for text in {turn.user_text, scope_text})):
                as_of = as_of_passage_handles(scope_text, hits, addresses, self._source_display,
                                              excluded_pairs=excluded)
                if as_of:
                    # Keep the eligible keyword choices alongside the confirmed window.
                    preferred = {row.handle for row in narrowed}
                    if not keywords:
                        as_of_pairs = {addresses[handle] for handle in as_of}
                        preferred = {handle for handle in preferred & event_nominations
                                     if addresses.get(handle) in as_of_pairs}
                    narrowed = [row for row in rows if row.handle in as_of or row.handle in preferred
                                or row.handle not in addresses]
        if focus is not None and (focus.source_artifact_id, focus.source_revision_id) in addresses.values():
            from .native_source_candidate_scope import episode_campaign_source_pairs
            deferred = episode_campaign_source_pairs(focus, self._source_display)
            narrowed = [
                row for row in narrowed
                if row.kind != "Exact source section" or addresses.get(row.handle) not in deferred
            ]
        # Explicitly named or already-opened sources survive every heuristic
        # narrowing stage. `rows` has already passed the hard cutoff above, so
        # this cannot reintroduce an excluded or unadmitted candidate.
        if opening_session_end(scope_text) is not None:
            explicit = explicit_source_pairs(scope_text,self._source_display,references)
            retained_handles = {row.handle for row in narrowed}
            narrowed = [row for row in rows if row.handle in retained_handles or addresses.get(row.handle) in explicit]
        if (sum(row.handle not in event_nominations for row in narrowed)
                != sum(row.handle not in event_nominations for row in rows)):
            narrowed.append(RetrievalCandidate(handle=self.expansion_handle(view),
                label='Expand source search if the currently offered passages cannot establish the requested details',
                kind='Expand to all other admitted native sources and matching sections; no source text is read by this choice'))
        return tuple(narrowed)

    def discover_initial(self):
        """Commit request-owned lexical discovery once, before retrieval votes.

        A retained grant without its observation is an interrupted search, not
        permission to repeat Core reads or fall back to the old search action.
        """
        from application_state.agent_conversation.native_corpus import (
            NativeCorpusAuthorityV1, NativeInitialSourceSearchAuthorizedV1, initial_source_discovery_enabled,
            NativePlanRequestSearchAuthorizedV1, request_source_discovery_enabled,
            plan_intent_excludes_source_discovery, plan_opening_excludes_corpus_discovery,
            build_initial_source_settlement,
        )
        a = self.adapter
        turn = a.fence.turn
        if (plan_intent_excludes_source_discovery(turn.graph_context_execution.events)
                or plan_opening_excludes_corpus_discovery(turn.graph_context_execution.events)):
            return
        request_owned = request_source_discovery_enabled(turn.graph_context_receipt, turn.graph_context_execution)
        execution = turn.graph_context_execution
        build_owned = build_initial_source_settlement(execution) is not None
        required_initial = request_owned or initial_source_discovery_enabled(execution)
        if build_owned:
            from application_state.agent_conversation.native_retrieval import NativeRetrievalAuthorizedV1

            if any(type(event) is NativeRetrievalAuthorizedV1 for event in execution.events):
                return
        if not (required_initial or build_owned):
            return
        view = _navigation_view(turn, fence=self.adapter.fence)
        if not isinstance(view.authority, NativeCorpusAuthorityV1):
            return
        grant_type = NativePlanRequestSearchAuthorizedV1 if request_owned else NativeInitialSourceSearchAuthorizedV1
        method = 'authorize_native_plan_request_search' if request_owned else 'authorize_initial_native_source_search'
        with a.fence.renewer._lock:
            grant, search, _, _ = self._events()
            if grant is not None:
                if type(grant) is not grant_type:
                    raise ValueError("Readonly Plan requires request-owned initial discovery, not the retired search route")
                # Replay through the actual APP owner refreshes/guards retained
                # state; public event presence alone is not a durable receipt.
                self._commit(method, event_id=grant.event_id)
                grant, search, _, _ = self._events()
                if (search is None or search.authorization_event_id != grant.event_id):
                    raise ValueError("Initial source discovery was interrupted; explicit recovery is required")
                return
            from application_state.agent_conversation.native_plan_assertions import NativeGraphQueryV4

            query = view.query
            if build_owned and not required_initial and self._page_basis() is None:
                # The direct recap reader already nominates exact passages.
                # Leave lexical search on the ballot for additional evidence.
                from .native_source_candidate_scope import explicit_source_pairs, verified_recap_session
                self._source_choices()
                recaps = {pair: display for pair, display in self._source_display.items()
                          if verified_recap_session(display) is not None}
                if explicit_source_pairs(turn.user_text, recaps):
                    return
            if (build_owned and not required_initial and isinstance(query, NativeGraphQueryV4) and query.object_matches
                    and (query.matches or query.assertion_matches)):
                # Keep the first mixed ballot available to acquire Graph support
                # before direct passage nomination charges the shared recap cap.
                return
            context = a.native_corpus_context
            grant = self._commit(method, event_id=uuid4())
        self._capture_search(grant, turn.world_id, context)

    def _capture_search(self, grant, world_id, context):
        from ..integrations.dungeonmind.native_corpus_source import NativeRecapTransferBudget, capture_native_sources
        from application_state.agent_conversation.native_corpus import contextual_source_request, lexical_session_cutoff

        turn = self.adapter.fence.turn
        contextual = contextual_source_request(turn.graph_context_execution, turn.user_text)
        query = contextual.lexical_query if contextual is not None else turn.user_text
        if sha256(query.encode()).hexdigest() != grant.query_sha256:
            raise ValueError("Native source capture query differs from its grant")
        cutoff = None
        if type(turn.graph_context_receipt) in (t.SurfaceNativeContextReceiptV1, t.BuildPendingContextReceiptV1):
            cutoff = lexical_session_cutoff(turn.graph_context_execution, turn.user_text)
        lens = memory_lens(turn.graph_context_execution)
        if lens:
            cutoff = None
        trace = getattr(self.adapter, "trace", None)
        reserve_transfer = getattr(self.adapter, 'reserve_recap_transfer', None)
        with trace.measure_host_work("native_source_materialization") if trace is not None else nullcontext():
            cutoff_balance_request = None
            if cutoff is not None:
                owners = (turn.graph_context_receipt, *turn.graph_context_execution.events)
                named_bound = any(getattr(getattr(owner, field, None), 'named_recap_bound', None) is not None
                    for owner in owners for field in ('native_query', 'query'))
                if not named_bound:
                    cutoff_balance_request = turn.user_text
            with ExitStack() as transport:
                # Borrow any adjacent direct connections. Core still
                # opens fresh transactions for each authority and release check.
                if getattr(context, "record_catalog", False):
                    repo = context.repository
                    for database, method in (
                        (repo, "reuse_native_source_read_connection"),
                        (getattr(repo, "record_database", None), "reuse_record_read_connection"),
                    ):
                        reuse = getattr(database, method, None)
                        if reuse is not None:
                            try:
                                transport.enter_context(reuse())
                            except PersistenceUnavailableError:
                                # Only setup is optional. Never replay a failed capture.
                                pass
                capture = capture_native_sources(managed_world_id=world_id,
                    principal=context.principal, prepared=context, user_text=query,
                    source_scope_text=contextual.query if contextual is not None else query,
                    recap_session_cutoff=cutoff, cutoff_balance_request=cutoff_balance_request,
                    reserve_transfer=reserve_transfer, page_basis=self._page_basis(), **({"recap_memory": lens} if lens else {}))
        self._commit('observe_native_body_search', event_id=uuid4(),
            authorization_event_id=grant.event_id, capture=capture)
        if isinstance(reserve_transfer, NativeRecapTransferBudget):
            reserve_transfer.remember_captured_passages(capture.published_recaps)
        self._captured_recap_passages = {
            catalog.source.evidence_ref_id: (catalog, excerpt.text)
            for catalog, excerpt in capture.published_recaps
        }

    @staticmethod
    def _readable_events(view, admitted_passages):
        from application_state.agent_conversation.native_corpus import (
            NativeInitialSourceSearchAuthorizedV1, initial_source_discovery_enabled,
            NativePlanRequestSearchAuthorizedV1, request_source_discovery_enabled,
        )

        turn = view.turn
        grant, search, auths, reads = view.events
        request_owned = request_source_discovery_enabled(turn.graph_context_receipt, turn.graph_context_execution)
        expected_grant = NativePlanRequestSearchAuthorizedV1 if request_owned else NativeInitialSourceSearchAuthorizedV1
        if ((request_owned or initial_source_discovery_enabled(turn.graph_context_execution))
                and type(grant) is not expected_grant):
            raise ValueError("Readonly Plan requires initial source discovery before retrieval preparation")
        if tuple(auth for auth in auths if auth.event_id not in reads) != admitted_passages:
            raise ValueError("Native source read has an unresolved durable grant")
        if grant is not None and search is None:
            raise ValueError("Native source search has an unresolved durable grant")
        return grant, search, auths

    def offered(self, *, view=None, admitted_passages=()):
        from application_state.agent_conversation.native_corpus import (
            NativeCorpusAuthorityV1, NativePublishedPassage, lexical_query_text, native_corpus_search_handle,
            native_body_handle, native_full_document_handle, short_world_note_candidate,
        )
        if self.adapter.fence is None:
            if not isinstance(self.adapter.native_source_authority,NativeCorpusAuthorityV1):
                return ()
            # Pre-claim offers are Core metadata only; actual reads still require
            # the acknowledged native decision under the accepted Turn claim.
            rows=[self._direct_source_offer(handle, display)
                for handle,(_pair,_digest,display) in self._source_choices().items()]
            rows.append(RetrievalCandidate(handle=native_corpus_search_handle(
                sha256(self.adapter.request.message.encode()).hexdigest()),
                label='Search admitted native source sections for the current question',
                kind='Source lexical navigation; not evidence or semantic completeness'))
            return tuple(rows)
        view = view if view is not None else _navigation_view(self.adapter.fence.turn, fence=self.adapter.fence)
        turn = view.turn
        if not isinstance(view.authority, NativeCorpusAuthorityV1):
            return ()
        grant, search, auths = self._readable_events(view, admitted_passages)

        def source_identity(catalog):
            source = catalog.source
            revision = source.revision
            return (source.artifact.source_artifact_id, revision.source_revision_id,
                    revision.content_sha256)

        from application_state.agent_conversation.native_corpus import (
            NativeDirectSourceAuthorizedV1,
        )

        attempted = {self._handle(auth) for auth in auths}
        # A historical grant already spent the choice for this revision.
        spent = {(a.source_artifact_id, a.source_revision_id, a.content_sha256)
                 for a in auths if isinstance(a, NativeDirectSourceAuthorizedV1)}
        acquired = view.acquired
        opened_pairs = {source_identity(catalog)[:2]
                        for read, catalog in acquired if read.excerpt.selector_policy == 'native_full_document_v1'}
        rows = []
        lens = memory_lens(turn.graph_context_execution)
        direct = self._source_choices() if not lens and type(turn.graph_context_receipt) in (t.SurfaceNativeContextReceiptV1, t.BuildPendingContextReceiptV1) else {}
        direct_positions = {}
        for handle, (pair, digest, display) in direct.items():
            if handle not in attempted and pair not in opened_pairs and (*pair, digest) not in spent:
                direct_positions[(*pair, digest)] = len(rows)
                rows.append(self._direct_source_offer(handle, display))
        from application_state.agent_conversation.native_corpus import uses_passage_selection
        from application_state.agent_conversation.native_retrieval import native_selection_types
        execution = turn.graph_context_execution
        reviewed = {handle for selection in execution.events if isinstance(selection, native_selection_types())
                    for handle in selection.selected_handles}
        passages = uses_passage_selection(execution)
        if passages:
            from application_state.agent_conversation.native_source_catalog import INSPECTED_SOURCE_SELECTOR

            for read, catalog in acquired:
                if read.excerpt.selector_policy != "native_full_document_v1":
                    continue
                for section in catalog.sections:
                    handle = native_body_handle(catalog.catalog_sha256, section.section_id)
                    if handle in reviewed or section.byte_end - section.byte_start == catalog.body_bytes:
                        continue
                    rows.append(RetrievalCandidate(handle=handle,
                        label=self._source_name(catalog) + f" · {section.label} · lines {section.line_start}–{section.line_end}",
                        kind="Select passage from inspected source",
                        reviewed_passage=(read.excerpt.text[section.char_start:min(section.char_end, section.char_start + 240)]
                            if catalog.selector_policy == INSPECTED_SOURCE_SELECTOR else None)))
                    attempted.add(handle)
        if grant is None:
            query = lexical_query_text(execution, turn.user_text)
            rows.append(RetrievalCandidate(handle=native_corpus_search_handle(sha256(query.encode()).hexdigest()),
                label="Search admitted native source sections for the current question",
                kind="Source lexical navigation; not evidence or semantic completeness"))
            if self._page_basis() is not None:
                return tuple(rows)
            if not lens:
                rows.extend(self._keyword_offers(view))
            return self._scoped_offers(rows, search, view=view)
        surface = getattr(getattr(turn.graph_context_receipt, "work_context", None), "surface_id", None)
        offer_passage_after_document = passages or surface == "play"

        acquired_by_source = defaultdict(list)
        for read, catalog in acquired:
            acquired_by_source[source_identity(catalog)].append(read.excerpt)

        def opened(excerpts, start, end, *, section_vote=False):
            return any(excerpt.section.byte_start <= start and excerpt.section.byte_end >= end
                and not (section_vote and offer_passage_after_document
                         and excerpt.selector_policy == 'native_full_document_v1')
                for excerpt in excerpts)

        hits = {(row.catalog_sha256, row.section_id): row.matched_terms for row in search.matches}
        event_labels = {}
        if search.event_passage_projection is not None:
            for support in search.event_passage_projection.passages:
                event_labels.setdefault((support.catalog_sha256, support.section_id), support.label)
        event_nominations = set()
        direct_pairs = {pair for pair, _, _ in direct.values()}
        from ..integrations.dungeonmind.native_corpus_source import is_recap_artifact
        for catalog in search.catalogs:
            if lens and not lens.admits_catalog(catalog):
                continue
            if (not isinstance(catalog, NativePublishedPassage)
                    and is_recap_artifact(catalog.source.artifact)):
                continue
            identity = source_identity(catalog)
            excerpts = acquired_by_source.get(identity, ())
            name = self._source_name(catalog)
            matched = [row for row in catalog.sections if (catalog.catalog_sha256, row.section_id) in hits]
            # An indivisible note has no section action. Keep the lexical match
            # on the existing explicit choice without opening it or adding a vote.
            position = direct_positions.get(identity)
            if position is not None and matched and short_world_note_candidate(catalog):
                offer = rows[position]
                terms = hits[(catalog.catalog_sha256, matched[0].section_id)]
                rows[position] = offer.model_copy(update={"label": offer.label + " · matched terms: " + ", ".join(terms)})
            for section in catalog.sections:
                key = (catalog.catalog_sha256, section.section_id)
                if key not in hits and key not in event_labels:
                    continue
                # A degenerate one-section document offers only its explicit
                # full-document action, never an implicit whole-body section.
                if section.byte_start == 0 and section.byte_end == catalog.body_bytes:
                    continue
                handle = native_body_handle(catalog.catalog_sha256, section.section_id)
                if handle not in attempted and not opened(excerpts, section.byte_start, section.byte_end, section_vote=True):
                    label = section.label
                    if passages:
                        label += f" · lines {section.line_start}–{section.line_end}"
                    if key in event_labels:
                        label += " · Event: " + event_labels[key]
                    if key in hits:
                        label += " · matched terms: " + ", ".join(hits[key])
                    else:
                        event_nominations.add(handle)
                    rows.append(RetrievalCandidate(handle=handle,
                        label=name + " · " + label,
                        kind="Exact source section"))
            handle = native_full_document_handle(catalog.catalog_sha256)
            if (not isinstance(catalog, NativePublishedPassage) and identity[:2] not in direct_pairs
                    and matched and handle not in attempted and not opened(excerpts, 0, catalog.body_bytes)):
                terms = sorted({term for section in matched
                                for term in hits[(catalog.catalog_sha256, section.section_id)]})
                rows.append(RetrievalCandidate(handle=handle,
                    label="Read full document: " + name + " · matched terms: " + ", ".join(terms),
                    kind="Explicit full-document read"))
        return self._scoped_offers(rows, search, view=view, event_nominations=event_nominations)

    def examined(self, *, view=None):
        from application_state.agent_conversation.native_corpus import NativeCorpusAuthorityV1, native_corpus_search_handle
        if self.adapter.fence is None:
            return ()
        view = view if view is not None else _navigation_view(self.adapter.fence.turn, fence=self.adapter.fence)
        turn, authority = view.turn, view.authority
        if authority is None:
            return ()
        if not isinstance(authority, NativeCorpusAuthorityV1):
            return (RetrievalCandidate(handle="native-source-unavailable:" + authority.failure_code,
                label="Native source inspection unavailable", kind=authority.failure_code + "; not evidence of absence"),)
        grant, search, auths, reads = view.events
        rows = []
        if grant is not None:
            incomplete = ('; published recap ranges remain unexplored'
                          if search is not None and search.published_recaps_incomplete else '')
            rows.append(RetrievalCandidate(handle=native_corpus_search_handle(grant.query_sha256),
                label="Admitted native source search", kind=(
                    f"Navigation scan: {search.source_count} accessible revisions, {search.unavailable_source_count} unavailable; semantic/global completeness not established{incomplete}"
                    if search is not None else "Unresolved source search")))
        from application_state.agent_conversation.native_corpus import (
            NativeAuthoredSourceReadV1, native_body_handle, native_full_document_handle,
        )
        for read, catalog in view.acquired:
            excerpt = read.excerpt
            full = excerpt.section.byte_start == 0 and excerpt.section.byte_end == catalog.body_bytes
            handle = (native_full_document_handle(catalog.catalog_sha256) if full
                else native_body_handle(catalog.catalog_sha256, excerpt.section.section_id))
            from application_state.agent_conversation.native_corpus import request_source_discovery_enabled
            review_passage = (not full and not isinstance(read, NativeAuthoredSourceReadV1)
                              and request_source_discovery_enabled(
                                  turn.graph_context_receipt, turn.graph_context_execution))
            rows.append(RetrievalCandidate(handle=handle,
                reviewed_passage=excerpt.text if review_passage else None,
                label=self._source_name(catalog) + " · " + excerpt.section.label
                    + f" · lines {excerpt.section.line_start}–{excerpt.section.line_end}",
                kind=("Acquired user-selected source text; mandatory writer input" if isinstance(read, NativeAuthoredSourceReadV1)
                    else "Acquired exact source text") + "; not an answer-sufficiency verdict"))
        for auth in auths:
            read = reads.get(auth.event_id)
            if read is None or read.excerpt is None:
                rows.append(RetrievalCandidate(handle=self._handle(auth), label="Previously selected native source extent",
                    kind="Unavailable source read" if read is not None else "Unresolved source read"))
        if type(turn.graph_context_receipt) in (t.SurfaceNativeContextReceiptV1, t.BuildPendingContextReceiptV1):
            from application_state.agent_conversation.native_source_keywords import retained_keyword_candidates
            focus = retained_keyword_candidates(turn, scope_sha256=view.scope_sha256)
            if focus and self._expanded(view):
                rows.extend(focus)
        return tuple(rows)

    def ballot_rows(self, *, view=None):
        view = self.projection_view(view=view)
        return self.offered(view=view), self.examined(view=view)

    def projection_view(self, *, view=None):
        if self.adapter.fence is None:
            return None
        turn = self.adapter.fence.turn
        return view if view is not None and view.turn is turn else _navigation_view(turn, fence=self.adapter.fence)

    def _commit(self, method, **fields):
        a = self.adapter
        trace = getattr(a, "trace", None)
        from application_state.agent_conversation.native_execution import uses_build_source_observation

        pending = uses_build_source_observation(a.fence.turn.graph_context_execution)
        with trace.measure_host_work("native_source_append") if trace is not None else nullcontext():
            if pending:
                fields['authorize_current_access'] = a.pending_build_access
            elif method in {'authorize_native_body_reads', 'authorize_native_direct_sources',
                          'observe_native_body_reads', 'observe_native_direct_sources'}:
                events = a.fence.commit_session_source_events(method, **fields)
                if events is not None:
                    return events
            result = a.fence.commit(method, **fields)
        a.turn = result[0]
        if method in {'authorize_native_direct_sources', 'authorize_native_body_reads',
                      'observe_native_body_reads', 'observe_native_direct_sources'}:
            from application_state.agent_conversation.native_reads import committed_source_events, following_lexical_grant_id
            ids = tuple(row['event_id'] for row in fields.get('reads', fields.get('grants', ())))
            if fields.get('authorize_following_search') is True:
                ids += (following_lexical_grant_id(ids[-1]),)
            return committed_source_events(
                result[0].graph_context_execution.events, ids,
                include_passages=bool(fields.get('following_passage_handles')),
            )
        if pending:
            return next(e for e in result[0].graph_context_execution.events if e.event_id == fields['event_id'])
        return result[0].graph_context_execution.events[-1]

    def _fulfilled_in_current_selection(self, handle, *, current_selection_only=False):
        """A prior read in this acknowledged batch may cover a selected section.

        The controller can select a full document and one of its sections at
        once. Do not reopen the section or label its already acquired text as
        unavailable. Prior decisions and merely similar sources cannot satisfy it.
        """
        from application_state.agent_conversation.build_pending_native import read_selection as current_selection
        if not handle.startswith('native-body:'):
            return False
        owner = self.adapter.fence.renewer
        with owner._lock:
            if owner._session is not None:
                return owner._session.covers_source_selection(handle, current_selection_only=current_selection_only)
            turn = self.adapter.fence.turn
        return self._selection_covers_section(turn.graph_context_execution, current_selection(turn), handle,
            current_selection_only=current_selection_only)

    @staticmethod
    def _selection_covers_section(execution, selection, handle, *, current_selection_only=False):
        from application_state.agent_conversation.native_corpus import selected_batch_covering_reads

        return bool(selected_batch_covering_reads(
            execution, selection, handle,
            current_selection_only=current_selection_only,
        ))

    def select(self, handles, *, conclude_if_terminal=False, admitted_passages=(), admitted_selection=None):
        # Reuse transports across selected work and publish each grant before I/O.
        from application_state.agent_conversation.service import reuse_source_append_connection

        measure = getattr(getattr(self.adapter, "trace", None), "measure_host_work", nullcontext)
        with (measure("native_source_selection"), reuse_source_append_connection(),
              closing(ExitStack()) as source_session):
            return self._select_with_read_session(handles, source_session,
                conclude_if_terminal=conclude_if_terminal, admitted_passages=admitted_passages,
                admitted_selection=admitted_selection)

    def _select_with_read_session(self, handles, source_session, *, conclude_if_terminal, admitted_passages,
                                  admitted_selection):
        from application_state.agent_conversation.hybrid_action import resolved_target
        from application_state.agent_conversation.native_corpus import (
            NativeBodyReadAuthorizedV1, NativePublishedPassage, lexical_query_text, native_corpus_search_handle,
        )
        from application_state.agent_conversation.native_reads import NativeBodyCapture, selected_body_extents
        from .native_retrieval_runtime import CORPUS_READ_PREFIXES
        from ..integrations.dungeonmind.native_corpus_source import (
            DirectNativeSourceBatch, NativeCorpusContext, is_recap_artifact, read_native_corpus_member,
            reopen_published_recap_passages,
        )
        a = self.adapter
        trace = getattr(a, "trace", None)
        measure = getattr(trace, "measure_host_work", nullcontext)
        with measure("native_source_selection_validation"):
            context = getattr(a, "native_corpus_context", None)
            if not isinstance(context, NativeCorpusContext):
                raise ValueError("Native navigation requires its original trusted source context")
            view = _navigation_view(a.fence.turn, fence=a.fence)
            if not _navigation_source_context_matches(view.turn, context, view.authority):
                raise ValueError("Native navigation requires its original trusted source context")
            reuse_connection = getattr(context.repository, "reuse_native_source_read_connection", None)
            requested = set(handles)
            if not requested or len(requested) != len(handles):
                raise ValueError('Native source selection requires distinct selected handles')
            granted = set()
            if admitted_passages:
                if any(type(grant) is not NativeBodyReadAuthorizedV1 or grant.retrieval_kind != 'section'
                       for grant in admitted_passages) or any(not handle.startswith('native-body:') for handle in handles):
                    raise ValueError('Preissued grants require a selected passage group')
                granted = {self._handle(grant) for grant in admitted_passages}
                if not granted <= requested:
                    raise ValueError('Native source selection differs from its preissued passage grants')
            if admitted_selection is not None:
                from application_state.agent_conversation.native_reads import _current_body_selection

                current = _current_body_selection(view.turn, view.turn.graph_context_execution)
                if (current != admitted_selection or current.operation != 'select_candidates'
                        or tuple(h for h in current.selected_handles if h in requested) != tuple(handles)
                        or any(not h.startswith(CORPUS_READ_PREFIXES) for h in handles)
                        or any(g.provider_attempt_id != current.controller_attempt_id for g in admitted_passages)):
                    raise ValueError('Native source batch differs from its current acknowledged selection')
                grant, _, prior_grants = self._readable_events(view, admitted_passages)
                # Routing comes from the ballot. The current grant owner still
                # proves exact extents and access before the selected Core I/O.
                attempted = {self._handle(auth) for auth in prior_grants}
                if grant is not None:
                    attempted.add(native_corpus_search_handle(grant.query_sha256))
                offered = (requested - attempted) | granted
            else:
                offered = {row.handle for row in self.offered(view=view, admitted_passages=admitted_passages)} | granted
            if any(handle not in offered and not self._fulfilled_in_current_selection(handle) for handle in handles):
                raise ValueError("Native source selection differs from its offered current catalog")

        def ensure_read_connection():
            nonlocal reuse_connection
            if reuse_connection is not None:
                # Reuse the Core transport after the APP grant is durable.
                source_session.enter_context(reuse_connection())
                reuse_connection = None

        from .native_retrieval_activity import announce_source_search, observed_native_source_reads
        page_target = (
            resolved_target(view.turn.graph_context_execution.events)
            if getattr(a.request, "world_question", False) else None
        )
        completed_handles = set()
        next_search_grant = None
        next_passage_grants = admitted_passages
        for index, handle in enumerate(handles):
            if handle in completed_handles or handle not in offered:
                continue  # Its exact text was already read in this selected batch.
            with measure("native_source_grant_group"), a.fence.renewer._lock:
                session = a.fence.renewer._session
                turn = a.fence.renewer._turn if session is None else None
                world_id, user_text = ((turn.world_id, turn.user_text) if turn is not None
                                       else session.source_coordinates())
                if turn is not None:
                    user_text = lexical_query_text(turn.graph_context_execution, user_text)
                search_handle = native_corpus_search_handle(sha256(user_text.encode()).hexdigest())
                is_search = handle == search_handle
                is_direct = handle.startswith('native-direct-source:')
                if is_direct:
                    choices = self._source_choices()
                    if handle not in choices or admitted_selection is not None:
                        choices = choices | self.legacy_passage_sources(admitted_selection)
                    group = []
                    for selected_handle in handles[index:]:
                        if not selected_handle.startswith('native-direct-source:'):
                            break
                        if selected_handle not in choices:
                            raise ValueError("Selected direct source is no longer available")
                        pair, digest, display = choices[selected_handle]
                        group.append((selected_handle, dict(event_id=uuid4(),
                            source_artifact_id=pair[0], source_revision_id=pair[1], content_sha256=digest,
                            presentation_name=source_display_name(display, 'Admitted source'))))
                    grants = self._commit('authorize_native_direct_sources', grants=tuple(row for _, row in group))
                    direct_group = tuple((h, grant, fields['presentation_name'])
                        for (h, fields), grant in zip(group, grants, strict=True))
                elif is_search:
                    auth = next_search_grant or self._commit("authorize_native_body_search", event_id=uuid4())
                    next_search_grant = None
                else:
                    from application_state.agent_conversation.build_pending_native import read_selection as current_selection

                    # Plan uses its private session owner. Otherwise resolve the
                    # selection once from the exact Turn under the claim lock.
                    # Coverage may change after another group settles.
                    if turn is None:
                        covered = self._fulfilled_in_current_selection
                    else:
                        selection = current_selection(turn)
                        covered = partial(self._selection_covers_section, turn.graph_context_execution, selection)
                    if covered(handle):
                        continue
                    catalogs = {}
                    if turn is not None:
                        _, search, _, _ = self._events(turn)
                        search_event_id = search.event_id
                        selection_handles = tuple(selection.selected_handles)
                    else:
                        catalog_sha = handle.split(':', 2)[1]
                        search_event_id, selection_handles, catalogs[catalog_sha] = session.source_batch_catalog(catalog_sha)
                    if next_passage_grants:
                        grants, next_passage_grants = next_passage_grants, ()
                        extents = tuple((self._handle(g), g.catalog_sha256, g.section_id) for g in grants)
                        if handle != extents[0][0]:
                            raise ValueError('Current source extent group differs from its durable grants')
                        opened = {row[0] for row in extents}
                        end = handles.index(extents[-1][0], index) + 1
                        completed_handles.update(h for h in handles[index:end] if h not in opened)
                    else:
                        kind, extents, skipped = selected_body_extents(handles[index:], selection_handles, covered, offered)
                        completed_handles.update(skipped)
                        grants = self._commit('authorize_native_body_reads', grants=tuple(dict(
                            event_id=uuid4(), search_event_id=search_event_id, catalog_sha256=digest,
                            retrieval_kind=kind, section_id=section_id) for _, digest, section_id in extents))
                    for _, digest, _ in extents:
                        if digest not in catalogs:
                            catalogs[digest] = (session.source_batch_catalog(digest)[2] if turn is None else
                                next(row for row in search.catalogs if row.catalog_sha256 == digest))
                    from application_state.agent_conversation.build_pending_native import read_source_authority
                    body_authority = (context.authority if turn is None else
                        read_source_authority(turn.graph_context_receipt, turn.graph_context_execution))
                    body_group = tuple((h, g, self._read_label(catalogs[digest], g.section_id))
                        for (h, digest, _), g in zip(extents, grants, strict=True))
            if is_direct:
                reads = []
                try:
                    retain = (context.record_catalog and index + len(direct_group) == len(handles) - 1
                              and handles[-1] == search_handle and search_handle in offered)
                    with _direct_transport(source_session, retain_for_search=retain) as direct_scope:
                        batch = DirectNativeSourceBatch(
                            context, direct_group[0][1].authority, direct_scope,
                            reserve_transfer=getattr(a, 'reserve_recap_transfer', None),
                            transfer_budget=getattr(a, 'recap_transfer_budget', None),
                            captured_passages=self._captured_recap_passages,
                            page_target=self._bind_page_target_title(page_target),
                            pending_section_handles=frozenset(
                                h for h in handles[index + len(direct_group):]
                                if h.startswith('native-body:') and h in offered and h not in completed_handles
                            ),
                        )
                        def source_key(row):
                            grant = row[1]
                            return grant.source_artifact_id, grant.source_revision_id, grant.content_sha256

                        def reopen_direct_transport():
                            nonlocal reuse_connection
                            direct_scope.close()
                            source_session.close()
                            reuse_connection = getattr(context.repository, 'reuse_native_source_read_connection', None)
                            if reuse_connection is not None:
                                direct_scope.enter_context(reuse_connection())

                        for kind, selected_group in groupby(
                            direct_group, key=lambda row: batch.group_kind(source_key(row)),
                        ):
                            limit = (batch.worldbuilding_group_limit if kind == 'worldbuilding'
                                     else batch.published_group_limit)
                            for chunk in batched(selected_group, limit):
                                issued = observed_native_source_reads(chunk)
                                group = None
                                if kind == 'published_recap' and len(chunk) > 1:
                                    issued = tuple(issued)
                                    with measure('native_source_materialization'), measure('native_direct_recap_passage_group'):
                                        try:
                                            group = batch.read_published_group(
                                                tuple(source_key(row) for row in chunk), user_text=user_text, trace=trace,
                                            )
                                        except PersistenceUnavailableError:
                                            reopen_direct_transport()
                                elif kind == 'worldbuilding' and len(chunk) > 1:
                                    issued = tuple(issued)
                                    phase = getattr(trace, 'phase', nullcontext)
                                    with measure('native_source_materialization'), phase('native_direct_worldbuilding_passage_group') as span:
                                        try:
                                            group = batch.read_worldbuilding_group(
                                                tuple(source_key(row) for row in chunk), user_text=user_text, trace=trace)
                                        except PersistenceUnavailableError:
                                            reopen_direct_transport()
                                        if span is not None:
                                            trace.complete_phase(span, status='ok' if group is not None else 'unavailable',
                                                attributes={'source_count': len(chunk),
                                                    'result_count': len(chunk) - len(group.deferred_slots) if group is not None else 0})
                                read_since_batch = False
                                for slot, (_, grant, _) in enumerate(issued):
                                    if group is not None and slot not in group.deferred_slots and read_since_batch:
                                        # A fresh single can cross an authority change. Discard any
                                        # unconsumed batch results before using them at the new epoch.
                                        with measure('native_direct_source_group_freshness'):
                                            if not batch.group_is_current(group.epoch):
                                                group = None
                                        read_since_batch = False
                                    if group is not None and slot not in group.deferred_slots:
                                        result = group.results[slot]
                                    else:
                                        with measure('native_source_materialization'):
                                            source = dict(source_artifact_id=grant.source_artifact_id,
                                                source_revision_id=grant.source_revision_id, content_sha256=grant.content_sha256,
                                                user_text=user_text)
                                            try:
                                                result = batch.read(**source)
                                            except PersistenceUnavailableError:
                                                if len(chunk) == 1 or kind not in {'worldbuilding', 'published_recap'}:
                                                    raise
                                                # Resume this outstanding grant against fresh Core access.
                                                # Nothing already verified needs to be opened again.
                                                reopen_direct_transport()
                                                result = batch.read(**source)
                                        read_since_batch = True
                                    reads.append(dict(event_id=uuid4(), authorization_event_id=grant.event_id, result=result))
                finally:
                    if reads:
                        next_index = index + len(direct_group)
                        following_search = False
                        fields = {}
                        if len(reads) == len(direct_group) and next_index < len(handles):
                            following_search = handles[next_index] == search_handle and search_handle in offered
                            if following_search:
                                fields['authorize_following_search'] = True
                            else:
                                passages = tuple(takewhile(lambda h: h.startswith('native-body:'), handles[next_index:]))
                                if passages and all(h in offered for h in passages):
                                    fields['following_passage_handles'] = passages
                        observed = self._commit('observe_native_direct_sources', reads=tuple(reads), **fields)
                        if following_search:
                            next_search_grant = observed[-1]
                        else:
                            next_passage_grants = observed[len(reads):]
                        completed_handles.update(h for h, _, _ in direct_group[:len(reads)])
                continue
            if not is_direct and not is_search:
                captures = {}
                reads = []
                bounded_runs = {}
                ordered_catalogs = (catalogs[grant.catalog_sha256] for _, grant, _ in body_group)
                for published, run in groupby(ordered_catalogs, lambda c: isinstance(c, NativePublishedPassage)):
                    if published:
                        batch = tuple(run)
                        bounded_runs[batch[0].catalog_sha256] = batch
                published_texts = {}
                try:
                    for _, grant, _ in observed_native_source_reads(body_group):
                        digest = grant.catalog_sha256
                        if digest not in captures:
                            catalog = catalogs[digest]
                            if isinstance(catalog, NativePublishedPassage):
                                if batch := bounded_runs.get(digest):
                                    with measure('native_source_materialization'):
                                        ensure_read_connection()
                                        texts = reopen_published_recap_passages(context, authority=body_authority,
                                            catalogs=batch, principal=context.principal,
                                            reserve_transfer=getattr(a, 'reserve_recap_transfer', None),
                                            captured_passages=self._captured_recap_passages)
                                    published_texts.update(zip((c.catalog_sha256 for c in batch), texts, strict=True))
                                text = published_texts.pop(digest)
                            elif not is_recap_artifact(catalog.source.artifact):
                                with measure('native_source_materialization'):
                                    ensure_read_connection()
                                    text = read_native_corpus_member(authority=body_authority, member=catalog.source,
                                        principal=context.principal, prepared=context)
                            else:
                                text = None
                            captures[digest] = NativeBodyCapture(body_authority, catalog.source, text)
                        reads.append(dict(event_id=uuid4(), authorization_event_id=grant.event_id))
                finally:
                    if reads:
                        finishes_group = (conclude_if_terminal and len(reads) == len(body_group)
                                          and body_group[-1][0] == handles[-1])
                        self._commit('observe_native_body_reads', reads=tuple(reads),
                            capture=tuple(captures.values()),
                            **({'conclude_if_terminal': True} if finishes_group else {}))
                        completed_handles.update(h for h, _, _ in body_group[:len(reads)])
                continue
            announce_source_search()
            self._capture_search(auth, world_id, context)
        return {"schema": "dmb_native_body_navigation_result_v1", "body_text_exposed": False}

    def unavailable(self, code):
        capture = getattr(self.adapter, "context_capture", None)
        if capture is not None:
            capture.observe({"kind": "failure", "phase": "source_read", "code": code})
        return {"schema": "dmb_native_body_navigation_unavailable_v1", "code": code}
