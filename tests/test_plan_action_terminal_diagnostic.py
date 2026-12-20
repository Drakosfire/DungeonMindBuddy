from tests.test_hosted_native_graph_access import hosted, recap_lane  # noqa: F401
"""Strict historical vocabulary and private diagnostic reads."""
import pytest
from application_state.plan_action_dialogue.types import ActionTerminalFailureV1
from apps.live_control_server.services.hermes_graph_agent_contract import validate_terminal_failure_record
from tests.application_state.test_plan_action_prompt_capture import frozen


@pytest.fixture
def application_state_dsn(application_state_dsn):
    from tests.application_state import test_plan_action_consultation as cases
    cases.action_worlds.__wrapped__(application_state_dsn)
    yield application_state_dsn


FAILURE = dict(phase="provider_lifecycle", reason="provider_transport_ambiguous",
    transition="outcome_unknown", acknowledged=True, transportExceptionClass="ReadTimeout")


@pytest.mark.parametrize("change", [{}, {"acknowledged": 1}, {"secret": "PRIVATE"},
    {"reason": "invented"}, {"transition": "known_not_sent"}, {"responseStatus": "failed"},
    {"transportExceptionClass": "SecretException"}, {"incompleteReason": "length"},
    {"reason": "lifecycle_ack_denied", "transportExceptionClass": None},
    {"reason": "provider_response_incomplete", "transportExceptionClass": None, "responseStatus": "incomplete", "incompleteReason": "length"}])
def test_app_and_actual_runtime_sanitizer_agree(change):
    value = {**FAILURE, **change}
    expected = validate_terminal_failure_record(value)
    try:
        actual = ActionTerminalFailureV1.model_validate(value).model_dump(exclude_none=True)
    except ValueError:
        actual = None
    assert actual == expected


def test_mounted_diagnostic_read_requires_auth_owner_and_exact_selector(application_state_dsn, monkeypatch, tmp_path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from apps.live_control_server.routes import live
    from tests.application_state.test_plan_action_terminal_diagnostic import diagnostic, retain
    store, action, _, _ = frozen()
    action, _ = retain(store, action, diagnostic(action))
    monkeypatch.setenv("DMB_AGENT_GRAPH_AUTH_MODE", "local_operator")
    monkeypatch.setenv("DMB_AGENT_GRAPH_AUTH_ENVIRONMENT", "local")
    monkeypatch.setenv("DMB_AGENT_GRAPH_LOCAL_OPERATOR_TOKEN", "x" * 40)
    from apps.live_control_server.services.world_container_registry import create_world_container
    create_world_container(name="Synthetic World")
    monkeypatch.setenv("DMB_MANAGED_WORLD_DATA_ROOT", str(tmp_path / "missing-files"))
    app = FastAPI(); app.include_router(live.router)
    client = TestClient(app, client=("127.0.0.1", 12345))
    path = f"/api/live/world-plan-edit/actions/{action.action_id}/terminal-diagnostic"
    assert client.get(path, params={"world_id": action.basis.world_id}).status_code == 401
    headers = {"Authorization": "Bearer " + "x" * 40}
    response = client.get(path, params={"world_id": action.basis.world_id}, headers=headers)
    assert response.status_code == 200
    assert response.json()["diagnostic"]["unavailable_reason"] == "missing_or_not_retained"
    assert "dispatch_fence" not in response.text
    assert response.headers["cache-control"] == "no-store" and response.headers["pragma"] == "no-cache"
    for query, status in (("world_id=other-world", 404), ("world_id=synthetic-world&world_id=synthetic-world", 422),
                          ("world_id=synthetic-world&blob=forged", 422)):
        assert client.get(path + "?" + query, headers=headers).status_code == status
    old = frozen()[1]
    response = client.get(f"/api/live/world-plan-edit/actions/{old.action_id}/terminal-diagnostic?world_id=synthetic-world", headers=headers)
    assert response.status_code == 200 and response.json()["diagnostic"] is None


def test_hosted_diagnostic_reads_persisted_action_in_exact_world(application_state_dsn, monkeypatch, request):
    import json

    from tests.application_state.test_plan_action_terminal_diagnostic import diagnostic, retain
    from tests.test_hosted_native_graph_access import HOSTED_WORLD_ACCESS_ENV, OWNER, _record

    store, action, _, _ = frozen()
    action, _ = retain(store, action, diagnostic(action))
    hosted = request.getfixturevalue("hosted")
    world = action.basis.world_id
    hosted.records[world] = _record(world, OWNER, "native-diagnostic-fixture")
    monkeypatch.setenv(HOSTED_WORLD_ACCESS_ENV, json.dumps({world: [OWNER], "managed": [OWNER]}))
    path = f"/api/live/world-plan-edit/actions/{action.action_id}/terminal-diagnostic"

    result = hosted.client.request("GET", f"{path}?world_id={world}")
    assert result.status_code == 200, result.text
    assert result.json()["action_id"] == str(action.action_id)
    assert result.json()["diagnostic"]["unavailable_reason"] == "missing_or_not_retained"
    assert "dispatch_fence" not in result.text
    assert result.headers["cache-control"] == "no-store"
    assert hosted.client.request("GET", f"{path}?world_id=managed").status_code == 404
    assert hosted.client.request("GET", f"{path}?world_id={world}", session="other-session").status_code == 403
