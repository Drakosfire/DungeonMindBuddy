import asyncio
import json

import pytest

from evals.right_action_intent.run import configure_jev, require_decision_smoke


CASE = {"id": "test", "input": {"user_utterance": "What do you think?"}, "expected": "discuss", "tier": "direct"}
ACTIONS = {"discuss": "Discuss in chat", "clarify": "Ask a question"}


@pytest.mark.parametrize(
    ("choice", "error", "expected_status"),
    [("clarify", None, "valid_decision"), (None, None, "invalid_output"),
     (None, RuntimeError("private provider detail"), "provider_error")],
)
def test_smoke_classifies_one_response(tmp_path, choice, error, expected_status):
    calls = []

    async def decide(body):
        calls.append(body)
        if error:
            raise error
        return choice, {"private": "not smoke evidence"}

    output = tmp_path / "smoke.json"
    if expected_status == "valid_decision":
        asyncio.run(require_decision_smoke(CASE, ACTIONS, decide, output))
    else:
        with pytest.raises(SystemExit, match=expected_status):
            asyncio.run(require_decision_smoke(CASE, ACTIONS, decide, output))
    assert len(calls) == 1
    assert "expected" not in calls[0]
    result = json.loads(output.read_text())
    assert result["status"] == expected_status
    assert "private" not in output.read_text()


def test_missing_credential_is_configuration_failure(monkeypatch):
    monkeypatch.delenv("TYPESAFE_JEV_API_KEY", raising=False)
    with pytest.raises(SystemExit, match="Smoke configuration failure"):
        configure_jev(None)


def test_existing_smoke_receipt_prevents_provider_call(tmp_path):
    async def decide(_):
        pytest.fail("Provider should not be called")

    output = tmp_path / "smoke.json"
    output.write_text("retained evidence")
    with pytest.raises(SystemExit, match="Choose a new output path"):
        asyncio.run(require_decision_smoke(CASE, ACTIONS, decide, output))
    assert output.read_text() == "retained evidence"
