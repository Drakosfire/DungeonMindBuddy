"""Guard offline provider replay without network access."""

import asyncio
import json
from types import SimpleNamespace

import httpx
import httpx2
import pytest

from apps.live_control_server.services.agent_turn_service import AgentTurnServiceError
from scripts import dev_fixture_replay as fixture


def test_decision_fixture_rejects_a_different_capability():
    request = httpx2.Request("POST", "https://fixture.invalid/decision", json={
        "model": "synthetic",
        "questions": {"requested_work": {"criteria": {"write_current_page": {}, "read_source": {}}}},
    })
    with pytest.raises(ValueError, match="does not implement this decision stage"):
        asyncio.run(fixture.FixtureDecision().handle_async_request(request))


@pytest.mark.parametrize("incomplete", [False, True])
def test_writer_uses_output_schema_without_reading_dialogue(incomplete):
    request = httpx.Request("POST", "https://fixture.invalid/responses", json={
        "model": "synthetic",
        "input": [{"role": "user", "content": "Plain conversation text"}],
        "text": {"format": {"schema": {"properties": {"schema": {"const": "fixture-answer"}}}}},
        "tools": [],
        "stream": True,
    })
    response = asyncio.run(fixture.FixtureWriter(incomplete=incomplete).handle_async_request(request))
    frames = [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")]
    terminal = frames[-1]["response"]
    if incomplete:
        assert frames[-1]["type"] == "response.incomplete"
        assert terminal["incomplete_details"] == {"reason": "max_output_tokens"}
        assert terminal["output"] == []
    else:
        assert frames[-1]["type"] == "response.completed"
        answer = json.loads(terminal["output"][0]["content"][0]["text"])
        assert answer["schema"] == "fixture-answer"
        assert answer["answer_segments"][0]["text"] == fixture.ANSWER


def test_unknown_turn_does_not_fall_back_to_a_provider():
    with pytest.raises(AgentTurnServiceError) as error:
        fixture.turn_runtime(SimpleNamespace(world_question=False))

    assert error.value.code == "fixture_turn_not_supported"
    assert error.value.provider_dispatched is False
