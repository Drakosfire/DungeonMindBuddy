"""Actual Plan dispatch gate and APP receipt with synthetic GE transport."""
import asyncio
from contextlib import ExitStack
from dataclasses import replace
from hashlib import sha256
import json
from uuid import uuid4
from types import SimpleNamespace

import httpx2
import pytest
from generationengine import BinaryDecisionQuestion, DecisionRequest, GenerationEngineError
from application_state.agent_conversation import AgentConversationService
from application_state.agent_conversation import types as t
from application_state.agent_conversation.jev_retrieval_contract import RetrievalCandidate
from apps.live_control_server.services import agent_turn_service as owner
from apps.live_control_server.services.agent_runtime import AgentWorldScope
from apps.live_control_server.services.plan_jev_dispatch import PlanJevDispatch, decision_client, request_budget
from graph_memory.interaction.session import CoverageState, GraphRetrievalSession, SessionSnapshot
from tests.test_agent_turn_service import _pinned_plan_request, _pinned_plan_work


@pytest.mark.parametrize('case', ['success', 'sending_veto', 'transport_timeout', 'response_veto', 'body_timeout'])
def test_shared_jev_transport_joins_actual_wire_and_response_to_the_admitted_attempt(monkeypatch, case):
    from apps.live_control_server.services import agent_turn_trace

    trace = agent_turn_trace.AgentTurnTraceBuilder(agent_thread_id=None, turn_id=str(uuid4()),
        runtime='test', backend='generationengine', mode='graph')
    captured, observed, authorized, wire_requests = [], [], [], []
    monkeypatch.setattr(agent_turn_trace, 'emit_baseline_trace_log',
        lambda value: captured.append(agent_turn_trace.retained_trace_payload(value)))
    observe = trace.observe_jev_transport

    def log(attempt_id, milestone):
        observed.append((attempt_id, milestone))
        observe(attempt_id, milestone)

    monkeypatch.setattr(trace, 'observe_jev_transport', log)

    class Body(httpx2.AsyncByteStream):
        async def __aiter__(self):
            yield b'{"model":"jev-1.14.0","usage":{},'
            if case == 'body_timeout':
                raise httpx2.ReadTimeout('synthetic body timeout')
            yield b'"answers":{"yes":{"type":"noul","noul":0.8}}}'

    class Transport(httpx2.AsyncBaseTransport):
        async def handle_async_request(self, request):
            wire_requests.append(request)
            attempt_id = authorized[-1]
            assert observed[-1] == (attempt_id, 'dispatch')
            assert attempt_id not in repr(request.extensions)
            assert attempt_id not in str(request.headers)
            assert attempt_id.encode() not in request.content
            for event in ("connection.connect_tcp.complete", "connection.start_tls.complete",
                          "http2.send_request_body.complete"):
                await request.extensions["trace"](event, {"headers": "private-sentinel"})
            if case == 'transport_timeout':
                raise httpx2.ReadTimeout('synthetic wire timeout', request=request)
            return httpx2.Response(200, request=request, stream=Body(),
                headers={'content-type': 'application/json'})

    async def run():
        async def authorize(prepared):
            authorized.append(prepared.attempt_id)
            return True

        async def record(event):
            if event.outcome == 'response_received':
                assert observed[-1] == (event.request.attempt_id, 'response_headers')
            return ((case, event.outcome) not in {('sending_veto', 'sending'),
                ('response_veto', 'response_received')})

        client = decision_client(authorize=authorize, record=record, trace=trace,
            transport=Transport(), api_key='synthetic-not-a-credential')
        try:
            request = DecisionRequest(provider='typesafe', model='jev-1.14.0',
                state={'fixture': 'private-sentinel'},
                questions=(BinaryDecisionQuestion(name='yes', question='Ready?'),), max_transport_retries=0)
            if case == 'success':
                for _ in range(2):
                    assert (await client.decide(request)).answers['yes'].value is True
            else:
                with pytest.raises(GenerationEngineError):
                    await client.decide(request)
        finally:
            await client.aclose()

    asyncio.run(run())
    public = trace.finalize_and_log(status='ok' if case == 'success' else 'error')
    assert 'jev_transport' not in public
    assert 'private-sentinel' not in json.dumps(captured)
    setup, = [row for row in captured[0]['spans'] if row['name'] == 'jev_client_setup']
    assert setup['kind'] == 'phase' and setup['status'] == 'ok'
    setup_offsets = setup['attributes']
    assert 0 <= setup_offsets['start_offset_ms'] <= setup_offsets['end_offset_ms']
    if case == 'sending_veto':
        assert not wire_requests and 'jev_transport' not in captured[0]
        return
    transports = captured[0]['jev_transport']
    assert round(setup_offsets['end_offset_ms'], 1) <= transports[0]['dispatch_offset_ms']
    assert len(wire_requests) == len(transports) == len(authorized)
    assert [row['provider_attempt_id'] for row in transports] == authorized
    expected = {
        'success': ['dispatch', 'response_headers', 'response_acknowledged', 'response_body'],
        'response_veto': ['dispatch', 'response_headers'],
        'transport_timeout': ['dispatch', 'transport_interrupted'],
        'body_timeout': ['dispatch', 'response_headers', 'response_acknowledged', 'response_body_interrupted'],
    }[case]
    assert all("trace" not in request.extensions for request in wire_requests)
    expected[1:1] = ["tcp_connected", "tls_ready", "body_sent"]
    for row in transports:
        offsets = [row[f'{milestone}_offset_ms'] for milestone in expected]
        assert len(row) == len(offsets) + 1
        assert offsets == sorted(offsets)


def test_jev_client_setup_retains_constructor_failure_without_dispatched_attempt(monkeypatch):
    import generationengine
    from apps.live_control_server.services.agent_turn_trace import AgentTurnTraceBuilder

    trace = AgentTurnTraceBuilder(agent_thread_id=None, turn_id=None, runtime='test',
                                  backend='generationengine', mode='graph')
    failure = RuntimeError('synthetic Jev client setup failure')

    def fail(**kwargs):
        raise failure

    monkeypatch.setattr(generationengine, 'GenerationClient', fail)
    with pytest.raises(RuntimeError) as raised:
        decision_client(authorize=None, record=None, trace=trace,
                        transport=httpx2.MockTransport(lambda _: pytest.fail('Unexpected provider request')),
                        api_key='synthetic-not-secret')

    assert raised.value is failure and not trace._jev_transport
    setup, = trace.spans
    assert setup['name'] == 'jev_client_setup' and setup['status'] == 'error'


@pytest.fixture
def plan_adapter(application_state_dsn, monkeypatch):
    # This adapter deliberately uses a synthetic pinned basis, not a stored
    # Content object. Metadata CAS itself is covered by its owner tests.
    from apps.live_control_server.services import plan_source_turn

    checked_title = plan_source_turn._contextual_document_title
    monkeypatch.setattr(plan_source_turn, "_contextual_document_title",
        lambda basis, composed=None: checked_title(basis, composed) if composed is not None
        else "Synthetic park Plan")
    monkeypatch.setattr('apps.live_control_server.services.agent_graph_policy.resolve_agent_graph_openai_inference',
        lambda **_: ('openai-api', 'gpt-6-luna', 'https://api.openai.com/v1'))
    request = _pinned_plan_request()
    request = type(request).model_validate(request.model_dump(mode='json', by_alias=True) | {
        'turn_id': str(uuid4()), 'plan_context_policy': {'policy': 'auto_plan_world'},
        'graph_request': {'mode': 'none'}})
    work = _pinned_plan_work('# Synthetic park Plan\nA proposed visit, not a played fact.\n')
    work = replace(work, content_basis=work.content_basis.model_copy(update={"content_sha256": sha256(work.plan_markdown.encode()).hexdigest(), "work_revision_id": str(uuid4())}))
    request = request.model_copy(update={'primary_work': request.primary_work.model_copy(update={
        'expected_content_sha256': work.content_basis.content_sha256})})
    session = GraphRetrievalSession(snapshot=SessionSnapshot(world_id='native-park', campaign_id='',
        focus={'kind': 'none'}, admissibility='gm', revision_id='park:1', is_head=True, scope_mode='world'),
        question=request.message, coverage=CoverageState(state='empty'), claims=[], source_anchors=[])
    bootstrap = owner.AgentPlanWorldGraphBootstrap(graph_envelope={'status': 'empty', 'revision_id': 'park:1',
        'world_id': 'native-park', 'scope_mode': 'world'},
        world_scope=AgentWorldScope(world_id='native-park', campaign_id='', focus={'kind': 'none'},
            admissibility='gm', revision_id='park:1', scope_mode='world'), retrieval_session=session,
        binding_version=1, candidate_assertion_ids=(),
        candidate_relationship_ids=(), candidate_evidence_ref_ids=(), evidence_by_anchor_id={})
    adapter = owner._PolicyExecutionAdapter(service=AgentConversationService(), request=request,
        world_id='world:one', work=work, bootstrap=bootstrap, playable_target=None,
        submitted_intent=owner._submitted_turn_intent(request, world_id='world:one'), existing_turn=None,
        budget=request_budget(), context_read_enabled=True)
    monkeypatch.setattr('apps.live_control_server.services.native_source_navigation.resolve_managed_world_binding',
        lambda world: SimpleNamespace(managed_world_id='world:one', native_world_id='native-park', binding_version=1))
    yield adapter
    if adapter.fence is not None: adapter.fence.renewer.stop_and_join()


class Wire(httpx2.AsyncBaseTransport):
    def __init__(self, adapter, *, timeout=False, operation='finish_retrieval', missing_usage=False, independent_includes=False):
        self.adapter, self.timeout, self.calls = adapter, timeout, []
        self.operation, self.missing_usage = operation, missing_usage
        self.independent_includes = independent_includes
    async def handle_async_request(self, request):
        self.calls.append(request)
        current = self.adapter.service.list_turns('world:one', self.adapter.turn.conversation_id)[0]
        assert current.graph_context_execution.events[-1].outcome == 'sdk_entered'
        body = json.loads(request.content)
        assert set(body['state']) == {'question', 'relevance_guidance', 'candidates'}
        assert body['state']['candidates'] == [{'label': 'Park pond', 'kind': 'location'}]
        assert 'native-park' not in request.content.decode() and 'park:1' not in request.content.decode()
        if self.timeout: raise httpx2.ReadTimeout('synthetic ambiguous response', request=request)
        answers = {}
        for name, entry in body['questions'].items():
            choice = ('finish_retrieval' if self.operation == 'select_candidates' else self.operation) if name == 'operation' else ('include' if self.operation == 'select_candidates' or self.independent_includes else 'exclude')
            answers[name] = {'type': 'choice', 'choice': choice, 'confidence': 1.0,
                'probabilities': {key: float(key == choice) for key in entry['criteria']}}
        return httpx2.Response(200, request=request, json={'model': 'jev-1.14.0', 'answers': answers,
            'usage': {} if self.missing_usage else {'input_tokens': 37, 'output_tokens': 9}})


def controller(adapter):
    return PlanJevDispatch(adapter, (RetrievalCandidate(handle='node:park-pond', label='Park pond', kind='location'),))


def assert_controller_sdk_trace(rows):
    stages = ("plan_jev_request_preparation", "controller_sdk_preparation",
              "controller_context_mode_selection", "controller_pre_app_authorization")
    rounds = [[row for row in rows if row["operation"] == stage] for stage in stages]
    assert rounds[0] and all(len(stage) == len(rounds[0]) for stage in rounds)
    for staged, sdk, mode, authorization in zip(*rounds, strict=True):
        assert not any(row["failed"] for row in (staged, sdk, mode, authorization))
        assert (staged["end_offset_ms"] <= sdk["start_offset_ms"]
                <= mode["start_offset_ms"] <= mode["end_offset_ms"]
                <= sdk["end_offset_ms"] <= authorization["start_offset_ms"])


def assert_retrieval_driver_entry_trace(rows, *, next_operation):
    initializations = [row for row in rows if row["operation"] == "retrieval_driver_initialization"]
    preflight, = [row for row in rows if row["operation"] == "retrieval_run_preflight"]
    following = next(row for row in rows if row["operation"] == next_operation)
    assert initializations and not any(row["failed"] for row in (*initializations, preflight))
    assert (initializations[-1]["end_offset_ms"] <= preflight["start_offset_ms"]
            <= preflight["end_offset_ms"] <= following["start_offset_ms"])
    return preflight


def assert_controller_response_trace(trace, *, attempt_ids=None):
    work = trace["retrieval_work"]
    app = trace["app_storage"]
    attempts = [row for row in trace["jev_transport"] if "sdk_result_offset_ms" in row
                and (attempt_ids is None or row["provider_attempt_id"] in attempt_ids)]
    serialized = [row for row in work if row["operation"] == "controller_response_serialization"]
    captures = [row for row in app if row["operation"] == "controller_response_capture"]
    prepared = [row for row in work if row["operation"] == "controller_selection_preparation"]
    selected = [row for row in app if row["operation"] in {
        "record_pending_native_selection", "record_plan_requested_work_selection",
        "record_plan_jev_retrieval_selection", "record_plan_author_scope_observation",
    }]
    assert len(attempts) == sum(row["operation"] == "controller_sdk_preparation" for row in work)
    assert attempts
    previous_end = 0
    for attempt, encode, capture, prepare, selection in zip(
            attempts, serialized, captures, prepared, selected, strict=True):
        assert not any(row["failed"] for row in (encode, capture, prepare, selection))
        assert capture["metrics"]["sql_select"]["count"] > 0
        assert (previous_end <= attempt["dispatch_offset_ms"]
                <= attempt["response_body_offset_ms"] <= attempt["sdk_result_offset_ms"]
                <= encode["start_offset_ms"] <= encode["end_offset_ms"]
                <= capture["start_offset_ms"] <= capture["end_offset_ms"]
                <= prepare["start_offset_ms"] <= prepare["end_offset_ms"]
                <= selection["start_offset_ms"] <= selection["end_offset_ms"])
        previous_end = selection["end_offset_ms"]


@pytest.mark.parametrize('traced', [False, True])
def test_actual_first_plan_decision_freezes_wire_claim_and_selection(plan_adapter, traced):
    if traced:
        from apps.live_control_server.services.agent_turn_trace import AgentTurnTraceBuilder
        plan_adapter.trace = AgentTurnTraceBuilder(agent_thread_id=None, turn_id=None,
            runtime='plan-jev', backend='generationengine', mode='graph')
    dispatch = controller(plan_adapter); wire = Wire(plan_adapter)
    selection, result = asyncio.run(dispatch.run(transport=wire, api_key='synthetic-not-secret'))
    turn = plan_adapter.fence.turn
    assert len(wire.calls) == 1 and selection.operation == 'finish_retrieval'
    receipt, execution = turn.graph_context_receipt, turn.graph_context_execution
    assert isinstance(execution.policy, t.PlanJevRetrievalPolicyV1)
    assert receipt.assembled_input.assembled_input_sha256 == dispatch.prepared.body_sha256
    assert receipt.assembled_input.dispatched_assertion_ids == []
    assert receipt.assembled_input.dispatched_evidence_ref_ids == []
    assert execution.events[-1].actual_input_tokens == result.observation.input_tokens == 37
    assert execution.events[-1].actual_output_tokens == 9
    assert plan_adapter.context_capture.trace.capture_status == 'recording'
    if traced:
        assert_controller_sdk_trace(plan_adapter.trace._retrieval_work)
        spans = {span['name']: span for span in plan_adapter.trace.spans}
        expected = {'controller_round': 1, 'controller_authorization': 1,
            'controller_lifecycle_acknowledgement': 2, 'controller_selection_acknowledgement': 1}
        for name, count in expected.items():
            assert spans[name]['attributes']['count'] == count
            assert spans[name]['attributes']['error_count'] == 0
    assert [row.kind for row in execution.events] == ['plan_jev_provider_authorized_v1',
        'provider_outcome', 'provider_outcome', 'plan_jev_retrieval_selected_v1']
    assert not dispatch.authorize(dispatch.prepared)
    with pytest.raises(ValueError, match='unique'): asyncio.run(dispatch.acknowledge(result))


def test_controller_sdk_failure_before_authorization_retains_failed_interval(monkeypatch):
    from generationengine import GenerationClient
    from apps.live_control_server.services.agent_turn_trace import AgentTurnTraceBuilder

    trace = AgentTurnTraceBuilder(agent_thread_id=None, turn_id="synthetic", runtime="test",
                                  backend="generationengine", mode="graph")
    adapter = SimpleNamespace(fence=None, trace=trace,
        request=SimpleNamespace(message="Inspect the park", world_question=False, surface=SimpleNamespace(surface_id="plan")),
        bootstrap=SimpleNamespace(world_scope=SimpleNamespace(revision_id="park:1")))
    dispatch = controller(adapter)
    failure = ValueError("synthetic pre-authorization SDK failure")

    async def fail_before_authorization(*args, **kwargs):
        raise failure

    monkeypatch.setattr(GenerationClient, "decide", fail_before_authorization)
    with pytest.raises(ValueError) as raised:
        asyncio.run(dispatch.run(transport=Wire(adapter), api_key="synthetic-not-secret"))
    assert raised.value is failure
    assert dispatch.authorization is None and not trace._jev_transport
    staged, preparation, close = trace._retrieval_work
    assert close["operation"] == "controller_owned_client_close" and not close["failed"]
    assert staged["operation"] == "plan_jev_request_preparation" and not staged["failed"]
    assert preparation["operation"] == "controller_sdk_preparation" and preparation["failed"]
    assert staged["end_offset_ms"] <= preparation["start_offset_ms"] <= preparation["end_offset_ms"]


def test_actual_unknown_plan_dispatch_does_not_retry_or_admit_selection(plan_adapter):
    from apps.live_control_server.services.agent_turn_trace import AgentTurnTraceBuilder

    trace = AgentTurnTraceBuilder(agent_thread_id=None, turn_id=None,
        runtime='plan-jev', backend='generationengine', mode='graph')
    plan_adapter.trace = trace
    dispatch = controller(plan_adapter); wire = Wire(plan_adapter, timeout=True)
    with pytest.raises(GenerationEngineError):
        asyncio.run(dispatch.run(transport=wire, api_key='synthetic-not-secret'))
    execution = plan_adapter.fence.turn.graph_context_execution
    assert len(wire.calls) == 1 and execution.events[-1].outcome == 'outcome_unknown'
    assert not any(isinstance(e, t.PlanJevRetrievalSelectionV1) for e in execution.events)
    [attempt] = trace._jev_transport.values()
    assert 'transport_interrupted_offset_ms' in attempt and 'sdk_result_offset_ms' not in attempt
    assert not any(row['operation'] == 'controller_response_serialization' for row in trace._retrieval_work)


def test_plan_continuation_keeps_receipt_and_actual_call_accounting(plan_adapter):
    first = controller(plan_adapter); wire = Wire(plan_adapter, operation='select_candidates')
    selection, _ = asyncio.run(first.run(transport=wire, api_key='synthetic-not-secret'))
    receipt = plan_adapter.fence.turn.graph_context_receipt
    assert selection.operation == 'select_candidates'
    assert first.call['usage'] == {'status': 'reported', 'input_tokens': 37, 'output_tokens': 9, 'total_tokens': 46}
    final = controller(plan_adapter); final_wire = Wire(plan_adapter, missing_usage=True)
    selection, _ = asyncio.run(final.run(transport=final_wire, api_key='synthetic-not-secret'))
    assert selection.operation == 'finish_retrieval' and len(final_wire.calls) == 1
    assert plan_adapter.fence.turn.graph_context_receipt == receipt
    assert final.call['usage']['status'] == 'unavailable'
    assert final.call['usage']['input_tokens'] is None and final.call['usage']['output_tokens'] is None
    trace = plan_adapter.context_capture.trace
    usage = [row for row in trace.observations if row.kind == 'provider_call' and row.input_tokens == 37]
    assert len(usage) == 1 and usage[0].provider_attempt_id == first.authorization.provider_attempt_id
    assert plan_adapter.fence.turn.graph_context_execution.events[-1].actual_input_tokens is None


@pytest.mark.parametrize('mutation', ['metadata', 'question', 'relevance_guidance', 'model', 'hash', 'endpoint'])
def test_changed_actual_wire_refused_before_plan_claim(plan_adapter, mutation):
    from generationengine.decision_dispatch import PreparedDecisionDispatch
    from application_state.agent_conversation.jev_retrieval_contract import prepare_decision
    dispatch = controller(plan_adapter)
    request = prepare_decision(dispatch.parent)
    body = {'model': request.model, 'state': request.state, 'questions': {
        q.name: {'type': 'choice', 'instructions': q.question, 'criteria': {option: None for option in q.options}}
        for q in request.questions}}
    if mutation == 'metadata': body['state'] = body['state'] | {'receipt_sha256': 'host-only-proof'}
    if mutation == 'question': body['state'] = body['state'] | {'question': 'Different question'}
    if mutation == 'relevance_guidance': body['state']['relevance_guidance'] = 'Explore every related person.'
    if mutation == 'model': body['model'] = 'different-model'
    raw = json.dumps(body).encode()
    prepared = PreparedDecisionDispatch(str(uuid4()), 'typesafe', 'vercel_ai_gateway', 'jev-1.14.0',
        'POST', 'https://ai-gateway.vercel.sh/typesafe/v1/systemone', raw, sha256(raw).hexdigest(), len(raw))
    if mutation == 'hash': prepared = replace(prepared, body_sha256='a' * 64)
    if mutation == 'endpoint': prepared = replace(prepared, url='https://example.invalid/')
    with pytest.raises(ValueError): dispatch.authorize(prepared)
    assert plan_adapter.turn is None and plan_adapter.fence is None


def test_unknown_previous_decision_blocks_new_sdk_send(plan_adapter):
    first = controller(plan_adapter); first_wire = Wire(plan_adapter, timeout=True)
    with pytest.raises(GenerationEngineError):
        asyncio.run(first.run(transport=first_wire, api_key='synthetic-not-secret'))
    following = controller(plan_adapter); following_wire = Wire(plan_adapter)
    with pytest.raises(GenerationEngineError):
        asyncio.run(following.run(transport=following_wire, api_key='synthetic-not-secret'))
    assert len(first_wire.calls) == 1 and following_wire.calls == []
    assert following.call is None


def test_actual_app_composes_relevant_candidate_before_global_finish(plan_adapter):
    dispatch=controller(plan_adapter)
    wire=Wire(plan_adapter,independent_includes=True)
    selected,result=asyncio.run(dispatch.run(transport=wire,api_key='synthetic-not-secret'))
    assert selected.operation=='select_candidates' and selected.selected_handles==('node:park-pond',)
    assert result.answers['candidate_0'].selected=='include'
    event=plan_adapter.fence.turn.graph_context_execution.events[-1]
    assert event.operation=='select_candidates' and event.selected_handles==['node:park-pond']


@pytest.mark.parametrize("field", ["_build_native_acquisition_services", "_plan_graph_read_services"])
def test_active_native_acquisition_refuses_decision_before_claim_or_sdk_send(plan_adapter, field):
    dispatch = controller(plan_adapter)
    wire = Wire(plan_adapter)
    setattr(plan_adapter, field, object())
    try:
        with pytest.raises(GenerationEngineError):
            asyncio.run(dispatch.run(transport=wire, api_key='synthetic-not-secret'))
        assert wire.calls == []
        assert plan_adapter.fence is None
        assert dispatch.prepared is None
    finally:
        setattr(plan_adapter, field, None)


def test_invalid_actual_decision_is_captured_before_rejection(plan_adapter, monkeypatch):
    dispatch = controller(plan_adapter)
    wire = Wire(plan_adapter, operation='finish_retrieval')
    def reject(*args):
        raise ValueError('synthetic invalid typed result')
    monkeypatch.setattr('apps.live_control_server.services.plan_jev_dispatch.decode_selection', reject)
    with pytest.raises(ValueError, match='invalid typed result'):
        asyncio.run(dispatch.run(transport=wire, api_key='synthetic-not-secret'))
    captures = [m for row in plan_adapter.context_capture.trace.observations if row.kind == 'context_snapshot'
        for m in row.materials if m.item_id.startswith('unvalidated-plan-jev-result:')]
    assert len(captures) == 1
    assert json.loads(captures[0].text)['answers']['operation']['selected'] == 'finish_retrieval'
    assert not any(isinstance(e, t.PlanJevRetrievalSelectionV1) for e in plan_adapter._broker_execution().events)
    assert len(wire.calls) == 1


def test_explicit_gap_finish_is_acknowledged_and_qualifies_writer(plan_adapter):
    dispatch = PlanJevDispatch(plan_adapter,
        (RetrievalCandidate(handle='node:park-pond', label='Park pond', kind='location'),),
        allowed_operations=('select_candidates', 'finish_retrieval'))
    wire = Wire(plan_adapter, operation='finish_with_gaps')
    selection, _ = asyncio.run(dispatch.run(transport=wire, api_key='synthetic-not-secret'))
    assert selection.operation == 'finish_retrieval'
    assert any(isinstance(e, t.PlanJevRetrievalSelectionV1) and e.operation == 'finish_retrieval'
        for e in plan_adapter._broker_execution().events)
    assert any(o.kind == 'failure' and o.code == 'controller_finished_with_gaps'
        for o in plan_adapter.context_capture.trace.observations)
    assert len(wire.calls) == 1


@pytest.mark.parametrize('traced', [False, True])
def test_controller_accounting_preserves_refusal_and_exception_identity(monkeypatch, traced):
    from apps.live_control_server.services import plan_jev_dispatch as module
    from apps.live_control_server.services.agent_turn_trace import AgentTurnTraceBuilder

    trace = (AgentTurnTraceBuilder(agent_thread_id=None, turn_id=None,
        runtime='probe', backend='probe', mode='probe') if traced else None)
    dispatch = object.__new__(PlanJevDispatch)
    dispatch._sdk_preparation = ExitStack()
    dispatch._world_request = dispatch._read_request = None
    dispatch.adapter = SimpleNamespace(trace=trace, fence=None)
    dispatch.parent = SimpleNamespace()
    dispatch.prepared = dispatch.authorization = dispatch.selection = dispatch.call = None
    failure = RuntimeError('unchanged failure')
    def refuse(*args, **kwargs):
        raise failure
    monkeypatch.setattr(module, 'validate_prepared_decision', refuse)
    with pytest.raises(RuntimeError) as caught:
        dispatch.authorize(None)
    assert caught.value is failure
    assert dispatch.record(SimpleNamespace()) is False
    with pytest.raises(ValueError, match='unique actual authorized producer'):
        asyncio.run(dispatch.acknowledge(None))
    monkeypatch.setattr(module, 'prepare_decision', lambda *args, **kwargs: {})
    class Client:
        async def decide(self, *args, **kwargs):
            raise failure
    with pytest.raises(RuntimeError) as caught:
        asyncio.run(dispatch.run(client=Client()))
    assert caught.value is failure
    if traced:
        failures = {
            'controller_authorization': 1, 'controller_pre_app_authorization': 1,
            'controller_wire_validation': 1, 'controller_lifecycle_acknowledgement': 0,
            'controller_selection_acknowledgement': 1, 'controller_round': 1,
            'plan_jev_request_preparation': 0, 'controller_sdk_preparation': 1,
        }
        assert {span['name']: (span['attributes']['count'], span['attributes']['error_count'])
                for span in trace.spans} == {name: (1, errors) for name, errors in failures.items()}


@pytest.mark.parametrize('owns_client,usage_fails', [(True, False), (False, False), (True, True)])
def test_controller_times_existing_usage_and_only_closes_owned_client(monkeypatch, owns_client, usage_fails):
    from apps.live_control_server.services import plan_jev_dispatch as module
    from apps.live_control_server.services.agent_turn_trace import AgentTurnTraceBuilder

    trace = AgentTurnTraceBuilder(agent_thread_id=None, turn_id=None,
        runtime='probe', backend='probe', mode='probe')
    calls = []
    failure = RuntimeError('usage capture failed')
    dispatch = object.__new__(PlanJevDispatch)
    dispatch._sdk_preparation = ExitStack()
    dispatch._pending_prefix = None
    dispatch.parent = SimpleNamespace()
    dispatch.prepared = None
    dispatch.call = None
    result = SimpleNamespace(observation=SimpleNamespace(input_tokens=1, output_tokens=2, response_model='test'))

    def provider_usage(rows):
        calls.append('usage')
        assert rows == [dispatch.call] and rows[0]['usage']['total_tokens'] == 3
        if usage_fails:
            raise failure

    def acknowledge(actual):
        calls.append('acknowledge')
        assert actual is result
        return 'selection'

    class Client:
        async def decide(self, request):
            calls.append('decide')
            dispatch.call = {}
            return result

        async def aclose(self):
            calls.append('close')

    dispatch.adapter = SimpleNamespace(trace=trace, fence=None,
        context_capture=SimpleNamespace(provider_usage=provider_usage))
    dispatch.acknowledge = acknowledge
    client = Client()
    monkeypatch.setattr(module, 'prepare_decision', lambda *args, **kwargs: {})
    monkeypatch.setattr(module, 'decision_client', lambda **kwargs: client)
    task = dispatch.run(client=None if owns_client else client)
    if usage_fails:
        with pytest.raises(RuntimeError) as caught:
            asyncio.run(task)
        assert caught.value is failure
    else:
        assert asyncio.run(task) == ('selection', result)

    assert calls == ['decide', 'acknowledge', 'usage'] + (['close'] if owns_client else [])
    [usage] = [row for row in trace._retrieval_work if row['operation'] == 'controller_usage_capture']
    closes = [row for row in trace._retrieval_work if row['operation'] == 'controller_owned_client_close']
    assert usage['failed'] is usage_fails
    assert len(closes) == int(owns_client)
    if owns_client:
        [close] = closes
        assert usage['end_offset_ms'] <= close['start_offset_ms'] <= close['end_offset_ms']
        assert close['failed'] is False


@pytest.mark.parametrize("target, focus, saved_reply, expected", [
    (None, None, False, "v5"),
    ("encounter", None, False, "v5"),
    ("scene", "caret", False, "v8"),
    ("scene", None, False, "v8"),
    ("scene", "text_selection", False, "v6"),
    ("scene", "text_selection", True, "v8"),
])
def test_opening_source_version(target, focus, saved_reply, expected):
    from application_state.agent_conversation.native_execution import NativePlanActionV3
    from apps.live_control_server.services.plan_jev_dispatch import _opening_source_version

    action = NativePlanActionV3.model_construct(
        intent=SimpleNamespace(playable_target=SimpleNamespace(kind=target) if target else None),
        authoring_capture=SimpleNamespace(saved_reply=saved_reply),
    )
    assert _opening_source_version(action, focus) == expected


@pytest.mark.parametrize("pending, expected", [(True, "v8"), (False, None)])
def test_scene_source_version_in_serialized_author_scope(monkeypatch, pending, expected):
    from application_state.agent_conversation.native_context import (
        NativePlanRequestAdmissionV1, NativePlanSourcePendingV1, NativePlanGraphQueryPendingV1,
    )
    from application_state.agent_conversation.native_execution import NativePlanActionV2
    from apps.live_control_server.services import conversation_opening, plan_jev_dispatch

    question = "What guards the gate?"
    action = NativePlanActionV2.model_construct(authoring_capture=None,
        intent=SimpleNamespace(message=question, playable_target=SimpleNamespace(kind="scene")))
    authority = (NativePlanSourcePendingV1(managed_world_id="test") if pending
                 else NativePlanGraphQueryPendingV1(question=question))
    receipt = SimpleNamespace(source_authority=authority,
        assembled_input=NativePlanRequestAdmissionV1.model_construct(manifest_sha256="a" * 64))
    turn = SimpleNamespace(user_text=question, graph_context_receipt=receipt,
        graph_context_execution=SimpleNamespace(policy=SimpleNamespace(action=action)))
    adapter = SimpleNamespace(fence=SimpleNamespace(turn=turn),
        request=SimpleNamespace(plan_requested_operation=None))
    monkeypatch.setattr(PlanJevDispatch, "__init__", lambda *args, **kwargs: None)
    monkeypatch.setattr(plan_jev_dispatch, "scope_digest", lambda turn: "b" * 64)
    monkeypatch.setattr(conversation_opening, "available", lambda adapter: ())
    parent = PlanJevDispatch.author_scope(adapter, intent_opening=True).parent
    restored = type(parent).model_validate_json(parent.model_dump_json(by_alias=True))
    assert restored.intent_opening.source_use_version == expected
