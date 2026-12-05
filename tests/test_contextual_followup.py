import json
from uuid import UUID

import pytest

from application_state.agent_conversation.contextual_followup import (
    BoundContextualFollowupV1,
    ContextualHandoffV1,
    ContextualQuestionV1,
    ContextualReplyV1,
    build_followup_input,
    decode_contextual_followup,
)


def test_accepts_each_route_without_rewriting_proposed_work():
    reply = decode_contextual_followup(
        '{"route":"reply_user","reply":"Understood."}', message_count=3
    )
    assert isinstance(reply, ContextualReplyV1)

    question = decode_contextual_followup(
        json.dumps({
            "route": "ask_user",
            "question": "Which should I verify?",
            "options": [
                {"label": "Name", "request": "Verify the name in played records."},
                {"label": "Owner", "request": "Verify the owner in played records."},
            ],
        }),
        message_count=3,
    )
    assert isinstance(question, ContextualQuestionV1)
    assert question.options[1].request == "Verify the owner in played records."

    handoff = decode_contextual_followup(
        '{"route":"return_to_jev","request":"Check the played records.","basis":[1,3]}',
        message_count=3,
    )
    assert isinstance(handoff, ContextualHandoffV1)
    assert handoff.basis == (1, 3)


@pytest.mark.parametrize("payload", [
    '{"route":"reply_user","reply":" \\n "}',
    '{"route":"reply_user","route":"return_to_jev","reply":"Done."}',
    '{"route":"reply_user","reply":"Done.","world_id":"injected"}',
    r'{"route":"reply_user","reply":"x\u0000y"}',
    r'{"route":"reply_user","reply":"x\ud800y"}',
    '{"route":"return_to_jev","request":"Check the name.","basis":[true]}',
    '{"route":"return_to_jev","request":"Check the name.","basis":["1"]}',
    '{"route":"return_to_jev","request":"Check the name.","basis":[0]}',
    '{"route":"return_to_jev","request":"Check the name.","basis":[1,1]}',
    '{"route":"return_to_jev","request":"Check the name.","basis":[4]}',
    '{"route":"return_to_jev","request":"Check the name.","basis":[]}',
    '{"route":"write_page","request":"Change the page."}',
])
def test_rejects_invalid_authority_or_dialogue_references(payload):
    with pytest.raises(ValueError):
        decode_contextual_followup(payload, message_count=3)


@pytest.mark.parametrize("options", [
    [{"label": "Name", "request": "Research it."}],
    [
        {"label": "The name", "request": "Check the played records."},
        {"label": "  the  name  ", "request": "Check the current draft."},
    ],
    [
        {"label": "Name", "request": "Check the played records."},
        {"label": "Records", "request": "Check the played  records."},
    ],
    [
        {"label": "Café", "request": "Check the played records."},
        {"label": "Cafe\u0301", "request": "Check the current draft."},
    ],
])
def test_rejects_missing_or_indistinguishable_choices(options):
    payload = json.dumps({"route": "ask_user", "question": "Which?", "options": options})
    with pytest.raises(ValueError):
        decode_contextual_followup(payload, message_count=3)


def _build_capture(**changes):
    captured = {
        "world_id": "world-one",
        "conversation_id": UUID(int=1),
        "pointer_revision": 2,
        "turn_id": UUID(int=3),
        "original_message": "Check again",
        "history": [
            {
                "turn_id": str(UUID(int=4)),
                "user": "Which name did the played records use?",
                "assistant": "The draft has a title, but I didn't find it in the played record.",
            },
            {"turn_id": str(UUID(int=5)), "same_text_as": 0},
        ],
    }
    return build_followup_input(**(captured | changes))


def test_projects_complete_dialogue_without_host_identifiers():
    captured = _build_capture()
    projected = captured.provider_messages()
    assert projected == (
        {"role": "user", "text": "Which name did the played records use?"},
        {"role": "assistant", "text": "The draft has a title, but I didn't find it in the played record."},
        {"role": "user", "text": "Which name did the played records use?"},
        {"role": "assistant", "text": "The draft has a title, but I didn't find it in the played record."},
        {"role": "user", "text": "Check again"},
    )
    assert captured.dialogue[0].turn_id != captured.dialogue[2].turn_id


@pytest.mark.parametrize("changes", [
    {"world_id": "other-world"},
    {"conversation_id": UUID(int=2)},
    {"pointer_revision": 3},
    {"turn_id": UUID(int=6)},
    {"original_message": "Check again."},
    {"history": [
        {"turn_id": str(UUID(int=5)), "user": "A new question", "assistant": "A different answer"},
    ]},
])
def test_handoff_stays_bound_to_exact_original_capture(changes):
    captured = _build_capture()
    bound = captured.bind_result(
        '{"route":"return_to_jev","request":"Verify the name in played records.","basis":[1,5]}'
    )
    bound.require_input(captured)
    assert bound.result.request == "Verify the name in played records."
    assert captured.dialogue[-1].text == "Check again"
    with pytest.raises(ValueError):
        bound.require_input(_build_capture(**changes))


def test_last_message_alone_cannot_ground_a_contextual_handoff():
    captured = _build_capture()
    with pytest.raises(ValueError):
        captured.bind_result(
            '{"route":"return_to_jev","request":"Verify the name in played records.","basis":[5]}'
        )


@pytest.mark.parametrize("result", [
    {"route": "return_to_jev", "request": "Check the name.", "basis": [99]},
    {"route": "return_to_jev", "request": "Check the name.", "basis": [5]},
    {"route": "ask_user", "question": "Which?", "options": [
        {"label": "Name", "request": "Check the played records."},
        {"label": "Name", "request": "Check the current draft."},
    ]},
])
def test_replay_rechecks_result_even_with_correct_input_hash(result):
    captured = _build_capture()
    valid = captured.bind_result('{"route":"reply_user","reply":"Understood."}')
    replayed = BoundContextualFollowupV1.model_validate_json(json.dumps(
        {"input_sha256": valid.input_sha256, "result": result}
    ))
    with pytest.raises(ValueError):
        replayed.require_input(captured)
