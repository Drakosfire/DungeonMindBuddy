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
    assert named_page(target, "Check Field Notesbook", pages[:1], {"a"}) is None
    assert named_page(target, "Check MyField Notes", pages[:1], {"a"}) is None

    pages[1].label = "Ash"
    assert named_page(target, "In Ashford, compare Ash and Field Notes", pages, {"a", "b"}) is None
    pages[1].label = "Field Notes Archive"
    assert named_page(target, "Check Field Notes Archive", pages, {"a", "b"}) is None


def test_disconnect_captures_first_chunk(monkeypatch):
    import asyncio
    import httpx
    from generationengine.dispatch_observation import observe_dispatch
    from apps.live_control_server.services.flash_transport import (
        Prepared,
        Transport,
        URL,
    )

    class Interrupted(httpx.AsyncByteStream):
        async def __aiter__(self):
            yield b"data: {"
            raise httpx.ReadError("lost stream")

    async def response(self, request):
        return httpx.Response(200, request=request, stream=Interrupted())

    events = []
    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", response)
    controller = SimpleNamespace(authorize=lambda req: True, record=lambda event: True)

    async def exercise():
        async with Transport(controller, Prepared(b"{}")) as transport:
            with pytest.raises(httpx.ReadError):
                await transport.handle_async_request(
                    httpx.Request("POST", URL, content=b"{}")
                )

    with observe_dispatch(events.append):
        asyncio.run(exercise())
    assert [e.body for e in events if e.phase == "chunk"] == [b"data: {"]
    assert events[-1].phase in ("interrupted", "outcome_unknown")


@pytest.mark.parametrize("message", ["Actually list every page title.", "Pages only, exclude statblocks."])
def test_catalog_scope_is_explicit_in_typed_action(message):
    req = request("read_source", "find", "list")
    req.state.update(
        completed_exchanges=[dict(earlier_request="List statblocks", earlier_reply="None")],
        user_utterance=message,
    )
    wire = json.loads(flash.body(req))
    choices = wire["response_format"]["json_schema"]["schema"]["properties"]["selection"]["anyOf"]
    catalog, = [x["properties"] for x in choices if "records" in x["properties"]]
    assert catalog["records"]["enum"] == ["pages", "statblocks", "both"]
    assert "character sheet pages" in catalog["records"]["description"]
    assert "unresolved" in catalog["terms"]["description"]
    assert json.loads(wire["messages"][-1]["content"]) == req.state
    assert "correction overrides prior scope" in wire["messages"][0]["content"]
    assert "Apply exclusions first" in wire["messages"][0]["content"]


def test_scope_union_and_unresolved_identity_have_distinct_local_queries():
    req = request("find", "list", "read_source")
    wire = flash.body(req)
    for action, records, terms in (
        ("find", "both", ["Silver Owl"]),
        ("find", "both", []),
        ("list", "pages", ["Tower"]),
    ):
        result = flash.decode(stream(dict(action=action, records=records, terms=terms)))
        result.validate_menu(req, captured=wire)
        assert result.choice.query.records == records
        assert result.choice.query.terms == tuple(terms)


def test_history_is_a_restricted_read_and_old_wire_cannot_offer_it():
    req = request("read_source", "read_saved_work_and_source", "find")
    ordinary = dict(action="read_source", subject="captain", question="Who?", document_title="")
    historical = dict(ordinary, recap_memory=dict(campaign_id="north", session=4, boundary="before"))
    result = flash.decode(stream(historical))
    wire = flash.body(req)
    old = flash.body(req, historical=False)
    assert b"recap_memory" in wire and b"recap_memory" not in old
    result.validate_menu(req, captured=wire)
    assert result.choice.target.model_dump()["recap_memory"] == historical["recap_memory"]
    flash.decode(stream(ordinary)).validate_menu(req, captured=old)
    with pytest.raises(ValueError):
        result.validate_menu(req, captured=old)
    for change in [dict(action="read_saved_work_and_source"), dict(document_title="current"), dict(recap_memory=None)]:
        with pytest.raises(ValueError):
            flash.resolve(json.dumps(dict(selection=historical | change)), flash.menu(req))


def test_recap_guidance_is_local_to_the_historical_read_and_replays():
    req = request("find", "list", "read_source")
    req.state["user_utterance"] = "What was known in north through session 4?"
    current = json.loads(flash.body(req))
    ordinary = json.loads(flash.body(req, historical=False))
    branch = current["response_format"]["json_schema"]["schema"]["properties"]["selection"]["anyOf"].pop()
    assert current == ordinary
    assert "Before excludes" in branch["properties"]["recap_memory"]["description"]
    selection = dict(action="read_source", subject="captain", question="Who?", document_title="",
                     recap_memory=dict(campaign_id="north", session=4, boundary="through"))
    result = flash.decode(stream(selection))
    previous = flash._body(req, historical=True, shared_guidance=True)
    assert b"north-c2" in previous and b"north-c2" not in flash.body(req)
    for wire in (previous, flash.body(req)):
        result.validate_menu(req, captured=wire)
        with pytest.raises(ValueError, match="Changed Flash request"):
            result.validate_menu(req, captured=wire.replace(b"Before excludes", b"Before includes"))
