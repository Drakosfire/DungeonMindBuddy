"""Plan parent orchestration: semantic decisions, unique reads, one writer."""
from contextlib import ExitStack, nullcontext
import asyncio
import logging
from time import monotonic

from application_state.agent_conversation.rules_authority_policy import rules_capability
from .agent_runtime import AgentRuntimeDescriptor
from .governed_conversation import GovernedConversationRuntime
from .agent_turn_trace import host_work_observer
from .plan_jev_dispatch import PlanJevDispatch, request_budget
from .plan_jev_driver import PlanJevDriver
from .plan_jev_rules_runtime import PlanRulesRuntime
from .plan_jev_writer import PlanJevWriter


def _require_guest_discussion_selection(adapter, selected):
    """Temporarily keep effect-bearing Plan choices out of guest turns."""
    from apps.live_control_server.services.hosted_native_graph_access import HostedGuestGraphPrincipal
    from .agent_turn_service import AgentTurnServiceError

    if isinstance(getattr(adapter, "native_principal", None), HostedGuestGraphPrincipal) and selected not in {"discuss", "clarify"}:
        raise AgentTurnServiceError(
            "This guest conversation currently supports discussion only.",
            code="guest_turn_capability_unavailable", status_code=403,
        )


def _destination_unavailable():
    from .agent_turn_service import AgentTurnServiceError

    return AgentTurnServiceError(
        "This request needs another page or object. The request is retained; choose that destination before generating.",
        code="plan_authoring_destination_unavailable", status_code=409,
    )


class PlanJevHarness(GovernedConversationRuntime):
    idle_jev = None
    delivery_failure_suffix = "jev_delivery_failure"
    descriptor = AgentRuntimeDescriptor('buddy-plan-pi','generationengine','pi-plan-one-writer','graph')

    def configured_budget(self, request):
        if request.surface.surface_id != 'plan' or request.plan_context_policy is None:
            raise ValueError('Plan Jev requires a governed Plan question')
        return request_budget()

    def _run_decision(self, dispatch, **options):
        def decide(transport):
            return dispatch.run(transport=transport, api_key=self.decision_api_key, **options)

        if self.idle_jev is not None and self.decision_transport is None and self.decision_api_key is None:
            return self.idle_jev.run(decide)
        return asyncio.run(decide(self.decision_transport))

    def _observe_author_scope(self, dispatch, calls):
        try:
            from .conversation_opening import Opening
            opening = Opening(dispatch.adapter, calls) if getattr(dispatch.parent.intent_opening, "capabilities", ()) else None
            self._run_decision(dispatch, opening=opening)
        finally:
            if dispatch.call is not None:
                calls.append(dispatch.call)
        return dispatch.selection_event

    @staticmethod
    def _retained_intent(adapter):
        from application_state.agent_conversation.native_plan_opening import NativePlanAuthorScopeObservedV1
        from application_state.agent_conversation.native_retrieval import NativePlanAuthorScopeAuthorizedV1
        from .agent_turn_service import AgentTurnServiceError

        events = adapter.fence.turn.graph_context_execution.events
        authorizations = [
            event for event in events
            if type(event) is NativePlanAuthorScopeAuthorizedV1 and event.intent_opening
        ]
        if authorizations:
            observations = [
                event for event in events
                if type(event) is NativePlanAuthorScopeObservedV1
                and event.controller_attempt_id == authorizations[0].provider_attempt_id
            ]
            if len(authorizations) != 1 or len(observations) != 1:
                raise AgentTurnServiceError(
                    'The earlier Plan intent has no settled result and cannot be repeated.',
                    code='plan_intent_outcome_uncertain', status_code=409, provider_dispatched=False,
                )
            return observations[0]

    def _interpret_opening_intent(self, adapter, dialogue, calls, *, dispatch=None):
        intent = self._retained_intent(adapter)
        if intent is None:
            dispatch = dispatch or PlanJevDispatch.author_scope(adapter, dialogue=dialogue, intent_opening=True)
            intent = self._observe_author_scope(dispatch, calls)
        from .conversation_opening import selected
        if selected(intent):
            return intent
        if intent.scope_observation.requested_work == "different_destination":
            raise _destination_unavailable()
        return intent

    def _interpret_author_scope(self, adapter, dialogue, calls, *, contextual=True, intent=None):
        from application_state.agent_conversation.native_plan_opening import (
            author_scope_review_required, can_skip_author_scope_recheck,
        )

        intent = intent or self._interpret_opening_intent(adapter, dialogue, calls)
        if not contextual or intent.scope_observation.requested_work in {"discuss", "clarify"}:
            return intent
        first_dispatch = PlanJevDispatch.author_scope(adapter, dialogue=dialogue)
        first = self._observe_author_scope(first_dispatch, calls)
        if can_skip_author_scope_recheck(
            first_dispatch.parent, first.scope_observation, adapter.request.plan_authoring_capture
        ):
            return first
        second = self._observe_author_scope(
            PlanJevDispatch.author_scope(adapter, dialogue=dialogue, prior_scope=first), calls
        )
        if author_scope_review_required(adapter.request.message, first.scope_observation, second.scope_observation):
            return self._observe_author_scope(
                PlanJevDispatch.author_scope(adapter, dialogue=dialogue, review_scope=(first, second)), calls
            )
        return second

    def execute(self, adapter, *, dialogue=(), retained_navigation=()):
        with ExitStack() as stack:
            return self._execute(adapter, dialogue, retained_navigation, stack)

    def _execute(self, adapter, dialogue, retained_navigation, stack):
        from application_state.errors import ApplicationStateConflictError, ApplicationStateValidationError
        from .agent_turn_service import AgentTurnServiceError
        self.calls = []
        author_scope_calls = []
        page_title = next((line[2:].strip() for line in adapter.work.plan_markdown.splitlines() if line.startswith('# ') and line[2:].strip()), 'Current Plan')
        semantic = document = None
        rules = PlanRulesRuntime(adapter, rules_capability(graph=True))
        driver = writer = None
        primary_error = False
        trace = getattr(adapter, "trace", None)
        observer = host_work_observer.get()
        detailed = trace is not None and observer is not None

        async def write(proof):
            nonlocal writer
            if driver is not None and detailed:
                completed_at = monotonic()
                observer(trace.trace_id, "plan_retrieval_complete", completed_at, completed_at, False)
            if driver is None:
                from .plan_source_turn import native_writer_work_proof
                proof = native_writer_work_proof(adapter, dialogue)
            writer = PlanJevWriter(adapter, proof, rules)
            return await writer.deliver(transport=self.writer_transport, api_key=self.writer_api_key)

        def run(opening=None):
            from .pi_world_loop import run_conversation
            return asyncio.run(run_conversation(
                driver, adapter=adapter, dialogue=dialogue, write=write, opening=opening, document=document,
                transport=self.decision_transport, api_key=self.decision_api_key,
            ))

        try:
            from application_state.agent_conversation.native_writer import recoverable_writer_handoff

            if adapter.turn is not None and recoverable_writer_handoff(adapter.turn):
                # Pi can still need a passage comparison before the writer packet is known.
                adapter._claim_initial(None, resume_writer_handoff=True)
                rules.restore_committed_lookup()
                return run()
            from application_state.agent_conversation import types as t
            from application_state.agent_conversation.native_context import NativeProviderInputV1
            # Continue an existing SDK-admitted turn with its exact first wire.
            # The dispatch/claim owner verifies that wire and the retained basis;
            # never replace its receipt with a current request-first admission.
            receipt = adapter.turn.graph_context_receipt if adapter.turn is not None else None
            retained_sdk = (isinstance(receipt, (t.PlanSourceContextReceiptV1, t.SurfaceNativeContextReceiptV1))
                and type(receipt.assembled_input) in (t.PlanSourceProviderInputV1, NativeProviderInputV1))
            if retained_sdk:
                semantic = PlanJevDispatch.requested_work(adapter, page_title=page_title, dialogue=dialogue)
            else:
                if type(adapter.request.plan_context_policy) is not t.PlanContextPolicyV2:
                    raise ValueError('Current Plan orchestration requires the governed native request protocol')
                adapter.claim_native_plan_request(dialogue=dialogue)
                from .conversation_opening import registered_actions, selected, dispatch as dispatch_capability
                from .pi_world_loop import document_invocation
                from application_state.agent_conversation.surface_action_catalog import opening_choice

                def invoke(event, **options):
                    return dispatch_capability(adapter, event, dialogue, author_scope_calls,
                                               self.decision_transport, **options)

                prepare_graph = getattr(adapter, 'prepare_deferred_plan_query', None)
                intent = None
                from application_state.agent_conversation.native_context import NativePlanRequestAdmissionV1
                admission = getattr(adapter.fence.turn.graph_context_receipt, "assembled_input", None)
                if isinstance(admission, NativePlanRequestAdmissionV1):
                    intent = self._retained_intent(adapter)
                    if intent is None:
                        initial = PlanJevDispatch.author_scope(adapter, dialogue=dialogue, intent_opening=True)
                        request = initial.parent.intent_opening.prepare()
                        menu = next(q.options for q in request.questions if q.name == "requested_work")
                        actions = registered_actions(adapter, menu)
                    else:
                        # Restore exactly the admitted choice. Dispatch still rechecks
                        # current permission and can settle a withdrawn owner as declined.
                        menu = (opening_choice(intent),)
                        actions = [a for a in registered_actions(adapter, menu) if a["work"] is not None]
                    document = stack.enter_context(document_invocation(
                        dialogue=dialogue, question=adapter.request.message, menu=menu,
                        actions=actions, basis=admission.manifest_sha256, trace=trace))
                    if intent is None:
                        intent = self._interpret_opening_intent(adapter, dialogue, author_scope_calls, dispatch=initial)
                    elif intent.scope_observation.requested_work == "different_destination":
                        raise _destination_unavailable()
                    work = opening_choice(intent)
                    owner = selected(intent, work=work)
                    result = document.select(work, intent, owner=owner, invoke=invoke)
                    if owner:
                        return result
                if prepare_graph is not None:
                    from .plan_graph_need_dispatch import PlanGraphNeedDispatch
                    from .native_retrieval_runtime import prepare_plan_scope, prepare_retrieval_start
                    if prepare_retrieval_start(adapter) is not None:
                        adapter.turn = adapter.fence.turn
                        return run()

                    def decide_graph_need():
                        dispatch = PlanGraphNeedDispatch(adapter, dialogue=dialogue)
                        try:
                            return asyncio.run(dispatch.run(
                                transport=self.decision_transport, api_key=self.decision_api_key,
                            ))
                        finally:
                            if dispatch.call is not None:
                                author_scope_calls.append(dispatch.call)

                    clarification = prepare_plan_scope(adapter, intent, prepare_graph=prepare_graph,
                                                       decide_graph_need=decide_graph_need)
                    if clarification is not None:
                        return document.settle("question", clarification)
                from application_state.agent_conversation.native_execution import NativePlanActionV3
                action = adapter.fence.turn.graph_context_execution.policy.action
                if type(action) is NativePlanActionV3:
                    page_title = action.document_title or ''
                from .native_authored_references import acquire

                adapter.fence.begin_plan_opening()
                contextual = type(action) is NativePlanActionV3
                first = self._interpret_author_scope(adapter, dialogue, author_scope_calls, contextual=contextual, intent=intent)
                author_scope = first if contextual else None
                acquire(adapter)
                driver = PlanJevDriver(adapter, dialogue=dialogue, rules=rules, retained_navigation=retained_navigation)
                driver.native_sources.discover_initial()
                with trace.phase("plan_opening_candidate_preparation") if trace is not None else nullcontext():
                    semantic = PlanJevDispatch.requested_work(adapter, page_title=page_title,
                        author_scope=author_scope, **driver.decision_arguments())
                    from application_state.agent_conversation.native_plan_opening import NativePlanOpeningInputV1, can_finish_source_free_edit
                    if type(semantic.parent) is NativePlanOpeningInputV1:
                        source_free = can_finish_source_free_edit(
                            semantic.parent, adapter.fence.turn.graph_context_execution.events)
                        semantic.parent = semantic.parent.model_copy(update={
                            'work_choice_guidance_version': 'v2' if source_free else 'v1',
                            'finish_source_free_edit': source_free or None,
                        })
            if document is not None:
                selected = document.resolve_document_target(semantic, self._run_decision)
            else:
                selected, _ = self._run_decision(semantic)
            _require_guest_discussion_selection(adapter, selected)
            if selected == 'different_destination':
                raise _destination_unavailable()
            if selected == 'write_current_page':
                capture = adapter.request.plan_authoring_capture
                selector = semantic.selection_event.placement_selector
                catalog = adapter.request.plan_placement_catalog
                if capture is not None and catalog is not None and selector is not None:
                    capture = catalog.resolve(capture, selector)
                else:
                    capture = None
                if capture is None:
                    raise AgentTurnServiceError('The requested Plan writing has no captured page location. The request is retained; select a location on the Plan and try again.',
                        code='plan_authoring_target_unavailable', status_code=409)
                try:
                    action, _ = adapter.service.reserve_plan_authoring_action(capture=capture,
                        turn_id=adapter.fence.turn.turn_id, expected_revision=adapter.fence.turn.revision)
                except (ApplicationStateConflictError, ApplicationStateValidationError) as exc:
                    raise AgentTurnServiceError('The Plan or conversation changed before writing could start. The request is retained; review the current page location before trying again.',
                        code='plan_authoring_target_changed', status_code=409) from exc
                rules.authoring = (action, capture)
            opening = semantic if not retained_sdk and semantic.selection_event.operation is not None else None
            if opening is None:
                if retained_sdk and type(adapter.fence.turn.graph_context_receipt) is t.SurfaceNativeContextReceiptV1:
                    from .native_authored_references import acquire
                    acquire(adapter)
                driver = PlanJevDriver(adapter, dialogue=dialogue, rules=rules, retained_navigation=retained_navigation)
                from .corpus_source_navigation import NativeBodyNavigation
                if isinstance(driver.native_sources, NativeBodyNavigation):
                    driver.native_sources.discover_initial()
            return run(opening)
        except BaseException as exc:
            primary_error = True
            if writer is not None and writer.target_changed:
                raise AgentTurnServiceError('The Plan or conversation changed during preparation, before writing was sent. The request is retained; review the current page location before trying again.',
                    code='plan_authoring_target_changed', status_code=409) from exc
            raise
        finally:
            self.calls = author_scope_calls + ([semantic.call] if semantic is not None and semantic.call is not None else []) + (driver.calls if driver is not None else []) + list(getattr(adapter, "revision_calls", ())) + (writer.calls if writer is not None else [])
            self.output_limit_exceeded = writer.output_limit_exceeded if writer is not None else False
            if adapter.fence is not None:
                try:
                    phase = getattr(trace, "phase", nullcontext) if primary_error else nullcontext
                    with phase("guarded_claim_shutdown"):
                        adapter.stop()
                except Exception:
                    if not primary_error:
                        raise
                    logging.getLogger(__name__).exception(
                        "Plan claim cleanup failed; preserving the original execution failure")


def default_plan_jev_runtime():
    """Ordinary governed Plan factory; the parent owns dispatch authorization."""
    return PlanJevHarness()
