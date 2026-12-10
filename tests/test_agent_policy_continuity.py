from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest

from application_state.errors import ApplicationStateConflictError
from apps.live_control_server.models.agent_turn import AgentTurnRequest
from apps.live_control_server.services.agent_turn_service import (
    AgentTurnResolvedWork, AgentTurnServiceError, _accept_world_turn,
    _conversation_provenance, _policy_continuity_segment, _submitted_turn_intent,
)
from apps.live_control_server.services.hermes_session_store import HermesSessionPointerStore


def request(client_thread='client-a', turn='turn-a'):
    return AgentTurnRequest.model_validate({
        'schema': 'dmb_agent_turn_request_v1', 'client_thread_id': client_thread,
        'turn_id': turn, 'surface': {'surface_id': 'plan', 'instance_id': 'plan-main'},
        'owner_scope': {'kind': 'world', 'world_id': 'world:one'},
        'primary_work': None, 'client_work_state': 'none',
        'graph_request': {'mode': 'none'}, 'graph_selection': None, 'message': 'Tell me about the city.',
    })


def work():
    return AgentTurnResolvedWork(kind='plan', object_id='plan:one', revision=1,
                                 changed_since_expected=False, owner_kind='world', owner_id='world:one')


def test_policy_lookup_reuses_completion_key_despite_new_client_thread(tmp_path: Path):
    cid = uuid4()
    service = SimpleNamespace(get_active_conversation=lambda world: SimpleNamespace(conversation_id=cid))
    _, first = _policy_continuity_segment(service, request(), world_id='world:one', work=work())
    store = HermesSessionPointerStore(tmp_path)
    store.upsert_structured_after_turn(owner_kind='world', owner_id='world:one',
        work_kind='agent_conversation_segment', work_id=first, agent_thread_id=first,
        hermes_session_id='native-conversation')
    _, second = _policy_continuity_segment(service, request('client-b', 'turn-b'),
                                          world_id='world:one', work=work())
    restored = store.resolve_structured_for_request(owner_kind='world', owner_id='world:one',
        work_kind='agent_conversation_segment', work_id=second, agent_thread_id=second, pointer_id=None)
    assert restored.continuity_session_id == 'native-conversation'
    service.get_active_conversation = lambda world: SimpleNamespace(conversation_id=uuid4())
    _, fresh = _policy_continuity_segment(service, request('client-b', 'turn-c'),
                                         world_id='world:one', work=work())
    assert fresh != first
    assert store.resolve_structured_for_request(owner_kind='world', owner_id='world:one',
        work_kind='agent_conversation_segment', work_id=fresh, agent_thread_id=fresh,
        pointer_id=None).continuity_session_id is None


def test_absent_conversation_does_not_create_pre_admission_state():
    service = SimpleNamespace(get_active_conversation=lambda world: None)
    assert _policy_continuity_segment(service, request(), world_id='world:one', work=work()) is None


def test_conversation_switch_is_rejected_before_acceptance_or_provider():
    expected = uuid4()
    service = SimpleNamespace(get_active_conversation=lambda world: SimpleNamespace(
        conversation_id=uuid4(), revision=1))
    req = request()
    with pytest.raises(AgentTurnServiceError) as failure:
        _accept_world_turn(service, req, world_id='world:one',
            provenance=_conversation_provenance(req, world_id='world:one', work=work()),
            submitted_intent=_submitted_turn_intent(req, world_id='world:one'), expected_conversation_id=expected)
    assert failure.value.code == 'conversation_changed'
    assert failure.value.provider_dispatched is False


def _accept_discussion(service, **kwargs):
    req = request()
    return _accept_world_turn(
        service, req, world_id="world:one",
        provenance=_conversation_provenance(req, world_id="world:one", work=work()),
        submitted_intent=_submitted_turn_intent(req, world_id="world:one"),
        **kwargs,
    )


@pytest.mark.parametrize("same_command", [False, True])
def test_first_send_uses_only_its_own_racing_creation_receipt(same_command):
    active = SimpleNamespace(conversation_id=uuid4(), revision=1)
    service = SimpleNamespace(
        get_active_conversation=Mock(return_value=None),
        get_world_pointer=Mock(return_value=SimpleNamespace(
            active_conversation_id=active.conversation_id, revision=7)),
        new_conversation=Mock(),
        get_new_conversation_receipt=Mock(return_value=active if same_command else None),
        get_conversation=Mock(return_value=active),
        accept_turn=Mock(),
    )
    if same_command:
        assert _accept_discussion(service) is service.accept_turn.return_value
        assert service.accept_turn.call_args.args[0].conversation_id == active.conversation_id
    else:
        with pytest.raises(AgentTurnServiceError) as caught:
            _accept_discussion(service)
        assert caught.value.code == "conversation_changed"
        assert caught.value.provider_dispatched is False
        service.accept_turn.assert_not_called()
    service.new_conversation.assert_not_called()
    command = service.get_new_conversation_receipt.call_args.args[0]
    assert command.expected_pointer_revision == 6
    assert command.expected_active_conversation_id is None


def test_first_send_rejects_a_creation_cas_loss_instead_of_adopting_winner():
    service = SimpleNamespace(
        get_active_conversation=Mock(return_value=None),
        get_world_pointer=Mock(return_value=SimpleNamespace(
            active_conversation_id=None, revision=6)),
        new_conversation=Mock(side_effect=ApplicationStateConflictError("pointer revision mismatch")),
        accept_turn=Mock(),
    )
    with pytest.raises(AgentTurnServiceError) as caught:
        _accept_discussion(service)
    assert caught.value.code == "conversation_changed"
    assert caught.value.provider_dispatched is False
    service.accept_turn.assert_not_called()
    assert service.new_conversation.call_args.args[0].expected_active_conversation_id is None


def test_missing_expected_conversation_does_not_create_another_conversation():
    service = SimpleNamespace(get_active_conversation=Mock(return_value=None))
    with pytest.raises(AgentTurnServiceError) as caught:
        _accept_discussion(service, expected_conversation_id=uuid4())
    assert caught.value.code == "conversation_changed"
    assert caught.value.provider_dispatched is False


@pytest.mark.parametrize("same_conversation", [False, True])
def test_admission_cas_retries_the_same_conversation_only(same_conversation):
    original = SimpleNamespace(conversation_id=uuid4(), revision=7)
    latest = SimpleNamespace(
        conversation_id=original.conversation_id if same_conversation else uuid4(), revision=8,
    )
    saved_turn = object()
    service = SimpleNamespace(
        get_active_conversation=Mock(side_effect=[original, latest]),
        accept_turn=Mock(side_effect=[ApplicationStateConflictError("conversation revision mismatch"), saved_turn]),
    )
    if same_conversation:
        assert _accept_discussion(service) is saved_turn
        submissions = [call.args[0] for call in service.accept_turn.call_args_list]
        assert [item.expected_conversation_revision for item in submissions] == [7, 8]
        assert {item.idempotency_key for item in submissions} == {submissions[0].idempotency_key}
        assert {item.conversation_id for item in submissions} == {original.conversation_id}
    else:
        with pytest.raises(AgentTurnServiceError) as caught:
            _accept_discussion(service)
        assert caught.value.code == "conversation_changed"
        assert caught.value.provider_dispatched is False
        service.accept_turn.assert_called_once()


def test_conversation_baseline_is_excluded_from_generic_request_serialization():
    payload = request().model_dump(mode="json", by_alias=True)
    payload["conversation_baseline"] = {
        "expected_active_conversation_id": str(uuid4()),
        "expected_pointer_revision": 9,
    }
    submitted = AgentTurnRequest.model_validate(payload)
    assert submitted.conversation_baseline.expected_pointer_revision == 9
    assert "conversation_baseline" not in submitted.model_dump(mode="json", by_alias=True)
    assert _submitted_turn_intent(submitted, world_id="world:one") == _submitted_turn_intent(
        request(), world_id="world:one",
    )


@pytest.mark.parametrize('outcome', ['present', 'absent', 'read_failure', 'binding_failure'])
def test_policy_continuity_traces_single_read_and_conditional_binding(monkeypatch, outcome):
    from apps.live_control_server.services import agent_turn_service, agent_turn_trace

    logs, calls = [], []
    monkeypatch.setattr(agent_turn_trace, 'emit_baseline_trace_log',
        lambda payload: logs.append(agent_turn_trace.retained_trace_payload(payload)))
    trace = agent_turn_trace.AgentTurnTraceBuilder(agent_thread_id=None, turn_id=None,
        runtime='test', backend='test', mode='graph')
    cid = uuid4()
    error = ValueError('synthetic failure')

    def read(world):
        calls.append(world)
        if outcome == 'read_failure':
            raise error
        return None if outcome == 'absent' else SimpleNamespace(conversation_id=cid)

    if outcome == 'binding_failure':
        def fail_binding(*args, **kwargs):
            raise error
        monkeypatch.setattr(agent_turn_service, '_conversation_provenance', fail_binding)
    if outcome.endswith('failure'):
        with pytest.raises(ValueError) as raised:
            _policy_continuity_segment(SimpleNamespace(get_active_conversation=read), request(),
                world_id='world:one', work=work(), trace=trace)
        assert raised.value is error
    else:
        result = _policy_continuity_segment(SimpleNamespace(get_active_conversation=read), request(),
            world_id='world:one', work=work(), trace=trace)
        assert (result is None) == (outcome == 'absent')
        if result is not None:
            assert result[0] == cid
    trace.finalize_and_log(status='error' if outcome.endswith('failure') else 'ok')
    assert calls == ['world:one']
    row, = [row for row in logs[0]['app_storage'] if row['operation'] == 'policy_active_conversation_read']
    assert row['failed'] is (outcome == 'read_failure')
    spans = [span for span in logs[0]['spans'] if span['name'] == 'policy_continuity_binding']
    assert len(spans) == int(outcome in ('present', 'binding_failure'))
    if spans:
        assert spans[0]['status'] == ('error' if outcome == 'binding_failure' else 'ok')
