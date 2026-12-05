import json

import pytest

from application_state.agent_conversation.contextual_followup import (
    ContextualHandoffV1,
    ContextualQuestionV1,
    ContextualReplyV1,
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
