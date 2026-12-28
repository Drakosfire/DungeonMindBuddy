import json
from types import SimpleNamespace
import pytest
from application_state.agent_conversation import hybrid_action as flash


def request(*options):
    work = SimpleNamespace(
        name="requested_work",
        options=options,
        option_descriptions={k: k for k in options},
    )
    return SimpleNamespace(
        questions=[work], state=dict(surface="world", user_utterance="Check the map.")
    )


def stream(selection):
    chunk = dict(
        provider="DeepInfra",
        model=flash.MODEL,
        choices=[
            dict(
                index=0,
                finish_reason="stop",
                delta=dict(content=json.dumps(dict(selection=selection))),
            )
        ],
        usage=dict(prompt_tokens=20, completion_tokens=10),
    )
    return "data: " + json.dumps(chunk) + "\n\ndata: [DONE]\n"


def test_scoped_choice_and_replay():
    req = request("read_source", "find", "list", "discuss", "write_document")
    wire = flash.body(req)
    assert b"write_document" not in wire
    target = dict(
        action="read_source",
        document_title="Cartographer’s log",
        subject="map",
        question="Where is the map?",
    )
    result = flash.decode(stream(target))
    result.validate_menu(req, captured=wire)
    assert result.choice.target.document_title == target["document_title"]
    assert result.answers["requested_work"].selected == "read_source"
    with pytest.raises(ValueError):
        result.validate_menu(req, captured=wire + b" ")
    with pytest.raises(ValueError):
        result.model_copy(update=dict(input_tokens=80)).validate_menu(req)


def test_lineup_only_when_offered():
    vote = flash.decode(stream(dict(action="read_saved_lineup")))
    with pytest.raises(ValueError):
        vote.validate_menu(request("read_source"))
    vote.validate_menu(request("read_source", "read_saved_lineup"))


@pytest.mark.parametrize(
    "action,terms", [("find", []), ("find", ["North", "Northe"]), ("list", [])]
)
def test_terms(action, terms):
    vote = flash.decode(stream(dict(action=action, records="both", terms=terms)))
    vote.validate_menu(request("read_source", "find", "list"))
    assert vote.choice.query.terms == tuple(terms)


@pytest.mark.parametrize(
    "invalid",
    [
        dict(action="read_source"),
        dict(action="find", terms=[" "], records="both"),
        dict(action="write_document"),
        dict(action="discuss", terms=[]),
        dict(action="list", records="both", terms=[], world="another"),
    ],
)
def test_reject_invalid(invalid):
    with pytest.raises(ValueError):
        flash.decode(stream(invalid)).validate_menu(
            request("read_source", "find", "list", "discuss")
        )


def test_one_terminal_and_consistent_usage():
    wire = stream(dict(action="discuss"))
    with pytest.raises(ValueError):
        flash.decode("data: [DONE]\n" + wire)
    with pytest.raises(ValueError):
        flash.decode("data: [DONE]\n" + wire.replace("data: [DONE]", ": data: [DONE]"))
    for bad in [-1, True, "2"]:
        with pytest.raises(ValueError):
            flash.decode(
                wire.replace(
                    '"prompt_tokens": 20', '"prompt_tokens": ' + json.dumps(bad)
                )
            )
    first = json.loads(wire.splitlines()[0][6:])
    trailer = dict(first, choices=[])
    separate = lambda: (
        "data: "
        + json.dumps(first)
        + "\n\ndata: "
        + json.dumps(trailer)
        + "\n\ndata: [DONE]\n"
    )
    first["usage"] = dict(prompt_tokens=1, completion_tokens=4)
    with pytest.raises(ValueError):
        flash.decode(separate())
    first.pop("usage")
    assert flash.decode(separate()).input_tokens == 20


def test_navigation_keeps_alternatives_for_guesses():
    from apps.live_control_server.services.plan_jev_driver import named_page

    pages = [
        SimpleNamespace(handle="a", label="Field Notes"),
        SimpleNamespace(handle="b", label="Field Notes"),
    ]
    target = flash.EvidenceTarget(
        document_title="Field Notes", subject="", question="Where?"
    )
    assert named_page(target, "Check Field Notes", pages[:1], {"a"}) is pages[0]
    assert named_page(target, "Check that document", pages[:1], {"a"}) is None
    assert named_page(target, "Check Field Notes", pages, {"a", "b"}) is None
    assert named_page(target, "Check Field Notes", pages[:1], set()) is None
