"""Plan parent owns acquisitions; Jev selects semantic catalog entries only."""
import json
import logging
from contextlib import nullcontext
from functools import partial

from application_state.agent_conversation import types as t
from application_state.agent_conversation.jev_retrieval_contract import RetrievalCandidate
from application_state.agent_conversation.plan_jev_rules_lookup import rules_candidate
from application_state.agent_conversation.plan_jev_decision import current_selection
from .plan_jev_dispatch import PlanJevDispatch

_RUNTIME_GRAPH_FIELDS = {"retrievalSessionId", "addedClaimIds", "claimLedger"}


def named_page(target, message, candidates, pages):
    """Narrow navigation only for a unique title explicitly supplied in this Send."""
    from .world_inventory import _fold
    title = _fold(target.document_title)
    utterance = _fold(message)
    def mentioned(item):
        label = _fold(item.label)
        if not label:
            return False
        start = utterance.find(label)
        while start >= 0:
            end = start + len(label)
            if (not start or not utterance[start-1].isalnum()) and not utterance[end:end+1].isalnum():
                return True
            start = utterance.find(label, start+1)
        return False

    exact = [item for item in candidates if item.handle in pages and mentioned(item)]
    if len(exact) == 1 and _fold(exact[0].label) == title:
        return exact[0]
    return None


class PlanJevDriver:
    def __init__(self, adapter, *, dialogue=(), rules=None, retained_navigation=(), settled_build=False,
                 hosted_jev_transport=None):
        trace = getattr(adapter, "trace", None)
        measure = getattr(trace, "measure_host_work", nullcontext)
        with measure("retrieval_driver_initialization"):
            self.adapter, self.rules = adapter, rules
            self.hosted_jev_transport = hosted_jev_transport
            self.dialogue = [{"role": item["role"], "content": item["content"]} for item in dialogue]
            self.finished = False
            self.unavailable_pages = set()
            self.calls = []
            self.current = None
            self.saved_statblocks = {}
            self.prior_statblock_read = None
            self.attempted_statblocks = set()
            self.mechanics_offered = False
            self.settled_build = settled_build
            if settled_build:
                # Recovery must be able to close an observed batch before opening a
                # navigator or reoffering anything to the controller.
                self.native_sources = None
                return
            from .native_source_navigation import navigator
            self.native_sources = navigator(adapter)
            self.catalog = {}
            self.native_statement_attempts = set()
            self.native_assertion_attempts = set()
            self.node_kinds = {}
            self.graph_available = adapter.bootstrap is not None
            if self.graph_available:
                self._remember_node_kinds(adapter.bootstrap.graph_envelope.get("nodes", []), "node_id")
            self.attempted_nodes, self.attempted_anchors = set(), set()
            self.discovered = not self.graph_available or adapter.bootstrap.completed_discovery_query == adapter.request.message
            from .plan_jev_acquisition import query_identity
            self.attempted_queries = ({query_identity(adapter.bootstrap.completed_discovery_query)}
                if self.graph_available and adapter.bootstrap.completed_discovery_query else set())
            self.saved_page_catalog={}
            self.attempted_saved_pages=set()
            if adapter.fence is not None and type(adapter.fence.turn.graph_context_receipt) is t.SurfaceNativeContextReceiptV1:
                receipt=adapter.fence.turn.graph_context_receipt
                if receipt.work_context.surface_id=='build':
                    from application_state.agent_conversation.build_draft_context import context_record
                    from application_state.agent_conversation.build_intentional_response import OTHER_SOURCE_LOOKUP, selected_action
                    from application_state.agent_conversation.build_section import saved_section_catalog

                    basis = receipt.work_context.source_basis
                    execution = adapter._broker_execution()
                    work = selected_action(execution)
                    if not isinstance(work, t.BuildRequestedWorkResolutionV1) or work.resolution.get('source_scope') != OTHER_SOURCE_LOOKUP:
                        self.saved_page_catalog = saved_section_catalog(adapter.work.build_source.markdown, basis)
                    elif context_record(execution).record.snapshot.saved_basis() != basis.model_dump(mode='json', by_alias=True):
                        raise ValueError('External source lookup requires its admitted current draft basis')
            self.attempted_related_pages = set()
            self._refresh_related_catalog()
            if (adapter._is_build_turn() and adapter.fence is not None
                    and isinstance(adapter.fence.turn.graph_context_receipt, t.SurfaceNativeContextReceiptV1)):
                self.saved_statblocks = self._statblock_offers()
            self.gaps = []
            if self.graph_available:
                self._collect_candidates(adapter.bootstrap.retrieval_session.project_for_hermes())
                self._collect_candidates({"candidates": [{"kind": "node", "id": node, "label": label}
                    for node, label in adapter.bootstrap.navigation_candidates]})
            elif retained_navigation:
                raise ValueError("Prior Graph labels cannot grant an absent current Graph capability")
            for subject in retained_navigation:
                self.catalog.setdefault(f"node:{subject.node_id}", (subject.node_id, RetrievalCandidate(
                    handle=f"node:{subject.node_id}", label=subject.label,
                    kind=f"Previously explored {subject.kind}; navigation only, not current evidence")))

    def _remember_node_kinds(self, nodes, id_key):
        """Navigation metadata only; kinds never supply claims or read authority."""
        for node in nodes:
            node_id, kind = node.get(id_key), node.get("kind")
            if node_id and isinstance(kind, str) and kind.strip():
                self.node_kinds[node_id] = kind

    def _refresh_related_catalog(self):
        from application_state.agent_conversation.build_related_pages import (
            plan_catalog_available, effective_catalog, plan_handle, records, world_page_catalog,
        )
        from application_state.agent_conversation.build_source_free import shared_explicit_page_work

        a = self.adapter
        self.related_saved_pages = {}
        self.shared_build_pages = False
        if a.fence is None:
            return
        execution = a._broker_execution()
        self.shared_build_pages = shared_explicit_page_work(execution) is not None
        if self.shared_build_pages or plan_catalog_available(a.fence.turn.graph_context_receipt, execution):
            self.related_saved_pages = {plan_handle(page): page for page in effective_catalog(execution) or ()}
        if self.shared_build_pages or world_page_catalog(execution) is not None:
            self.attempted_related_pages.update(plan_handle(read.page) for read in records(execution))

    def _collect_candidates(self, session):
        for row in session.get("candidates", []):
            if row.get("kind") != "node" or not row.get("label") or not row.get("id"):
                continue
            node = row["id"]
            handle = f"node:{node}"
            kind = self.node_kinds.get(node)
            if handle not in self.catalog or kind is not None:
                self.catalog[handle] = (node, RetrievalCandidate(
                    handle=handle, label=row["label"],
                    kind=f"World entity: {kind}" if kind is not None else "World entity"))

    def _anchored_discussion(self):
        adapter = self.adapter
        if not adapter._is_build_turn():
            return False
        from application_state.agent_conversation.build_intentional_response import is_anchored_discussion, selected_action

        execution = adapter._broker_execution()
        if not any(isinstance(event, t.BuildRequestedWorkResolutionV1) for event in execution.events):
            return False
        return is_anchored_discussion(selected_action(execution))

    def _variant_approval(self):
        if not self.adapter._is_build_turn():
            return False
        from application_state.agent_conversation.build_intentional_response import is_variant_approval

        return any(is_variant_approval(event) for event in self.adapter._broker_execution().events)

    def _anchored_variant_draft(self):
        if self.adapter.request.surface.surface_id != "build" or len(self.saved_statblocks) != 1:
            return False
        # Only a statblock bound through an explicit or carried World reference
        # qualifies. A catalog hit from the generic mechanics search does not.
        entry, = self.saved_statblocks.values()
        if len(entry) != 4:
            return False
        events = self.adapter._broker_execution().events
        return (
            any(isinstance(event, t.BuildDraftContextCapturedV1) for event in events)
            and any(
                isinstance(event, t.BuildRequestedWorkResolutionV1)
                and event.requested_work == "draft_in_conversation"
                and event.resolution.get("source_scope") == "anchored"
                for event in events
            )
        )

    def _plan_conversation_only(self):
        if self.adapter.request.surface.surface_id != "plan" or self.adapter.fence is None:
            return False
        from application_state.agent_conversation.native_corpus import plan_intent_excludes_source_discovery

        return plan_intent_excludes_source_discovery(self.adapter._broker_execution().events)

    def _plan_saved_page_only(self):
        if self.adapter.request.surface.surface_id != "plan" or self.adapter.fence is None:
            return False
        from application_state.agent_conversation.native_plan_opening import NativePlanAuthorScopeObservedV1

        return any(type(event) is NativePlanAuthorScopeObservedV1
                   and event.scope_observation.source_use == "saved_page_only"
                   for event in self.adapter._broker_execution().events)

    def _related_saved_page_candidates(self):
        pages = self.related_saved_pages
        if not pages:
            return ()

        world = getattr(self.adapter.request, "world_question", False)
        kind = "Saved authored Worldbuilding page"
        if world:
            kind += ". Read for authored facts. This cannot prove what happened in play."
        elif not self.shared_build_pages:
            kind += ("; read its exact current saved text, not played truth. "
                     "New connected-page review needs a relevant saved page origin.")
        from application_state.agent_conversation.jev_retrieval_contract import SAVED_RECAP_PREFIX

        def description(page):
            description = kind
            if world and page.recap is not None:
                description = (f"{SAVED_RECAP_PREFIX}{page.recap.session}. Read for recorded events "
                               "and participation. Only the passage can establish what happened.")
            return description

        from application_state.agent_conversation.model_markdown import project_retained_source_markdown
        return tuple(RetrievalCandidate(handle=handle,
            label=(project_retained_source_markdown(page.title).strip() or "Untitled page") if world else page.title,
            kind=description(page))
            for handle, page in self.related_saved_pages.items() if handle not in self.attempted_related_pages)

    def offered(self, *, object_catalog=None, source_view=None):
        if self.finished or self._variant_approval() or self._plan_conversation_only():
            return ()
        if getattr(self.adapter.request, "world_question", False) and self.adapter.fence is not None:
            from application_state.agent_conversation.native_play_source_settlement import world_page_only
            from application_state.agent_conversation.hybrid_action import memory_lens
            execution = self.adapter.fence.turn.graph_context_execution
            if memory_lens(execution) or world_page_only(execution):
                return self.native_sources.offered(view=source_view)
        if self._plan_saved_page_only():
            return self._related_saved_page_candidates()
        if self._anchored_variant_draft():
            return self._saved_statblock_candidates()
        if self._anchored_discussion():
            rules = (rules_candidate(),) if self.rules is not None and not self.rules.selected else ()
            return rules + self._saved_build_sections() + self._saved_statblock_candidates()
        result = [candidate for node, candidate in self.catalog.values() if node not in self.attempted_nodes]
        from .plan_jev_acquisition import query_identity, read_subject_labels
        seen = set(self.attempted_queries)
        for node, label in (read_subject_labels(self.adapter) if self.graph_available else {}).items():
            key = query_identity(label)
            if key not in seen:
                result.append(RetrievalCandidate(handle=f"mentions:{node}", label=label,
                    kind="Search other mentions of this explored World subject"))
                seen.add(key)
        if self.rules is not None and not self.rules.selected:
            # Rules lookups are sealed at writer entry. A native first read
            # can only resume World discovery, never reopen Rules authority.
            from application_state.agent_conversation.first_read import witness
            if not (self.adapter.request.world_question and self.adapter.fence is not None
                    and witness(self.adapter.fence.turn.graph_context_execution)):
                result.append(rules_candidate())
        from application_state.agent_conversation.native_plan_statements import NativePlanQueryV1, selection_handle
        from application_state.agent_conversation.native_plan_assertions import NativeGraphQueryV4
        query = getattr(self.adapter, 'native_query', None)
        if isinstance(query, NativeGraphQueryV4):
            result.extend(self._native_object_candidates(catalog=object_catalog))
        elif isinstance(query, NativePlanQueryV1):
            result.extend(RetrievalCandidate(handle=selection_handle(query, match), label=match.label,
                kind='Qualified native source statement; select to open its complete attributed support')
                for match in query.matches if match.statement_id not in self.native_statement_attempts)
        from application_state.agent_conversation.native_plan_assertions import NativePlanQueryV2, selection_handle as assertion_handle
        if isinstance(query, NativePlanQueryV2) and not isinstance(query, NativeGraphQueryV4):
            result.extend(RetrievalCandidate(handle=assertion_handle(query, match), label=match.label,
                kind='Reviewed native Graph assertion; select to read its qualifications and exact supporting evidence')
                for match in query.assertion_matches if match.assertion_id not in self.native_assertion_attempts)
        result.extend(self._saved_build_sections())
        result.extend(self._related_saved_page_candidates())
        if getattr(self.adapter.request, "world_question", False):
            from application_state.agent_conversation.world_session_selection import candidates
            from application_state.agent_conversation.world_statblock_selection import candidates as sheet_candidates
            events = self.adapter._broker_execution().events
            from application_state.agent_conversation.hybrid_action import resolved_target
            target = resolved_target(events)
            if target and target.document_title.strip() and not self.attempted_related_pages:
                page = named_page(target, self.adapter.request.message, result, self.related_saved_pages)
                if page is not None:
                    return (page,)
            result.extend(candidates(events))
            result.extend(sheet_candidates(events))
        result.extend(self._saved_statblock_candidates())
        result.extend(self.native_sources.offered(view=source_view) if source_view is not None
                      else self.native_sources.offered())
        return tuple(result)

    def _saved_build_sections(self):
        return tuple(candidate for handle, (candidate, _range) in self.saved_page_catalog.items()
                     if handle not in self.attempted_saved_pages)

    def _statblock_offers(self):
        from fastapi import HTTPException
        from application_state.agent_conversation.authored_graph_references import object_selections
        from application_state.agent_conversation.build_intentional_response import (
            OTHER_SOURCE_LOOKUP, is_variant_approval,
        )
        from application_state.agent_conversation.build_saved_statblock import catalog_handle
        from application_state.errors import ApplicationStateError
        from apps.live_control_server.routes.statblock_storage import statblock_data_root
        from .statblock_saved_revision import iter_saved_mechanics

        adapter = self.adapter
        turn = adapter.fence.turn
        if getattr(getattr(adapter, "native_principal", None), "role", None) != "gm":
            return {}
        work = [e for e in turn.graph_context_execution.events if isinstance(e, t.BuildRequestedWorkResolutionV1)]
        if any(is_variant_approval(e) for e in work):
            return {}
        lookup = len(work) == 1 and work[0].resolution.get("source_scope") in {"source_lookup", OTHER_SOURCE_LOOKUP}
        if self.settled_build and not lookup:
            return {}

        self.statblock_world = turn.world_id
        pinned = {}
        try:
            if not self.settled_build:
                references = object_selections(adapter.request.build_authored_references)
                if references:
                    entries = self._referenced_statblocks(references)
                    if entries is not None:
                        if not entries:
                            return {}
                        self.statblock_root = statblock_data_root(adapter.root)
                        return {f"saved-statblock:{i}": entry for i, entry in enumerate(entries)}
            carry = self.settled_build or adapter.request.build_authored_references is None
            bound = self._prior_bound_statblock() if carry else ()
            if not bound and not lookup:
                return {}
            self.statblock_root = statblock_data_root(adapter.root)
            if not lookup:
                return {"saved-statblock:0": bound[0]}

            # Keep the verified reference distinct even if another sheet has the
            # same name. A fresh lookup can also switch to a different creature.
            def handle(entry):
                return catalog_handle(
                    turn.graph_context_receipt.context_receipt_sha256, turn.world_id, entry[1], entry[2],
                )

            pinned = {handle(entry): entry for entry in bound}
            catalog = {
                handle(entry): entry
                for entry in iter_saved_mechanics(self.statblock_root, world_id=self.statblock_world, optional_lookup=True)
                if entry[0].strip()
            }
            return catalog | pinned
        except (HTTPException, OSError, ApplicationStateError, ValueError):
            logging.getLogger(__name__).warning("Saved mechanics catalog unavailable")
            return pinned

    def _saved_statblock_candidates(self):
        return tuple(RetrievalCandidate(handle=handle, label=entry[0],
                     kind=("Saved statblock; bound World reference" if len(entry) == 4 else
                           "Saved statblock; open its exact saved mechanics revision"))
                     for handle, entry in self.saved_statblocks.items() if handle not in self.attempted_statblocks)

    def _graph_read(self, operation, node=None, *, query=None):
        a = self.adapter
        if not self.graph_available:
            raise ValueError("This Plan turn has no authorized Graph capability")
        arguments = {"retrievalSessionId": a.bootstrap.retrieval_session.id, "operation": operation}
        if node is not None: arguments["targets"] = [{"kind": "node", "id": node}]
        else: arguments["queryText"] = a.request.message if query is None else query
        before = set(a.operation_payloads)
        reply = a.broker_graph_operation({"toolName": "expand_graph_retrieval", "arguments": arguments})
        if a.failure is not None: raise a.failure
        if isinstance(reply.get("retrievalSession"), dict): self._collect_candidates(reply["retrievalSession"])
        added = set(a.operation_payloads) - before
        for identity in added:
            packet = json.loads(a.operation_payloads[identity])
            self._remember_node_kinds(packet.get("nodes", []), "nodeId")
            self._collect_candidates({"candidates": [{"kind": "node", "id": node.get("nodeId"),
                "label": node.get("label")} for node in packet.get("nodes", [])]})
        if len(added) != 1:
            self.gaps.append(json.loads(reply["resultJson"]).get("code", "graph_read_unavailable"))
        return added

    def _read_new_sources(self, operations):
        if not operations:
            return
        from .world_source_acquisition import read_operation_sources
        return read_operation_sources(self.adapter, operations, self.attempted_anchors, self.gaps)

    def apply(self, dispatch):
        if self.finished or dispatch is not self.current or dispatch.selection is None:
            raise ValueError("Plan acquisition requires its current acknowledged decision")
        return self._apply_admitted(dispatch, dispatch.selection)

    def apply_opening(self, dispatch):
        from application_state.agent_conversation.native_plan_opening import NATIVE_PLAN_OPENING_INPUT_TYPES
        from application_state.agent_conversation.native_execution import NATIVE_PLAN_OPENING_SELECTION_TYPES
        measure = getattr(getattr(self.adapter, "trace", None), "measure_retrieval_interval", nullcontext)
        with measure("plan_opening_selection_check"):
            event = dispatch.selection_event
            if (self.finished or self.current is not None or type(dispatch.parent) not in NATIVE_PLAN_OPENING_INPUT_TYPES
                    or type(event) not in NATIVE_PLAN_OPENING_SELECTION_TYPES or event.operation is None
                    or current_selection(self.adapter.fence.turn).event_id != event.event_id):
                raise ValueError('Opening acquisition requires its actual active atomic selection')
        with measure("plan_opening_related_catalog"):
            self._refresh_related_catalog()  # Actual work now narrows conditional metadata.
        return self._apply_admitted(dispatch, event)

    def _prepare_discussion_source(self, intent, capabilities, *, first_read=None):
        from uuid import uuid4

        from application_state.agent_conversation.native_context import NativePlayWorldPendingV1
        from application_state.agent_conversation.native_play_source_settlement import (
            NativePlaySourceSettledV1, NativePlaySourceStartedV1,
        )
        from .agent_turn_service import _require_fresh_execution_append
        from .plan_source_turn import publish_prepared_source_and_graph

        adapter = self.adapter
        fence = adapter.fence
        pending = fence.turn.graph_context_receipt.native_query
        if type(pending) is not NativePlayWorldPendingV1 or (not adapter.request.world_question and intent.defers_source_reads):
            return
        execution = adapter._broker_execution()
        start = NativePlaySourceStartedV1(
            event_id=uuid4(), sequence=len(execution.events),
            pending_sha256=t.canonical_sha256(pending), intent_event_id=intent.event_id, first_read=first_read,
        )
        adapter.turn = _require_fresh_execution_append(
            fence.append("record_play_source_preparation", "event", start))
        from .build_construction_stream import observe_native_discovery, observe_retrieval, retrieval_sink
        if not adapter.request.world_question and retrieval_sink.get() is not None:
            from application_state.agent_conversation.surface_action_catalog import opening_action_menu

            observe_retrieval({'stage': 'intent', 'options': list(opening_action_menu('play', capabilities=capabilities)),
                               'selected': intent.requested_work})
            observe_retrieval({'stage': 'native_retrieval'})
        from .world_conversation_catalog import discover_world_catalogs

        if getattr(intent, "core_focus", None) == "page":
            from application_state.agent_conversation.build_source_free import page_producer_digest
            from application_state.agent_conversation.native_plan_statements import NativePlanQueryUnavailableV1
            from ..integrations.dungeonmind.native_source_coverage import pinned_page_source

            context, _, source, authority = adapter.prepare_deferred_discussion_query(page_only=True)
            basis = execution.policy.action.intent
            page = pinned_page_source(source, basis) if source is not None else None
            query = NativePlanQueryUnavailableV1(
                managed_world_id=basis.world_id, reason="current_page_only",
                page_producer_sha256=page_producer_digest(
                    basis, page.source_artifact, page.source_revision) if page else None)
            pages, sessions, sheets = (), None, ()
        else:
            context, query, source, authority = adapter.prepare_deferred_discussion_query()
            pages, sessions, sheets = discover_world_catalogs(adapter)
        execution = adapter._broker_execution()
        from application_state.agent_conversation.native_play_source_settlement import creative_build_lookup
        comparison = getattr(intent, "core_focus", None) == "comparison"
        producer = None
        if source is not None and (comparison or creative_build_lookup(execution)):
            from application_state.agent_conversation.build_source_free import page_producer_digest
            from ..integrations.dungeonmind.native_source_coverage import pinned_page_source
            basis = execution.policy.action.intent
            page = pinned_page_source(source, basis)
            if page is not None:
                producer = page_producer_digest(basis, page.source_artifact, page.source_revision)
        settlement = NativePlaySourceSettledV1(
            comparison_producer_sha256=producer if comparison else None,
            creative_page_sha256=None if comparison else producer,
            world_pages=pages, world_sessions=sessions, world_sheets=sheets,
            event_id=uuid4(), sequence=len(execution.events), started_event_id=start.event_id,
            authority=authority, query=query,
        )
        adapter.turn = _require_fresh_execution_append(
            fence.append("record_play_source_preparation", "event", settlement))
        if pages:
            self._refresh_related_catalog()
        observe_native_discovery(query, context=context, start_trail=adapter.request.world_question)
        publish_prepared_source_and_graph(adapter, context=context, query=query, source=source, authority=authority)
        if (adapter.request.world_question and adapter.request.authored_references
                and getattr(intent, "core_focus", None) != "page"):
            from .native_authored_references import acquire, capture_input
            capture_input(adapter)
            acquire(adapter)

    def _apply_admitted(self, dispatch, selected):
        measure = getattr(getattr(self.adapter, "trace", None), "measure_retrieval_interval", nullcontext)
        with measure("plan_admitted_selection_check"):
            admitted = current_selection(self.adapter.fence.turn)
            if (admitted.controller_attempt_id != dispatch.authorization.provider_attempt_id
                    or admitted.decision_request_id != dispatch.parent.request_id
                    or admitted.parent_request_sha256 != dispatch.parent.digest
                    or admitted.controller_envelope_sha256 != dispatch.authorization.envelope_sha256
                    or admitted.operation != selected.operation
                    or tuple(admitted.selected_handles) != tuple(selected.selected_handles)):
                raise ValueError("Plan acquisition decision is no longer current")
            if selected.operation != "finish_retrieval" and self._plan_conversation_only():
                raise ValueError("Conversation-only Plan intent cannot acquire sources")
            if self._plan_saved_page_only() and (selected.operation == "discover_more"
                    or any(handle not in self.related_saved_pages for handle in selected.selected_handles)):
                raise ValueError("Saved-page-only Plan intent cannot acquire other sources")
            from application_state.agent_conversation.native_retrieval import scope_digest
            from application_state.agent_conversation.native_source_keywords import KEYWORD_PREFIX

            # The committed ballot owns navigation metadata. Check its scope
            # once before applying any effects from a mixed selection.
            if (any(handle.startswith((KEYWORD_PREFIX, 'native-corpus-expand:'))
                    for handle in selected.selected_handles)
                    and dispatch.parent.scope_sha256 != scope_digest(self.adapter.fence.turn)):
                raise ValueError('Native navigation selection belongs to another frozen scope')
        self.current = None
        from application_state.agent_conversation.revision_replay import recalled
        if recalled(admitted):
            self.finished = True
            return
        from application_state.agent_conversation.native_retrieval import NativePlayIntentSelectedV1

        if type(admitted) is NativePlayIntentSelectedV1 and selected.operation != 'finish_retrieval':
            if selected.operation != 'discover_more' or self.adapter.request.authored_references:
                self.adapter.turn = self.adapter.fence.finish_shared_opening()
        if (type(admitted) is NativePlayIntentSelectedV1 and not admitted.defers_source_reads
                and self.adapter.request.authored_references):
            from .native_authored_references import acquire

            acquire(self.adapter)
        if selected.operation == "finish_retrieval":
            self.finished = True
            return
        operations = set()
        if selected.operation == "discover_more":
            from application_state.agent_conversation.jev_retrieval_contract import NativePlayIntentDecisionInputV1

            from application_state.agent_conversation.native_context import NativePlayWorldPendingV1

            if (type(dispatch.parent) is NativePlayIntentDecisionInputV1
                    or type(self.adapter.native_query) is NativePlayWorldPendingV1):
                self._prepare_discussion_source(admitted, dispatch.parent.capabilities)
                if type(dispatch.parent) is NativePlayIntentDecisionInputV1:
                    self.adapter.turn = self.adapter.fence.finish_shared_opening()
                return
            if self.discovered: raise ValueError("Plan discovery cannot repeat the same query")
            self.discovered = True
            from .plan_jev_acquisition import query_identity
            self.attempted_queries.add(query_identity(self.adapter.request.message))
            operations.update(self._graph_read("search"))
        else:
            offered = {candidate.handle for candidate in dispatch.parent.candidates}
            if not set(selected.selected_handles) <= offered:
                raise ValueError("Plan selection changed its offered catalog")
            from .corpus_source_navigation import NativeBodyNavigation
            from .native_retrieval_runtime import CORPUS_READ_PREFIXES, apply_acknowledged_reads

            admitted_source_selection = admitted if type(self.native_sources) is NativeBodyNavigation else None
            if admitted_source_selection is not None:
                native_handles = {handle for handle in selected.selected_handles
                                  if handle.startswith(CORPUS_READ_PREFIXES)}
            else:
                native_handles = {candidate.handle for candidate in self.native_sources.offered()}

            handles = selected.selected_handles
            page_handles = tuple(handle for handle in handles if handle in self.related_saved_pages)
            combined_pages = ()

            def acquire_support(before_first_grant):
                self._read_selected_support(dispatch, handles, before_first_grant)
                if self.shared_build_pages and page_handles:
                    from .build_pending_app_pages import acquire_selected_app_pages

                    if self.attempted_related_pages.intersection(page_handles):
                        raise ValueError('Related saved page cannot be reacquired')
                    acquire_selected_app_pages(self.adapter, (self.related_saved_pages[handle].document_id
                                                              for handle in page_handles))
                    self.attempted_related_pages.update(page_handles)

            def acquire_other(handle, following):
                nonlocal combined_pages
                from application_state.agent_conversation.world_session_selection import PREFIX, WorldSessionRead
                from application_state.agent_conversation.world_statblock_selection import PREFIX as SHEET_PREFIX
                if handle.startswith(SHEET_PREFIX):
                    from .world_conversation_catalog import acquire_sheet
                    acquire_sheet(self.adapter, handle, admitted)
                elif handle.startswith(PREFIX):
                    from uuid import uuid4
                    from .agent_turn_service import _require_fresh_execution_append

                    adapter = self.adapter
                    read = WorldSessionRead(event_id=uuid4(), sequence=len(adapter._broker_execution().events),
                        handle=handle, selection_event_id=admitted.event_id, record=None)
                    adapter.turn = _require_fresh_execution_append(adapter.fence.append(
                        "record_world_session_read", "event", read, authorize=adapter.authorize_saved_context))
                elif handle in self.saved_statblocks:
                    self._read_saved_statblock(handle, dispatch.selection_event)
                elif handle in self.related_saved_pages:
                    if self.shared_build_pages or handle in combined_pages:
                        return
                    from .build_related_pages import WorldPageUnavailable
                    if (following and admitted_source_selection is not None
                            and (not self.adapter.request.world_question or len(page_handles) == 1)
                            and tuple(handles) == (*page_handles, *following)
                            and set(following) <= native_handles
                            and not self.attempted_related_pages.intersection(page_handles)):
                        from .build_related_pages import acquire_plan_pages_with_passages

                        try:
                            grants = acquire_plan_pages_with_passages(self.adapter,
                                (self.related_saved_pages[page] for page in page_handles),
                                dispatch.selection_event, following)
                        except WorldPageUnavailable:
                            self.attempted_related_pages.update(page_handles)
                            self.unavailable_pages.update(page_handles)
                            self.gaps.append("saved_page_unavailable")
                            return
                        combined_pages = page_handles
                        self.attempted_related_pages.update(combined_pages)
                        return grants
                    if handle in self.attempted_related_pages:
                        raise ValueError('Related saved page cannot be reacquired')
                    self.attempted_related_pages.add(handle)
                    from .build_related_pages import acquire_plan_page

                    try:
                        acquire_plan_page(self.adapter, self.related_saved_pages[handle], dispatch.selection_event)
                    except WorldPageUnavailable:
                        self.unavailable_pages.add(handle)
                        self.gaps.append("saved_page_unavailable")
                elif handle in self.saved_page_catalog:
                    if handle in self.attempted_saved_pages:
                        raise ValueError('Saved page block cannot be reacquired')
                    self.attempted_saved_pages.add(handle)
                    first, last = self.saved_page_catalog[handle][1]
                    self.adapter.read_build_section(line_start=first, line_end=last)
                elif handle == rules_candidate().handle:
                    if self.rules is None or self.rules.selected:
                        raise ValueError("Plan Rules offer was already used")
                    self.rules.lookup_selected(dispatch.parent.model_dump_json(by_alias=True))

            self.finished = apply_acknowledged_reads(
                self.adapter, admitted, native_handles,
                acquire_corpus=partial(self._select_corpus_batch, admitted_selection=admitted_source_selection),
                acquire_support=acquire_support, acquire_other=acquire_other,
                search_before_graph=admitted_source_selection is not None,
            )
            return
        self._read_new_sources(operations)

    def _read_selected_support(self, dispatch, handles, before_first_grant):
        from application_state.agent_conversation.native_plan_statements import NativePlanQueryV1, selection_handle
        from application_state.agent_conversation.native_plan_assertions import (
            NativeGraphQueryV4, NativePlanQueryV2, selection_handle as assertion_handle,
        )

        query = getattr(self.adapter, 'native_query', None)
        if isinstance(query, NativeGraphQueryV4):
            if any(handle.startswith("native-object:") for handle in handles):
                from .native_object_navigation import read_selected_objects

                attempts = {"statement": self.native_statement_attempts, "assertion": self.native_assertion_attempts}
                for family, ids, unavailable in read_selected_objects(
                    self.adapter, query, handles, before_first_grant=before_first_grant,
                ):
                    attempts[family].update(ids)
                    if unavailable:
                        self.gaps.append(f"native_{family}_support_unavailable")
        elif isinstance(query, NativePlanQueryV1):
            selected_ids = [m.statement_id for m in query.matches if selection_handle(query, m) in handles]
            if selected_ids:
                self._read_native("statement", selected_ids)
        if isinstance(query, NativePlanQueryV2) and not isinstance(query, NativeGraphQueryV4):
            assertion_ids = [m.assertion_id for m in query.assertion_matches if assertion_handle(query, m) in handles]
            if assertion_ids:
                self._read_native("assertion", assertion_ids)

        nodes = [self.catalog[handle][0] for handle in handles if handle.startswith("node:")]
        if any(node in self.attempted_nodes for node in nodes):
            raise ValueError("Plan object cannot be reacquired")
        operations = set()
        with self.adapter.plan_graph_acquisition(nodes) if nodes else nullcontext():
            for node in nodes:
                if node in self.attempted_nodes:
                    raise ValueError("Plan object cannot be reacquired")
                self.attempted_nodes.add(node)  # mark before IO, including failures
                operations.update(self._graph_read("object", node))
        self._read_new_sources(operations)

        from .plan_jev_acquisition import query_identity, subject_search_acquisition

        for handle in handles:
            if not handle.startswith("mentions:"):
                continue
            with subject_search_acquisition(self.adapter, dispatch, handle) as query:
                key = query_identity(query)
                if key in self.attempted_queries:
                    raise ValueError("Plan subject query cannot repeat")
                self.attempted_queries.add(key)  # consume even when IO fails
                self._graph_read("search", query=query)

    def _select_corpus_batch(self, handles, *, before_graph=False, conclude_if_terminal=False, admitted_passages=(),
                             admitted_selection=None):
        from application_state.errors import ApplicationStateValidationError

        try:
            terminal_passage = conclude_if_terminal and handles[-1].startswith('native-body:')
            fields = {'conclude_if_terminal': True} if terminal_passage else {}
            if admitted_passages:
                fields['admitted_passages'] = admitted_passages
            if admitted_selection is not None:
                fields['admitted_selection'] = admitted_selection
            self.native_sources.select(handles, **fields)
        except (ValueError, ApplicationStateValidationError):
            if self.settled_build:
                raise
            self.native_sources.unavailable('source_navigation_unavailable')
            if before_graph:
                grant, observed, _, _ = self.native_sources._events()
                if grant is not None and observed is None:
                    raise

    def _prior_bound_statblock(self):
        from application_state.agent_conversation.authored_graph_references import native_references, object_selections
        from application_state.agent_conversation.build_saved_statblock import BuildSavedStatblockReadV1

        adapter = self.adapter
        turn = adapter.fence.turn
        if turn.sequence <= 1:
            return ()
        prior = adapter.service.list_turns(
            self.statblock_world, turn.conversation_id, limit=12, before_sequence=turn.sequence,
        )
        for previous in reversed(prior):
            if not isinstance(previous, t.Turn) or previous.status != "completed":
                return ()
            receipt = previous.graph_context_receipt
            if (not isinstance(receipt, t.SurfaceNativeContextReceiptV1)
                    or receipt.work_context.surface_id != "build"
                    or receipt.work_context.source_basis != turn.graph_context_receipt.work_context.source_basis
                    or previous.graph_context_execution is None):
                return ()
            events = previous.graph_context_execution.events
            reads = [event for event in events if isinstance(event, BuildSavedStatblockReadV1)]
            captures = [event for event in events if isinstance(event, t.BuildAuthoredReferencesCapturedV1)]
            if reads:
                if len(reads) != 1 or len(captures) > 1:
                    return ()
                break
            if captures or native_references(previous.graph_context_execution) is not None or not any(
                isinstance(event, t.BuildRequestedWorkResolutionV1) and event.requested_work == "discuss"
                for event in events
            ):
                return ()
        else:
            return ()
        read = reads[0]
        reference = self._published_statblock_reference(read.draft_id, read.locator)
        if reference is None:
            return ()
        if read.association_anchor is None:
            if not captures:
                return ()
        elif read.association_anchor != self._current_statblock_anchor(reference, read.draft_id, read.locator):
            return ()
        if captures and not any(
            (selected.managed_world_id, selected.native_world_id, selected.binding_version, selected.node_id)
            == (reference.managed_world_id, reference.native_world_id, reference.binding_version, reference.node_id)
            for selected in object_selections(captures[0].references)
        ):
            return ()
        self.prior_statblock_read = (previous, read)
        return ((reference.label, read.draft_id, read.locator, reference),)

    def _referenced_statblocks(self, references):
        from application_state.world_mechanics.service import list_current
        from .world_creature_selection import catalog

        records = list_current(world_id=self.statblock_world)
        selected_nodes = {ref.node_id for ref in references if ref.managed_world_id == self.statblock_world}
        records = [record for record in records if record.request.target.node_id in selected_nodes]
        if not records:
            return None

        entries = []
        for ref in references:
            if ref.managed_world_id != self.statblock_world or not any(
                record.request.target.node_id == ref.node_id for record in records
            ):
                continue
            view = catalog(self.statblock_world, revision_id=ref.graph_revision)
            if view.revision_id != view.head_revision_id:
                continue
            if (view.native_world_id, view.binding_version, view.revision_id) != (
                ref.native_world_id, ref.binding_version, ref.graph_revision
            ):
                continue
            matches = [
                (target, record)
                for target in view.targets if target.node_id == ref.node_id
                for record in records if record.request.target.matches_association_target(target)
            ]
            if len(matches) == 1:
                target, record = matches[0]
                entries.append((target.label, record.request.draft_id, record.proof.locator, ref))
        return entries

    def _statblock_authority(self):
        from application_state.agent_conversation.build_saved_statblock import statblock_authority
        return statblock_authority(self.adapter.fence.turn)

    def _published_statblock_reference(self, draft_id, locator):
        from application_state.agent_conversation.authored_graph_references import AuthoredGraphReferenceV1
        from application_state.agent_conversation.native_corpus import NativeCorpusAuthorityV1
        from application_state.world_mechanics.service import list_current
        from .world_creature_selection import catalog

        authority = self._statblock_authority()
        if not isinstance(authority, NativeCorpusAuthorityV1):
            return None
        records = [
            record for record in list_current(world_id=self.statblock_world)
            if str(record.request.draft_id) == str(draft_id) and record.proof.locator == locator
        ]
        if not records:
            return None
        view = catalog(self.statblock_world, revision_id=authority.revision_id)
        if (view.native_world_id, view.binding_version, view.revision_id) != (
            authority.native_world_id, authority.binding_version, authority.revision_id
        ) or view.revision_id != view.head_revision_id:
            return None
        matches = [
            target for record in records for target in view.targets
            if record.request.target.matches_association_target(target)
        ]
        if len(matches) != 1:
            return None
        target = matches[0]
        return AuthoredGraphReferenceV1(
            managed_world_id=view.managed_world_id, native_world_id=view.native_world_id,
            binding_version=view.binding_version, graph_revision=view.revision_id,
            node_id=target.node_id, label=target.label,
        )

    def _current_statblock_anchor(self, reference, draft_id, locator):
        from application_state.agent_conversation.build_saved_statblock import SavedStatblockAssociationAnchor
        from application_state.world_mechanics.service import list_current

        if reference is None or reference.managed_world_id != self.statblock_world:
            return None
        matches = [
            record for record in list_current(world_id=self.statblock_world)
            if str(record.request.draft_id) == str(draft_id) and record.proof.locator == locator
            and (record.request.target.managed_world_id, record.request.target.native_world_id,
                 record.request.target.binding_version, record.request.target.node_id)
            == (reference.managed_world_id, reference.native_world_id,
                reference.binding_version, reference.node_id)
        ]
        if len(matches) != 1:
            return None
        return SavedStatblockAssociationAnchor(
            association_id=matches[0].association_id, node_id=reference.node_id,
        )

    def _read_saved_statblock(self, handle, selection):
        from uuid import UUID, uuid4
        from application_state.agent_conversation.build_saved_statblock import BuildSavedStatblockReadV1
        from .agent_turn_service import _require_fresh_execution_append
        from .statblock_saved_revision import open_version

        if handle in self.attempted_statblocks:
            raise ValueError("Saved statblock cannot be reacquired")
        self.attempted_statblocks.add(handle)
        _, draft_id, locator, *references = self.saved_statblocks[handle]
        adapter = self.adapter
        event_id = uuid4()
        sequence = len(adapter._broker_execution().events)

        from application_state.agent_conversation.build_saved_statblock import validate_prior_read
        from application_state.agent_conversation.native_corpus import NativeCorpusAuthorityV1
        from apps.live_control_server.integrations.dungeonmind import native_registry_source
        from .native_graph_inspection import InspectionUnavailable, statblock_pdf_support
        from .native_pdf_evidence import reviewed_pdf_regions

        current = adapter.fence.turn
        authority = self._statblock_authority()
        epoch = authority.acquisition_epoch if isinstance(authority, NativeCorpusAuthorityV1) else None

        def current_epoch():
            return native_registry_source.read_repository().open_native_source_view(authority.native_world_id).epoch

        fields = dict(event_id=event_id, sequence=sequence, selection_event_id=selection.event_id,
                      handle=handle, world_id=self.statblock_world, draft_id=UUID(str(draft_id)), locator=locator)
        reference = references[0] if references else None
        anchor = self._current_statblock_anchor(reference, draft_id, locator) if epoch is not None else None
        prior = self.prior_statblock_read
        event = None
        if prior is not None and prior[1].continuity_verified and anchor is not None:
            previous, record = prior
            support = record.pdf_support
            stored_support = support is None or all(
                item.evidence_ref_id.startswith("ev:") for item in support.support
            )
            candidate = BuildSavedStatblockReadV1(
                **fields, definition=record.definition, pdf_support=record.pdf_support,
                continuity_verified=True, association_anchor=anchor, reused_from_turn_id=previous.turn_id,
            )
            try:
                validate_prior_read(candidate, current, previous)
                from application_state.agent_conversation.native_execution import validate_context_binding

                execution = adapter._broker_execution()
                validate_context_binding(current.graph_context_receipt, execution.model_copy(
                    update={"events": [*execution.events, candidate]},
                ))
            except ValueError:
                pass
            else:
                if stored_support and current_epoch() == epoch:
                    event = candidate
        if event is None:
            opened = open_version(self.statblock_root, world_id=self.statblock_world,
                                  draft_id=draft_id, revision_id=locator.revision_id)
            if (opened["locator"] != locator.model_dump(mode="json")
                    or opened["world_id"] != fields["world_id"]
                    or UUID(str(opened["draft_id"])) != fields["draft_id"]):
                raise ValueError("Opened statblock differs from its selected saved revision")
            regions = reviewed_pdf_regions(opened["resource"], world_id=self.statblock_world)
            pdf_support = None
            verified = False
            if regions:
                if reference is None:
                    reference = self._published_statblock_reference(draft_id, locator)
                    anchor = self._current_statblock_anchor(reference, draft_id, locator) if epoch is not None else None
                if reference is not None:
                    if epoch is not None:
                        try:
                            pdf_support = statblock_pdf_support(
                                reference, regions, adapter.native_principal, expected_source_epoch=epoch,
                            )
                        except InspectionUnavailable:
                            pdf_support = statblock_pdf_support(reference, regions, adapter.native_principal)
                        else:
                            verified = True
                    else:
                        pdf_support = statblock_pdf_support(reference, regions, adapter.native_principal)
            elif anchor is not None:
                verified = current_epoch() == epoch
            event = BuildSavedStatblockReadV1(
                **fields, definition=opened["resource"]["definition"], pdf_support=pdf_support,
                continuity_verified=verified and anchor is not None,
                association_anchor=anchor if verified else None,
            )

        def materialize():
            if event.continuity_verified:
                if current_epoch() != epoch:
                    raise ValueError("Saved statblock source authority changed before admission")
                if self._current_statblock_anchor(reference, draft_id, locator) != event.association_anchor:
                    raise ValueError("Saved statblock World association changed before admission")
            return event

        adapter.turn = _require_fresh_execution_append(adapter.fence.append(
            "record_build_saved_statblock", "event", event, materializer=materialize,
        ))

    def _read_native(self, record_kind, identities):
        from .native_object_navigation import authorize_graph_read, observe_graph_read

        if record_kind == "assertion":
            attempts = self.native_assertion_attempts
        elif record_kind == "statement":
            attempts = self.native_statement_attempts
        else:
            raise ValueError("Unknown native selected-read record kind")
        if attempts & set(identities):
            raise ValueError(f"Native {record_kind} cannot be reacquired")
        adapter = self.adapter
        grant = authorize_graph_read(adapter, record_kind, identities)
        attempts.update(identities)
        if observe_graph_read(adapter, adapter.native_query, record_kind, grant):
            self.gaps.append(f"native_{record_kind}_support_unavailable")

    def _native_object_candidates(self, *, examined=False, opened=(), catalog=None):
        from application_state.agent_conversation.native_plan_assertions import object_record_catalog
        if catalog is None:
            catalog = object_record_catalog(self.adapter.native_query)
        from .native_object_navigation import object_candidates

        return object_candidates(catalog, statement_attempts=self.native_statement_attempts,
            assertion_attempts=self.native_assertion_attempts, examined=examined, opened=opened)

    def _native_object_examined(self, *, catalog=None):
        """Navigation only after both record families settle under the frozen owner."""
        from application_state.agent_conversation.native_plan_assertions import NativeGraphQueryV4
        from application_state.agent_conversation.native_reads import validate_execution_binding
        from .native_object_navigation import object_read_state
        a = self.adapter
        if a.fence is None or not isinstance(getattr(a, 'native_query', None), NativeGraphQueryV4):
            return ()
        receipt, execution = a.fence.turn.graph_context_receipt, a._broker_execution()
        verified = getattr(a.fence, 'matches_verified_plan_execution', None)
        if verified is None or verified(receipt, execution) is not True:
            validate_execution_binding(receipt, execution)
        from application_state.agent_conversation.native_execution import effective_native_query
        if effective_native_query(receipt, execution).sha256 != a.native_query.sha256:
            raise ValueError('Native controller query differs from its frozen receipt')
        opened = set()
        state = object_read_state(execution)
        for family, attempts in (('assertion', self.native_assertion_attempts),
                                 ('statement', self.native_statement_attempts)):
            grants, observed, attempted, records = state[family]
            if ({event.event_id for event in grants} != set(observed) or not attempts <= attempted):
                raise ValueError('Native acquisition must settle before another controller decision')
            attempts.update(attempted)
            opened.update((family == 'assertion', identity) for identity in records)
        return self._native_object_candidates(examined=True, opened=opened, catalog=catalog)

    def _native_assertion_examined(self):
        from application_state.agent_conversation.native_plan_assertions import (
            NativePlanQueryV2, NativePlanAssertionReadAuthorizedV1, NativePlanAssertionReadObservedV1, selection_handle)
        a = self.adapter
        if a.fence is None or not hasattr(a.fence.turn.graph_context_receipt, "native_query"):
            return ()
        from application_state.agent_conversation.native_execution import effective_native_query
        from application_state.agent_conversation.native_reads import validate_execution_binding
        receipt, execution = a.fence.turn.graph_context_receipt, a._broker_execution()
        validate_execution_binding(receipt, execution)
        query = effective_native_query(receipt, execution)
        if not isinstance(query, NativePlanQueryV2):
            return ()
        if a.native_query.sha256 != query.sha256:
            raise ValueError('Native assertion query differs from its frozen receipt')
        grants = {e.event_id: e for e in execution.events if isinstance(e, NativePlanAssertionReadAuthorizedV1)}
        observed = [e for e in execution.events if isinstance(e, NativePlanAssertionReadObservedV1)]
        if set(grants) != {e.authorization_event_id for e in observed}:
            raise ValueError('Native assertion acquisition must settle before another decision')
        matches = {m.assertion_id: m for m in query.assertion_matches}
        return tuple(RetrievalCandidate(handle=selection_handle(query, matches[identity]), label=matches[identity].label,
            kind='Previously selected native assertion: ' + ('opened' if identity in {r.assertion.assertion_id for r in event.reads} else 'unavailable')
                + '; not an answer-sufficiency verdict')
            for event in observed for identity in grants[event.authorization_event_id].assertion_ids)

    def _native_statement_examined(self):
        """Truthful read outcomes for navigation, never an answer-sufficiency verdict."""
        from application_state.agent_conversation.native_plan_statements import (
            NativePlanQueryV1, NativePlanStatementReadAuthorizedV1,
            NativePlanStatementReadObservedV1, selection_handle)
        a = self.adapter
        # The first controller dispatch may precede the initial durable claim.
        if a.fence is None:
            return ()
        receipt = a.fence.turn.graph_context_receipt
        if not isinstance(receipt, (t.PlanNativeContextReceiptV1,t.SurfaceNativeContextReceiptV1)):
            return ()
        from application_state.agent_conversation.native_reads import validate_execution_binding
        execution = a._broker_execution()
        validate_execution_binding(receipt, execution)
        from application_state.agent_conversation.native_execution import effective_native_query
        query = effective_native_query(receipt, execution)
        if not isinstance(query, NativePlanQueryV1):
            return ()
        if not isinstance(a.native_query, NativePlanQueryV1) or a.native_query.sha256 != query.sha256:
            raise ValueError('Native controller query differs from its frozen receipt')
        grants = {e.event_id: e for e in execution.events if isinstance(e, NativePlanStatementReadAuthorizedV1)}
        observed = [e for e in execution.events if isinstance(e, NativePlanStatementReadObservedV1)]
        if set(grants) != {e.authorization_event_id for e in observed}:
            raise ValueError('Native acquisition must settle before another controller decision')
        matches = {m.statement_id: m for m in query.matches}
        result = []
        for event in observed:
            opened = {read.support.statement_id for read in event.reads}
            for identity in grants[event.authorization_event_id].statement_ids:
                match = matches[identity]
                status = 'opened' if identity in opened else 'unavailable'
                result.append(RetrievalCandidate(handle=selection_handle(query, match), label=match.label,
                    kind=f'Previously selected native statement: {status}; not an answer-sufficiency verdict'))
        return tuple(result)

    def decision_arguments(self):
        """One actual catalog producer for opening and subsequent decisions."""
        from application_state.agent_conversation.native_context import NativePlayWorldPendingV1
        if self.adapter.request.world_question and type(self.adapter.native_query) is NativePlayWorldPendingV1:
            return dict(candidates=(), dialogue=self.dialogue, examined_candidates=(),
                        allowed_operations=("discover_more", "finish_retrieval"))
        if (self.adapter.request.surface.surface_id == "play"
                and not self.adapter.request.world_question
                and self.adapter.fence is None
                and self.adapter.native_source_authority is not None):
            return dict(candidates=(), dialogue=self.dialogue, examined_candidates=(),
                        allowed_operations=("discover_more", "finish_retrieval"),
                        play_intent_opening=True)
        if self._plan_conversation_only():
            return dict(candidates=(), dialogue=self.dialogue, examined_candidates=(),
                        allowed_operations=("select_candidates", "finish_retrieval"))
        if self._variant_approval():
            return dict(candidates=(), dialogue=self.dialogue, examined_candidates=(),
                        allowed_operations=("select_candidates", "finish_retrieval"))
        operations = (
            ('select_candidates', 'finish_retrieval')
            if self.discovered or self._anchored_discussion() or self._anchored_variant_draft() or self._plan_saved_page_only()
            else ('select_candidates', 'discover_more', 'finish_retrieval')
        )
        examined = [candidate for node, candidate in self.catalog.values() if node in self.attempted_nodes]
        if self.rules is not None and self.rules.selected:
            examined.append(rules_candidate())
        examined.extend(self.saved_page_catalog[h][0] for h in sorted(self.attempted_saved_pages))
        if getattr(self.adapter.request, "world_question", False):
            from application_state.agent_conversation.world_statblock_selection import examined as examined_sheets
            examined.extend(examined_sheets(self.adapter._broker_execution().events))
        if self.attempted_statblocks:
            from application_state.agent_conversation.build_saved_statblock import BuildSavedStatblockReadV1

            examined.extend(
                RetrievalCandidate(
                    handle=event.handle, label=self.saved_statblocks[event.handle][0],
                    kind="Saved statblock: acquired exact mechanics in this turn",
                )
                for event in self.adapter._broker_execution().events
                if isinstance(event, BuildSavedStatblockReadV1) and event.handle in self.saved_statblocks
            )
        from .corpus_source_navigation import NativeBodyNavigation

        source_view = self.native_sources.projection_view() if isinstance(self.native_sources, NativeBodyNavigation) else None
        examined.extend(self.native_sources.examined(view=source_view) if source_view is not None
                        else self.native_sources.examined())
        from application_state.agent_conversation.native_plan_assertions import NativeGraphQueryV4, object_record_catalog
        query = getattr(self.adapter, 'native_query', None)
        object_catalog = None
        if isinstance(query, NativeGraphQueryV4):
            if self.adapter.fence is not None:
                object_catalog = object_record_catalog(query)
            examined.extend(self._native_object_examined(catalog=object_catalog))
        else:
            examined.extend(self._native_statement_examined())
            examined.extend(self._native_assertion_examined())
        candidates = self.offered(object_catalog=object_catalog, source_view=source_view)
        return dict(candidates=candidates, dialogue=self.dialogue,
            examined_candidates=examined, allowed_operations=operations)

    def _advance_settled_build(self, previous, *, source_view=None):
        """Bind an acknowledged Build selection to its durable scope before offering another round."""
        from application_state.agent_conversation.build_source_free import shared_build_page_catalog
        from application_state.agent_conversation.build_related_pages import RelatedPageRead, plan_handle
        from application_state.agent_conversation.native_corpus import native_corpus_search_handle
        from application_state.agent_conversation.native_plan_assertions import NativeGraphQueryV4, object_record_catalog
        from application_state.agent_conversation.native_retrieval import (
            NativeReadBatchConcludedV1, NativeRetrievalAuthorizedV1, NativeRetrievalSelectedV1,
            NativeRetrievalSelectedV2, _current_selection_from_execution, source_expansion_handle,
        )
        from application_state.agent_conversation.native_source_keywords import KEYWORD_PREFIX, keyword_catalog_for_turn
        from application_state.agent_conversation.plan_jev_rules_lookup import RULES_HANDLE
        from .corpus_source_navigation import _navigation_view
        from .native_object_navigation import object_candidates, object_read_state, read_selected_objects
        from .native_retrieval_runtime import (
            CORPUS_READ_PREFIXES, apply_acknowledged_reads, conclude_final_batch,
        )
        from .native_source_navigation import navigator

        adapter, rules, query = self.adapter, self.rules, self.adapter.native_query
        turn = adapter.fence.turn
        view = (source_view if source_view is not None and source_view.turn is turn
                else _navigation_view(turn, fence=adapter.fence))
        execution, scope_sha256 = view.admitted_execution, view.scope_sha256
        if execution is None or (source_view is not None and view is not source_view and query != view.query):
            raise ValueError("Pending retrieval cannot substitute its prepared query")
        if any(type(e) is NativeReadBatchConcludedV1 for e in execution.events):
            return None
        from application_state.agent_conversation.build_source_free import scoped_core_page
        page_only = scoped_core_page(execution)
        if view.authority is None or page_only:
            # Saved pages remain useful without a Core source scope.
            rules = None
        auths = [e for e in execution.events if type(e) is NativeRetrievalAuthorizedV1]
        selected = None
        if auths:
            choices = [e for e in execution.events if type(e) in (NativeRetrievalSelectedV1, NativeRetrievalSelectedV2)
                       and e.controller_attempt_id == auths[-1].provider_attempt_id]
            if len(choices) != 1:
                raise ValueError('Pending native dispatch is unresolved and cannot be resent')
            selected = _current_selection_from_execution(execution)
            if selected.operation == 'finish_retrieval':
                return None
            if selected.operation != 'select_candidates':
                raise ValueError('Pending native discovery was already prepared once')
            if previous is None and conclude_final_batch(adapter, selected.event_id):
                return None
        if self.native_sources is None:
            self.native_sources = navigator(adapter, view=view)
            if selected is None:
                self.native_sources.discover_initial()
                if adapter.fence.turn is not turn:
                    view = _navigation_view(adapter.fence.turn, fence=adapter.fence)
                    turn, execution, scope_sha256 = view.turn, view.admitted_execution, view.scope_sha256
        from application_state.agent_conversation.build_saved_statblock import BuildSavedStatblockReadV1
        if (view.authority is not None and not self.mechanics_offered
                and isinstance(turn.graph_context_receipt, t.SurfaceNativeContextReceiptV1)):
            self.saved_statblocks = self._statblock_offers()
            self.mechanics_offered = True

        def mechanics_reads():
            return [e for e in adapter._broker_execution().events if isinstance(e, BuildSavedStatblockReadV1)]

        self.attempted_statblocks.update(e.handle for e in mechanics_reads())
        sources = self.native_sources
        pages = {plan_handle(page): page for page in shared_build_page_catalog(execution.events) or ()}
        read_pages = {plan_handle(read.page) for read in execution.events if type(read) is RelatedPageRead}
        object_catalog = None
        if type(query) is NativeGraphQueryV4:
            measure = getattr(getattr(adapter, "trace", None), "measure_retrieval_interval", nullcontext)
            with measure("native_graph_read_catalog") if selected is not None else nullcontext():
                object_catalog = object_record_catalog(query)
        if selected is not None:
            object_handles = {unit.handle for unit in object_catalog.units} if object_catalog is not None else set()
            grant, search, auths_read, reads = view.events
            settled = {sources._handle(g) for g in auths_read if g.event_id in reads}
            if grant is not None and search is not None:
                settled.add(native_corpus_search_handle(grant.query_sha256))
            recovered_passages = set()
            if previous is None:
                native_offers = {row.handle for row in sources.offered(view=view)}
                missing = {h for h in selected.selected_handles
                           if h.startswith("native-direct-source:")} - settled - native_offers
                if missing:
                    # Resolve legacy handles only through still-eligible marked passage offers.
                    recovered_passages = missing.intersection(sources.legacy_passage_sources(selected, eligible=native_offers))
                    native_offers.update(recovered_passages)
                metadata = set(keyword_catalog_for_turn(turn, scope_sha256)) | {
                    source_expansion_handle(turn, scope_sha256=scope_sha256)}
            else:
                if (previous.selection_event != selected or previous.parent.request_id != selected.decision_request_id
                        or previous.parent.digest != selected.parent_request_sha256
                        or previous.parent.scope_sha256 != scope_sha256):
                    raise ValueError('Pending native selection differs from its admitted ballot')
                native_offers = {row.handle for row in previous.parent.candidates
                                 if row.handle.startswith(CORPUS_READ_PREFIXES)}
                metadata = {handle for handle in selected.selected_handles
                            if handle.startswith((KEYWORD_PREFIX, 'native-corpus-expand:'))}
            known = object_handles | native_offers | settled | metadata | ({RULES_HANDLE} if rules is not None else set())
            known |= pages.keys() | self.saved_statblocks.keys() | self.attempted_statblocks
            if not set(selected.selected_handles) <= known:
                raise ValueError('Pending native selection differs from its actual acquisition catalogue')
            from .build_pending_app_pages import acquire_selected_app_pages

            eligible_reads = native_offers - settled - metadata
            selected_pages = tuple(handle for handle in selected.selected_handles if handle in pages)
            unread_pages = tuple(handle for handle in selected_pages if handle not in read_pages)

            def acquire_pages_first(following):
                grants = acquire_selected_app_pages(adapter, (pages[handle].document_id for handle in unread_pages),
                    following_passage_handles=following if unread_pages == selected_pages
                    and set(following) <= eligible_reads else ())
                read_pages.update(unread_pages)
                return grants

            def acquire_support(before_first_grant):
                read_selected_objects(adapter, query, selected.selected_handles, catalog=object_catalog,
                                      before_first_grant=before_first_grant)

            def acquire_sheet(handle, _following):
                if handle in self.saved_statblocks and handle not in self.attempted_statblocks:
                    self._read_saved_statblock(handle, selected)

            def acquire_rules():
                if rules is not None and RULES_HANDLE in selected.selected_handles and not rules.selected:
                    if previous is None or previous.selection_event != selected:
                        raise ValueError('Recovered Rules selection requires its original runtime and prepared proof')
                    rules.lookup_selected(previous.proof['parent_request_json'])

            if apply_acknowledged_reads(
                adapter, selected, eligible_reads,
                acquire_corpus=partial(self._select_corpus_batch, admitted_selection=selected if previous is not None or recovered_passages else None),
                acquire_support=acquire_support, acquire_pages_first=acquire_pages_first, acquire_tail=acquire_rules,
                acquire_other=acquire_sheet,
                search_before_graph=previous is not None,
            ):
                return None
        trace = getattr(adapter, "trace", None)
        with trace.measure_host_work("settled_retrieval_offer_projection") if trace is not None else nullcontext():
            offers, examined = (), ()
            if object_catalog is not None:
                state = object_read_state(adapter._broker_execution())
                attempts = dict(statement_attempts=state['statement'][2], assertion_attempts=state['assertion'][2])
                opened = {(family == 'assertion', identity) for family, (_, _, _, records) in state.items()
                          for identity in records}
                offers = object_candidates(object_catalog, **attempts)
                examined = object_candidates(object_catalog, examined=True, opened=opened, **attempts)
            source_offers, source_examined = sources.ballot_rows(view=view)
            if page_only:
                if any(row.kind != "Exact source section" for row in source_offers):
                    raise ValueError("Current Page discussion cannot offer other sources")
                candidates = list(source_offers)
            else:
                candidates = [*offers, *source_offers, *self._saved_statblock_candidates()]
            reviewed = [*examined, *source_examined]
            for read in mechanics_reads():
                entry = self.saved_statblocks.get(read.handle)
                reviewed.append(RetrievalCandidate(
                    handle=read.handle, label=entry[0] if entry else read.definition["identity"]["name"],
                    kind="Saved statblock: acquired exact mechanics in this turn",
                ))
            for handle, page in pages.items():
                (reviewed if handle in read_pages else candidates).append(RetrievalCandidate(
                    handle=handle, label=page.title, kind='Saved authored Worldbuilding page'))
            if rules is not None:
                (reviewed if rules.selected else candidates).append(rules_candidate())
            return selected, dict(candidates=candidates, dialogue=self.dialogue,
                examined_candidates=reviewed, allowed_operations=('select_candidates', 'finish_retrieval'))

    def prepare_rounds(self, *, transport=None, api_key=None, observe_round=None, opening=None):
        trace = getattr(self.adapter, "trace", None)
        measure_host = getattr(trace, "measure_host_work", nullcontext)
        preflight_view = None
        with measure_host("retrieval_run_preflight"):
            from application_state.agent_conversation.plan_contextual_targets import is_question
            fence = getattr(self.adapter, 'fence', None)
            if self.settled_build:
                from .corpus_source_navigation import _navigation_view

                with measure_host("retrieval_pending_owner_snapshot"):
                    turn = fence.turn
                with measure_host("retrieval_pending_owner_validation"):
                    preflight_view = _navigation_view(turn, fence=fence)
                del turn
                if self.adapter.native_query != preflight_view.query:
                    raise ValueError("Pending retrieval cannot substitute its prepared query")
            elif fence is not None and is_question(fence.turn.graph_context_execution):
                if self.current is not None:
                    raise ValueError('Question-only work cannot carry an active retrieval dispatch')
                self.finished = True
                return None
            if opening is not None:
                with measure_host("plan_opening_selection_apply"):
                    self.apply_opening(opening)
            if self.finished:
                return None
            from .native_retrieval_runtime import continue_after_selection, RetrievalRounds

        measure = getattr(trace, "phase_before_first_jev", nullcontext)
        measure_interval = getattr(trace, "measure_retrieval_interval", nullcontext)

        def advance(previous):
            nonlocal preflight_view
            prior = previous if previous is not None else opening
            if self.settled_build:
                with trace.measure_host_work("settled_retrieval_pass") if trace is not None else nullcontext():
                    pending_round = self._advance_settled_build(previous, source_view=preflight_view)
                preflight_view = None
                if pending_round is None:
                    self.finished = True
                    return None
                selected, arguments = pending_round
            else:
                if previous is not None:
                    with trace.measure_host_work("retrieval_selection_apply") if trace is not None else nullcontext():
                        self.apply(previous)
                if self.finished:
                    return None
                selected = prior.selection_event if prior is not None else None
            with trace.measure_host_work("retrieval_candidate_preparation") if trace is not None else nullcontext():
                with measure("native_first_jev_candidate_preparation"):
                    if not self.settled_build:
                        arguments = self.decision_arguments()
                    with measure_interval("native_retrieval_schedule"):
                        if not continue_after_selection(self.adapter, selected, arguments,
                                                        unavailable_pages=self.unavailable_pages):
                            self.finished = True
                            return None
                    self.current = PlanJevDispatch(self.adapter, **arguments)
            return self.current

        async def dispatch(current, client):
            if observe_round is not None:
                observe_round(current, finished=False)
            try:
                with trace.measure_host_work("retrieval_decision") if trace is not None else nullcontext():
                    await current.run(client=client, live_action_transport=transport is None and api_key is None)
            finally:
                with measure_interval("retrieval_round_completion"):
                    if current.call is not None:
                        self.calls.append(current.call)
                    if observe_round is not None:
                        observe_round(current, finished=True)

        decision_transport = self.hosted_jev_transport if transport is None and api_key is None else transport
        return RetrievalRounds(advance, dispatch, adapter=self.adapter, transport=decision_transport,
                               api_key=api_key, calls=self.calls)

    async def run(self, *, transport=None, api_key=None, observe_round=None, opening=None):
        from .pi_world_loop import run_loop

        rounds = self.prepare_rounds(transport=transport, api_key=api_key, observe_round=observe_round, opening=opening)
        if rounds is None or rounds.current is None:
            return self.measured_proof()

        async def proof():
            # No proof can be issued until the last provider session closes.
            await rounds.close()
            return self.measured_proof()

        try:
            return await run_loop(dialogue=self.dialogue, question=self.adapter.request.message,
                                  rounds=rounds, write=proof, trace=getattr(self.adapter, "trace", None))
        finally:
            await rounds.close()

    def measured_proof(self):
        measure_interval = getattr(getattr(self.adapter, "trace", None), "measure_retrieval_interval", nullcontext)
        with measure_interval("retrieval_proof_preparation"):
            return self.proof()

    def proof(self):
        if not self.finished or self.adapter.failure is not None:
            raise ValueError("Plan writer cannot use unfinished acquisition")
        if self.settled_build:
            return {}  # Build work is reconstructed from the captured APP records.
        a = self.adapter
        if type(a.fence.turn.graph_context_receipt) is t.SurfaceNativeContextReceiptV1:
            from .plan_source_turn import native_writer_work_proof

            return native_writer_work_proof(a, self.dialogue)
        names = {}
        for event in a._broker_execution().events:
            if not isinstance(event, t.SOURCE_PASSAGE_EVENTS) or event.event_id not in a.source_payloads:
                continue
            payload = json.loads(a.source_payloads[event.event_id])
            rows = payload.get("reads", [payload])
            titles = {row["anchorId"]: row.get("sourceName") for row in rows}
            for receipt in event.receipts:
                title = titles.get(receipt.anchor_id)
                if receipt.returned_chars and isinstance(title, str) and title.strip(): names[receipt.source_read_id] = title
        # Only strip known parent-added runtime fields. The canonical remainder
        # must still match the owning durable Graph operation digest at admission.
        packets = {identity: json.dumps({key: value for key, value in json.loads(raw).items()
            if key not in _RUNTIME_GRAPH_FIELDS}, ensure_ascii=False, separators=(",", ":"))
            for identity, raw in a.operation_payloads.items()}
        sessions = (a.work.session_evidence or {}).get("sessions", [])
        proof={"graph_packets": packets, "source_names": names, "plan_markdown": a.work.plan_markdown,
                "session_evidence": sessions, "dialogue": self.dialogue}
        if isinstance(a.fence.turn.graph_context_execution.policy,t.PlanAuthoringPolicyV1):
            capture = a.request.plan_authoring_capture
            if isinstance(a.fence.turn.graph_context_execution.policy,t.PlanPlacementAuthoringPolicyV1):
                from application_state.agent_conversation.plan_authoring import parse_opening_capture
                from application_state.agent_conversation.plan_placement import decode_plan_placement_catalog
                choices=[event for event in a.fence.turn.graph_context_execution.events
                    if isinstance(event,t.PlanRequestedWorkSelectedV2)]
                if len(choices)!=1:
                    raise ValueError('Plan writer requires its retained placement decision')
                choice=choices[0]
                proof['original_authoring_capture']=choice.original_capture
                proof['placement_catalog']=choice.placement_catalog
                capture=parse_opening_capture(choice.original_capture) if choice.original_capture is not None else None
                if choice.requested_work=='write_current_page':
                    if capture is None or choice.placement_catalog is None or choice.placement_selector is None:
                        raise ValueError('Plan writing has no resolved offered target')
                    capture=decode_plan_placement_catalog(choice.placement_catalog).resolve(capture,choice.placement_selector)
            proof['authoring_capture']=(capture.model_dump(mode='json',by_alias=True) if capture is not None else None)
        return proof
