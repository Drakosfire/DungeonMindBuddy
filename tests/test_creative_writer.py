"""No real GM text. The ordinary answer and optional decision validate separately."""

from copy import deepcopy

import pytest
from jsonschema import Draft202012Validator

from application_state.agent_conversation.creative_writer import (
    BASE,
    FORMAT,
    answer_format,
    split,
)
from application_state.agent_conversation.creative_decisions import Adoption, Revision
from application_state.agent_conversation.dialogue_projection import dialogue_messages

PAIRS = [
    dict(user="Ideas?", assistant="A kite or a lantern."),
    dict(user="Keep the second.", assistant="Lantern."),
]
HISTORY = list(dialogue_messages(PAIRS, writer=True))
ANSWER = dict(
    schema="test", answer_segments=[], limitations=[], requested_detail_gaps=[]
)
CHOICE = dict(adopted="Lantern", rejected=[], unresolved=["Maker"])
BASE_FORMAT = dict(
    type="json_schema",
    strict=True,
    name=BASE,
    schema=dict(
        type="object",
        properties={key: {} for key in ANSWER},
        required=list(ANSWER),
        additionalProperties=False,
    ),
)


@pytest.mark.parametrize("operation", ["adopt", "correct", "withdraw", None])
def test_proposal(operation):
    original = deepcopy(BASE_FORMAT)
    out = answer_format(BASE_FORMAT, HISTORY)
    assert BASE_FORMAT == original and out["name"] == FORMAT
    value = (
        dict(
            operation=operation,
            offer_exchange=0,
            choice=None if operation == "withdraw" else CHOICE,
        )
        if operation
        else None
    )
    wire = {**ANSWER, "creative_decision": value}
    schema = out["schema"]
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema).validate(wire)
    base, proposal = split(wire, format_name=FORMAT, messages=HISTORY)
    assert base == ANSWER and wire["creative_decision"] == value
    if not operation:
        assert proposal is None
    elif operation == "adopt":
        assert (
            isinstance(proposal.change, Adoption)
            and proposal.change.choice.adopted == "Lantern"
        )
    else:
        assert (
            isinstance(proposal.change, Revision)
            and proposal.change.operation == operation
        )
    assert split(wire, format_name=BASE, messages=HISTORY) == (wire, None)


@pytest.mark.parametrize(
    "override",
    [
        dict(offer_exchange=-1),
        dict(offer_exchange=2),
        dict(offer_exchange=True),
        dict(operation="save"),
        dict(operation="withdraw"),
        dict(choice=None),
        dict(choice={**CHOICE, "actor": "x"}),
        dict(turn_id="x"),
    ],
)
def test_invalid_memory_never_replaces_an_answer(override):
    wire = {
        **ANSWER,
        "creative_decision": dict(operation="adopt", offer_exchange=0, choice=CHOICE)
        | override,
    }
    assert not Draft202012Validator(
        answer_format(BASE_FORMAT, HISTORY)["schema"]
    ).is_valid(wire)
    assert split(wire, format_name=FORMAT, messages=HISTORY) == (ANSWER, None)


def test_only_prior_complete_pairs_are_selectable():
    assert answer_format(BASE_FORMAT, []) is BASE_FORMAT
    for invalid in (HISTORY[:-1], HISTORY[::-1]):
        with pytest.raises(ValueError):
            answer_format(BASE_FORMAT, invalid)
    with pytest.raises(ValueError):
        answer_format({**BASE_FORMAT, "name": "other"}, HISTORY)


def test_component_is_scoped_to_direct_history_and_bound_to_the_manifest():
    from application_state.agent_conversation.response_prompt import (
        compose_response_prompt,
        instruction_layers,
    )
    from application_state.agent_conversation.creative_writer import GUIDANCE

    base = deepcopy(BASE_FORMAT)
    base["schema"]["properties"]["answer_segments"] = {
        "items": {"anyOf": [{"properties": {"kind": {"const": "discussion"}}}]}
    }
    options = dict(world_discussion=True, direct_dialogue=True, prior_dialogue=True)
    prior = compose_response_prompt(**options, answer_schema=base["schema"])
    schema = answer_format(base, HISTORY)["schema"]
    prompt = compose_response_prompt(**options, answer_schema=schema)
    assert prompt.components[:-1] == prior.components
    assert prompt.instructions == prior.instructions + "\n\n" + GUIDANCE
    assert (
        instruction_layers(prompt.manifest(), prompt.instructions)[-1]["name"]
        == "creative_decision"
    )
    with pytest.raises(ValueError, match="earlier exchange"):
        compose_response_prompt(
            world_discussion=True, direct_dialogue=True, answer_schema=schema
        )
