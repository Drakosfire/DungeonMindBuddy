"""One explicitly selected corpus scan; no prose is added to model context."""
from hashlib import sha256
from itertools import groupby
import re
from contextlib import ExitStack, closing, nullcontext
from collections import Counter, defaultdict
from types import SimpleNamespace
from uuid import uuid4
from application_state.agent_conversation import types as t
from application_state.agent_conversation.corpus_source_search import action_handle, enabled, terms, SourceRevisionIdentity
from application_state.agent_conversation.jev_retrieval_contract import RetrievalCandidate
from application_state.source.naming import registered_source_name
from .native_source_display import source_display_name
from dungeonmind.domain.canonical import canonical_json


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


def _navigation_source_authority(adapter, turn=None):
    if adapter.fence is None:
        return adapter.native_source_authority
    if turn is None:
        guarded = getattr(adapter.fence, "guarded_source_authority", None)
        if guarded is not None:
            authority = guarded()
            if authority is not None:
                return authority
        turn = adapter.fence.turn
    from application_state.agent_conversation.native_execution import uses_build_source_observation
    if uses_build_source_observation(turn.graph_context_execution):
        from application_state.agent_conversation.build_pending_native import pending_native_source_owner
        _, _, (authority, _) = pending_native_source_owner(turn)
        return authority
    from application_state.agent_conversation.native_plan_graph_need import effective_plan_source_authority
    return effective_plan_source_authority(turn.graph_context_receipt, turn.graph_context_execution.events)


def _navigation_source_context_matches(adapter, context, authority):
    from application_state.agent_conversation.native_execution import uses_build_source_observation
    if adapter.fence is not None and uses_build_source_observation(adapter.fence.turn.graph_context_execution):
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


class NativeBodyNavigation:
    """Native source navigation; no classic registry dispatch or body cache."""
    def __init__(self, adapter):
        from application_state.agent_conversation.native_corpus import NativeCorpusAuthorityV1
        from ..integrations.dungeonmind.native_corpus_source import NativeCorpusContext
        authority = _navigation_source_authority(adapter)
        context = getattr(adapter, "native_corpus_context", None)
        if isinstance(authority, NativeCorpusAuthorityV1) and (
                not isinstance(context, NativeCorpusContext) or not _navigation_source_context_matches(adapter, context, authority)):
            raise ValueError("Native navigation requires its original trusted source context")
        self.adapter = adapter
        self._source_display = None
        self._direct_sources = None

    def _source_choices(self):
        # Existing Core catalogue is metadata only. Source bodies require the
        # later explicit, durable controller selection and refreshed Core read.
        if self._source_display is None:
            from application_state.agent_conversation.native_corpus import native_direct_source_handle
            context = self.adapter.native_corpus_context
            self._source_display, self._direct_sources = {}, {}
            for item, label in context.source_display_rows:
                pair = (item.source_artifact.source_artifact_id, item.source_revision.source_revision_id)
                self._source_display[pair] = label
                handle = native_direct_source_handle(context.authority, *pair, item.source_revision.content_sha256)
                self._direct_sources[handle] = (pair, item.source_revision.content_sha256, label)
        return self._direct_sources

    def _source_name(self, catalog):
        self._source_choices()
        source = catalog.source
        display = self._source_display.get((source.artifact.source_artifact_id, source.revision.source_revision_id))
        return source_display_name(display, catalog.sections[0].label)

    def _read_label(self, catalog, section_id=None):
        name = self._source_name(catalog)
        if section_id is None:
            return name
        section = next(row for row in catalog.sections if row.section_id == section_id)
        return f"{name} · {section.label} · lines {section.line_start}–{section.line_end}"

    def _events(self, turn=None):
        from application_state.agent_conversation.native_corpus import (
            NativeBodySearchAuthorizedV1, NativeBodySearchObservedV1,
            NativeBodyReadAuthorizedV1, NativeBodyReadObservedV1, NativeDirectSourceAuthorizedV1,
        )
        events = (turn if turn is not None else self.adapter.fence.turn).graph_context_execution.events
        from application_state.agent_conversation.native_corpus import NativeInitialSourceSearchAuthorizedV1, NativePlanRequestSearchAuthorizedV1
        grant = next((e for e in events if isinstance(e,
            (NativeBodySearchAuthorizedV1, NativeInitialSourceSearchAuthorizedV1, NativePlanRequestSearchAuthorizedV1))), None)
        search = next((e for e in events if isinstance(e, NativeBodySearchObservedV1)), None)
        auths = [e for e in events if isinstance(e, (NativeBodyReadAuthorizedV1, NativeDirectSourceAuthorizedV1))]
        reads = {e.authorization_event_id: e for e in events if isinstance(e, NativeBodyReadObservedV1)}
        return grant, search, auths, reads

    @staticmethod
    def _handle(auth):
        from application_state.agent_conversation.native_corpus import (
            native_body_handle, native_full_document_handle, NativeDirectSourceAuthorizedV1, native_direct_source_handle)
        if isinstance(auth, NativeDirectSourceAuthorizedV1):
            return native_direct_source_handle(auth.authority, auth.source_artifact_id,
                auth.source_revision_id, auth.content_sha256)
        return (native_full_document_handle(auth.catalog_sha256) if auth.retrieval_kind == "full_document"
            else native_body_handle(auth.catalog_sha256, auth.section_id))

    def _acquired_extents(self):
        from application_state.agent_conversation.native_corpus import acquired_body_reads, acquired_body_catalogs
        execution = self.adapter.fence.turn.graph_context_execution
        catalogs = acquired_body_catalogs(execution)
        return tuple((read, catalogs[read.excerpt.catalog_sha256]) for read in acquired_body_reads(execution))

    def _keyword_catalog(self):
        from application_state.agent_conversation.native_retrieval import scope_digest
        from application_state.agent_conversation.native_source_keywords import keyword_catalog
        turn = self.adapter.fence.turn
        return keyword_catalog(turn.user_text, scope_digest(turn))

    def _keyword_offers(self):
        from application_state.agent_conversation.native_retrieval import native_selection_types
        from application_state.agent_conversation.native_source_keywords import KEYWORD_KIND
        turn = self.adapter.fence.turn
        if (type(turn.graph_context_receipt) not in (t.SurfaceNativeContextReceiptV1, t.BuildPendingContextReceiptV1) or
                any(type(e) in native_selection_types() for e in turn.graph_context_execution.events) or
                self._acquired_extents()):
            return ()
        return tuple(RetrievalCandidate(handle=handle, label=repr(word), kind=KEYWORD_KIND)
            for handle, word in self._keyword_catalog().items())

    def _selected_keywords(self):
        from application_state.agent_conversation.native_source_keywords import acknowledged_keyword_catalog
        return set(acknowledged_keyword_catalog(self.adapter.fence.turn).values())

    def accept_keyword_selection(self, handle, *, parent):
        if handle not in self._keyword_catalog():
            raise ValueError('Native keyword belongs to another query or frozen scope')
        self._require_metadata_selection(handle, parent=parent)

    def expansion_handle(self):
        from application_state.agent_conversation.native_retrieval import source_expansion_handle
        return source_expansion_handle(self.adapter.fence.turn)

    def _expanded(self):
        from application_state.agent_conversation.native_retrieval import source_expansion_selected
        return source_expansion_selected(self.adapter.fence.turn)

    def _scoped_offers(self, rows, search):
        turn = self.adapter.fence.turn
        if type(turn.graph_context_receipt) not in (t.SurfaceNativeContextReceiptV1, t.BuildPendingContextReceiptV1):
            return tuple(rows)
        from .native_source_candidate_scope import (
            explicit_source_pairs, opening_session_end, post_cutoff_source_pairs, post_named_recap_source_pairs, preferred_source_pairs,
        )
        self._source_choices()
        from application_state.agent_conversation.native_corpus import (
            NativeAuthoredSourceReadV1, controller_selected_source_discovery, plan_source_discovery_settlement,
            request_source_discovery_enabled, settled_source_discovery_owner,
        )
        references = set()
        if search is None or opening_session_end(turn.user_text) is not None:
            references = {(read.catalog.source.artifact.source_artifact_id, read.catalog.source.revision.source_revision_id)
                for read in turn.graph_context_execution.events if isinstance(read, NativeAuthoredSourceReadV1)}
        pairs = preferred_source_pairs(turn.user_text, self._source_display, opened_reference_pairs=references)
        keywords = self._selected_keywords() if search is not None else set()
        # An unfiltered catalogue is presentation, not an acknowledged action.
        # Require execution ownership only when a hint can actually affect it.
        execution = turn.graph_context_execution
        shared_opening = search is not None and (
            settled_source_discovery_owner(execution, execution.events) is not None
            or plan_source_discovery_settlement(execution, execution.events) is not None
        )
        defer_full_documents = shared_opening and pairs is None
        rank_opening = (not shared_opening and search is not None and pairs is None and not keywords
                        and (controller_selected_source_discovery(turn.graph_context_execution)
                             or request_source_discovery_enabled(
                                 turn.graph_context_receipt, turn.graph_context_execution)))
        query = _navigation_query(turn)
        excluded = post_cutoff_source_pairs(turn.user_text, self._source_display)
        excluded |= post_named_recap_source_pairs(
            getattr(query, "named_recap_bound", None),
            self._source_display,
        )
        focus = getattr(query, "episode_campaign_focus", None) if search is not None else None
        if pairs is None and not keywords and not rank_opening and not defer_full_documents and not excluded and focus is None:
            return tuple(rows)
        addresses = {handle: pair for handle, (pair, _, _) in self._direct_sources.items()}
        if search is not None:
            from application_state.agent_conversation.native_corpus import native_body_handle, native_full_document_handle

            catalog_pairs = {
                catalog.catalog_sha256: (
                    catalog.source.artifact.source_artifact_id,
                    catalog.source.revision.source_revision_id,
                )
                for catalog in search.catalogs
            }
            addresses.update((native_full_document_handle(digest), pair)
                             for digest, pair in catalog_pairs.items())
            # Chronology uses all retained matches, including those no longer offered.
            # Inspected passages can also be offered without matching the query.
            hits = {}
            for hit in search.matches:
                handle = native_body_handle(hit.catalog_sha256, hit.section_id)
                addresses[handle] = catalog_pairs[hit.catalog_sha256]
                hits[handle] = set(hit.matched_terms)
            for row in rows:
                if row.handle not in addresses and row.handle.startswith("native-body:"):
                    digest, _, _ = row.handle.removeprefix("native-body:").partition(":")
                    if digest in catalog_pairs:
                        addresses[row.handle] = catalog_pairs[digest]
        if excluded:
            rows = [row for row in rows if addresses.get(row.handle) not in excluded]
        if self._expanded():
            return tuple(rows)
        known = set(self._source_display)
        narrowed = [row for row in rows if pairs is None or row.handle not in addresses or
            addresses[row.handle] not in known or addresses[row.handle] in pairs]
        if search is not None:
            from .native_source_candidate_scope import as_of_passage_handles
            if not keywords:
                as_of = as_of_passage_handles(turn.user_text, hits, addresses, self._source_display)
                if as_of:
                    narrowed = [row for row in rows if row.handle in as_of or row.handle not in addresses]
                    rank_opening = False
            if shared_opening and 's' not in terms(re.sub(r"['’]s\b", "", turn.user_text, flags=re.I)):
                # Tokenization splits possessives into a spurious match on s.
                narrowed = [row for row in narrowed if hits.get(row.handle) != {'s'}]
            # A positive hit can prioritize known sections. Unknown metadata and
            # all full-document/Graph/Rules choices remain reachable. No literal
            # match is not semantic absence, so retain the current view then.
            if keywords and any(keywords & hits.get(row.handle, set()) for row in narrowed):
                explicit = (explicit_source_pairs(turn.user_text,self._source_display,references)
                    if opening_session_end(turn.user_text) is not None else set())
                narrowed = [row for row in narrowed if row.handle not in hits
                    or keywords & hits[row.handle] or addresses.get(row.handle) in explicit]
        if rank_opening:
            sections = [row for row in narrowed if row.kind == 'Exact source section']
            strongest = max((len(hits[row.handle]) for row in sections), default=0)
            if strongest:
                frequency = Counter(term for terms in hits.values() for term in terms)
                leaders = [hits[row.handle] for row in sections
                           if len(hits[row.handle]) == strongest]
                anchors = []
                for leader_terms in leaders:
                    if len(leader_terms) >= 2:
                        cutoff = sorted(frequency[term] for term in leader_terms)[1]
                        anchors.append({term for term in leader_terms if frequency[term] <= cutoff})
                section_handles = {row.handle for row in sections
                                   if len(hits[row.handle]) == strongest
                                   or any(anchor <= hits[row.handle] for anchor in anchors)}
                # A locally distinctive query pair can identify another episode
                # that is diluted in the full-question overlap score.
                words = re.findall(r"[^\W\d_]+", turn.user_text.casefold())
                pair_matches = []
                for first, second in zip(words, words[1:]):
                    if min(len(first), len(second)) < 4 or first == second:
                        continue
                    matches = [row.handle for row in sections
                               if {first, second} <= hits[row.handle]]
                    if matches:
                        best = max(len(hits[handle]) for handle in matches)
                        pair_matches.append(((len(matches), -best),
                                             {handle for handle in matches
                                              if len(hits[handle]) == best}))
                if pair_matches:
                    best_score = min(score for score, _ in pair_matches)
                    section_handles.update(handle for score, handles in pair_matches
                                           if score == best_score for handle in handles)
                from .native_source_candidate_scope import (
                    chronological_passage_handles, preceding_recap_passage_handles, rare_named_section_handles,
                )
                chronology = chronological_passage_handles(
                    turn.user_text, {row.handle: hits[row.handle] for row in sections},
                    addresses, self._source_display)
                if chronology:
                    section_handles = chronology
                elif len(section_handles) <= 3:
                    section_handles.update(
                        native_body_handle(match.catalog_sha256, match.section_id)
                        for match in search.matches
                        if match.distinctiveness_rank in (1, 2)
                    )
                if not chronology:
                    section_handles.update(rare_named_section_handles(
                        turn.user_text, {row.handle: hits[row.handle] for row in sections}))
                section_handles.update(preceding_recap_passage_handles(
                    turn.user_text, section_handles,
                    {row.handle: hits[row.handle] for row in sections}, addresses, self._source_display))
                # The existing expansion action still exposes full-document navigation.
                narrowed = [row for row in narrowed
                            if row.handle in section_handles or row.handle not in addresses]
        if defer_full_documents:
            narrowed = [
                row for row in narrowed
                if not row.handle.startswith(('native-direct-source:', 'native-full-document:'))
            ]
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
        if opening_session_end(turn.user_text) is not None:
            explicit = explicit_source_pairs(turn.user_text,self._source_display,references)
            retained_handles = {row.handle for row in narrowed}
            narrowed = [row for row in rows if row.handle in retained_handles or addresses.get(row.handle) in explicit]
        if len(narrowed) != len(rows):
            narrowed.append(RetrievalCandidate(handle=self.expansion_handle(),
                label='Expand source search if the currently offered passages cannot establish the requested details',
                kind='Expand to all other admitted native sources and matching sections; no source text is read by this choice'))
        return tuple(narrowed)

    def _require_metadata_selection(self, handle, *, parent):
        from application_state.agent_conversation.build_pending_native import read_selection as current_selection
        selection = current_selection(self.adapter.fence.turn)
        if (selection.operation != 'select_candidates'
                or handle not in selection.selected_handles
                or parent.request_id != selection.decision_request_id
                or parent.digest != selection.parent_request_sha256
                or handle not in {row.handle for row in parent.candidates}):
            raise ValueError('Native navigation lacks its exact acknowledged parent selection')

    def expand_selected(self, handle, *, parent):
        if handle != self.expansion_handle():
            raise ValueError('Native corpus expansion belongs to another query or frozen scope')
        self._require_metadata_selection(handle, parent=parent)
        # The admitted event already reconstructs the broad view. No grant,
        # source read, Graph operation, or extra state transition is needed.

    def discover_initial(self):
        """Commit request-owned lexical discovery once, before retrieval votes.

        A retained grant without its observation is an interrupted search, not
        permission to repeat Core reads or fall back to the old search action.
        """
        from application_state.agent_conversation.native_corpus import (
            NativeCorpusAuthorityV1, NativeInitialSourceSearchAuthorizedV1, initial_source_discovery_required,
            NativePlanRequestSearchAuthorizedV1, request_source_discovery_enabled,
            plan_intent_excludes_source_discovery,
        )
        a = self.adapter
        turn = a.fence.turn
        if plan_intent_excludes_source_discovery(turn.graph_context_execution.events):
            return
        request_owned = request_source_discovery_enabled(turn.graph_context_receipt, turn.graph_context_execution)
        if (not (request_owned or initial_source_discovery_required(turn.graph_context_execution))
                or not isinstance(_navigation_source_authority(self.adapter), NativeCorpusAuthorityV1)):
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
            context = a.native_corpus_context
            grant = self._commit(method, event_id=uuid4())
        self._capture_search(grant, turn.world_id, context)

    def _capture_search(self, grant, world_id, context):
        from ..integrations.dungeonmind.native_corpus_source import capture_native_sources

        trace = getattr(self.adapter, "trace", None)
        with trace.measure_host_work("native_source_materialization") if trace is not None else nullcontext():
            capture = capture_native_sources(managed_world_id=world_id,
                principal=context.principal, prepared=context)
        self._commit('observe_native_body_search', event_id=uuid4(),
            authorization_event_id=grant.event_id, capture=capture)

    def offered(self):
        from application_state.agent_conversation.native_corpus import (
            NativeCorpusAuthorityV1, native_corpus_search_handle, native_body_handle, native_full_document_handle,
        )
        if self.adapter.fence is None:
            if not isinstance(self.adapter.native_source_authority,NativeCorpusAuthorityV1):
                return ()
            # Pre-claim offers are Core metadata only; actual reads still require
            # the acknowledged native decision under the accepted Turn claim.
            rows=[RetrievalCandidate(handle=handle,
                label='Read full document: '+source_display_name(display,'Admitted source'),
                kind='Explicit admitted full-source read; metadata choice, not evidence')
                for handle,(_pair,_digest,display) in self._source_choices().items()]
            rows.append(RetrievalCandidate(handle=native_corpus_search_handle(
                sha256(self.adapter.request.message.encode()).hexdigest()),
                label='Search admitted native source sections for the current question',
                kind='Source lexical navigation; not evidence or semantic completeness'))
            return tuple(rows)
        turn = self.adapter.fence.turn
        if not isinstance(_navigation_source_authority(self.adapter, turn), NativeCorpusAuthorityV1):
            return ()
        grant, search, auths, reads = self._readable_events(turn)
        attempted = {self._handle(auth) for auth in auths}
        acquired = self._acquired_extents()
        opened_pairs = {(catalog.source.artifact.source_artifact_id, catalog.source.revision.source_revision_id)
                        for read, catalog in acquired if read.excerpt.selector_policy == 'native_full_document_v1'}
        rows = []
        direct = self._source_choices() if type(turn.graph_context_receipt) in (t.SurfaceNativeContextReceiptV1, t.BuildPendingContextReceiptV1) else {}
        for handle, (pair, digest, display) in direct.items():
            if handle not in attempted and pair not in opened_pairs:
                rows.append(RetrievalCandidate(handle=handle,
                    label='Read full document: ' + source_display_name(display, 'Admitted source'),
                    kind='Explicit admitted full-source read; metadata choice, not evidence'))
        from application_state.agent_conversation.native_corpus import uses_inspected_passage_selection
        from application_state.agent_conversation.native_retrieval import native_selection_types
        execution = turn.graph_context_execution
        inspected_passages = uses_inspected_passage_selection(execution)
        reviewed = {handle for selection in execution.events if isinstance(selection, native_selection_types())
                    for handle in selection.selected_handles}
        plan = getattr(getattr(turn.graph_context_receipt, "work_context", None), "surface_id", None) == "plan"

        identities = {}

        def source_identity(catalog):
            source = catalog.source
            key = (source.artifact_json, source.revision_json)
            if key not in identities:
                revision = source.revision
                identities[key] = (source.artifact.source_artifact_id,
                                   revision.source_revision_id, revision.content_sha256)
            return identities[key]

        acquired_by_source = defaultdict(list)
        for read, catalog in acquired:
            acquired_by_source[source_identity(catalog)].append(read.excerpt)

        def opened(catalog, start, end, *, section_vote=False):
            return any(
                excerpt.section.byte_start <= start and excerpt.section.byte_end >= end
                and not (section_vote and (plan or inspected_passages)
                         and excerpt.selector_policy == 'native_full_document_v1')
                for excerpt in acquired_by_source.get(source_identity(catalog), ())
            )

        from application_state.agent_conversation.native_corpus import is_corpus_metadata_section

        def section_available(catalog, section, handle, *, inspected=False):
            if is_corpus_metadata_section(catalog, section):
                return False
            if (section.byte_start, section.byte_end) == (0, catalog.body_bytes):
                return False
            if inspected:
                # This exact catalog's full body is already available. A
                # covering read alone does not admit an unselected subsection.
                return handle not in reviewed
            return handle not in attempted and not opened(
                catalog, section.byte_start, section.byte_end, section_vote=handle not in reviewed,
            )

        if inspected_passages:
            for read, catalog in acquired:
                if read.excerpt.selector_policy != "native_full_document_v1":
                    continue
                for section in catalog.sections:
                    handle = native_body_handle(catalog.catalog_sha256, section.section_id)
                    if not section_available(catalog, section, handle, inspected=True):
                        continue
                    rows.append(RetrievalCandidate(handle=handle,
                        label=self._source_name(catalog) + f" · {section.label} · lines {section.line_start}–{section.line_end}",
                        kind="Select passage from inspected source"))
                    attempted.add(handle)
        if grant is None:
            rows.append(RetrievalCandidate(handle=native_corpus_search_handle(sha256(turn.user_text.encode()).hexdigest()),
                label="Search admitted native source sections for the current question",
                kind="Source lexical navigation; not evidence or semantic completeness"))
            rows.extend(self._keyword_offers())
            return self._scoped_offers(rows, search)
        hits = {(row.catalog_sha256, row.section_id): row.matched_terms for row in search.matches}
        direct_pairs = {pair for pair, _, _ in direct.values()}
        for catalog in search.catalogs:
            name = self._source_name(catalog)
            matched = [row for row in catalog.sections if (catalog.catalog_sha256, row.section_id) in hits]
            for section in matched:
                handle = native_body_handle(catalog.catalog_sha256, section.section_id)
                if section_available(catalog, section, handle):
                    label = section.label
                    if plan:
                        label += f" · lines {section.line_start}–{section.line_end}"
                    rows.append(RetrievalCandidate(handle=handle,
                        label=name + " · " + label + " · matched terms: " + ", ".join(hits[(catalog.catalog_sha256, section.section_id)]),
                        kind="Exact source section"))
            handle = native_full_document_handle(catalog.catalog_sha256)
            pair = (catalog.source.artifact.source_artifact_id, catalog.source.revision.source_revision_id)
            if pair not in direct_pairs and matched and handle not in attempted and not opened(catalog, 0, catalog.body_bytes):
                terms = sorted({term for section in matched
                                for term in hits[(catalog.catalog_sha256, section.section_id)]})
                rows.append(RetrievalCandidate(handle=handle,
                    label="Read full document: " + name + " · matched terms: " + ", ".join(terms),
                    kind="Explicit full-document read"))
        return self._scoped_offers(rows, search)

    def examined(self):
        from application_state.agent_conversation.native_corpus import NativeCorpusAuthorityV1, native_corpus_search_handle
        if self.adapter.fence is None:
            return ()
        turn = self.adapter.fence.turn
        authority = _navigation_source_authority(self.adapter, turn)
        if authority is None:
            return ()
        if not isinstance(authority, NativeCorpusAuthorityV1):
            return (RetrievalCandidate(handle="native-source-unavailable:" + authority.failure_code,
                label="Native source inspection unavailable", kind=authority.failure_code + "; not evidence of absence"),)
        grant, search, auths, reads = self._events(turn)
        rows = []
        if grant is not None:
            rows.append(RetrievalCandidate(handle=native_corpus_search_handle(grant.query_sha256),
                label="Admitted native source search", kind=(
                    "Navigation scan: some sources were unavailable; semantic/global completeness not established"
                    if search is not None and search.unavailable_source_count else
                    "Navigation scan: search attempted; semantic/global completeness not established"
                    if search is not None else "Unresolved source search")))
        from application_state.agent_conversation.native_corpus import (
            NativeAuthoredSourceReadV1, initial_source_discovery_enabled, native_body_handle,
            native_full_document_handle, request_source_discovery_enabled,
        )
        execution = turn.graph_context_execution
        # Only Plan's discovery ballot can project reviewed text on expansion.
        review_passages = (initial_source_discovery_enabled(execution)
                           and request_source_discovery_enabled(turn.graph_context_receipt, execution))
        for read, catalog in self._acquired_extents():
            excerpt = read.excerpt
            full = excerpt.section.byte_start == 0 and excerpt.section.byte_end == catalog.body_bytes
            handle = (native_full_document_handle(catalog.catalog_sha256) if full
                else native_body_handle(catalog.catalog_sha256, excerpt.section.section_id))
            review_passage = review_passages and not full and not isinstance(read, NativeAuthoredSourceReadV1)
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
            focus = retained_keyword_candidates(turn)
            if focus and self._expanded():
                rows.extend(focus)
        return tuple(rows)

    def _commit(self, method, **fields):
        a = self.adapter
        trace = getattr(a, "trace", None)
        from application_state.agent_conversation.native_execution import uses_build_source_observation

        pending = uses_build_source_observation(a.fence.turn.graph_context_execution)
        with trace.measure_host_work("native_source_append") if trace is not None else nullcontext():
            if pending:
                fields['authorize_current_access'] = a.pending_build_access
            if method in {'authorize_native_body_reads', 'authorize_native_direct_sources',
                          'observe_native_body_reads', 'observe_native_direct_sources'}:
                events = a.fence.commit_session_source_events(method, **fields)
                if events is not None:
                    return events
            result = a.fence.commit(method, **fields)
        a.turn = result[0]
        if method in {'authorize_native_direct_sources', 'authorize_native_body_reads',
                      'observe_native_body_reads', 'observe_native_direct_sources'}:
            by_id = {event.event_id: event for event in result[0].graph_context_execution.events}
            return tuple(by_id[row['event_id']] for row in fields.get('reads', fields.get('grants', ())))
        if pending:
            return next(e for e in result[0].graph_context_execution.events if e.event_id == fields['event_id'])
        return result[0].graph_context_execution.events[-1]

    def _fulfilled_in_current_selection(self, handle):
        """A prior read in this acknowledged batch may cover a selected section.

        The controller can select a full document and one of its sections at
        once. Do not reopen the section or label its already acquired text as
        unavailable. Prior decisions and merely similar sources cannot satisfy it.
        """
        from application_state.agent_conversation.build_pending_native import read_selection as current_selection
        from application_state.agent_conversation.native_corpus import selected_batch_covering_reads
        owner = self.adapter.fence.renewer
        with owner._lock:
            if owner._session is not None:
                return owner._session.covers_source_selection(handle)
            turn = self.adapter.fence.turn
        from application_state.agent_conversation.native_corpus import uses_inspected_passage_selection
        execution = turn.graph_context_execution
        return bool(selected_batch_covering_reads(
            execution, current_selection(turn), handle,
            require_passage=uses_inspected_passage_selection(execution),
        ))

    def _readable_events(self, turn):
        grant, search, auths, reads = self._events(turn)
        from application_state.agent_conversation.native_corpus import (
            NativeInitialSourceSearchAuthorizedV1, initial_source_discovery_required,
            NativePlanRequestSearchAuthorizedV1, request_source_discovery_enabled,
        )
        request_owned = request_source_discovery_enabled(turn.graph_context_receipt, turn.graph_context_execution)
        expected_grant = NativePlanRequestSearchAuthorizedV1 if request_owned else NativeInitialSourceSearchAuthorizedV1
        if ((request_owned or initial_source_discovery_required(turn.graph_context_execution))
                and type(grant) is not expected_grant):
            raise ValueError("Readonly Plan requires initial source discovery before retrieval preparation")
        if any(auth.event_id not in reads for auth in auths):
            raise ValueError("Native source read has an unresolved durable grant")
        if grant is not None and search is None:
            raise ValueError("Native source search has an unresolved durable grant")
        return grant, search, auths, reads

    def select(self, handles, *, acknowledged=False):
        from application_state.world_catalog.service import reuse_world_read_connection

        # Reuse read transports, with independent registry snapshots. Each
        # observation still owns its original durable checkpoint boundary.
        with closing(ExitStack()) as source_session, reuse_world_read_connection():
            batch_session = getattr(self.adapter.fence, "build_source_batch_session", nullcontext)
            with batch_session():
                return self._select_with_read_session(handles, source_session, acknowledged=acknowledged)

    def _select_with_read_session(self, handles, source_session, *, acknowledged=False):
        from application_state.agent_conversation.native_corpus import native_corpus_search_handle
        from application_state.agent_conversation.native_reads import NativeBodyCapture
        from ..integrations.dungeonmind.native_corpus_source import (
            NativeCorpusContext, read_native_corpus_member, read_direct_native_source,
        )
        a = self.adapter
        context = getattr(a, "native_corpus_context", None)
        if not isinstance(context, NativeCorpusContext) or not _navigation_source_context_matches(a, context, _navigation_source_authority(a)):
            raise ValueError("Native navigation requires its original trusted source context")
        reuse_connection = getattr(context.repository, "reuse_native_source_read_connection", None)

        from application_state.agent_conversation.native_execution import uses_bounded_corpus_admission

        frontmatter_aware = uses_bounded_corpus_admission(a.fence.turn.graph_context_execution)
        def read_direct(grant):
            return read_direct_native_source(context, authority=grant.authority,
                source_artifact_id=grant.source_artifact_id, source_revision_id=grant.source_revision_id,
                content_sha256=grant.content_sha256, frontmatter_aware=frontmatter_aware)

        def read_member(authority, member):
            nonlocal reuse_connection
            if reuse_connection is not None:
                # Reuse the Core transport after the APP grant is durable.
                source_session.enter_context(reuse_connection())
                reuse_connection = None
            return read_native_corpus_member(
                authority=authority, member=member, principal=context.principal, prepared=context,
            )

        if acknowledged:
            # The shared driver already intersected with the admitted ballot.
            # App State still binds each grant to the exact current selection.
            self._readable_events(a.fence.turn)
            offered = set(handles)
        else:
            offered = {row.handle for row in self.offered()}
        if (not handles or len(set(handles)) != len(handles)
                or any(handle not in offered and not self._fulfilled_in_current_selection(handle) for handle in handles)):
            raise ValueError("Native source selection differs from its offered current catalog")
        from .native_retrieval_activity import (
            observe_native_retrieval, observe_native_retrieval_completions, observe_native_retrieval_starts,
        )
        completed_handles = set()
        for index, handle in enumerate(handles):
            if handle in completed_handles or handle not in offered or self._fulfilled_in_current_selection(handle):
                continue  # Its exact text was already read in this selected batch.
            with a.fence.renewer._lock:
                session = a.fence.renewer._session
                turn = a.fence.renewer._turn if session is None else None
                world_id, user_text = ((turn.world_id, turn.user_text) if turn is not None
                                       else session.source_coordinates())
                is_search = handle == native_corpus_search_handle(sha256(user_text.encode()).hexdigest())
                is_direct = handle.startswith('native-direct-source:')
                if is_direct:
                    choices = self._source_choices()
                    group = []
                    for selected_handle in handles[index:]:
                        if not selected_handle.startswith('native-direct-source:'):
                            break
                        pair, digest, _ = choices[selected_handle]
                        group.append((selected_handle, dict(event_id=uuid4(),
                            source_artifact_id=pair[0], source_revision_id=pair[1], content_sha256=digest)))
                    grants = self._commit('authorize_native_direct_sources', grants=tuple(row for _, row in group))
                    operation = 'source_document_read'
                    direct_group = tuple((h, grant, source_display_name(choices[h][2], 'Admitted source'))
                        for (h, _), grant in zip(group, grants, strict=True))
                elif is_search:
                    auth = self._commit("authorize_native_body_search", event_id=uuid4())
                    operation = 'source_search'
                    label = user_text  # Exact query used by the native lexical-search owner.
                else:
                    if handle.startswith("native-full-document:"):
                        catalog_sha, section, kind = handle.removeprefix("native-full-document:"), None, "full_document"
                    else:
                        catalog_sha, section = handle.removeprefix("native-body:").split(":", 1)
                        kind = "section"
                    from application_state.agent_conversation.build_pending_native import read_selection as current_selection
                    if turn is not None:
                        _, search, _, _ = self._events(turn)
                        search_event_id = search.event_id
                        selection_handles = tuple(current_selection(turn).selected_handles)
                        catalog = next(row for row in search.catalogs if row.catalog_sha256 == catalog_sha)
                    else:
                        search_event_id, selection_handles, catalog = session.source_batch_catalog(catalog_sha)
                    catalogs = {catalog_sha: catalog}
                    extents = [(handle, catalog_sha, section)]
                    if kind == 'section' and 'native-full-document:' + catalog_sha not in selection_handles:
                        position = selection_handles.index(handle)
                        following_selections = selection_handles[position + 1:]
                        for following, selected in zip(handles[index + 1:], following_selections):
                            if (following != selected or not following.startswith('native-body:')
                                    or following not in offered
                                    or self._fulfilled_in_current_selection(following)):
                                break
                            following_sha, following_section = following.removeprefix('native-body:').split(':', 1)
                            if 'native-full-document:' + following_sha in selection_handles:
                                break
                            if following_sha not in catalogs:
                                if turn is None:
                                    _, _, catalogs[following_sha] = session.source_batch_catalog(following_sha)
                                else:
                                    catalogs[following_sha] = next(row for row in search.catalogs
                                        if row.catalog_sha256 == following_sha)
                            extents.append((following, following_sha, following_section))
                    grants = self._commit('authorize_native_body_reads', grants=tuple(dict(
                        event_id=uuid4(), search_event_id=search_event_id, catalog_sha256=digest,
                        retrieval_kind=kind, section_id=section_id) for _, digest, section_id in extents))
                    from application_state.agent_conversation.build_pending_native import read_source_authority
                    body_authority = (session.source_authority() if turn is None else
                        read_source_authority(turn.graph_context_receipt, turn.graph_context_execution))
                    operation = 'source_document_read' if kind == 'full_document' else 'source_section_read'
                    body_group = tuple((h, g, self._read_label(catalogs[digest], g.section_id))
                        for (h, digest, _), g in zip(extents, grants, strict=True))
            if is_direct:
                trace = getattr(a, 'trace', None)
                reads = []
                try:
                    for h, grant, label in direct_group:
                        observe_native_retrieval(a, operation, h, label=label)
                        with trace.measure_host_work('native_source_materialization') if trace is not None else nullcontext():
                            result = read_direct(grant)
                        reads.append(dict(event_id=uuid4(), authorization_event_id=grant.event_id, result=result))
                finally:
                    if reads:
                        outcomes = self._commit('observe_native_direct_sources', reads=tuple(reads))
                        completions = tuple((h, label, outcome.excerpt is None)
                            for (h, _, label), outcome in zip(direct_group, outcomes))
                        observe_native_retrieval_completions(a, operation, completions)
                        completed_handles.update(h for h, _, _ in completions)
                continue
            if not is_direct and not is_search:
                captures = {}
                reads = []
                trace = getattr(a, "trace", None)
                try:
                    # The entire group has durable grants. Publish all issued
                    # requests now; completions below describe only settled reads.
                    observe_native_retrieval_starts(a, operation, tuple((handle, label)
                        for handle, _, label in body_group), queued=len(catalogs) > 1)
                    for digest, same_body in groupby(body_group, key=lambda row: row[1].catalog_sha256):
                        group = tuple(same_body)
                        if digest not in captures:
                            member = catalogs[digest].source
                            with trace.measure_host_work("native_source_materialization") if trace is not None else nullcontext():
                                text = read_member(body_authority, member)
                            captures[digest] = NativeBodyCapture(body_authority, member, text)
                        reads.extend(dict(event_id=uuid4(), authorization_event_id=grant.event_id)
                                     for _, grant, _ in group)
                finally:
                    if reads:
                        results = self._commit('observe_native_body_reads', reads=tuple(reads),
                            capture=tuple(captures.values()))
                        completions = tuple((h, label, result.excerpt is None)
                            for (h, _, label), result in zip(body_group[:len(reads)], results, strict=True))
                        observe_native_retrieval_completions(a, operation, completions)
                        completed_handles.update(h for h, _, _ in completions)
                continue
            observe_native_retrieval(a, operation, handle, label=label)
            self._capture_search(auth, world_id, context)
            observe_native_retrieval(a, operation, handle, label=label, completed=True)
        return {"schema": "dmb_native_body_navigation_result_v1", "body_text_exposed": False}

    def unavailable(self, code):
        capture = getattr(self.adapter, "context_capture", None)
        if capture is not None:
            capture.observe({"kind": "failure", "phase": "source_read", "code": code})
        return {"schema": "dmb_native_body_navigation_unavailable_v1", "code": code}
