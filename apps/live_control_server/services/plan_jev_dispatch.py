"""Plan-owned actual Jev dispatch. Host bindings never enter model state."""
from hashlib import sha256
from contextlib import ExitStack, nullcontext
from contextvars import ContextVar
from copy import deepcopy
import json
import httpx2
from generationengine import GenerationEngineError
from time import perf_counter
from uuid import UUID, uuid4


from application_state.agent_conversation import types as t
from application_state.agent_conversation.jev_retrieval_contract import (
    MODEL, PROVIDER, NativeBuildBatchDecisionInputV1, RetrievalDecisionInput,
    PlanSourceRetrievalDecisionInputV1, decode_selection,
    prepare_decision, validate_prepared_decision, validate_wire_body,
)
from application_state.agent_conversation.plan_jev_decision import scope_digest
from application_state.agent_conversation.plan_authoring import (
    PlanRequestedWorkInputV1, decode_requested_work_decision, prepare_requested_work_decision,
    validate_prepared_requested_work, validate_requested_work_wire,
)

from application_state.agent_conversation.plan_placement import PlanRequestedWorkInputV2, PlanRequestedWorkInputV7, PlanRequestedWorkInputV8, work_choice


def request_budget():
    from .agent_turn_service import _policy_request_budget
    budget = _policy_request_budget()
    return budget | {"provider": PROVIDER, "model": MODEL, "apiMode": "decision",
        "providerRoles": {
            "controller": {"provider": PROVIDER, "model": MODEL, "api_mode": "decision"},
            "writer": {"provider": "openai", "model": budget["model"], "api_mode": "responses"},
        }}


class _ObservedJevResponseStream(httpx2.AsyncByteStream):
    """Observe consumption by the existing SDK reader without buffering its bytes."""

    def __init__(self, stream, observe):
        self.stream = stream
        self.observe = observe

    async def __aiter__(self):
        try:
            async for chunk in self.stream:
                yield chunk
        except BaseException:
            self.observe("response_body_interrupted")
            raise
        self.observe("response_body")

    async def aclose(self):
        await self.stream.aclose()


def observe_jev_sdk_result(trace, attempt_id):
    if trace is not None and attempt_id is not None:
        try:
            trace.observe_jev_transport(attempt_id, "sdk_result")
        except Exception:
            # A timing failure does not reject an already received decision.
            pass


class _ObservedJevTransport(httpx2.AsyncBaseTransport):
    """Observe the admitted attempt without attaching its ID to the HTTP request."""

    def __init__(self, transport, trace, on_dispatch):
        self.transport = transport
        self.trace = trace
        self.on_dispatch = on_dispatch
        self.admitted_attempt = ContextVar("admitted_jev_attempt", default=None)

    def observe(self, attempt_id, milestone):
        if self.trace is not None and attempt_id is not None:
            try:
                self.trace.observe_jev_transport(attempt_id, milestone)
            except Exception:
                # Diagnostics cannot change dispatch, response delivery or recovery.
                pass

    async def record(self, event, record):
        acknowledged = await record(event)
        if event.outcome == "sending" and acknowledged is True:
            self.admitted_attempt.set(event.request.attempt_id)
        elif event.outcome == "known_not_sent":
            self.admitted_attempt.set(None)
        elif event.outcome == "response_received" and acknowledged is True:
            self.observe(event.request.attempt_id, "response_acknowledged")
        return acknowledged

    async def handle_async_request(self, request):
        attempt_id = self.admitted_attempt.get()
        self.admitted_attempt.set(None)
        if self.on_dispatch is not None:
            self.on_dispatch()
        self.observe(attempt_id, "dispatch")
        try:
            if self.trace is not None and attempt_id is not None:
                from .agent_turn_trace import send_with_wire_timing
                response = await send_with_wire_timing(
                    self.transport, request, lambda mark: self.observe(attempt_id, mark))
            else:
                response = await self.transport.handle_async_request(request)
        except BaseException:
            self.observe(attempt_id, "transport_interrupted")
            raise
        if self.trace is not None and attempt_id is not None:
            self.observe(attempt_id, "response_headers")
            if response.is_stream_consumed:
                self.observe(attempt_id, "response_body")
            else:
                response.stream = _ObservedJevResponseStream(
                    response.stream, lambda milestone: self.observe(attempt_id, milestone))
        return response

    async def aclose(self):
        await self.transport.aclose()


def decision_client(*, authorize, record, transport=None, api_key=None, select_context=None, trace=None, on_dispatch=None, opening=None):
    with trace.phase("jev_client_setup") if trace is not None else nullcontext():
        from generationengine import GenerationClient
        from generationengine.decision_dispatch import DecisionDispatchGate
        from generationengine.providers.typesafe_decision import TypeSafeDecisionProvider

        pending = None
        if opening is not None and opening.pending():
            from .conversation_opening import PendingOpening
            pending = PendingOpening(opening, transport, authorize, record)
            authorize, record = pending.authorize_wire, pending.record_wire
        if trace is not None or on_dispatch is not None:
            transport = _ObservedJevTransport(transport or httpx2.AsyncHTTPTransport(retries=0), trace, on_dispatch)

            async def observed_record(event):
                return await transport.record(event, record)
        else:
            observed_record = record

        options = {"dispatch_gate": DecisionDispatchGate(authorize, observed_record, select_context), "transport": transport}
        if api_key is not None:
            options["api_key"] = api_key
        client = GenerationClient(decision_providers={PROVIDER: TypeSafeDecisionProvider(**options)})
        if pending is not None:
            pending.client = client
            return pending
        return client


def verify_initial_input(view, request, work, parent):
    from .agent_turn_service import _governed_graph_turn
    from application_state.agent_conversation.jev_retrieval_contract import (
        NativePlayRetrievalDecisionInputV1, NativeRetrievalDecisionInputV2,
    )
    if request.world_question:
        from application_state.agent_conversation.jev_retrieval_contract import NativePlanBatchDecisionInputV3
        valid_basis = type(parent) in (NativeRetrievalDecisionInputV2, NativePlanBatchDecisionInputV3) and work is None
    elif request.surface.surface_id == "play":
        valid_basis = (isinstance(parent, NativePlayRetrievalDecisionInputV1)
                       and work is not None and work.play_context_receipt is not None)
    else:
        valid_basis = (request.surface.surface_id == "plan" and work is not None
            and isinstance(parent, (RetrievalDecisionInput, PlanSourceRetrievalDecisionInputV1, PlanRequestedWorkInputV1))
            and work.content_basis is not None and isinstance(work.plan_markdown, str))
    if (not valid_basis or not _governed_graph_turn(request) or parent.question != request.message
            or (view.get("provider"), view.get("model"), view.get("apiMode")) != (PROVIDER, MODEL, "decision")):
        raise ValueError("Jev requires its exact governed question, work basis and provider")
    raw = view["payloadJson"].encode()
    if len(raw) != view["payloadUtf8Bytes"] or sha256(raw).hexdigest() != view["payloadSha256"]:
        raise ValueError("Plan Jev wire bytes changed before claim")
    if set(json.loads(raw).get("questions", {})) == {"domain"}:
        from application_state.agent_conversation.domain_link import domain_question
        from application_state.agent_conversation.jev_retrieval_contract import validate_choice_wire
        validate_choice_wire(domain_question(parent), raw, descriptions=True, ordered_state=True)
    else:
        (validate_requested_work_wire if isinstance(parent, PlanRequestedWorkInputV1) else validate_wire_body)(parent, raw)


def _pending_ballot_identity(turn):
    # Lease renewal changes the revision and deadline. App checks both at dispatch.
    return (turn.world_id, turn.conversation_id, turn.turn_id, turn.attempt, turn.status,
        turn.user_text, turn.submitted_intent_fingerprint_v1, turn.submitted_intent_fingerprint_v2,
        turn.provenance, turn.graph_context_receipt)


def _opening_source_version(action, editor_focus):
    from application_state.agent_conversation.native_execution import NativePlanActionV3

    if (type(action) is NativePlanActionV3 and editor_focus == 'text_selection'
            and not action.authoring_capture.saved_reply):
        return 'v6'
    if getattr(action.intent.playable_target, 'kind', None) == 'scene':
        return 'v8'
    return 'v5'


def _saved_read_fields(surface):
    return {"saved_origin": surface, **({"core_build_focus": True} if surface == "build" else {})}


class PlanJevDispatch:
    """One actual GE call, durable dispatch gate and typed-result admission.

    No retries or fallback. The parent creates the candidate catalog; neither
    returned labels nor model choices create evidence or authorize a source read.
    """
    def __init__(self, adapter, candidates, *, dialogue=(), examined_candidates=(), allowed_operations=("select_candidates", "discover_more", "finish_retrieval"), play_intent_opening=False):
        self.adapter = adapter
        turn = adapter.fence.turn if adapter.fence is not None else None
        receipt = turn.graph_context_receipt if turn is not None else None
        from application_state.agent_conversation.native_execution import uses_build_source_observation

        pending = turn is not None and uses_build_source_observation(turn.graph_context_execution)
        question = turn.user_text if pending else adapter.request.message
        fields = dict(request_id=uuid4(), parent_attempt_id=uuid4(), scope_sha256="0" * 64,
            question=question, dialogue=tuple(dialogue), candidates=tuple(candidates),
            examined_candidates=tuple(examined_candidates), allowed_operations=tuple(allowed_operations))
        authority = getattr(adapter, "native_source_authority", None)
        self._pending_prefix = None
        self.proof = None
        if (getattr(adapter, "revision_objective", None) is not None and adapter.request.world_question
                and not getattr(adapter.request, "selection_discussion", False)
                and not candidates and not examined_candidates
                and tuple(allowed_operations) == ("discover_more", "finish_retrieval")
                and (turn is None or not turn.graph_context_execution.events)):
            fields["revision_objective"] = adapter.revision_objective
        if pending:
            from application_state.agent_conversation.native_retrieval import retrieval_ballot_scope

            self._pending_prefix, self._pending_scope, pins = retrieval_ballot_scope(turn)
            self._pending_identity = deepcopy(_pending_ballot_identity(turn))
            if getattr(adapter, 'prepare_deferred_build_query', None) is not None:
                raise ValueError('Pending retrieval cannot race deferred source preparation')
            fields.update(scope_sha256=self._pending_scope,
                question=self._pending_prefix.policy.action.intent.message)
            self.parent = NativeBuildBatchDecisionInputV1(**fields, **pins)
        elif adapter.request.surface.surface_id == 'play' and not adapter.request.world_question and authority is not None:
            from application_state.agent_conversation.jev_retrieval_contract import (
                NativePlayBatchDecisionInputV1, NativePlayIntentDecisionInputV1, NativePlayRetrievalDecisionInputV1,
            )
            from application_state.agent_conversation.native_play_work import project_work
            from application_state.agent_conversation.native_context import PlayWorkContextV1
            from .plan_source_turn import play_work_proof
            from .agent_turn_service import _conversation_provenance,_turn_idempotency_key
            proof=play_work_proof(adapter.request,adapter.work,dialogue)
            frame=t.PlaySourceFrameV1.model_validate_json(json.dumps(proof['source_frame']))
            work=PlayWorkContextV1(play_basis=adapter.work.play_context_receipt,
                play_sources=frame.manifest,play_source_frame_sha256=t.canonical_sha256(frame))
            provenance=(adapter.fence.turn.provenance if adapter.fence is not None else
                _conversation_provenance(adapter.request,world_id=adapter.world_id,work=adapter.work,
                    playable_target=adapter.playable_target))
            from application_state.agent_conversation.native_retrieval import _source_pins, play_read_batch_enabled
            pins = _source_pins(authority, adapter.native_query)

            codec = NativePlayRetrievalDecisionInputV1
            if play_intent_opening:
                codec = NativePlayIntentDecisionInputV1
                from .conversation_opening import pending_offer
                fields["capabilities"] = pending_offer(adapter, candidates, examined_candidates)
                from .revision_selection import run_revision_objective
                fields["revision_objective"] = run_revision_objective(adapter)
            elif receipt is not None and play_read_batch_enabled(adapter.fence.turn.graph_context_execution):
                codec = NativePlayBatchDecisionInputV1
            self.parent=codec(**fields,**pins,play_work=project_work(
                work,provenance,_turn_idempotency_key(adapter.world_id,adapter.request.turn_id),proof))
        elif type(receipt) is t.SurfaceNativeContextReceiptV1:
            from application_state.agent_conversation.native_retrieval import source_expansion_selected, source_pins
            from application_state.agent_conversation.jev_retrieval_contract import NativeRetrievalDecisionInputV2, NativeBuildRetrievalDecisionInputV4
            codec = (NativeBuildRetrievalDecisionInputV4
                if receipt.work_context.surface_id == "build" else NativeRetrievalDecisionInputV2)
            from application_state.agent_conversation.native_retrieval import readonly_batch_enabled
            if readonly_batch_enabled(adapter.fence.turn.graph_context_execution):
                from application_state.agent_conversation.jev_retrieval_contract import NativePlanBatchDecisionInputV3
                codec = NativePlanBatchDecisionInputV3
                from application_state.agent_conversation.first_read import witness
                if first := witness(adapter.fence.turn.graph_context_execution):
                    fields["first_gap"] = first.detail
                    from application_state.agent_conversation.native_retrieval import native_follow_up
                    fields["observe_result"] = True
                    from .world_experiment import stage_settings
                    settings = stage_settings(getattr(adapter, "trace", None))
                    if settings and settings.review and settings.review.final_first_batch:
                        fields["final_first_batch"] = True
                    fields["continued_review"] = native_follow_up(adapter.fence.turn.graph_context_execution.events)
                fields['graph_relevance_version'] = 'v1'
                if source_expansion_selected(adapter.fence.turn):
                    fields['expanded_relevance_version'] = 'v1'
            self.parent = codec(**fields,**source_pins(receipt, adapter.fence.turn.graph_context_execution))
        elif adapter.request.world_question and authority is not None:
            from application_state.agent_conversation.jev_retrieval_contract import NativeRetrievalDecisionInputV2
            from application_state.agent_conversation.native_retrieval import _source_pins
            from .conversation_opening import pending_offer
            fields["capabilities"] = pending_offer(adapter, candidates, examined_candidates)
            from application_state.agent_conversation.native_context import NativePlayWorldPendingV1
            if (type(adapter.native_query) is NativePlayWorldPendingV1
                    and not candidates and not examined_candidates
                    and tuple(allowed_operations) == ("discover_more", "finish_retrieval")
                    and (turn is None or not turn.graph_context_execution.events)):
                if fields["dialogue"]:
                    fields["history_format"] = "complete_v2"
                    if "write_document" in fields["capabilities"]:
                        fields["authoring_intent"] = "request_v2" if "edit_document" in fields["capabilities"] else "request_v1"
                    elif "edit_document" in fields["capabilities"]:
                        fields["authoring_intent"] = "destination_v1"
                fields["reference_kinds"] = getattr(adapter.submitted_intent, "reference_kinds", ())
                # Only an authorized GM with the conversation draft routes can reopen drafts.
                fields["world_opening_version"] = ("v4" if callable(getattr(adapter, "authorize_saved_context", None))
                                                    else "v2")
                if (fields["world_opening_version"] == "v4" and not fields.get("revision_objective")
                        and not fields["reference_kinds"]):
                    fields["source_scope"] = "optional_v1"
                    from .world_inventory import available as inventory_available
                    if "graph_add" in fields["capabilities"]:
                        fields["graph_domain_wording"] = "v1"
                        if "write_document" in fields["capabilities"]:
                            fields["make_action_wording"] = "reply_scope_v2"
                    if inventory_available(adapter):
                        fields["inventory_menu"] = (
                            "lineup_v3" if getattr(adapter.submitted_intent, "saved_lineup", None) else "v2")
                    if fields.get("authoring_intent") == "request_v2":
                        fields["draft_action_wording"] = "v1"
                    if "edit_document" in fields["capabilities"]:
                        fields["combat_note_wording"] = "v1"
                    origin = getattr(adapter.request, "origin_work", None)
                    if "edit_document" in fields["capabilities"] and (
                            getattr(origin, "play_field", None) or
                            (fields["dialogue"] and adapter.request.surface.surface_id != "play")):
                        fields["play_field_wording"] = "v1"
                    if {"edit_document", "revise_passage"}.issubset(fields["capabilities"]):
                        if not fields["dialogue"]:
                            fields["authoring_intent"] = "initial_destination_v1"
                        fields["document_read"] = "named_v2"
                if getattr(adapter, "resolve_saved_context", None) is not None:
                    fields.update(_saved_read_fields(adapter.request.surface.surface_id))
                    if fields.get("source_scope") == "optional_v1":
                        fields["focus_scope"] = "reference_v1"
                if getattr(adapter, "draft_reader", None) is not None and not adapter.request.working_text:
                    fields["draft_origin"] = adapter.request.surface.surface_id
                    from .conversation_placement import available
                    if fields.get("saved_origin") == fields["draft_origin"] and available(adapter):
                        fields["suggestion_origin"] = fields["draft_origin"]
                        fields["result_format"] = "proposal_v1"
                if "edit_document" in fields["capabilities"]:
                    fields["edit_vote"] = "unique_40_v1"
                from .world_experiment import configure_opening
                configure_opening(getattr(adapter, "trace", None), fields)
            self.parent = NativeRetrievalDecisionInputV2(**fields, **_source_pins(authority, adapter.native_query))
        elif authority is not None:
            from application_state.agent_conversation.native_corpus import NativeCorpusAuthorityV1
            available = isinstance(authority, NativeCorpusAuthorityV1)
            from application_state.agent_conversation.plan_jev_decision import _source_pins
            pins = (_source_pins(adapter.fence.turn.graph_context_receipt)
                if adapter.fence is not None else dict(
                    source_authority_status="available" if available else "unavailable",
                    source_revision=authority.revision_id if available else None,
                    graph_revision=adapter.bootstrap.world_scope.revision_id if adapter.bootstrap is not None else None))
            self.parent = PlanSourceRetrievalDecisionInputV1(**fields,**pins)
        else:
            self.parent = RetrievalDecisionInput(**fields, revision=adapter.bootstrap.world_scope.revision_id)
        self.prepared = None
        self.authorization = None
        self.selection = None
        self.selection_event = None
        self._world_request = None
        self._read_request = None
        self.world_work = None
        self.call = None
        self.response_received = False
        self._sdk_preparation = ExitStack()
        self._prepared_capacity = None

    @classmethod
    def requested_work(cls, adapter, *, page_title, dialogue=(), candidates=(), examined_candidates=(),
            allowed_operations=('select_candidates', 'finish_retrieval'), author_scope=None):
        """Prepare the one actual opening producer selected by its admission codec."""
        dispatch = cls(adapter, (), dialogue=dialogue)
        capture = adapter.request.plan_authoring_capture
        references = adapter.request.authored_references
        operation = adapter.request.plan_requested_operation
        parent_type = PlanRequestedWorkInputV8 if isinstance(adapter.request.plan_context_policy,t.PlanContextPolicyV2) else PlanRequestedWorkInputV7
        from application_state.agent_conversation.native_context import NativePlanRequestAdmissionV1
        from application_state.agent_conversation.native_plan_opening import (
            NativePlanAuthorScopeObservedV1, NativePlanOpeningInputV2, NativePlanOpeningInputV3,
            bind_opening_author_scope, opening_input_type,
        )
        from application_state.agent_conversation.native_retrieval import source_pins
        opening = adapter.fence is not None and type(adapter.fence.turn.graph_context_receipt.assembled_input) is NativePlanRequestAdmissionV1
        if opening:
            parent_type = opening_input_type(adapter.fence.turn.graph_context_execution.policy.action)
            if parent_type in (NativePlanOpeningInputV2, NativePlanOpeningInputV3):
                page_title = adapter.fence.turn.graph_context_execution.policy.action.document_title or ''
        navigation = dict(candidates=tuple(candidates), examined_candidates=tuple(examined_candidates),
            allowed_operations=tuple(allowed_operations), **source_pins(adapter.fence.turn.graph_context_receipt)) if opening else {}
        if opening:
            if any(type(event) is NativePlanAuthorScopeObservedV1
                   and event.scope_observation.source_use in {"source_needed", "saved_page_only"}
                   for event in adapter.fence.turn.graph_context_execution.events):
                navigation["source_requirement_guidance_version"] = "v1"
        if parent_type is NativePlanOpeningInputV2:
            navigation['evidence_relevance_version'] = 'v1'
            navigation['opening_graph_relevance_version'] = 'v1'
            navigation['implicit_caret_version'] = 'v1'
            from application_state.agent_conversation.native_context import NativePlanSourcePendingV1

            if type(adapter.fence.turn.graph_context_receipt.source_authority) is NativePlanSourcePendingV1:
                navigation["captured_selection_version"] = (
                    "v2" if getattr(capture, "saved_reply", None) else "v1"
                )
                from application_state.agent_conversation.plan_scene import can_promote
                if author_scope is not None and can_promote(capture):
                    navigation["selection_format_version"] = "v1"
        elif parent_type is NativePlanOpeningInputV3:
            navigation['column_scope_version'] = 'v1'
            navigation['implicit_caret_version'] = 'v1'
        if author_scope is not None:
            if parent_type not in (NativePlanOpeningInputV2, NativePlanOpeningInputV3) or type(author_scope) is not NativePlanAuthorScopeObservedV1:
                raise ValueError('Bound opening requires its actual contextual author scope observation')
            navigation['author_scope_binding'] = bind_opening_author_scope(
                adapter.fence.turn.graph_context_execution,
                author_scope.event_id, author_scope.scope_observation)
        dispatch.parent = parent_type(
            plan_requested_operation=operation, authored_references=references,
            request_id=uuid4(), parent_attempt_id=uuid4(),
            scope_sha256='0' * 64, question=adapter.request.message, page_title=page_title,
            dialogue=tuple(row.model_dump() if hasattr(row, 'model_dump') else row for row in dialogue),
            target_capture_sha256=capture.sha256 if capture is not None else None,
            target_available=capture is not None, placement_catalog=adapter.request.plan_placement_catalog, original_capture=capture,
            **navigation)
        return dispatch

    @property
    def session_opening(self):
        from application_state.agent_conversation.jev_retrieval_contract import NativePlayIntentDecisionInputV1
        return type(self.parent) is NativePlayIntentDecisionInputV1

    @property
    def session_basis(self):
        # The provider ID and scope are assigned during authorization. Everything
        # else, including the immutable session projection, must already be fixed.
        if not self.session_opening:
            return None
        # Pi started with Domain's decision ID. Action has a separate call ID
        # while the original session and its content must still match.
        parent = self.parent
        if self.domain_evidence:
            parent = parent.model_copy(update={"request_id": self.domain_step.decision_request_id})
        payload = parent.model_dump_json(by_alias=True, exclude={"parent_attempt_id", "scope_sha256", "domain_menu"})
        return sha256(payload.encode()).hexdigest()

    def world_menu(self):
        """Give Pi the exact labels of the opening we will authorize and send."""
        session = self.session_opening
        if self._world_request is not None or not (session or getattr(self.parent, "world_opening_version", None)
                                                   or getattr(self.parent, "opening_menu", None)):
            raise ValueError("World opening requires a fresh ballot")
        self._world_request = prepare_decision(self.parent, controller_accounting=self._native_accounting())
        from application_state.agent_conversation.surface_action_catalog import (
            DRAFT_ONLY, DRAFT_WITH_SOURCE, SAVED_ONLY, SAVED_WITH_SOURCE, SUGGESTIONS_WITH_SOURCE, WORLD_SUGGESTIONS,
        )
        menu = next(q.options for q in self._world_request.questions if q.name == "requested_work")
        if getattr(self.parent, "inventory_menu", None):
            menu = (*menu, "find", "list")
            if self.parent.offers_lineup:
                menu = (*menu, "read_saved_lineup")
        reads = tuple(k for k in menu if k in ("read_source", SAVED_ONLY, SAVED_WITH_SOURCE, DRAFT_ONLY, DRAFT_WITH_SOURCE))
        proposals = [dict(name=k, source=k in SUGGESTIONS_WITH_SOURCE) for k in menu if k in WORLD_SUGGESTIONS]
        from application_state.agent_conversation.surface_action_catalog import (
            ACCENT_PREVIEWS, EDITABLE_CHAT,
        )
        session_responses = ("clarify_request", "play_edit", "different_destination") if session else ()
        responses = tuple(k for k in menu if k in ACCENT_PREVIEWS or k in (EDITABLE_CHAT, "find", "list", "read_saved_lineup") or k in session_responses)
        from .conversation_opening import registered_actions
        actions = registered_actions(self.adapter, menu)
        return menu, reads, proposals, actions, responses

    domain_step = None
    domain_evidence = None

    async def deliver_inventory(self, event, dialogue, calls):
        """Execute only the local read retained on this opening."""
        from .pi_world_loop import PiUnavailable
        from .world_inventory import complete, lookup

        if (event is not self.selection_event or getattr(event, "inventory", None) != "local_v1"
                or not getattr(self.parent, "inventory_menu", None)
                or self.world_work not in ("find", "list", "read_saved_lineup") or event.world_action != self.world_work):
            raise PiUnavailable("Missing local inventory selection")
        if self.world_work == "read_saved_lineup":
            if not self.parent.offers_lineup:
                raise PiUnavailable("Missing saved lineup offer")
            return complete(self.adapter, None)
        if event.inventory_query is not None:
            from .world_inventory import typed_lookup
            result = await typed_lookup(self.adapter, self.world_work, event.inventory_query)
        else:
            result = await lookup(self.adapter, dialogue, self.world_work, calls)
        return complete(self.adapter, result)

    def domain_ballot(self):
        """Fork the compiled opening before either provider attempt starts."""
        from copy import copy
        from application_state.agent_conversation.domain_link import domain_question

        if self.prepared is not None or self.domain_step is not None or self._world_request is None:
            raise ValueError("Domain requires an unconsumed opening")
        ballot = copy(self)
        ballot._sdk_preparation = ExitStack()
        policy = "segmented_v1" if self.session_opening else "change_v3"
        if not self.session_opening and "write_document" in self.parent.capabilities:
            policy = "document_v4"
            if self.parent.suggestion_origin == "build" and "edit_document" in self.parent.capabilities:
                policy = "caret_v6"
        ballot.parent = self.parent.model_copy(update={"domain_menu": policy})
        ballot.domain_step = "domain_v1"
        ballot._world_request = domain_question(ballot.parent, self._world_request)
        return ballot

    def follow_domain(self, ballot):
        from application_state.agent_conversation.domain_link import prepare_action_v1

        link = ballot.domain_vote
        self.parent = ballot.parent.model_copy(update={"request_id": uuid4(), "parent_attempt_id": uuid4()})
        self._world_request = prepare_action_v1(self.parent, link)
        self.domain_step = link
        self.domain_evidence = ballot.domain_evidence
        return link.pi_vote()

    def world_observation(self):
        """Expose the exact model-safe ballot, never its authority or private handles."""
        if (self._read_request is not None or self._world_request is not None
                or getattr(self.parent, "world_opening_version", None)):
            raise ValueError("World read requires a fresh retrieval ballot")
        self._read_request = prepare_decision(self.parent, controller_accounting=self._native_accounting())
        return self._read_request.state

    def _native_accounting(self):
        if self.adapter.fence is None:
            return None
        from application_state.agent_conversation.native_retrieval import controller_accounting
        return controller_accounting(self.adapter.fence.turn.graph_context_execution)

    @classmethod
    def author_scope(cls, adapter, *, dialogue=(), prior_scope=None, review_scope=(), intent_opening=False):
        from application_state.agent_conversation.native_context import NativePlanRequestAdmissionV1, NativePlanSourcePendingV1
        from application_state.agent_conversation.native_execution import NativePlanActionV2, NativePlanActionV3
        from application_state.agent_conversation.native_plan_opening import (
            NativePlanAuthorScopeObservedV1, NativePlanAuthorScopeParentV1,
            NativePlanOpeningInputV2, NativePlanOpeningInputV3, NativePlanOpeningScopeBindingV1, opening_input_type,
            author_editor_focus, plan_intent_input, require_retained_author_scope,
        )

        turn = adapter.fence.turn
        admission = turn.graph_context_receipt.assembled_input
        if (type(admission) is not NativePlanRequestAdmissionV1
                or type(turn.graph_context_execution.policy.action) not in (
                    (NativePlanActionV2, NativePlanActionV3) if intent_opening else (NativePlanActionV3,)
                )):
            raise ValueError('Author scope requires an admitted contextual Plan turn')
        if prior_scope is not None and review_scope:
            raise ValueError('Author scope recheck and review require separate stages')
        for event in (prior_scope,) if prior_scope is not None else review_scope:
            if type(event) is not NativePlanAuthorScopeObservedV1:
                raise ValueError('Author scope follow-up requires the actual prior observation')
            require_retained_author_scope(turn.graph_context_execution,
                event.event_id, event.scope_observation)
        review = tuple(NativePlanOpeningScopeBindingV1(
            observation_event_id=event.event_id, observation=event.scope_observation) for event in review_scope)
        dispatch = cls(adapter, (), dialogue=dialogue)
        action = turn.graph_context_execution.policy.action
        editor_focus = author_editor_focus(action)
        source_version = None
        if type(turn.graph_context_receipt.source_authority) is NativePlanSourcePendingV1:
            source_version = _opening_source_version(action, editor_focus)
        objective = getattr(adapter, "revision_objective", None)
        if not (intent_opening and objective and adapter.request.plan_requested_operation is None
                and not getattr(adapter.request.authored_references, "references", ())
                and callable(getattr(adapter, "revision_access", None))
                and type(turn.graph_context_receipt.source_authority) is NativePlanSourcePendingV1):
            objective = None
        from .conversation_opening import available
        capabilities = available(adapter) if intent_opening and source_version else ()
        dispatch.parent = NativePlanAuthorScopeParentV1(
            question=turn.user_text, dialogue=tuple(dialogue), quote_context=prior_scope is not None,
            assess_page_edit=not review,
            selection_reference_version='v1',
            editor_focus=editor_focus,
            caret_guidance_version='v2' if editor_focus == 'caret' else None,
            implicit_caret_version=('v1' if opening_input_type(turn.graph_context_execution.policy.action)
                in (NativePlanOpeningInputV2, NativePlanOpeningInputV3) else None),
            requested_operation=adapter.request.plan_requested_operation if not review else None,
            max_span_attempts=2048, request_id=uuid4(), parent_attempt_id=uuid4(),
            scope_sha256=scope_digest(turn), request_manifest_sha256=admission.manifest_sha256,
            prior_scope_event_id=prior_scope.event_id if prior_scope is not None else None,
            scope_review=review or None,
            revision_objective=objective,
            intent_opening=plan_intent_input(turn.graph_context_execution.policy.action, dialogue,
                source_use_version=source_version, capabilities=capabilities,
                core_page_search=True if source_version else None) if intent_opening else None)
        return dispatch

    def _host_phase(self):
        from application_state.agent_conversation.jev_retrieval_contract import NativeBuildRetrievalDecisionInputV3
        return "navigate" if isinstance(self.parent, NativeBuildRetrievalDecisionInputV3) else None

    async def select_context(self, prepared):
        measure = getattr(getattr(self.adapter, "trace", None), "measure_host_work", nullcontext)
        with measure("controller_context_mode_selection"):
            from generationengine.decision_dispatch import DecisionContextMode
            from .build_jev_dispatch import PreparedDecisionCapacity

            self._prepared_capacity = None
            descriptor = self._native_accounting()
            if descriptor is None:
                return DecisionContextMode.DEFAULT
            accounting = self.adapter._build_jev_accounting
            if accounting.descriptor != descriptor:
                raise ValueError("Native Build decision counter differs from its actual policy")
            self._prepared_capacity = PreparedDecisionCapacity.measure(prepared, accounting, host_phase=self._host_phase())
            return self._prepared_capacity.request.context_mode

    def claim_opening(self, prepared):
        self._claim_view(self._wire_view(prepared))

    @staticmethod
    def _wire_view(prepared):
        from .flash_transport import Prepared
        from application_state.agent_conversation.hybrid_action import IDENTITY
        provider, model, mode = IDENTITY if isinstance(prepared, Prepared) else (PROVIDER, MODEL, "decision")
        return {"provider": provider, "model": model, "apiMode": mode,
                "payloadJson": prepared.body.decode(), "payloadSha256": prepared.body_sha256,
                "payloadUtf8Bytes": prepared.body_size}

    def _claim_view(self, view):
        self.adapter._active_plan_jev_request = self.parent
        try:
            self.adapter._ensure_claimed(view)
        finally:
            self.adapter._active_plan_jev_request = None

    def authorize(self, prepared):
        # This callback follows SDK preparation of the actual wire request.
        self._sdk_preparation.close()
        measured, self._prepared_capacity = getattr(self, "_prepared_capacity", None), None
        trace = getattr(self.adapter, "trace", None)
        measure = trace.measure_host_work if trace is not None else lambda _: nullcontext()
        with measure("controller_authorization"), ExitStack() as preparation:
            preparation.enter_context(measure("controller_pre_app_authorization"))
            from .agent_turn_service import AgentTurnServiceError, _json_node_count, _require_fresh_execution_append
            from application_state.agent_conversation.native_plan_opening import NativePlanAuthorScopeParentV1

            author_scope = type(self.parent) is NativePlanAuthorScopeParentV1
            semantic = author_scope or isinstance(self.parent, PlanRequestedWorkInputV1)
            with measure("controller_wire_validation"):
                if self.domain_step is not None:
                    from application_state.agent_conversation.jev_retrieval_contract import (
                        validate_prepared_identity, validate_choice_wire,
                    )
                    from .flash_transport import Prepared
                    from application_state.agent_conversation.hybrid_action import eligible, body
                    if isinstance(prepared, Prepared):
                        if not eligible(self.parent,self.domain_step) or prepared.body != body(self._world_request):
                            raise ValueError("Unbound Flash wire")
                    else:
                        validate_prepared_identity(prepared)
                        validate_choice_wire(self._world_request, prepared.body, descriptions=True, ordered_state=True)
                elif semantic:
                    validate_prepared_requested_work(self.parent,prepared)
                else:
                    validate_prepared_decision(self.parent,prepared,controller_accounting=self._native_accounting())
            a = self.adapter
            if getattr(a.request, "world_question", False) and not semantic:
                from application_state.agent_conversation.world_statblock_selection import PREFIX as SHEET_PREFIX
                if any(row.handle.startswith(SHEET_PREFIX)
                       for row in (*self.parent.candidates, *self.parent.examined_candidates)):
                    check = getattr(a, "authorize_saved_context", None)
                    if not callable(check) or check(a.fence.turn.world_id) is not None:
                        raise PermissionError("World sheet access changed before selection")
            pending = self._pending_prefix is not None
            if (a.failure is not None or self.prepared is not None
                    or getattr(a, "_build_native_acquisition_services", None) is not None
                    or getattr(a, "_plan_graph_read_services", None) is not None):
                return False
            native_build = self._native_accounting() is not None
            view = self._wire_view(prepared)
            if native_build:
                from .build_jev_dispatch import prepared_view
                if a._build_jev_accounting.descriptor != self._native_accounting():
                    raise ValueError("Native Build decision counter differs from its actual policy")
                from .build_jev_accounting import DecisionCapacityError
                try:
                    with measure("controller_envelope_accounting"):
                        view = prepared_view(prepared, json.loads(prepared.body)["state"],
                            accounting=a._build_jev_accounting, host_phase=self._host_phase(), measured=measured)
                except DecisionCapacityError as exc:
                    if not pending:
                        raise
                    a.failure = AgentTurnServiceError(str(exc), code="provider_envelope_over_budget",
                        status_code=413, provider_dispatched=False)
                    return False
            elif self.domain_evidence:
                if a.fence is None:
                    raise ValueError("Action lost the Domain claim")
            elif not author_scope:
                try:
                    self._claim_view(view)
                except AgentTurnServiceError as exc:
                    a.failure = exc
                    raise
            from application_state.agent_conversation.jev_retrieval_contract import NativePlayIntentDecisionInputV1

            play_opening = type(self.parent) is NativePlayIntentDecisionInputV1
            if not pending and a.request.surface.surface_id == "play" and not a.request.world_question and not play_opening and not any(
                isinstance(e, t.ProviderAttemptAuthorizedEventV1)
                for e in a.fence.turn.graph_context_execution.events
            ):
                from .native_authored_references import acquire
                acquire(a)
            turn = a.fence.turn
            execution = turn.graph_context_execution
            native = not semantic and type(turn.graph_context_receipt) in (t.SurfaceNativeContextReceiptV1, t.BuildPendingContextReceiptV1)
            if pending:
                if execution != self._pending_prefix or _pending_ballot_identity(turn) != self._pending_identity:
                    return False
                dispatch_scope = self._pending_scope
            elif native:
                from application_state.agent_conversation.native_retrieval import scope_digest as selected_scope

                dispatch_scope = selected_scope(turn)
            else:
                dispatch_scope = scope_digest(turn)
            self.parent = self.parent.model_copy(update={"parent_attempt_id": UUID(prepared.attempt_id),
                "scope_sha256": dispatch_scope})
            raw = view["payloadJson"]
            if native_build:
                estimate = view["requestInputTokens"]
            else:
                with measure("controller_input_size_estimate"):
                    estimate = len(raw.encode()) + 64 * (1 + _json_node_count(json.loads(raw)))
            if not native_build and a.budget["contextLimitTokens"] is not None and estimate + a.budget["outputReserveTokens"] > a.budget["contextLimitTokens"]:
                raise ValueError("Plan Jev actual request exceeds the existing provider context allowance")
            from application_state.agent_conversation.native_retrieval import NativeRetrievalAuthorizedV1, NativePlanOpeningAuthorizedV1
            from application_state.agent_conversation.native_retrieval import NativePlanAuthorScopeAuthorizedV1
            from application_state.agent_conversation.native_plan_opening import NATIVE_PLAN_OPENING_INPUT_TYPES
            opening = type(self.parent) in NATIVE_PLAN_OPENING_INPUT_TYPES
            auth_type = NativePlanOpeningAuthorizedV1 if opening else t.PlanRequestedWorkAuthorizedV2 if isinstance(self.parent, PlanRequestedWorkInputV2) else t.PlanRequestedWorkAuthorizedV1 if semantic else NativeRetrievalAuthorizedV1 if native else t.PlanJevProviderAuthorizedV1
            build_context = dict(context_mode=view["contextMode"],context_phase=view["contextPhase"],
                max_question_input_tokens=view["maxQuestionInputTokens"],dispatch_identity_sha256=view["dispatchIdentitySha256"]) if native_build else None
            auth_kind = 'native_plan_opening_authorized_v1' if opening else 'plan_requested_work_authorized_v2' if isinstance(self.parent, PlanRequestedWorkInputV2) else 'plan_requested_work_authorized_v1' if semantic else 'native_retrieval_authorized_v1' if native else 'plan_jev_provider_authorized_v1'
            if author_scope:
                auth_type, auth_kind = NativePlanAuthorScopeAuthorizedV1, 'native_plan_author_scope_authorized_v1'
            scope_binding = getattr(self.parent, 'author_scope_binding', None)
            opening_fields = {'author_scope_event_id': scope_binding.observation_event_id} if scope_binding else {}
            if self.domain_step is not None:
                opening_fields["domain_step"] = self.domain_step
            if play_opening:
                opening_fields["play_intent_opening"] = True
            if author_scope and self.parent.intent_opening is not None:
                opening_fields["intent_opening"] = True
            if author_scope and self.parent.prior_scope_event_id is not None:
                opening_fields['prior_scope_event_id'] = self.parent.prior_scope_event_id
            if author_scope and self.parent.scope_review is not None:
                opening_fields['scope_review_event_ids'] = tuple(row.observation_event_id for row in self.parent.scope_review)
            auth = auth_type(kind=auth_kind, event_id=uuid4(),
                sequence=len(execution.events), provider_attempt_id=UUID(prepared.attempt_id),
                decision_request_id=self.parent.request_id, parent_request_sha256=self.parent.digest,
                envelope_sha256=prepared.body_sha256,
                serializer_version="canonical-json-utf8-v1" if view["provider"]=="openrouter" else "typesafe-sdk-json-v1",
                provider=view["provider"], model=view["model"], api_mode=view["apiMode"], tool_schema_sha256=sha256(b"[]").hexdigest(),
                input_accounting_kind="estimated_token_count" if native_build else "conservative_upper_bound",
                input_estimator=execution.policy.controller_continuation_accounting.policy if native_build else a.budget["estimator"],
                input_tokens=estimate, output_token_reserve=0 if native_build else a.budget["outputReserveTokens"],
                included_assertion_ids=[], included_relationship_ids=[], included_evidence_ref_ids=[],
                included_graph_event_ids=[], included_source_read_event_ids=[],
                **({"build_context":build_context} if native else {}), **opening_fields)
            self.proof = {"parent_request_json": self.parent.model_dump_json(by_alias=True), "request_json": raw}
            preparation.close()
            from .agent_context_trace_collector import ContextTraceCollector
            combined = (not pending and author_scope and auth.intent_opening is True
                        and auth.sequence == 0 and type(a.context_capture) is ContextTraceCollector
                        and not a.context_capture.trace.observations)
            if pending:
                a.turn = _require_fresh_execution_append(a.fence.append(
                    "authorize_pending_native_retrieval", "authorization", auth,
                    prepared_input_proof=self.proof, authorize_current_access=a.pending_build_access))
                a._prepared_build_decision = prepared
            elif combined:
                a.turn = _require_fresh_execution_append(
                    a.context_capture.authorize_plan_intent(view, auth, self.proof))
            else:
                a.turn = _require_fresh_execution_append(a.fence.append(
                    "authorize_plan_jev_provider", "authorization", auth, producer_proof=self.proof | (self.domain_evidence or {})))
            a.last_provider_attempt_id = auth.provider_attempt_id
            if not combined:
                a._capture_prepared_prompt(view, auth)
            if pending:
                from .build_jev_driver import capture_draft_context

                capture_draft_context(a)
            self.prepared, self.authorization = prepared, auth
            from .world_observation import provider
            provider("domain" if self.domain_step == "domain_v1" else
                     "opening" if self._world_request is not None else "ballot", self, prepared)
            return True

    def record(self, event):
        trace = getattr(self.adapter, "trace", None)
        with trace.measure_host_work('controller_lifecycle_acknowledgement') if trace is not None else nullcontext():
            if self.prepared is None or event.request != self.prepared:
                return False
            transition = {"sending": "sdk_entered", "known_not_sent": "known_not_sent",
                "response_received": "response_received", "outcome_unknown": "outcome_unknown"}.get(event.outcome)
            from application_state.agent_conversation.native_retrieval import (
                NativePlanAuthorScopeAuthorizedV1, NativePlanOpeningAuthorizedV1,
            )
            entry_binding = ({'opening_authorization': self.authorization}
                if transition == 'sdk_entered' and type(self.authorization) in (
                    NativePlanOpeningAuthorizedV1, NativePlanAuthorScopeAuthorizedV1) else {})
            if self._pending_prefix is not None:
                acknowledged = self.adapter.record_prepared_build_decision(event)
            else:
                acknowledged = transition is not None and self.adapter.record_lifecycle({
                    "transition": transition, "statusCode": event.http_status,
                    "runtimeApiRequestId": f"generationengine:{self.prepared.attempt_id}"}, **entry_binding)
            if acknowledged and transition == "response_received":
                self.response_received = True
            if acknowledged and transition == "sdk_entered":
                if self._pending_prefix is not None and self.adapter.context_capture is not None:
                    self.adapter.context_capture.bind_provider_request(
                        f"generationengine:{self.prepared.attempt_id}", self.authorization.provider_attempt_id)
                self.call = {"provider": self.authorization.provider, "requested_model": self.authorization.model,
                    "runtime_api_request_id": f"generationengine:{self.prepared.attempt_id}",
                    "status": "error", "usage": {"status": "unavailable"}}
            return acknowledged

    def acknowledge(self, result):
        trace = getattr(self.adapter, "trace", None)
        measure = getattr(trace, "measure_host_work", nullcontext)
        measure_interval = getattr(trace, "measure_retrieval_interval", nullcontext)
        measure_storage = getattr(trace, "measure_app_storage", nullcontext)
        with measure("controller_selection_acknowledgement"), ExitStack() as preparation:
            from .agent_turn_service import _require_fresh_execution_append
            if self.prepared is None or self.authorization is None or self.selection is not None:
                raise ValueError("Plan decision has no unique actual authorized producer")
            a = self.adapter
            pending = self._pending_prefix is not None
            with measure("controller_response_serialization"):
                if pending:
                    from .build_jev_driver import canonical

                    raw = canonical(result.model_dump(mode="json"))
                else:
                    raw = result.model_dump_json()
            with measure_storage("controller_response_capture"):
                from application_state.agent_conversation.native_retrieval import NativeRetrievalAuthorizedV1, NativeRetrievalSelectedV1, NativeRetrievalSelectedV2

                native = type(self.authorization) is NativeRetrievalAuthorizedV1
                if pending:
                    a.context_capture.controller_decision_response(
                        raw, producing_provider_attempt_id=self.authorization.provider_attempt_id)
                if not (pending and native):
                    capture_name = "unvalidated-native-retrieval-result" if native else "unvalidated-plan-jev-result"
                    a.context_capture.observe({"kind": "context_snapshot", "stage": "after", "materials": [{
                        "item_id": f"{capture_name}:{self.authorization.provider_attempt_id}",
                        "state": "model_context", "role": "assistant", "text": raw}]})
            from application_state.agent_conversation.native_retrieval import NativePlanAuthorScopeAuthorizedV1
            if self.domain_step == "domain_v1":
                from application_state.agent_conversation.domain_link import bind_domain_v1

                self.domain_vote = bind_domain_v1(self.parent, self.prepared.body, raw)
                self.domain_evidence = dict(domain_request_json=self.prepared.body.decode(), domain_response_json=raw)
                return self.domain_vote
            from application_state.agent_conversation.domain_menu import check_segment
            check_segment(self.parent, self.domain_step, result)
            if type(self.authorization) is NativePlanAuthorScopeAuthorizedV1:
                return self._acknowledge_author_scope(result, raw)
            preparation.enter_context(measure("controller_selection_preparation"))
            semantic = isinstance(self.parent, PlanRequestedWorkInputV1)
            from application_state.agent_conversation.native_plan_opening import (
                NATIVE_PLAN_OPENING_INPUT_TYPES, NativePlanOpeningInputV2, NativePlanOpeningInputV3,
                composed_opening_fields, decode_opening_decision,
            )
            opening = type(self.parent) in NATIVE_PLAN_OPENING_INPUT_TYPES
            contextual = type(self.parent) is NativePlanOpeningInputV2
            composed = type(self.parent) is NativePlanOpeningInputV3
            if opening:
                selected, first_batch = decode_opening_decision(self.parent, result)
            else:
                selected = (decode_requested_work_decision if semantic else decode_selection)(self.parent, result)
            execution = a.fence.plan_execution_checkpoint()
            placement = isinstance(self.parent, PlanRequestedWorkInputV2)
            if composed:
                resolved = composed_opening_fields(self.parent, result) | {
                    'author_scope_binding': self.parent.author_scope_binding,
                    'author_operation': self.parent.plan_requested_operation,
                    'scope_document_title': self.parent.page_title,
                }
            elif placement:
                resolved = work_choice(self.parent, selected, **({'contextual_answers':
                    {k: v.selected for k, v in result.answers.items()}} if contextual else {}))
            else:
                resolved = {}
            selected_fields = (resolved | {
                'original_capture_sha256': self.parent.target_capture_sha256,
                'original_capture': self.parent.original_capture.model_dump(mode='json',by_alias=True) if self.parent.original_capture is not None else None,
                'placement_catalog': self.parent.placement_catalog.model_dump(mode='json',by_alias=True) if self.parent.placement_catalog is not None else None,
                'placement_catalog_sha256': self.parent.placement_catalog.sha256 if self.parent.placement_catalog is not None else None,
            }) if placement else {'requested_work': selected, 'target_capture_sha256': self.parent.target_capture_sha256} if semantic else {'operation': selected.operation, 'selected_handles': list(selected.selected_handles)}
            from application_state.agent_conversation.native_execution import (
                NativePlanRequestedWorkSelectedV3, NativePlanOpeningSelectedV1,
                NativePlanOpeningSelectedV2, NativePlanOpeningSelectedV3,
            )
            from application_state.agent_conversation.jev_retrieval_contract import NativePlanBatchDecisionInputV3
            from application_state.agent_conversation.jev_retrieval_contract import NativePlayIntentDecisionInputV1
            from application_state.agent_conversation.jev_retrieval_contract import NativePlayBatchDecisionInputV1
            planned = type(self.parent) in (NativePlanBatchDecisionInputV3, NativePlayBatchDecisionInputV1, NativeBuildBatchDecisionInputV1)
            if planned:
                selected_fields['post_read_plan'] = selected.post_read_plan
                if getattr(self.parent, "observe_result", None) and self.parent.world_review:
                    selected_fields["native_follow_up"] = self.parent.world_review
            if opening:
                selected_fields.update(operation=first_batch.operation if first_batch is not None else None,
                    selected_handles=list(first_batch.selected_handles) if first_batch is not None else [],
                    post_read_plan=first_batch.post_read_plan if first_batch is not None else None)
            if (not pending and (opening or not semantic)) or (pending and native and not semantic):
                from application_state.agent_conversation.jev_retrieval_contract import retrieval_exclusions_for_replay
                selected_fields["exclusion_replay"] = retrieval_exclusions_for_replay(
                    self.parent, result, requested_work=selected_fields.get("requested_work") if opening else None,
                )
            current_work = isinstance(self.parent, PlanRequestedWorkInputV8)
            if composed:
                event_type, kind = NativePlanOpeningSelectedV3, 'native_plan_opening_selected_v3'
            elif contextual:
                event_type, kind = NativePlanOpeningSelectedV2, 'native_plan_opening_selected_v2'
            elif opening:
                event_type, kind = NativePlanOpeningSelectedV1, 'native_plan_opening_selected_v1'
            elif current_work:
                event_type, kind = NativePlanRequestedWorkSelectedV3, 'plan_requested_work_selected_v3'
            elif placement:
                event_type, kind = t.PlanRequestedWorkSelectedV2, 'plan_requested_work_selected_v2'
            elif semantic:
                event_type, kind = t.PlanRequestedWorkSelectedV1, 'plan_requested_work_selected_v1'
            elif planned:
                event_type, kind = NativeRetrievalSelectedV2, 'native_retrieval_selected_v2'
            elif native:
                from application_state.agent_conversation.native_retrieval import revision_response
                selected_fields["revision_response"] = revision_response(self.parent, result)
                from application_state.agent_conversation.surface_action_catalog import graph_guidance, preview_capability
                if work := result.answers.get("requested_work"):
                    selected_fields["preview_capability"] = preview_capability(work.selected, selected_fields["revision_response"])
                    selected_fields["graph_guidance"] = graph_guidance(work.selected, selected_fields["revision_response"])
                if type(self.parent) is NativePlayIntentDecisionInputV1:
                    from application_state.agent_conversation.native_play_opening import decode_play_opening
                    from application_state.agent_conversation.native_retrieval import NativePlayIntentSelectedV1
                    selected_fields["requested_work"] = decode_play_opening(
                        result, self.parent.revision_objective, capabilities=self.parent.capabilities)
                    event_type, kind = NativePlayIntentSelectedV1, 'native_play_intent_selected_v1'
                else:
                    from application_state.agent_conversation.jev_retrieval_contract import (
                        optional_research, selected_core_focus, selected_draft_origin, selected_saved_origin,
                        selected_world_action, selected_world_read,
                    )
                    selected_fields["selected_read"] = selected_world_read(self.parent, result)
                    selected_fields["optional_research"] = optional_research(self.parent, result)
                    selected_fields["core_focus"] = selected_core_focus(self.parent, result)
                    selected_fields["saved_origin"] = selected_saved_origin(self.parent, result)
                    selected_fields["draft_origin"] = selected_draft_origin(self.parent, result)
                    selected_fields["world_action"] = selected_world_action(self.parent, result)
                    from application_state.agent_conversation.hybrid_action import FlashResult
                    if isinstance(result, FlashResult):
                        selected_fields["inventory_query"] = result.choice.query
                        selected_fields["evidence_target"] = result.choice.target
                    if selected_fields["world_action"] in ("find", "list", "read_saved_lineup"):
                        selected_fields["inventory"] = "local_v1"
                    event_type, kind = NativeRetrievalSelectedV1, 'native_retrieval_selected_v1'
            else:
                event_type, kind = t.PlanJevRetrievalSelectionV1, 'plan_jev_retrieval_selected_v1'
            from application_state.agent_conversation.native_retrieval import eligible_offer_sha256, native_selection_types

            if event_type in native_selection_types():
                selected_fields['eligible_offer_sha256'] = eligible_offer_sha256(
                    self.parent.candidates, self.parent.allowed_operations)
            event = event_type(kind=kind, event_id=uuid4(),
                sequence=execution.sequence, context_receipt_sha256=execution.context_receipt_sha256,
                execution_policy_sha256=execution.execution_policy_sha256,
                controller_attempt_id=self.authorization.provider_attempt_id, decision_request_id=self.parent.request_id,
                controller_envelope_sha256=self.prepared.body_sha256, parent_request_sha256=self.parent.digest,
                controller_response_sha256=sha256(raw.encode()).hexdigest(),
                **selected_fields,
                actual_input_tokens=result.observation.input_tokens,
                actual_output_tokens=result.observation.output_tokens)
            self.proof = self.proof | {"response_json": raw}
            preparation.close()
            if pending:
                a.turn = _require_fresh_execution_append(a.fence.append(
                    'record_pending_native_selection', 'selection', event, producer_proof=self.proof,
                    authorize_current_access=a.pending_build_access))
            else:
                a.turn = _require_fresh_execution_append(a.fence.append(
                    'record_plan_requested_work_selection' if semantic else 'record_plan_jev_retrieval_selection',
                    'selection', event, producer_proof=self.proof, **_revision_access(a, event)))
            with measure_interval("controller_selection_post_append"):
                if not semantic and getattr(event, "exclusion_replay", None) is not None:
                    from .build_construction_stream import observe_retrieval_exclusions

                    observe_retrieval_exclusions(event.exclusion_replay)
                fallback = result.answers.get("operation")
                if (not semantic and selected.operation == "finish_retrieval"
                        and fallback is not None and fallback.selected == "finish_with_gaps"):
                    a.context_capture.observe({"kind": "failure", "phase": "graph_retrieval",
                                               "code": "controller_finished_with_gaps"})
                self.selection_event = event
                if self._world_request is not None:
                    # Retain the raw vote in the receipt. For work with no read, use
                    # the admitted action (a split effect vote stays in discussion).
                    from application_state.agent_conversation.surface_action_catalog import (
                        DOCUMENT_PREVIEW, GRAPH_LOOKUP, SUGGESTIONS_WITH_SOURCE, opening_choice,
                    )
                    if event.operation != "finish_retrieval" or event.draft_origin or event.saved_origin:
                        self.world_work = result.answers["requested_work"].selected
                        # Source lookup can survive a split vote on proposing an edit.
                        # Only the retained action authorizes placement.
                        if (event.core_focus == "page" or self.world_work in (GRAPH_LOOKUP, DOCUMENT_PREVIEW)
                                or (self.world_work in SUGGESTIONS_WITH_SOURCE and not event.world_action)):
                            self.world_work = "read_source"
                    else:
                        # A preview without a registered proposal stays in chat.
                        self.world_work = opening_choice(event) or "discuss"
                    _record_action_resolution(event, result, self.world_work, edit_vote=getattr(self.parent, "edit_vote", None))
                self.selection = selected_fields["requested_work"] if placement else selected
                return self.selection

    def _acknowledge_author_scope(self, result, raw):
        from .agent_turn_service import _require_fresh_execution_append
        from application_state.agent_conversation.native_plan_opening import (
            NativePlanAuthorScopeObservedV1, decode_author_scope_decision,
        )

        adapter = self.adapter
        measure = getattr(getattr(adapter, "trace", None), "measure_host_work", nullcontext)
        with measure("controller_selection_preparation"):
            execution = adapter.fence.plan_execution_checkpoint()
            from application_state.agent_conversation.native_retrieval import revision_response
            observation = decode_author_scope_decision(self.parent, result)
            event = NativePlanAuthorScopeObservedV1(event_id=uuid4(), sequence=execution.sequence,
                decision_request_id=self.parent.request_id, controller_attempt_id=self.authorization.provider_attempt_id,
                context_receipt_sha256=execution.context_receipt_sha256,
                execution_policy_sha256=execution.execution_policy_sha256,
                parent_request_sha256=self.parent.digest, controller_envelope_sha256=self.prepared.body_sha256,
                controller_response_sha256=sha256(raw.encode()).hexdigest(), scope_observation=observation,
                revision_response=revision_response(self.parent, result),
                actual_input_tokens=result.observation.input_tokens, actual_output_tokens=result.observation.output_tokens)
            proof = {'parent_request_json': self.parent.model_dump_json(by_alias=True),
                'request_json': self.prepared.body.decode(), 'response_json': raw}
        adapter.turn = _require_fresh_execution_append(adapter.fence.append(
            'record_plan_author_scope_observation', 'observation', event,
            producer_proof=proof, **_revision_access(adapter, event)))
        self.selection_event, self.selection = event, observation
        return observation

    def _record_build_usage(self, observation, started, status):
        if self.call is None:
            return
        raw = (observation.model_dump(mode="json") if observation is not None
               else {"provider": self.call["provider"], "resolved_model": self.call["requested_model"]})
        known = all(type(raw.get(key)) is int for key in ("input_tokens", "output_tokens"))
        usage = {**raw, "status": "reported" if known else "unavailable"}
        if known and usage.get("total_tokens") is None:
            usage["total_tokens"] = raw["input_tokens"] + raw["output_tokens"]
        elapsed = (perf_counter() - started) * 1000
        self.call.update(status=status, response_model=raw.get("response_model") or raw.get("resolved_model"),
            duration_ms=elapsed, api_duration=elapsed / 1000, usage=usage, inference_observation=raw)

    async def run(self, *, transport=None, api_key=None, client=None, opening=None, live_action_transport=False):
        trace = getattr(self.adapter, "trace", None)
        measure = getattr(trace, "measure_host_work", nullcontext)
        measure_interval = getattr(trace, "measure_retrieval_interval", nullcontext)
        with trace.measure_host_work('controller_round') if trace is not None else nullcontext():
            async def authorize(prepared): return self.authorize(prepared)
            async def record(event): return self.record(event)
            owns_client = client is None
            if owns_client:
                client = decision_client(authorize=authorize, record=record, transport=transport,
                    api_key=api_key, select_context=self.select_context, trace=trace, opening=opening)
            started = perf_counter()
            try:
                with trace.measure_host_work("plan_jev_request_preparation") if trace is not None else nullcontext():
                    from application_state.agent_conversation.native_plan_opening import (
                        NativePlanAuthorScopeParentV1, prepare_author_scope_decision,
                    )
                    if self._world_request is not None:
                        request = self._world_request
                    elif self._read_request is not None:
                        request = self._read_request
                    elif type(self.parent) is NativePlanAuthorScopeParentV1:
                        request = prepare_author_scope_decision(self.parent)
                    else:
                        request = (prepare_requested_work_decision(self.parent)
                            if isinstance(self.parent, PlanRequestedWorkInputV1)
                            else prepare_decision(self.parent, controller_accounting=self._native_accounting()))
                with self._sdk_preparation as preparation:
                    preparation.enter_context(measure("controller_sdk_preparation"))
                    import os
                    from application_state.agent_conversation.hybrid_action import eligible
                    if os.environ.get("DMB_REMEMBER_FLASH") == "1" and eligible(self.parent,self.domain_step):
                        from .flash_transport import decide
                        result = await decide(self, request, live_transport=live_action_transport)
                    else:
                        result = await client.decide(request)
                    from .conversation_opening import selected
                    if selected(result):
                        self.selection_event = result
                        return result, None
                    if trace is not None and self.prepared is not None:
                        observe_jev_sdk_result(trace, self.prepared.attempt_id)
                observation = result.observation
                if self._pending_prefix is not None:
                    self._record_build_usage(observation, started, "ok")
                elif self.call is not None:
                    counts = {"input_tokens": observation.input_tokens, "output_tokens": observation.output_tokens}
                    usage = {"status": "reported" if any(value is not None for value in counts.values()) else "unavailable", **counts}
                    if all(value is not None for value in counts.values()): usage["total_tokens"] = sum(counts.values())
                    self.call.update(status="ok", response_model=observation.response_model, usage=usage)
                try:
                    return self.acknowledge(result), result
                except Exception:
                    if self._pending_prefix is not None and self.adapter.context_capture is not None:
                        self.adapter.context_capture.observe({"kind": "failure", "phase": "delivery",
                            "code": "build_controller_decision_rejected"})
                    raise
            except GenerationEngineError as exc:
                # A trusted host rejection retains its public code; an SDK failure
                # cannot invent one from exception text or response bodies.
                from .agent_turn_service import AgentTurnServiceError
                rejection = self.adapter.failure
                if self._pending_prefix is not None:
                    self._record_build_usage(exc.observation, started, "error")
                    if not isinstance(rejection, AgentTurnServiceError) or rejection.code != "provider_envelope_over_budget":
                        raise
                if self.adapter.context_capture is not None:
                    self.adapter.context_capture.observe({"kind": "failure",
                        "phase": "context_build" if isinstance(rejection, AgentTurnServiceError) else "provider",
                        "code": rejection.code if isinstance(rejection, AgentTurnServiceError)
                            else "plan_jev_" + exc.failure.code.value.lower()})
                if isinstance(rejection, AgentTurnServiceError):
                    raise rejection from exc
                raise
            finally:
                try:
                    from .world_observation import selection
                    selection(self)
                    if self.call is not None:
                        self.call.setdefault("duration_ms", (perf_counter() - started) * 1000)
                        with measure_interval("controller_usage_capture"):
                            self.adapter.context_capture.provider_usage([self.call])
                finally:
                    if owns_client:
                        with measure_interval("controller_owned_client_close"):
                            await client.aclose()


def _record_action_resolution(event, result, effective, *, edit_vote=None):
    """Explain a narrowed fresh Action vote, after the selection was recorded."""
    from application_state.agent_conversation.surface_action_catalog import WORLD_SUGGESTIONS, below_action_threshold
    from .provider_transcript import application_step

    work = result.answers["requested_work"]
    if event.world_action is not None:
        return
    if event.revision_response is not None and event.revision_response.relation != "new_topic":
        return
    suggestion = work.selected in WORLD_SUGGESTIONS
    if below_action_threshold(work.selected, work.probabilities, edit_vote=edit_vote):
        subject = "The proposed edit" if suggestion else f"The selected action ({work.selected})"
        share = (work.probabilities or {}).get(work.selected)
        reason = (f"{subject} did not receive more than half the Action vote."
                  if share is not None and 0 <= share <= 0.5
                  else f"A majority could not be verified for {work.selected}.")
        if work.selected == "edit_document" and edit_vote == "unique_40_v1":
            reason = "Editing requires a unique leading Action vote of at least 40%."
    elif not suggestion:
        return
    elif intent := result.answers.get("requested_result"):
        if intent.selected != "use_action":
            reason = "The result vote selected a chat reply."
        elif not intent.probabilities or "use_action" not in intent.probabilities:
            reason = "A majority could not be verified for using an action."
        elif intent.probabilities["use_action"] <= 0.5:
            reason = "Using an action did not receive more than half the result vote."
        else:
            return
    else:
        return
    if not suggestion:
        if effective == "discuss":
            application_step(event.controller_attempt_id, "Action resolution", f"{reason} Continue in chat.")
        return
    routes = {"read_source": "Source lookup remains selected. No editor suggestion.",
              "discuss": "Continue in chat without an editor suggestion."}
    if effective in routes:
        application_step(event.controller_attempt_id, "Action resolution", f"{reason} {routes[effective]}")


def _revision_access(adapter, event):
    from application_state.agent_conversation.revision_objective import requires_destination
    from .native_statement_clause_reads import revision_readers

    if not requires_destination(getattr(event, "revision_response", None)):
        return {}
    return dict(revision_readers=revision_readers(adapter.native_principal),
                revision_access=getattr(adapter, "revision_access", None))
