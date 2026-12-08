"""Plan parent orchestration: semantic decisions, unique reads, one writer."""
from contextlib import nullcontext
import asyncio
import json
import logging
import re
from time import monotonic

from application_state.agent_conversation.rules_authority_policy import rules_capability
from .agent_runtime import AgentRuntimeDescriptor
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


class PlanJevHarness:
    descriptor = AgentRuntimeDescriptor('buddy-plan-jev','generationengine','plan-jev-one-writer','graph')

    def __init__(self, *, decision_transport=None, writer_transport=None, decision_api_key=None, writer_api_key=None):
        self.decision_transport, self.writer_transport = decision_transport, writer_transport
        self.decision_api_key, self.writer_api_key = decision_api_key, writer_api_key
        self.calls = []
        self.output_limit_exceeded = False

    def configured_budget(self, request):
        if request.surface.surface_id != 'plan' or request.plan_context_policy is None:
            raise ValueError('Plan Jev requires a governed Plan question')
        return request_budget()

    def run_with_provider_authorization(self, *args, **kwargs):
        raise ValueError('Plan Jev requires its trusted parent orchestration')

    def _observe_author_scope(self, dispatch, calls):
        try:
            asyncio.run(dispatch.run(transport=self.decision_transport, api_key=self.decision_api_key))
        finally:
            if dispatch.call is not None:
                calls.append(dispatch.call)
        return dispatch.selection_event

    def _interpret_opening_intent(self, adapter, dialogue, calls):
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
            intent = observations[0]
        else:
            dispatch = PlanJevDispatch.author_scope(adapter, dialogue=dialogue, intent_opening=True)
            intent = self._observe_author_scope(dispatch, calls)
        if intent.scope_observation.requested_work == "different_destination":
            raise _destination_unavailable()
        return intent

    def _interpret_author_scope(self, adapter, dialogue, calls, *, contextual=True):
        from application_state.agent_conversation.native_plan_opening import (
            author_scope_review_required, can_skip_author_scope_recheck,
        )

        intent = self._interpret_opening_intent(adapter, dialogue, calls)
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
        from application_state.errors import ApplicationStateConflictError, ApplicationStateValidationError
        from .agent_turn_service import AgentTurnServiceError
        self.calls = []
        author_scope_calls = []
        page_title = next((line[2:].strip() for line in adapter.work.plan_markdown.splitlines() if line.startswith('# ') and line[2:].strip()), 'Current Plan')
        semantic = graph_need = None
        rules = PlanRulesRuntime(adapter, rules_capability(graph=True))
        driver = writer = None
        primary_error = False
        trace = getattr(adapter, "trace", None)
        observer = host_work_observer.get()
        detailed = trace is not None and observer is not None
        measure = trace.measure_host_work if detailed else lambda _: nullcontext()
        try:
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
                prepare_graph = getattr(adapter, 'prepare_deferred_plan_query', None)
                if prepare_graph is not None:
                    from .plan_graph_need_dispatch import PlanGraphNeedDispatch, settle_graph_need
                    from application_state.agent_conversation.native_plan_graph_need import NativePlanGraphNeedObservedV1
                    from application_state.agent_conversation.native_plan_opening import anchored_discussion
                    from application_state.agent_conversation.native_retrieval import NativePlanGraphNeedAuthorizedV1
                    intent = self._interpret_opening_intent(adapter, dialogue, author_scope_calls)
                    if anchored_discussion(adapter.fence.turn.graph_context_execution) is not None:
                        proof = dict(plan_markdown=adapter.work.plan_markdown,
                            session_evidence=(adapter.work.session_evidence or {}).get('sessions', []),
                            dialogue=list(dialogue))
                        writer = PlanJevWriter(adapter, proof, rules)
                        return asyncio.run(writer.deliver(transport=self.writer_transport, api_key=self.writer_api_key))
                    saved_page_only = (intent.scope_observation.requested_work != "clarify"
                                       and intent.scope_observation.source_use == "saved_page_only")
                    events = adapter.fence.turn.graph_context_execution.events
                    observed_events = [event for event in events if type(event) is NativePlanGraphNeedObservedV1]
                    if observed_events:
                        observed = observed_events[0]
                    elif any(type(event) is NativePlanGraphNeedAuthorizedV1 for event in events):
                        raise AgentTurnServiceError('The earlier Graph decision has an uncertain outcome and cannot be repeated.',
                            code='plan_graph_need_outcome_uncertain', status_code=409, provider_dispatched=False)
                    else:
                        observed = None
                        if (intent.scope_observation.requested_work != 'clarify'
                                and intent.scope_observation.source_use not in {'conversation_only', 'uncertain', 'saved_page_only'}):
                            graph_need = PlanGraphNeedDispatch(adapter, dialogue=dialogue)
                            try:
                                observed = asyncio.run(graph_need.run(
                                    transport=self.decision_transport, api_key=self.decision_api_key
                                ))
                            finally:
                                if graph_need.call is not None:
                                    author_scope_calls.append(graph_need.call)
                    if observed is None:
                        adapter.native_query_context = adapter.native_query = None
                    else:
                        from application_state.agent_conversation.native_context import NativePlanSourcePendingV1

                        if observed.choice == 'uncertain':
                            adapter.turn = adapter.fence.finish_shared_opening()
                        prepare_corpus = (type(adapter.native_source_authority) is NativePlanSourcePendingV1
                                          and intent.scope_observation.source_use == "source_needed")
                        clarification = settle_graph_need(adapter, observed, prepare_graph=prepare_graph,
                            prepare_corpus=prepare_corpus)
                        if clarification is not None:
                            return clarification
                    if saved_page_only or (observed is not None and (observed.choice == "require_graph"
                            or intent.scope_observation.source_use == "source_needed")):
                        from uuid import uuid4
                        from .agent_turn_service import _require_fresh_execution_append
                        from .build_related_pages import discover
                        from application_state.agent_conversation.build_related_pages import PagePointer, PlanPageCatalogObservedV1
                        from application_state.agent_conversation.native_plan_graph_need import (
                            NativePlanGraphQueryClosedV1, NativePlanGraphQuerySettledV1,
                        )

                        execution = adapter.fence.turn.graph_context_execution
                        if (execution.policy.action.related_page_catalog is None
                                and not any(type(event) is PlanPageCatalogObservedV1 for event in execution.events)):
                            source_decision = intent
                            if not saved_page_only:
                                source_decision, = [event for event in execution.events
                                    if type(event) in (NativePlanGraphQueryClosedV1, NativePlanGraphQuerySettledV1)]
                            event = PlanPageCatalogObservedV1(
                                event_id=uuid4(), sequence=len(execution.events), source_decision_event_id=source_decision.event_id,
                                pages=tuple(PagePointer.model_validate(row) for row in discover(adapter.request)),
                            )
                            adapter.turn = _require_fresh_execution_append(
                                adapter.fence.append("record_plan_page_catalog", "event", event))
                    adapter.turn = adapter.fence.finish_shared_opening()
                from application_state.agent_conversation.native_execution import NativePlanActionV3
                action = adapter.fence.turn.graph_context_execution.policy.action
                if type(action) is NativePlanActionV3:
                    page_title = action.document_title or ''
                from .native_authored_references import acquire

                adapter.fence.begin_plan_opening()
                contextual = type(action) is NativePlanActionV3
                first = self._interpret_author_scope(adapter, dialogue, author_scope_calls, contextual=contextual)
                author_scope = first if contextual else None
                acquire(adapter)
                driver = PlanJevDriver(adapter, dialogue=dialogue, rules=rules, retained_navigation=retained_navigation)
                driver.native_sources.discover_initial()
                with trace.phase("plan_opening_candidate_preparation") if trace is not None else nullcontext():
                    semantic = PlanJevDispatch.requested_work(adapter, page_title=page_title,
                        author_scope=author_scope, **driver.decision_arguments())
                    from application_state.agent_conversation.native_plan_opening import NativePlanOpeningInputV1
                    if type(semantic.parent) is NativePlanOpeningInputV1:
                        semantic.parent = semantic.parent.model_copy(
                            update={'work_choice_guidance_version': 'v1'})
            selected, _ = asyncio.run(semantic.run(transport=self.decision_transport, api_key=self.decision_api_key))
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
            if not retained_sdk and semantic.selection_event.operation is not None:
                with measure("plan_opening_selection_apply"):
                    driver.apply_opening(semantic)
            else:
                if retained_sdk and type(adapter.fence.turn.graph_context_receipt) is t.SurfaceNativeContextReceiptV1:
                    from .native_authored_references import acquire
                    acquire(adapter)
                driver = PlanJevDriver(adapter, dialogue=dialogue, rules=rules, retained_navigation=retained_navigation)
                from .corpus_source_navigation import NativeBodyNavigation
                if isinstance(driver.native_sources, NativeBodyNavigation):
                    driver.native_sources.discover_initial()
            proof = asyncio.run(driver.run(transport=self.decision_transport, api_key=self.decision_api_key))
            if detailed:
                completed_at = monotonic()
                observer(trace.trace_id, "plan_retrieval_complete", completed_at, completed_at, False)
            writer = PlanJevWriter(adapter, proof, rules)
            return asyncio.run(writer.deliver(transport=self.writer_transport, api_key=self.writer_api_key))
        except BaseException as exc:
            primary_error = True
            if writer is not None and writer.target_changed:
                raise AgentTurnServiceError('The Plan or conversation changed during preparation, before writing was sent. The request is retained; review the current page location before trying again.',
                    code='plan_authoring_target_changed', status_code=409) from exc
            raise
        finally:
            self.calls = author_scope_calls + ([semantic.call] if semantic is not None and semantic.call is not None else []) + (driver.calls if driver is not None else []) + ([writer.call] if writer is not None and writer.call is not None else [])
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

    def execute_response(self, adapter, *, owner, trace, dialogue=(), retained_navigation=()):
        from .agent_turn_http_timing import reply_projection_phase
        from .agent_turn_service import AgentTurnServiceError, _completed_turn_replay, _interrupt_policy_delivery
        span=trace.start_phase('runtime_dispatch')
        try:
            completed=self.execute(adapter,dialogue=dialogue,retained_navigation=retained_navigation)
        except BaseException as exc:
            # Observe before fail_turn closes the attempt capture. This is a
            # diagnostic, never completion/evidence or permission to retry.
            surface=adapter.request.surface.surface_id
            failure_code=f'{surface}_jev_delivery_failure'
            code = exc.code if isinstance(exc, AgentTurnServiceError) else failure_code
            if not isinstance(code, str) or re.fullmatch(r'[a-z][a-z0-9_]{0,63}', code) is None:
                code = failure_code
            if adapter.context_capture is not None:
                try:
                    with trace.measure_app_storage("record_guarded_delivery_failure"):
                        adapter.context_capture.observe(dict(kind='failure', phase='delivery', code=code))
                except Exception:
                    logging.getLogger(__name__).exception(
                        "Plan failure observation could not be recorded; preserving the execution failure")
            trace.complete_phase(span,status='error')
            try:
                if adapter.fence is not None:
                    current = adapter.fence.turn
                    if current.status == "running":
                        _interrupt_policy_delivery(adapter.service, current,
                            trace=trace,
                            output_limit_exceeded=self.output_limit_exceeded,
                            failure_code_override=exc.code if isinstance(exc, AgentTurnServiceError) and exc.code in {
                                "plan_authoring_target_unavailable", "plan_authoring_target_changed", "plan_authoring_destination_unavailable",
                                "authored_source_unavailable"} else None)
            finally:
                trace.finalize_and_log(status='error', model_calls=self.calls, observed_model_call_count=len(self.calls))
            if isinstance(exc,AgentTurnServiceError): raise
            raise AgentTurnServiceError(f'The {surface.title()} reply could not complete safely. No request was replayed.',
                code=failure_code,status_code=503) from exc
        trace.complete_phase(span)
        final=trace.finalize_and_log(status='ok',model_calls=self.calls,observed_model_call_count=len(self.calls),
            hermes_fields={'conversation_context':'structured'})
        with reply_projection_phase("fresh_reply_receipt_projection"):
            response = _completed_turn_replay(adapter.request, owner=owner, turn=completed)
        with reply_projection_phase("fresh_reply_response_dump"):
            payload = response.model_dump(mode='json', by_alias=True)
        payload['answer']['trace']=final
        # The durable projection deliberately omits live work on a replay. A
        # fresh response must carry the committed basis resolved for this turn.
        if adapter.request.surface.surface_id=='plan':
            payload['primary_work']['content_basis']=adapter.work.content_basis.model_dump(mode='json')
        if payload.get('plan_context') is not None: payload['plan_context']['delivery_replay']=False
        if payload.get('play_context') is not None: payload['play_context']['delivery_replay']=False
        if payload.get('rules_context') is not None:
            for key in ('base_context','unclaimed_context'):
                if payload['rules_context'].get(key) is not None: payload['rules_context'][key]['delivery_replay']=False
        with reply_projection_phase("fresh_reply_response_validation"):
            return type(response).model_validate_json(json.dumps(payload))


def default_plan_jev_runtime():
    """Ordinary governed Plan factory; the parent owns dispatch authorization."""
    return PlanJevHarness()
