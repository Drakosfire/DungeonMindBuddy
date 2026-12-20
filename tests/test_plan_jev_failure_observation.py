"""Native orchestration retains failures without turning them into answers."""
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest

from apps.live_control_server.services import plan_jev_harness as module
from apps.live_control_server.services.agent_turn_service import AgentTurnServiceError


@pytest.mark.parametrize("surface", ["build", "plan", "play"])
def test_interruption_persistence_failure_is_logged_before_return(monkeypatch, surface):
    from application_state.errors import ApplicationStateConflictError
    from apps.live_control_server.services import agent_turn_trace
    from apps.live_control_server.services.build_jev_harness import BuildJevHarness

    harness = BuildJevHarness() if surface == "build" else module.PlanJevHarness()
    harness.calls = []
    harness.execute = Mock(side_effect=AgentTurnServiceError(
        "Delivery failed", code="delivery_failed", status_code=503))
    turn = SimpleNamespace(world_id="fixture-world", conversation_id=uuid4(), turn_id=uuid4(),
                           revision=1, status="running", graph_context_execution=None)
    refused = ApplicationStateConflictError("PRIVATE_SETTLEMENT_FAILURE")
    service = SimpleNamespace(fail_turn=Mock(side_effect=refused))
    adapter = SimpleNamespace(turn=turn, fence=SimpleNamespace(turn=turn), service=service,
        request=SimpleNamespace(surface=SimpleNamespace(surface_id=surface)), context_capture=None)
    trace = agent_turn_trace.AgentTurnTraceBuilder(agent_thread_id=None, turn_id=None,
        runtime="jev", backend="application_state", mode=surface)
    retained = []
    monkeypatch.setattr(agent_turn_trace, "emit_baseline_trace_log",
        lambda payload: retained.append(agent_turn_trace.retained_trace_payload(payload)))

    with pytest.raises(AgentTurnServiceError) as failed:
        harness.execute_response(adapter, owner={}, trace=trace)

    assert failed.value.code == "turn_persistence_indeterminate"
    assert failed.value.__cause__ is refused
    service.fail_turn.assert_called_once()
    [logged] = retained
    [settlement] = logged["app_storage"]
    assert logged["status"] == "error"
    assert settlement["operation"] == "interrupt_policy_delivery"
    assert settlement["failed"]
    assert "PRIVATE_SETTLEMENT_FAILURE" not in str(logged)


def test_runtime_failure_before_first_observation_preserves_original_error():
    from apps.live_control_server.services.governed_conversation import GovernedConversationRuntime

    error = AgentTurnServiceError("Worker unavailable", code="worker_unavailable", status_code=503)

    class EarlyFailure(GovernedConversationRuntime):
        def configured_budget(self, request):
            return {}

        def execute(self, adapter, **kwargs):
            raise error

    trace = Mock()
    adapter = SimpleNamespace(context_capture=None, fence=None,
        request=SimpleNamespace(surface=SimpleNamespace(surface_id="build")))
    with pytest.raises(AgentTurnServiceError) as failed:
        EarlyFailure().execute_response(adapter, owner={}, trace=trace)
    assert failed.value is error
    trace.finalize_and_log.assert_called_once_with(status="error", model_calls=[], observed_model_call_count=0)


@pytest.mark.parametrize('code', ['plan_authoring_destination_unavailable', 'plan_authoring_target_unavailable'])
def test_refusal_is_observed_before_terminal_settlement(monkeypatch, code):
    harness = module.PlanJevHarness()
    error = AgentTurnServiceError('A destination is required.', code=code, status_code=409)
    harness.execute = Mock(side_effect=error)
    events = []
    adapter = SimpleNamespace(context_capture=SimpleNamespace(observe=lambda value: events.append(value)),
        request=SimpleNamespace(surface=SimpleNamespace(surface_id='plan')),
        fence=SimpleNamespace(turn=SimpleNamespace(status='running')), service=object())
    def settle(*args, **kwargs):
        assert events == [dict(kind='failure', phase='delivery', code=code)]
        assert kwargs['failure_code_override'] == code
    monkeypatch.setattr('apps.live_control_server.services.agent_turn_service._interrupt_policy_delivery', settle)
    trace = Mock()
    trace.measure_app_storage.return_value = nullcontext()
    with pytest.raises(AgentTurnServiceError) as failed:
        harness.execute_response(adapter, owner=None, trace=trace)
    assert failed.value is error
    trace.finalize_and_log.assert_called_once()


@pytest.mark.parametrize('capture_fails', [False, True])
def test_unexpected_failure_does_not_export_exception_text_or_disappear(monkeypatch, capture_fails):
    harness = module.PlanJevHarness()
    harness.execute = Mock(side_effect=ValueError('PRIVATE_PROVIDER_OR_STORY_TEXT'))
    observed = []
    def observe(event):
        observed.append(event)
        if capture_fails:
            raise RuntimeError('observation unavailable')
    adapter = SimpleNamespace(context_capture=SimpleNamespace(observe=observe), fence=None,
        request=SimpleNamespace(surface=SimpleNamespace(surface_id='plan')))
    trace = Mock()
    trace.measure_app_storage.return_value = nullcontext()
    with pytest.raises(AgentTurnServiceError) as failed:
        harness.execute_response(adapter, owner=None, trace=trace)
    assert failed.value.code == 'plan_jev_delivery_failure'
    assert observed == [dict(kind='failure', phase='delivery', code='plan_jev_delivery_failure')]
    assert 'PRIVATE_PROVIDER_OR_STORY_TEXT' not in str(observed)
    assert isinstance(failed.value.__cause__, ValueError)
    trace.finalize_and_log.assert_called_once()


@pytest.fixture
def opening_turn(monkeypatch):
    monkeypatch.setattr(module.PlanJevHarness, "_interpret_author_scope", lambda *args, **kwargs: None)
    return SimpleNamespace(status="running", graph_context_receipt=None,
        graph_context_execution=SimpleNamespace(events=[], policy=SimpleNamespace(action=object())))


def test_cleanup_cannot_replace_the_known_destination_refusal(monkeypatch, opening_turn):
    harness = module.PlanJevHarness()
    semantic = SimpleNamespace(parent=None, call=None, run=Mock())
    async def select(**kwargs):
        return 'different_destination', None
    semantic.run = select
    monkeypatch.setattr(module.PlanJevDispatch, 'requested_work', lambda *args, **kwargs: semantic)
    monkeypatch.setattr(module, 'PlanRulesRuntime', lambda *args: object())
    driver = Mock(calls=[])
    driver.decision_arguments.return_value = {}
    monkeypatch.setattr(module, 'PlanJevDriver', lambda *args, **kwargs: driver)
    monkeypatch.setattr('apps.live_control_server.services.native_authored_references.acquire', lambda *args: None)
    from application_state.agent_conversation.types import PlanContextPolicyV2
    adapter = SimpleNamespace(work=SimpleNamespace(plan_markdown='# Session preparation'),
        request=SimpleNamespace(plan_context_policy=PlanContextPolicyV2(policy='auto_plan_world', graph_source='reviewed_native_graph')),
        claim_native_plan_request=Mock(), turn=opening_turn,
        fence=SimpleNamespace(turn=opening_turn, begin_plan_opening=Mock()), stop=Mock(side_effect=RuntimeError('claim cleanup failed')))
    with pytest.raises(AgentTurnServiceError) as failed:
        harness.execute(adapter)
    assert failed.value.code == 'plan_authoring_destination_unavailable'
    adapter.stop.assert_called_once()
    assert harness.calls == []


def test_guest_model_write_selection_never_reserves_action(monkeypatch, opening_turn):
    from application_state.agent_conversation.types import PlanContextPolicyV2
    from apps.live_control_server.services.hosted_native_graph_access import HostedGuestGraphPrincipal

    async def select(**_kwargs):
        return 'write_current_page', None

    semantic = SimpleNamespace(parent=None, call=None, run=select)
    monkeypatch.setattr(module.PlanJevDispatch, 'requested_work', lambda *args, **kwargs: semantic)
    monkeypatch.setattr(module, 'PlanRulesRuntime', lambda *args: object())
    driver = Mock(calls=[])
    driver.decision_arguments.return_value = {}
    monkeypatch.setattr(module, 'PlanJevDriver', lambda *args, **kwargs: driver)
    monkeypatch.setattr('apps.live_control_server.services.native_authored_references.acquire', lambda *args: None)
    principal = HostedGuestGraphPrincipal(subject='hosted_guest', role='gm', auth_method='hosted_guest',
        managed_world_id='world', session_id='session', request=SimpleNamespace())
    turn = opening_turn
    fence = SimpleNamespace(turn=turn, begin_plan_opening=Mock())
    service = SimpleNamespace(reserve_plan_authoring_action=Mock())
    adapter = SimpleNamespace(work=SimpleNamespace(plan_markdown='# Plan'), turn=turn,
        request=SimpleNamespace(plan_context_policy=PlanContextPolicyV2(policy='auto_plan_world', graph_source='reviewed_native_graph')),
        native_principal=principal, claim_native_plan_request=Mock(), fence=fence, service=service, stop=Mock())
    with pytest.raises(AgentTurnServiceError) as failed:
        module.PlanJevHarness().execute(adapter)
    assert failed.value.code == 'guest_turn_capability_unavailable'
    service.reserve_plan_authoring_action.assert_not_called()
