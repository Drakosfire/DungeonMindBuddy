"""A saved encounter identifies one original Send, never an ambient authorization."""

from uuid import uuid4

import pytest
from pydantic import ValidationError

from application_state.agent_conversation.types import (
    WorldQuestionIntentV1, submitted_turn_intent_fingerprint_v2 as fingerprint,
)
from apps.live_control_server.models.agent_turn import AgentTurnRequest
from apps.live_control_server.services.agent_turn_service import _submitted_turn_intent


def payload(surface):
    key = str(uuid4())
    body = dict(schema="dmb_agent_turn_request_v1", turn_id=key, client_thread_id=key,
        surface=dict(surface_id=surface, instance_id="admission-combat" if surface == "workspace" else "plan-test"),
        owner_scope=dict(kind="world", world_id="test"),
        primary_work=None, client_work_state="none", message="Who's on this roster?",
        graph_request=dict(mode="world", world_id="test", campaign_id=None, revision_pin=None,
                           focus=dict(kind="none", campaign_id=None, session_id=None)),
        graph_selection=None, saved_lineup=dict(encounter_id=str(uuid4()), revision=3))
    if surface == "plan":
        body["origin_work"] = dict(
            work=dict(kind="plan", object_id=str(uuid4()), expected_revision=5,
                      expected_revision_n=4, expected_content_sha256="a"*64),
            playable_target=dict(schema="dmb_plan_playable_target_v1", id="scene:gate", kind="scene"),
            scene_saved=True)
    return body


def submitted(body):
    return _submitted_turn_intent(AgentTurnRequest.model_validate(body), world_id=body["owner_scope"]["world_id"])


@pytest.mark.parametrize("surface", ["workspace", "plan"])
def test_lineup_is_retained_and_fingerprinted(surface):
    body = payload(surface)
    original = submitted(body)
    wire = original.model_dump(mode="json", by_alias=True)
    assert wire["saved_lineup"] == body["saved_lineup"]
    assert WorldQuestionIntentV1.model_validate(wire) == original
    for change in [dict(revision=4), dict(encounter_id=str(uuid4()))]:
        other = submitted({**body, "saved_lineup": {**body["saved_lineup"], **change}})
        assert fingerprint(other) != fingerprint(original)
    del body["saved_lineup"]
    legacy = submitted(body)
    assert "saved_lineup" not in legacy.model_dump()
    assert fingerprint(legacy) != fingerprint(original)


@pytest.mark.parametrize("case", ["workspace", "dirty", "selection", "missing", "zero", "boolean", "names"])
def test_lineup_requires_exact_context_at_intake_and_replay(case):
    body = payload("workspace" if case == "workspace" else "plan")
    wire = submitted(body).model_dump(mode="json", by_alias=True)
    if case == "workspace":
        body["surface"]["instance_id"] = wire["surface_instance_id"] = "admission-home"
    elif case == "missing":
        body["origin_work"] = wire["origin_work"] = None
    elif case in ("dirty", "selection"):
        for data in (body, wire):
            if case == "dirty":
                del data["origin_work"]["scene_saved"]
            else:
                data["origin_work"]["text_selection"] = True
    else:
        for data in (body, wire):
            data["saved_lineup"].update({"zero": {"revision": 0}, "boolean": {"revision": True},
                                         "names": {"names": ["Invented"]}}[case])
    with pytest.raises(ValidationError):
        AgentTurnRequest.model_validate(body)
    with pytest.raises(ValidationError):
        WorldQuestionIntentV1.model_validate(wire)


@pytest.mark.parametrize("surface", ["workspace", "plan"])
def test_pending_sheet_answer_cannot_replace_original_target(surface):
    body = payload(surface)
    question = uuid4()
    body["conversation_baseline"] = dict(
        expected_active_conversation_id=uuid4(), expected_pointer_revision=1,
        observed_reply_id=question, question_answer=dict(question_turn=question, action="select", key=uuid4()))
    with pytest.raises(ValidationError, match="original World question"):
        AgentTurnRequest.model_validate(body)
    del body["saved_lineup"]
    assert AgentTurnRequest.model_validate(body).world_question
