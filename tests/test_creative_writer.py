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

from application_state.agent_conversation.plan_writer_output_schema import (
    native_output_format,
    ASSERTION_POLICY,
)
from application_state.agent_conversation.native_writer import SCHEMA
from application_state.agent_conversation.rules_authority_plan_packet import (
    ModelRulesFrame,
)


def discussion(**extra):
    evidence = dict(
        schema=SCHEMA,
        answer_policy=ASSERTION_POLICY,
        native_statements=dict(statements=[]),
        native_body_evidence=dict(excerpts=[]),
        native_assertions=None,
    )
    return native_output_format(
        evidence,
        ModelRulesFrame(ruleset="test", lookups=(), supports=()),
        dict(schema="dmb_world_discussion_v1", requested_work="discuss", **extra),
    )


PAIRS = [
    dict(user="Ideas?", assistant="A kite or a lantern."),
    dict(user="Keep the second.", assistant="Lantern."),
]
HISTORY = list(dialogue_messages(PAIRS, writer=True))
ANSWER = dict(
    schema=ASSERTION_POLICY,
    answer_segments=[dict(kind="discussion", text="Agreed")],
    limitations=[],
    requested_detail_gaps=[],
)
CHOICE = dict(adopted="Lantern", rejected=[], unresolved=["Maker"])
BASE_FORMAT = discussion()


def test_no_evidence_or_non_direct_extension():
    from application_state.agent_conversation.response_prompt import (
        compose_response_prompt,
    )

    cited = discussion(related_authored_pages={"pages": [{"read_id": "first"}]})
    assert cited["name"] == BASE
    with pytest.raises(ValueError, match="direct discussion"):
        answer_format(cited, HISTORY)
    with pytest.raises(ValueError, match="direct discussion"):
        compose_response_prompt(
            world_discussion=True,
            prior_dialogue=True,
            answer_schema=answer_format(BASE_FORMAT, HISTORY)["schema"],
        )


@pytest.mark.parametrize("operation", ["adopt", "correct", "withdraw", "exclude", None])
def test_proposal(operation):
    original = deepcopy(BASE_FORMAT)
    out = answer_format(BASE_FORMAT, HISTORY)
    assert BASE_FORMAT == original and out["name"] == FORMAT
    value = (
        dict(
            operation=operation,
            offer_exchange=0,
            choice=None if operation == "withdraw" else (
                dict(scene="harbor festival", avoid="lanterns") if operation == "exclude" else CHOICE
            ),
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
        dict(offer_exchange=True),
        dict(operation="save"),
        dict(operation="withdraw"),
        dict(operation="exclude"),
        dict(choice=dict(scene="harbor festival", avoid="lanterns")),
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


@pytest.mark.parametrize("index", [-1, 2])
def test_bad_reference_drops_only_the_memory(index):
    wire = {
        **ANSWER,
        "creative_decision": dict(
            operation="adopt", offer_exchange=index, choice=CHOICE
        ),
    }
    Draft202012Validator(answer_format(BASE_FORMAT, HISTORY)["schema"]).validate(wire)
    assert split(wire, format_name=FORMAT, messages=HISTORY) == (ANSWER, None)


def test_retained_creative_formats_keep_the_original_contract():
    from application_state.agent_conversation.creative_writer import (
        GUIDANCE, EXCLUSION_FORMAT, EXCLUSION_GUIDANCE, PRIOR_FORMAT, PRIOR_GUIDANCE, verified_format,
    )
    current = answer_format(BASE_FORMAT, HISTORY)
    exclusion = deepcopy(current)
    exclusion["name"] = EXCLUSION_FORMAT
    exclusion["schema"]["properties"]["creative_decision"]["anyOf"].pop()
    previous = deepcopy(exclusion)
    previous["name"] = PRIOR_FORMAT
    del previous["schema"]["properties"]["creative_decision"]["anyOf"][2]
    for fmt, instructions in ((current, GUIDANCE), (exclusion, EXCLUSION_GUIDANCE), (previous, PRIOR_GUIDANCE)):
        body = dict(text=dict(format=fmt), instructions=instructions)
        assert verified_format(BASE_FORMAT, HISTORY, body, retained=True) == fmt
        if fmt != current:
            with pytest.raises(ValueError):
                verified_format(BASE_FORMAT, HISTORY, body, retained=False)
        else:
            assert verified_format(BASE_FORMAT, HISTORY, body, retained=False) == fmt
        body["instructions"] = GUIDANCE if fmt != current else PRIOR_GUIDANCE
        with pytest.raises(ValueError):
            verified_format(BASE_FORMAT, HISTORY, body, retained=True)


@pytest.mark.parametrize("field", ["scene", "avoid"])
def test_invalid_exclusion_keeps_answer(field):
    choice = dict(scene="harbor festival", avoid="lanterns")
    choice[field] += "\x00"
    wire = dict(ANSWER, creative_decision=dict(operation="exclude", offer_exchange=0, choice=choice))
    assert split(wire, format_name=FORMAT, messages=HISTORY) == (ANSWER, None)

def test_rejection_is_distinct_from_a_positive_pick():
    from application_state.agent_conversation.creative_writer import GUIDANCE
    from application_state.agent_conversation.creative_decisions import Constraint
    assert "in the current message" in GUIDANCE and "null for no change" in GUIDANCE
    assert "without choosing anything, use constrain" in GUIDANCE
    assert "even without a prior choice" in GUIDANCE
    choice = dict(rejected=["kite"], unresolved=["maker"])
    value = dict(operation="constrain", offer_exchange=0, choice=choice)
    schema = Draft202012Validator(answer_format(BASE_FORMAT, HISTORY)["schema"])
    wire = dict(ANSWER, creative_decision=value)
    schema.validate(wire)
    base, proposal = split(wire, format_name=FORMAT, messages=HISTORY)
    assert base == ANSWER and isinstance(proposal.change, Constraint)
    for invalid in (
        dict(value, choice=CHOICE), dict(value, choice=dict(choice, rejected=[])),
        dict(value, operation="adopt"), dict(value, operation="correct"),
    ):
        wire = dict(ANSWER, creative_decision=invalid)
        assert not schema.is_valid(wire)
        assert split(wire, format_name=FORMAT, messages=HISTORY) == (ANSWER, None)
