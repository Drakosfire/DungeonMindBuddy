"""Actual APP proposal ownership and generator lifecycle beneath the Harness action."""
from hashlib import sha256
import json
from types import SimpleNamespace
from uuid import uuid4, uuid5, NAMESPACE_URL

import psycopg
from application_state.agent_conversation import AgentConversationService
from application_state.agent_conversation.types import TurnSubmission, TurnProvenance, HistoricalReference, SubmittedTurnIntentV1, SubmittedPrimaryWorkIntentV1, SubmittedGraphRequestIntentV1

import pytest
from application_state.build_proposal.service import BuildProposalService
from apps.live_control_server.models.build_document_proposal import BuildWriteCapability
from apps.live_control_server.services.build_insertion_tool import BuildInsertionTool
from apps.live_control_server.services import build_document_proposal as owner
from tests.page_fixtures import page_text
from tests.test_build_document_proposal import request_case as proposal_case, Wire, TABLE


@pytest.fixture
def request_case(tmp_path, monkeypatch, application_state_dsn):
    return proposal_case.__wrapped__(tmp_path, monkeypatch, application_state_dsn)


def setup_tool(request, monkeypatch, *, timeout=False):
    capability = BuildWriteCapability(**request.model_dump(exclude={'instruction', 'origin'}))
    client_id = uuid4()
    service = AgentConversationService()
    provenance = TurnProvenance(world_id=capability.basis.world_id, surface_resolution='resolved', surface_id='build', surface_instance_id='build-test',
        primary_work=HistoricalReference(resolution='resolved', kind='build', object_id=capability.basis.document_id,
            revision=str(capability.basis.registry_revision), content_sha256=capability.basis.content_sha256),
        selected_object=HistoricalReference(resolution='absent'))
    accepted = service.accept_turn(TurnSubmission(world_id=capability.basis.world_id, conversation_id=capability.conversation_id,
        idempotency_key=uuid5(NAMESPACE_URL, f'dmb-agent-turn:{capability.basis.world_id}:{client_id}'),
        expected_conversation_revision=1, user_text='Put the agreed NPC on the page.', provenance=provenance,
        submitted_intent_v1=SubmittedTurnIntentV1(world_id=capability.basis.world_id, client_thread_id='test-thread',
            message='Put the agreed NPC on the page.', surface_id='build', surface_instance_id='build-test',
            client_work_state='saved_clean', primary_work=SubmittedPrimaryWorkIntentV1(kind='build',
                object_id=capability.basis.document_id, expected_revision=capability.basis.registry_revision,
                expected_content_sha256=capability.basis.content_sha256), graph_request=SubmittedGraphRequestIntentV1(mode='none'), graph_selection=None)))
    claimed = service.claim_turn(accepted.world_id, accepted.conversation_id, accepted.turn_id, expected_revision=accepted.revision).turn
    turn = SimpleNamespace(status=claimed.status, world_id=claimed.world_id,
        conversation_id=claimed.conversation_id, turn_id=claimed.turn_id, attempt=claimed.attempt,
        provenance=SimpleNamespace(surface_id='build', primary_work=SimpleNamespace(kind='build', object_id=capability.basis.document_id,
            revision=str(capability.basis.registry_revision), content_sha256=capability.basis.content_sha256)))
    wire = Wire(request, timeout=timeout)
    original = owner.compose
    async def generate(request):
        return await original(request, transport=wire)
    monkeypatch.setattr(owner, 'compose', generate)
    tool = BuildInsertionTool(capability, str(client_id), lambda: turn)
    message = dict(toolName='propose_build_insertion', operationId='host:g1', arguments={'instruction': 'Put the discussed Nia, a baker with a blue lantern, into a table.'})
    return tool, message, wire, turn


def assert_safe_continuation(tool_name, message, result_json, forbidden, validate):
    from apps.live_control_server.services.agent_turn_service import _included_tool_payloads
    from apps.live_control_server.services.build_insertion_tool import arguments_digest

    args = message['arguments']
    body = {'input': [dict(type='function_call', name=tool_name, call_id='call-1', arguments=json.dumps(args)),
                      dict(type='function_call_output', call_id='call-1', output=result_json)]}
    serialized = json.dumps(body)
    for value in forbidden:
        assert str(value) not in serialized
    round_trip = json.loads(serialized)
    assert _included_tool_payloads(round_trip, tool_name=tool_name) == [result_json]
    permitted = {(arguments_digest(args), result_json)}
    validate(round_trip, permitted)
    round_trip['input'][1]['output'] += ' '
    with pytest.raises(ValueError):
        validate(round_trip, permitted)
    round_trip['input'][1]['output'] = result_json
    round_trip['input'][0]['arguments'] = json.dumps({**args, 'forged': True})
    with pytest.raises(ValueError):
        validate(round_trip, permitted)


def parent_gate_fixture(monkeypatch):
    from tests import test_agent_turn_service as fixture_module
    original = fixture_module._related_recap_broker_fixture

    def current_fence(patch):
        fixture = original(patch)
        fixture.adapter.fence.plan_provider_checkpoint = lambda _attempt: None
        return fixture

    monkeypatch.setenv('DMB_AGENT_PROMPT_CAPTURE', '0')
    monkeypatch.setattr(fixture_module, '_related_recap_broker_fixture', current_fence)
    return fixture_module._denial_authorization_fixture(monkeypatch)


def test_tool_uses_real_generator_receipt_and_replays_without_second_call(request_case, monkeypatch):
    request, source, root = request_case
    request = request.model_copy(update={'basis': request.basis.model_copy(update={'editor_sha256': 'e' * 64})})
    tool, message, wire, _ = setup_tool(request, monkeypatch)
    from apps.live_control_server.services.build_insertion_tool import validate_included_results
    raw = tool.dispatch(message)['resultJson']
    reply = json.loads(raw)
    assert reply['status'] == 'awaiting_approval'
    assert_safe_continuation('propose_build_insertion', message, raw,
        [request.idempotency_key, request.conversation_id], validate_included_results)
    row = BuildProposalService().get('elderwyld', request.idempotency_key)
    assert row.proposal.replacement_markdown == TABLE and row.reservation.origin is not None
    assert row.reservation.basis.editor_sha256 == 'e' * 64
    assert row.reservation.origin.arguments_sha256 == sha256(json.dumps(message['arguments'], ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    assert row.authorization and row.raw_response and row.observation
    assert json.loads(wire.calls[0].content)['tools'] == []
    assert page_text(root, source.record.document_id) == source.markdown
    repeated = tool.dispatch({**message, 'operationId': 'host:g2'})
    assert json.loads(repeated['resultJson']) == reply and len(wire.calls) == 1
    changed_message = {**message, 'arguments': {'instruction': 'Replace it with something else'}}
    changed = tool.dispatch(changed_message)
    assert json.loads(changed['resultJson'])['status'] == 'unavailable' and len(wire.calls) == 1
    assert_safe_continuation('propose_build_insertion', changed_message, changed['resultJson'],
        [request.idempotency_key, request.conversation_id], validate_included_results)


def test_uncertain_generation_retains_action_and_never_regenerates(request_case, monkeypatch):
    request, _, _ = request_case
    tool, message, wire, _ = setup_tool(request, monkeypatch, timeout=True)
    from apps.live_control_server.services.build_insertion_tool import validate_included_results
    raw = tool.dispatch(message)['resultJson']
    first = json.loads(raw)
    assert_safe_continuation('propose_build_insertion', message, raw,
        [request.idempotency_key, request.conversation_id], validate_included_results)
    second = json.loads(tool.dispatch({**message, 'operationId': 'host:g2'})['resultJson'])
    assert first == second and first['status'] == 'unknown'
    assert 'action_id' not in first and len(wire.calls) == 1


def test_real_parent_gate_accepts_only_the_dispatched_insertion_result(request_case, monkeypatch):
    from apps.live_control_server.services.build_insertion_tool import arguments_digest
    from tests.test_agent_turn_service import _denial_call

    request, _, _ = request_case
    tool, message, wire, _ = setup_tool(request, monkeypatch)
    output = tool.dispatch(message)['resultJson']
    assert json.loads(output)['status'] == 'awaiting_approval'
    adapter, authorize = parent_gate_fixture(monkeypatch)
    adapter.build_insertion_results = {(arguments_digest(message['arguments']), output)}
    items = _denial_call('propose_build_insertion', message['arguments'], output)
    assert str(request.idempotency_key) not in json.dumps(items)
    assert authorize(items)
    assert len(wire.calls) == 1


@pytest.mark.parametrize('kind', ['insertion', 'image'])
def test_identical_results_require_each_conversations_own_dispatch(request_case, monkeypatch, kind):
    from application_state.agent_conversation.types import ConversationCommand
    from apps.live_control_server.services.build_insertion_tool import arguments_digest, validate_included_results

    request, source, root = request_case
    original_compose = owner.compose
    if kind == 'image':
        from apps.live_control_server.services.build_image_tool import validate_included_results
        from tests.test_build_image_tool import image_tool
        create_tool = image_tool
    else:
        def create_tool(candidate, patch):
            tool, message, wire, turn = setup_tool(candidate, patch)
            return tool, message, wire, turn

    first_tool, first_message, first_wire, _ = create_tool(request, monkeypatch)
    first = first_tool.dispatch(first_message)['resultJson']
    assert json.loads(first)['status'] == ('prepared' if kind == 'image' else 'awaiting_approval')
    service = AgentConversationService()
    pointer = service.get_world_pointer(request.basis.world_id)
    second_conversation = service.new_conversation(ConversationCommand(
        world_id=request.basis.world_id, command_id=uuid4(), expected_pointer_revision=pointer.revision,
        expected_active_conversation_id=pointer.active_conversation_id))
    second_request = request.model_copy(update={'conversation_id': second_conversation.conversation_id,
        'expected_pointer_revision': second_conversation.pointer_revision, 'idempotency_key': uuid4()})
    monkeypatch.setattr(owner, 'compose', original_compose)
    second_tool, second_message, second_wire, _ = create_tool(second_request, monkeypatch)
    assert second_message['arguments'] == first_message['arguments']
    body = {'input': [dict(type='function_call', name=first_message['toolName'], call_id='call-1',
                           arguments=json.dumps(first_message['arguments'])),
                      dict(type='function_call_output', call_id='call-1', output=first)]}
    # A new adapter begins with an empty permitted set, even if a previous
    # conversation produced the same sanitized result bytes.
    with pytest.raises(ValueError):
        validate_included_results(body, set())
    second = second_tool.dispatch(second_message)['resultJson']
    assert second == first
    validate_included_results(body, {(arguments_digest(second_message['arguments']), second)})
    if kind == 'image':
        from application_state.build_proposal.images import BuildImageService
        first_record = BuildImageService().get(uuid5(request.idempotency_key, 'image'), 'local_operator')
        second_record = BuildImageService().get(uuid5(second_request.idempotency_key, 'image'), 'local_operator')
        assert first_wire.calls == second_wire.calls == []
    else:
        first_record = BuildProposalService().get(request.basis.world_id, request.idempotency_key)
        second_record = BuildProposalService().get(second_request.basis.world_id, second_request.idempotency_key)
        assert len(first_wire.calls) == len(second_wire.calls) == 1
    assert first_record.action_id != second_record.action_id
    assert first_record.reservation.conversation_id == request.conversation_id
    assert second_record.reservation.conversation_id == second_request.conversation_id
    assert page_text(root, source.record.document_id) == source.markdown


@pytest.mark.parametrize(('kind', 'scenario'), [
    ('insertion', 'ready'), ('insertion', 'unknown'), ('insertion', 'unavailable'),
    ('image', 'ready'), ('image', 'unavailable'),
])
def test_real_agent_continuation_omits_host_action_id(request_case, tmp_path, monkeypatch, kind, scenario):
    from dataclasses import replace
    from unittest.mock import patch
    from apps.live_control_server.services import hermes_graph_agent as agent_module
    from apps.live_control_server.services.hermes_graph_agent import HermesGraphAgentTurnRequest, hermes_import_namespace, run_hermes_graph_agent_turn
    from graph_memory.hermes_graph_plugin import HermesGraphScope, HermesToolCapabilityRule, TOOLSET_NAME, parent_brokered_graph_expansion_policy

    request, _, _ = request_case
    if kind == 'image':
        from tests.test_build_image_tool import image_tool
        tool, message, wire, _ = image_tool(request, monkeypatch)
    else:
        tool, message, wire, _ = setup_tool(request, monkeypatch, timeout=scenario == 'unknown')
    if scenario == 'unavailable':
        tool.current_turn = lambda: None
    name = message['toolName']
    monkeypatch.setenv('DUNGEONMIND_HERMES_GRAPH_MODEL', 'gpt-6-luna')
    monkeypatch.setenv('DMB_HERMES_GRAPH_AGENT_SESSION_PROFILES_ROOT', str(tmp_path / 'profiles'))
    agent_type = agent_module.import_hermes_aiagent()
    scope = HermesGraphScope(world_id='world:one', campaign_id='', focus={'kind': 'none', 'sessionId': None},
        admissibility='gm', revision_pin='revision:test', scope_mode='world')
    policy = parent_brokered_graph_expansion_policy(scope)
    policy = replace(policy, enabled_tool_names=(*policy.enabled_tool_names, name),
        tool_rules=(*policy.tool_rules, HermesToolCapabilityRule(tool_name=name, toolset=TOOLSET_NAME,
            require_graph_scope=False, allowed_effects=frozenset({'write'}))))
    session = {'retrieval_session_id': 'sess:tool-result', 'candidates': [], 'claim_ledger': [],
        'intent_hint': None, 'available_expansions': ['search']}
    budget = {'schema': 'dmb_hermes_request_budget_policy_v1', 'provider': 'openai-api',
        'model': 'gpt-6-luna', 'apiMode': 'codex_responses', 'estimator': 'utf8_json_bytes_plus_64_per_node_v1',
        'contextLimitTokens': 1_050_000, 'outputReserveTokens': 2048, 'maxProviderAttempts': 4,
        'maxToolCapableAttempts': 3, 'maxGraphOperations': 8}
    streams = [[SimpleNamespace(type='response.output_item.done', item=SimpleNamespace(
        type='function_call', id='fc_1', call_id='call-1', name=name,
        arguments=json.dumps(message['arguments']), status='completed')),
        SimpleNamespace(type='response.completed', response=SimpleNamespace(id='resp-tool', status='completed',
            usage=SimpleNamespace(input_tokens=10, output_tokens=2)))],
        [SimpleNamespace(type='response.output_text.delta', delta='A preview is ready.'),
         SimpleNamespace(type='response.completed', response=SimpleNamespace(id='resp-final', status='completed',
             usage=SimpleNamespace(input_tokens=12, output_tokens=7)))]]
    bodies, authorizations, outputs = [], [], []

    def create_stream(**kwargs):
        bodies.append(kwargs)
        return iter(streams.pop(0))

    def factory(**kwargs):
        with hermes_import_namespace():
            with patch('run_agent.OpenAI'):
                instance = agent_type(api_key='offline-test-key', **kwargs)
        client = SimpleNamespace(responses=SimpleNamespace(create=create_stream))
        instance.client = client
        instance._create_request_openai_client = lambda **_kwargs: client
        instance._close_request_openai_client = lambda *_args, **_kwargs: None
        instance._cached_system_prompt = 'test'
        instance._use_prompt_caching = False
        instance.tool_delay = 0
        instance.compression_enabled = False
        instance.save_trajectories = False
        return instance

    def broker(tool_name, arguments):
        assert tool_name == name and arguments == message['arguments']
        raw = tool.dispatch(message)['resultJson']
        outputs.append(raw)
        return raw, session

    result = run_hermes_graph_agent_turn(HermesGraphAgentTurnRequest(
        question='Prepare the requested page work.', world_id=scope.world_id, campaign_id='', scope_mode='world',
        focus=dict(scope.focus), admissibility='gm', revision_pin=scope.revision_pin, root=tmp_path / 'graph',
        session_id='sess:tool-result', capability_policy=policy, retrieval_session_id='sess:tool-result',
        retrieval_session=session, request_budget=budget, provider_authorization_required=True,
        parent_graph_broker_required=True), agent_factory=factory,
        on_provider_authorization=lambda view: authorizations.append(view) or True,
        on_provider_lifecycle=lambda _event: True, on_parent_graph_operation=broker)
    assert result.status == 'ok', (result.error_code, result.error_message)
    assert len(bodies) == len(authorizations) == 2 and len(outputs) == 1
    expected_status = {'ready': 'prepared' if kind == 'image' else 'awaiting_approval',
        'unknown': 'unknown', 'unavailable': 'unavailable'}[scenario]
    assert json.loads(outputs[0])['status'] == expected_status
    assert len(wire.calls) == (1 if kind == 'insertion' and scenario != 'unavailable' else 0)
    continuation = json.loads(authorizations[-1].payload_json)
    assert continuation['input'] == bodies[-1]['input']
    assert any(item.get('type') == 'function_call_output' and item.get('output') == outputs[0]
        for item in continuation['input'])
    for identifier in (request.idempotency_key, request.conversation_id, uuid5(request.idempotency_key, 'image')):
        assert str(identifier) not in authorizations[-1].payload_json
    from apps.live_control_server.services.build_insertion_tool import arguments_digest
    adapter, authorize = parent_gate_fixture(monkeypatch)
    permitted = {(arguments_digest(message['arguments']), outputs[0])}
    if kind == 'image':
        adapter.build_image_results = permitted
    else:
        adapter.build_insertion_results = permitted
    assert authorize(continuation['input'])


@pytest.mark.parametrize('wrong', ['world', 'document', 'conversation', 'stale_source', 'model_target'])
def test_foreign_or_stale_tool_scope_never_dispatches(request_case, monkeypatch, wrong):
    request, _, _ = request_case
    tool, message, wire, turn = setup_tool(request, monkeypatch)
    if wrong == 'world':
        turn.world_id = 'another-world'
    if wrong == 'document':
        turn.provenance.primary_work.object_id = 'another-document'
    if wrong == 'conversation':
        turn.conversation_id = uuid4()
    if wrong == 'stale_source':
        monkeypatch.setattr(owner, '_source', lambda _: (_ for _ in ()).throw(ValueError('stale')))
    if wrong == 'model_target':
        message['arguments']['document_id'] = 'another-document'
    assert json.loads(tool.dispatch(message)['resultJson'])['status'] == 'unavailable'
    assert wire.calls == []


@pytest.mark.parametrize('failure', ['expired', 'reclaimed', 'failed', 'missing', 'client_identity'])
def test_actual_origin_claim_is_required_even_when_cached_turn_says_running(request_case, monkeypatch, application_state_dsn, failure):
    request, _, _ = request_case
    tool, message, wire, turn = setup_tool(request, monkeypatch)
    with psycopg.connect(application_state_dsn) as conn:
        if failure == 'expired':
            conn.execute("UPDATE agent.turn SET claim_expires_at=clock_timestamp()-interval '1 second' WHERE turn_id=%s", (turn.turn_id,))
        elif failure == 'reclaimed':
            conn.execute('UPDATE agent.turn SET attempt=attempt+1 WHERE turn_id=%s', (turn.turn_id,))
        elif failure == 'failed':
            conn.execute("UPDATE agent.turn SET status='failed', failure_code='test_failure', completed_at=clock_timestamp(), claim_expires_at=NULL WHERE turn_id=%s", (turn.turn_id,))
        elif failure == 'missing':
            turn.turn_id = uuid4()
        else:
            tool.client_turn_id = uuid4()
    assert turn.status == 'running'
    assert json.loads(tool.dispatch(message)['resultJson'])['status'] == 'unavailable'
    assert wire.calls == []


@pytest.mark.parametrize('boundary', ['authorized', 'sdk_entered'])
def test_claim_loss_after_reservation_still_prevents_generator_http(request_case, monkeypatch, application_state_dsn, boundary):
    request, _, _ = request_case
    tool, message, wire, turn = setup_tool(request, monkeypatch)
    advance = BuildProposalService.advance
    def lose_claim(self, *args, **kwargs):
        if kwargs.get('state') == boundary:
            with psycopg.connect(application_state_dsn) as conn:
                conn.execute("UPDATE agent.turn SET claim_expires_at=clock_timestamp()-interval '1 second' WHERE turn_id=%s", (turn.turn_id,))
        return advance(self, *args, **kwargs)
    monkeypatch.setattr(BuildProposalService, 'advance', lose_claim)
    result = json.loads(tool.dispatch(message)['resultJson'])
    assert result['status'] != 'awaiting_approval' and wire.calls == []


def test_prepared_agent_input_must_contain_the_exact_parent_tool_result():
    from apps.live_control_server.services.build_insertion_tool import arguments_digest, validate_included_results
    from apps.live_control_server.services.agent_turn_service import _included_tool_payloads
    args = {'instruction': 'Put Nella on the page.'}
    body = {'input': [dict(type='function_call', name='propose_build_insertion', call_id='tool-1', arguments=json.dumps(args)),
                      dict(type='function_call_output', call_id='tool-1', output='{"status":"awaiting_approval"}') ]}
    permitted = {(arguments_digest(args), body['input'][1]['output'])}
    validate_included_results(body, permitted)
    assert _included_tool_payloads(body, tool_name='expand_graph_retrieval') == []
    assert _included_tool_payloads(body, tool_name='propose_build_insertion') == [body['input'][1]['output']]
    with pytest.raises(ValueError):
        validate_included_results(body, set())
    body['input'][0]['arguments'] = json.dumps({'instruction': 'Write a different table.'})
    with pytest.raises(ValueError):
        validate_included_results(body, permitted)


def test_editor_capability_is_bound_to_the_exact_build_request_and_intent(request_case):
    from apps.live_control_server.models.agent_turn import AgentTurnRequest
    from apps.live_control_server.services.agent_turn_service import _submitted_turn_intent
    from application_state.agent_conversation.types import submitted_turn_intent_fingerprint_v2
    from tests.test_agent_build_surface_context import graph_request
    request, source, _ = request_case
    cap = BuildWriteCapability(**request.model_dump(exclude={'instruction', 'origin'}))
    body = graph_request(source).model_dump(by_alias=True)
    body['build_write_capability'] = cap.model_dump(mode='json')
    good = AgentTurnRequest.model_validate(body)
    first = submitted_turn_intent_fingerprint_v2(_submitted_turn_intent(good, world_id='elderwyld'))
    body['build_write_capability']['basis']['caret'] += 1
    changed = AgentTurnRequest.model_validate(body)
    assert submitted_turn_intent_fingerprint_v2(_submitted_turn_intent(changed, world_id='elderwyld')) != first
    body['build_write_capability']['basis']['world_id'] = 'foreign'
    with pytest.raises(ValueError):
        AgentTurnRequest.model_validate(body)
