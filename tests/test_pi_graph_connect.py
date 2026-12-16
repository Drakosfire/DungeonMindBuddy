"""OM03 boundary controls. Synthetic Jev is not a benchmark pass."""
import json
from uuid import uuid4

import httpx2
import pytest

from apps.live_control_server.services import conversation_graph_write as chat
from apps.live_control_server.services import pi_graph_connect as connect
from apps.live_control_server.services import native_graph_explorer as graph
from tests.test_saved_turn_recovery import world_chat  # noqa: F401
from tests.test_plan_jev_dispatch import plan_adapter  # noqa: F401
from tests.test_agent_build_governed_graph import build_case  # noqa: F401
from tests.test_agent_turn_service import _pinned_plan_request
from tests.test_native_graph_explorer import explorer, recap_lane, _seed_objects, _read  # noqa: F401

SAVE = "Elira Vale leads the Northern Watch. Save that relationship."


ADD = "Create Corvin Vale without any connections"


class Wire(httpx2.AsyncBaseTransport):
    def __init__(self, selected="graph_connect"):
        self.selected = selected
        self.calls = 0

    async def handle_async_request(self, request):
        self.calls += 1
        body = json.loads(request.content)
        if "action" not in body["questions"]:
            choices = {"operation": "graph_connect", "requested_work": "graph_connect",
                       "source_use": "conversation_only", "source_need": "anchored"}
            assert "graph_connect" in body["questions"].get("requested_work", body["questions"].get("operation"))["criteria"]
            return httpx2.Response(200, request=request, json={"model": body["model"],
                "usage": {"input_tokens": 132, "output_tokens": 14},
                "answers": {name: {"type": "choice", "choice": choices[name], "confidence": 1,
                    "probabilities": {k: float(k == choices[name]) for k in question["criteria"]}}
                    for name, question in body["questions"].items()}})
        labels = body["questions"]["action"]["criteria"]
        if "graph_create_and_connect" in labels:
            fields = {"request", "new_name", "new_kind", "relationship", "new_object_end"}
            if "Also link" in body["state"]["request"]:
                fields.add("additional_relationship_from_new_object")
                assert body["state"]["additional_relationship_from_new_object"] == "smuggler at"
            assert set(body["state"]) == fields
            assert set(labels) == {"graph_create_and_connect", "discuss", "clarify"}
        elif body["state"]["request"] == ADD:
            assert body["state"] == {"request": ADD, "name":"Corvin Vale", "existing_kinds_sharing_last_word": ["person"]}
            assert set(labels) == {"add_person", "add_location", "discuss", "clarify"}
        else:
            assert body["state"] == dict(request=SAVE, objects={"a":"Elira Vale","b":"Northern Watch"},
                                         previous_user_messages=[])
            if "connect" in labels:
                assert set(labels) == {"connect", "discuss", "page", "advice"}
            else:
                assert "Elira Vale → leads → Northern Watch" in labels.values()
                assert "Northern Watch → leads → Elira Vale" in labels.values()
        selected = self.selected
        if body["state"]["request"] == SAVE and selected in {"graph_connect", "clarify"}:
            if "connect" in labels:
                selected = "connect"
            elif selected == "graph_connect":
                selected = next(k for k, text in labels.items() if text == "Elira Vale → leads → Northern Watch")
            else:
                selected = "none"
        choices = {"action": selected, "endpoints": "ab", "wording": "describe"}
        return httpx2.Response(200, request=request, json={"model": body["model"],
            "usage": {"input_tokens": 132, "output_tokens": 14},
            "answers": {name: {"type": "choice", "choice": choices[name], "confidence": 1,
                "probabilities": {k: float(k == choices[name]) for k in question["criteria"]}}
                for name, question in body["questions"].items()}})


def command(message=SAVE):
    return chat.command_for_turn(_pinned_plan_request().model_copy(update=dict(message=message)))


@pytest.mark.parametrize("message", ["What if Elira led the Northern Watch?", "Who leads the Northern Watch?",
    "Don't connect Elira to Northern Watch as leads.", f'“{SAVE}”', "If true, " + SAVE, "Example: " + SAVE])
def test_discussion_never_enters_mutation_path(message):
    assert command(message) is None


@pytest.mark.parametrize("choice,scope", [
    ("inspect_relationship", "other_source_lookup"), ("how_to_connect", "anchored"),
])
def test_saved_build_relationship_scope_ignores_inactive_source_vote(choice, scope):
    from types import SimpleNamespace
    from application_state.agent_conversation import build_intentional_response as build

    action = SimpleNamespace(
        shared_saved_page_ballot=True, intent=SimpleNamespace(build_draft_context_sha256="a"*64),
        requested_work_menu_sha256=build.WORLD_MENU, image_move_capture=None, related_page_catalog=None,
    )
    execution = SimpleNamespace(policy=SimpleNamespace(action=action), events=())
    question = build.opening_discussion_source_question(saved_page_scope=True)
    request = {"questions": {"source_need": question}}
    response = {"answers": {
        "requested_work": {"selected": choice},
        "source_need": {"selected": "anchored",
                        "probabilities": {k: float(k == "anchored") for k in question["criteria"]}},
    }}
    assert build.opening_discussion_scope(execution, request, response, "discuss") == scope


@pytest.mark.parametrize("share,expected", [(0.31, "discuss"), (0.5, "discuss"), (0.81, "graph_connect")])
def test_shared_opening_split_vote_never_creates_another_effect(share, expected):
    from application_state.agent_conversation.surface_action_catalog import conversation_work
    votes = {"graph_connect": share, "discuss": (1-share)/3,
             "how_to_connect": (1-share)/3, "inspect_relationship": (1-share)/3}
    assert conversation_work("graph_connect", votes) == expected
    assert conversation_work("discuss", votes) == "discuss"
    assert conversation_work("graph_connect", None) == "discuss"


def test_complete_connect_ignores_unrelated_prior_label_spans(explorer, monkeypatch):
    monkeypatch.setenv("TYPESAFE_JEV_API_KEY", "synthetic-only")
    _seed_objects(explorer, person="Elira Vale", location="Northern Watch")
    prior = "Please give me a short overview of the political situation across all three coastal provinces."
    request = connect.ConnectRequest(SAVE, (
        dict(role="user", content=prior), dict(role="assistant", content="The provinces are at peace."),
    ))
    wire = Wire()
    result = chat.execute(request, principal=explorer.principal, world_id="managed", turn_id=str(uuid4()),
                          trace=None, transport=wire, calls=[], renew=lambda: None)
    assert isinstance(result, chat.CommittedGraphWrite)
    assert result.receipt.assertion_id and wire.calls == 2


@pytest.mark.parametrize("choice", ["graph_connect", "clarify", "discuss", "page", "advice"])
def test_named_pi_connect_and_recover(explorer, monkeypatch, choice):
    monkeypatch.setenv("TYPESAFE_JEV_API_KEY", "synthetic-only")
    ids = _seed_objects(explorer, person="Elira Vale", location="Northern Watch")
    before = _read(explorer).json()["graph"]
    turn = dict(principal=explorer.principal, world_id="managed", turn_id=str(uuid4()))
    wire, calls, renewed = Wire(choice), [], []
    context = dict(trace=None, transport=wire, calls=calls, renew=lambda: renewed.append(True))
    request = connect.ConnectRequest(SAVE)
    assert isinstance(request, connect.ConnectRequest)
    if choice != "graph_connect":
        assert chat.execute(request, **turn, **context) == connect.GraphConnect.declined
        assert _read(explorer).json()["graph"] == before
        assert wire.calls == (2 if choice == "clarify" else 1)
        return
    confirm = graph.confirm

    def lose(*args):
        assert confirm(*args)["status"] == "committed"
        raise graph.NativeGraphExplorerError("lost", "lost", 503)

    monkeypatch.setattr(graph, "confirm", lose)
    with pytest.raises(chat.GraphWriteUnverified, match="original operation"):
        chat.execute(request, **turn, **context)
    reply = chat.recover_committed(request, **turn)
    assert reply == chat.execute(request, **turn, **context)
    assert wire.calls == len(calls) == 2 and len(renewed) == 4
    after = _read(explorer).json()["graph"]
    assert after["nodes"] == before["nodes"]
    edge, = after["edges"]
    assert (edge["source_id"], edge["predicate"], edge["target_id"]) == (ids["alice"], "leads", ids["tower"])
    assert reply.receipt.node_id == ids["alice"] and reply.receipt.assertion_id == edge["id"]
    assert "already exists" in chat.execute(request, **(turn | dict(turn_id=str(uuid4()))), **context)
    assert _read(explorer).json()["graph"] == after


def test_unconfirmed_operation_keeps_one_invocation_and_no_assertion(explorer, monkeypatch):
    monkeypatch.setenv("TYPESAFE_JEV_API_KEY", "synthetic-only")
    _seed_objects(explorer, person="Elira Vale", location="Northern Watch")
    events, confirmations, wire = [], [], Wire()
    def uncertain(identity, principal):
        confirmations.append(identity)
        return {"status": "unknown"}

    monkeypatch.setattr(graph, "confirm", uncertain)
    monkeypatch.setattr(graph, "operation", lambda *_, **kwargs: {"status": "unknown" if confirmations else "not_found"})
    key = str(uuid4())
    for _ in range(2):
        with pytest.raises(chat.GraphWriteUnverified):
            chat.execute(connect.ConnectRequest(SAVE), principal=explorer.principal, world_id="managed", turn_id=key,
                         trace=None, transport=wire, calls=[], renew=lambda: None, observe=events.append)
    assert len(confirmations) == 1 and wire.calls == 2
    actions = [event for event in events if event["kind"] == "pi_action"]
    assert [event["stage"] for event in actions] == ["selected", "invoked", "unknown", "unknown"]
    assert all(event["assertion_id"] is None for event in actions)


@pytest.mark.parametrize("fact", ["b_patron_of", "none", "missing"])
def test_connect_binding_from_ordinary_language(explorer, monkeypatch, fact):
    """Exercise the effect boundary directly. Discovery is a separate browser gate."""
    monkeypatch.setenv("TYPESAFE_JEV_API_KEY", "synthetic-only")
    ids = _seed_objects(explorer, person="Zara", location="Harbor")
    message = "Add a connection between Harbor and Zara that Zara is Harbor’s patron."
    if fact == "missing":
        message = "Connect Zara to Missing Watch as harbor."

    class Select(httpx2.AsyncBaseTransport):
        async def handle_async_request(self, request):
            body = json.loads(request.content)
            assert body["state"] == dict(request=message, objects={"a":"Harbor","b":"Zara"},previous_user_messages=[])
            criteria = body["questions"]["action"]["criteria"]
            if "connect" in criteria:
                selected = {"action": "connect", "wording": "describe", "endpoints": "missing" if fact == "missing" else "ab"}
            else:
                assert fact != "missing"
                key = next(k for k, text in criteria.items() if text == "Zara → patron of → Harbor")
                selected = {"action": key if fact == "b_patron_of" else "none"}
            assert set(body["questions"]) == set(selected)
            return httpx2.Response(200, request=request, json={"model": body["model"],
                "usage": {"input_tokens": 132, "output_tokens": 14},
                "answers": {name: {"type": "choice", "choice": selected[name], "confidence": 1,
                    "probabilities": {k: float(k == selected[name]) for k in question["criteria"]}}
                    for name, question in body["questions"].items()}})

    before = _read(explorer).json()["graph"]
    turn = dict(principal=explorer.principal, world_id="managed", turn_id=str(uuid4()))
    calls, events = [], []
    context = dict(trace=None, transport=Select(), calls=calls, renew=lambda: None, observe=events.append)
    request = connect.ConnectRequest(message)
    reply = chat.execute(request, **turn, **context)
    after = _read(explorer).json()["graph"]
    if fact == "missing":
        assert "couldn't match both names" in reply and before == after
        assert [e["stage"] for e in events if e["kind"] == "pi_action"] == ["clarify"]
    elif fact == "none":
        assert reply == connect.GraphConnect.declined and before == after
        assert [e["stage"] for e in events if e["kind"] == "pi_action"] == ["clarify"]
    else:
        assert chat.execute(request, **turn, **context) == reply
        edge, = after["edges"]
        assert edge == dict(source_id=ids["alice"], target_id=ids["tower"],
                            predicate="patron_of", id=reply.receipt.assertion_id)
        assert before["nodes"] == after["nodes"]
    assert len(calls) == (1 if fact == "missing" else 2)
    attempts = {e["provider_attempt_id"] for e in events if e["kind"] == "provider_call"}
    assert len(attempts) == len(calls)


def test_binding_requires_independent_mentions_and_keeps_long_labels():
    view = dict(nodes=[dict(id=name, presentation=dict(recorded_names=[name]))
                       for name in ("Mary Jane", "Jane", "Tower", "Jane Smith")],
                completeness={}, capabilities=dict(connect=True, allowed_predicates=[], allows_custom_predicates=True))
    assert isinstance(connect.bind("Connect Mary Jane to Missing as led by.", view), str)
    assert "overlap" in connect.bind("Connect Mary Jane Smith to Tower as leader.", view)
    binding = connect.bind("Connect Mary Jane to Tower as acting head of security for.", view)
    assert binding.ids == ("Mary Jane", "Tower")
    assert "acting_head_of_security_for" in binding.predicates
    view["nodes"].pop()
    assert connect.bind("Jane leads Mary Jane. Save that relationship.", view).ids == ("Jane", "Mary Jane")


@pytest.mark.parametrize("dash", ["-", "‐", "‑", "–"])
def test_hyphenated_identity_is_not_two_names(dash):
    view = dict(nodes=[dict(id=name, presentation=dict(recorded_names=[name]))
                       for name in ("Mira", "Jane", "Tower")],
                completeness={}, capabilities=dict(connect=True, allowed_predicates=[], allows_custom_predicates=True))
    compound = f"Mira{dash}Jane"
    message = f"Connect {compound} to Tower as led by."
    assert isinstance(connect.bind(message, view), str)
    view["nodes"].append(dict(id="full", presentation=dict(recorded_names=[compound])))
    assert connect.bind(message, view).ids == ("full", "Tower")


@pytest.mark.parametrize("answer,adjacent,expected", [
    ("Elira Vale.", True, "Elira Vale"),
    ("I meant Elira Reed, thanks.", True, "Elira Reed"),
    ("Elira Reed and Elira Vale", True, "alternatives"),
    ("Elira Reed-Smith", True, None),
    ("Someone else.", True, None),
    ("Elira Reed", False, None),
])
def test_clarified_endpoint_is_never_a_label(answer, adjacent, expected, monkeypatch):
    import asyncio

    view = dict(nodes=[dict(id=name, presentation=dict(recorded_names=[name]))
                       for name in ("Elira Reed", "Elira Vale", "Northern Watch", "Other")],
                completeness={}, capabilities=dict(connect=True, allowed_predicates=[], allows_custom_predicates=True))
    prior = "Connect Northern Watch to Elira as led by."
    question = connect.bind(prior, view)
    dialogue = (dict(role="user", content=prior), dict(role="assistant", content=question))
    command = connect.ConnectRequest(answer, dialogue, lambda: adjacent)
    binding, _ = connect.bind_conversation(command, view, (prior,))
    if expected == "alternatives":
        assert binding.competing_question == question
        assert set(binding.pairs) == binding.original_pairs
        assert len(binding.pairs) == 2
        return
    if not expected:
        assert binding == question
        return
    assert binding.ids == (expected, "Northern Watch")
    assert "elira" not in binding.predicates
    action = connect.GraphConnect({}, binding, None, None, lambda: None, None, [], previous_user_messages=(prior,))

    async def decide(request):
        assert request.state["previous_user_messages"] == []
        assert request.state["request"] == prior
        question, = request.questions
        options = question.option_descriptions
        assert not any("→ elira →" in text for text in options.values())
        return {"action": next(k for k, text in options.items() if text == f"Northern Watch → led by → {expected}")}

    monkeypatch.setattr(action, "decide", decide)
    args = asyncio.run(action.selection(answer, dict(action="connect", endpoints="ab", wording="literal", source="b")))
    assert args == dict(source="b", target="a", predicate="led_by")


@pytest.mark.parametrize("other,answer,expected", [
    ("Elira", "Elira Vale.", ("Elira Vale", "Northern Watch")),
    ("Elira Reed", "Elira Vale rather than Elira Reed.", ("Elira Vale", "Northern Watch")),
    ("Elira Reed", "Undecided between Elira Vale and Elira Reed.", None),
    ("Elira Reed", "Instead connect Elira Vale to Elira Reed as sibling.", ("Elira Reed", "Elira Vale")),
    (None, "Elira Vale.", None),
    ("Elira Reed", "Connect Other to Northern Watch as guards.", ("Northern Watch", "Other")),
])
def test_clarification_execution_offer(monkeypatch, other, answer, expected):
    from types import SimpleNamespace
    prior = "Connect Elira to Northern Watch as leads."
    dialogue = (dict(role="user", content=prior), dict(role="assistant", content="Which Elira?"))
    command = connect.ConnectRequest(answer, dialogue, lambda: True)
    view = dict(nodes=[dict(id=name, presentation=dict(recorded_names=[name]))
                       for name in ("Elira Vale", other, "Northern Watch", "Other") if name],
                completeness={}, capabilities=dict(connect=True, allowed_predicates=[], allows_custom_predicates=True))
    monkeypatch.setattr(connect, "reconcile", lambda *args: None)
    monkeypatch.setattr(graph, "action_candidates", lambda *args: {"graph": view})
    offers = []

    async def inspect(action, **kwargs):
        if action.binding.competing_question:
            opening = action.decision(answer).questions[0]
            assert {"clarify", "connect"} <= set(opening.options)
            assert action.previous_user_messages == (prior,)
            if expected is None:
                assert await action.selection(answer, dict(action="clarify")) is None
                assert "Which" in action.declined
                offers.append(None)
                return
            choices = action.endpoint_choices()
            assert choices == {"ab": ("Elira Reed", "Elira Vale"), "ac": ("Elira Reed", "Northern Watch"),
                               "bc": ("Elira Vale", "Northern Watch")}
            pair = next(key for key, ids in choices.items() if ids == expected)
            completion = pair == "bc"

            async def decide(request):
                question, = request.questions
                labels = question.option_descriptions
                assert request.state["previous_user_messages"] == []
                assert request.state["request"] == (prior if completion else answer)
                assert tuple(request.state["objects"].values()) == expected
                fact = "Elira Vale → leads → Northern Watch" if completion else "Elira Vale → sibling → Elira Reed"
                assert not any(("sibling" if completion else "leads") in text for text in labels.values())
                return {"action": next(key for key, text in labels.items() if text == fact)}

            monkeypatch.setattr(action, "decide", decide)
            args = await action.selection(answer, dict(action="connect", endpoints=pair, wording="literal", replacement_wording="literal", source="b"))
            assert args["predicate"] == ("leads" if completion else "sibling")
            offers.append(choices[pair])
        else:
            offers.append(action.binding.ids)
        assert "elira" not in action.binding.predicates

    monkeypatch.setattr(connect.pi_world_loop, "run_loop", inspect)
    connect.execute(command, SimpleNamespace(managed_world_id="world"), None,
                    renew=lambda: None, trace=None, calls=[], transport=None)
    assert offers == ([expected] if other else [])


@pytest.mark.parametrize("answer", [
    "Elira Vale rather than Rowan Vale.", "Elira Vale, not Rowan Vale.",
    "Elira Vale, not Rowan Vale, for Nolan Vale.",
])
def test_clarified_surname_can_also_belong_to_fixed_endpoint(answer):
    view = dict(nodes=[dict(id=name, presentation=dict(recorded_names=[name]))
                       for name in ("Rowan Vale", "Elira Vale", "Nolan Vale")],
                completeness={}, capabilities=dict(connect=True, allowed_predicates=[], allows_custom_predicates=True))
    prior = "Connect Vale to Nolan Vale as sibling."
    dialogue = (dict(role="user", content=prior), dict(role="assistant", content="Which Vale?"))
    command = connect.ConnectRequest(answer, dialogue, lambda: True)
    options, _ = connect.bind_conversation(command, view, (prior,))
    assert options.original_pairs == {("Elira Vale", "Nolan Vale"), ("Nolan Vale", "Rowan Vale")}
    for pair in options.original_pairs:
        assert "sibling" in options.pairs[pair]
        assert "rather_than" not in options.pairs[pair]


@pytest.mark.parametrize("answer", ["Elira Vale, for Northern Watch.", "Elira Vale, for Northern Watch as director."])
def test_repeated_fixed_name_preserves_the_original_pair_and_label(answer):
    view = dict(nodes=[dict(id=name, presentation=dict(recorded_names=[name]))
                       for name in ("Elira Reed", "Elira Vale", "Northern Watch")],
                completeness={}, capabilities=dict(connect=True, allowed_predicates=[], allows_custom_predicates=True))
    prior = "Connect Northern Watch to Elira as led by."
    dialogue = (dict(role="user", content=prior), dict(role="assistant", content="Which Elira?"))
    command = connect.ConnectRequest(answer, dialogue, lambda: True)
    options, _ = connect.bind_conversation(command, view, (prior,))
    pair = ("Elira Vale", "Northern Watch")
    assert options.original_pairs == set(options.pairs) == {pair}
    assert "led_by" in options.pairs[pair] and "director" not in options.pairs[pair]
    assert ("director" in options.revised_labels) == ("director" in answer)


def test_direction_change_with_same_label_uses_the_reply_source(monkeypatch):
    import asyncio

    view = dict(nodes=[dict(id=name, presentation=dict(recorded_names=[name]))
                       for name in ("Elira Reed", "Elira Vale", "Northern Watch")],
                completeness={}, capabilities=dict(connect=True, allowed_predicates=[], allows_custom_predicates=True))
    prior = "Connect Elira to Northern Watch as reports to."
    answer = "Instead connect Northern Watch to Elira Vale as reports to."
    dialogue = (dict(role="user", content=prior), dict(role="assistant", content="Which Elira?"))
    command = connect.ConnectRequest(answer, dialogue, lambda: True)
    binding, history = connect.bind_conversation(command, view, (prior,))
    action = connect.GraphConnect({}, binding, None, None, lambda: None, None, [], previous_user_messages=history)

    async def decide(request):
        options = request.questions[0].option_descriptions
        assert all(text.startswith("Northern Watch →") for key, text in options.items() if key != "none")
        return {"action": next(k for k, text in options.items() if "→ reports to →" in text)}

    monkeypatch.setattr(action, "decide", decide)
    args = asyncio.run(action.selection(answer, dict(action="connect", endpoints="ab", source="b", wording="literal")))
    assert args == dict(source="b", target="a", predicate="reports_to")


@pytest.mark.parametrize("collision", [False, True])
@pytest.mark.parametrize("inverse", [False, True])
def test_clarification_can_replace_role_without_offering_the_superseded_label(monkeypatch, collision, inverse):
    import asyncio

    view = dict(nodes=[dict(id=name, presentation=dict(recorded_names=[name]))
                       for name in ("Rowan Vale", "Elira Vale", "Old Mill")],
                completeness={}, capabilities=dict(connect=True, allowed_predicates=[], allows_custom_predicates=True))
    if collision:
        view["nodes"].append(dict(id="Captain", presentation=dict(recorded_names=["Captain"])))
    prior = "Connect Old Mill to Vale as led by." if inverse else "Connect Vale to Old Mill as caretaker."
    answer = "Elira Vale, change the relationship to reports to." if inverse else "Elira Vale, but as captain instead."
    label = "reports_to" if inverse else "captain"
    dialogue = (dict(role="user", content=prior), dict(role="assistant", content="Which Vale?"))
    command = connect.ConnectRequest(answer, dialogue, lambda: True)
    binding, history = connect.bind_conversation(command, view, (prior,))
    action = connect.GraphConnect({}, binding, None, None, lambda: None, None, [], previous_user_messages=history)
    pair = next(key for key, ids in action.endpoint_choices().items() if ids == ("Elira Vale", "Old Mill"))
    if collision and not inverse:
        assert ("Captain", "Elira Vale") in binding.pairs
        assert "captain" not in binding.pairs["Captain", "Elira Vale"]
    opening = {q.name: q for q in action.decision(answer).questions}
    assert f"revise_{pair}" in opening["endpoints"].options
    assert label in action.offer["choices"]["predicate"]
    assert "elira" not in binding.revised_labels
    source, target = pair[::-1] if inverse else pair
    names = opening["source"].option_descriptions
    assert names[source] == ("Old Mill" if inverse else "Elira Vale")
    answers = dict(action="connect", endpoints=f"revise_{pair}", wording="literal")
    if collision and not inverse:
        replacement = next(key for key, ids in action.endpoint_choices().items() if "Captain" in ids)
        assert f"revise_{replacement}" not in opening["endpoints"].options
        for candidate in names:
            assert asyncio.run(action.selection(answer, dict(answers, endpoints=f"revise_{replacement}", source=candidate))) is None
            assert action.declined == binding.competing_question
    for invalid in set(names) - set(pair):
        assert asyncio.run(action.selection(answer, dict(answers, source=invalid))) is None

    async def decide(request):
        question, = request.questions
        assert request.state["request"] == answer
        assert request.state["previous_user_messages"] == [prior]
        options = question.option_descriptions
        assert all(text.startswith(names[source] + " → ") and text.endswith(" → " + names[target])
                   for key, text in options.items() if key != "none")
        assert not any("caretaker" in text or "led by" in text for text in options.values())
        return {"action": next(k for k, text in options.items() if f"→ {label.replace('_', ' ')} →" in text)}

    monkeypatch.setattr(action, "decide", decide)
    args = asyncio.run(action.selection(answer, dict(answers, source=source)))
    assert args == dict(source=source, target=target, predicate=label)
    with pytest.raises(ValueError, match="Unbound directed relationship"):
        action.request(dict(args, predicate="caretaker"))


def test_extra_participant_prevents_saving_an_inconsistent_pair():
    import asyncio

    view = dict(nodes=[dict(id=f"private-{name}", presentation=dict(recorded_names=[name]))
                       for name in ("Mira", "Myra", "Weaver")],
                completeness={}, capabilities=dict(connect=True, allowed_predicates=[], allows_custom_predicates=True))
    prior = "Connect Mira and Weaver, since Myra is Weaver’s patron."
    binding = connect.bind(prior, view)
    action = connect.GraphConnect({}, binding, None, None, lambda: None, None, [])
    opening = action.decision(prior)
    assert "private-" not in str(opening)
    assert {q.name for q in opening.questions if q.name.startswith("mention_")} == {
        "mention_a", "mention_b", "mention_c",
    }
    for pair in action.endpoint_choices():
        answers = dict(action="connect", endpoints=pair, wording="describe",
                       mention_a="object", mention_b="object", mention_c="object")
        assert asyncio.run(action.selection(prior, answers)) is None
        assert all(name in action.declined for name in binding.names)
    dialogue = (dict(role="user", content=prior), dict(role="assistant", content=action.declined))
    for repeat in (prior, "Instead connect Myra and Weaver since Mira is Weaver’s patron."):
        repeated, history = connect.bind_conversation(
            connect.ConnectRequest(repeat, dialogue, lambda: True), view, (prior,))
        assert repeated.check_mentions and not history
    correction, _ = connect.bind_conversation(
        connect.ConnectRequest("Myra, as captain instead.", dialogue, lambda: True), view, (prior,))
    assert "captain" in correction.revised_labels and "myra" not in correction.revised_labels
    for name in binding.names[:2]:
        answer = f"I meant {name}."
        command = connect.ConnectRequest(answer, dialogue, lambda: True)
        resolved, history = connect.bind_conversation(command, view, (prior,))
        assert history == (prior,)
        assert len(resolved.pairs) == 2
        assert all(f"private-{name}" in pair for pair in resolved.pairs)
        assert not resolved.check_mentions
        ordinary, _ = connect.bind_conversation(
            connect.ConnectRequest(answer, dialogue, lambda: False), view, (prior,)
        )
        assert ordinary.check_mentions and not ordinary.original_pairs


@pytest.mark.parametrize("reverse", [False, True])
def test_described_fact_resolves_direction_with_the_predicate(monkeypatch, reverse):
    import asyncio

    view = dict(nodes=[dict(id=name, presentation=dict(recorded_names=[name]))
                       for name in ("Zara", "Zora", "Harbor")],
                completeness={}, capabilities=dict(connect=True, allowed_predicates=[], allows_custom_predicates=True))
    prior = "Connect Zara and Harbor, since Zora is Harbor’s patron."
    dialogue = (dict(role="user", content=prior), dict(role="assistant", content="Which names?"))
    answer = "Zora both times, but reverse the direction." if reverse else "I meant Zora both times."
    binding, history = connect.bind_conversation(connect.ConnectRequest(answer, dialogue, lambda: True), view, (prior,))
    action = connect.GraphConnect({}, binding, None, None, lambda: None, None, [], previous_user_messages=history)
    assert binding.revised_labels

    async def decide(request):
        question, = request.questions
        labels = question.option_descriptions
        assert request.state["request"] == prior
        assert request.state["clarification"] == answer
        assert {"Harbor → patron of → Zora", "Zora → patron of → Harbor"} <= set(labels.values())
        fact = "Harbor → patron of → Zora" if reverse else "Zora → patron of → Harbor"
        return {"action": next(key for key, text in labels.items() if text == fact)}

    monkeypatch.setattr(action, "decide", decide)
    args = asyncio.run(action.selection(answer, dict(action="connect", endpoints="ac", wording="describe", source="a")))
    assert args == dict(source="a" if reverse else "c", target="c" if reverse else "a", predicate="patron_of")


def test_replacing_a_conflicting_fact_cannot_reuse_the_previous_label(monkeypatch):
    import asyncio

    view = dict(nodes=[dict(id=name, presentation=dict(recorded_names=[name]))
                       for name in ("Mira", "Myra", "Weaver")],
                completeness={}, capabilities=dict(connect=True, allowed_predicates=[], allows_custom_predicates=True))
    prior = "Connect Mira and Weaver, since Myra is Weaver’s patron."
    dialogue = (dict(role="user", content=prior), dict(role="assistant", content="Which names?"))
    answer = "Instead connect Myra to Mira as sibling."
    command = connect.ConnectRequest(answer, dialogue, lambda: True)
    binding, history = connect.bind_conversation(command, view, (prior,))
    action = connect.GraphConnect({}, binding, None, None, lambda: None, None, [], previous_user_messages=history)
    options = {q.name: q.options for q in action.decision(answer).questions}["endpoints"]
    assert {key for key in options if key.startswith("replace_")} == {"replace_ab"}
    assert "replacement_wording" in {q.name for q in action.decision(answer).questions}

    async def decide(request):
        question, = request.questions
        assert request.state["request"] == answer
        assert not request.state["previous_user_messages"]
        assert not any("patron" in label for label in question.option_descriptions.values())
        return {"action": next(k for k, label in question.option_descriptions.items() if label == "Myra → sibling → Mira")}

    monkeypatch.setattr(action, "decide", decide)
    args = asyncio.run(action.selection(answer, dict(action="connect", endpoints="replace_ab", wording="describe", replacement_wording="literal")))
    assert args == dict(source="b", target="a", predicate="sibling")
    assert set(action.binding.pairs) == {("Mira", "Myra")}


def test_role_name_is_available_only_on_independent_pairs(monkeypatch):
    import asyncio

    view = dict(nodes=[dict(id=key, presentation=dict(recorded_names=[name]))
                       for key, name in (("person", "Elira Vale"), ("role", "Captain"), ("watch", "Northern Watch"))],
                completeness={}, capabilities=dict(connect=True, allowed_predicates=[], allows_custom_predicates=True))
    message = "Connect Elira Vale to Northern Watch as captain of the royal city guard."
    binding = connect.bind(message, view)
    label = "captain_of_the_royal_city_guard"
    assert label in binding.pairs["person", "watch"]
    assert label not in binding.pairs["role", "person"]
    action = connect.GraphConnect({}, binding, None, None, lambda: None, None, [])

    async def decide(request):
        question, = request.questions
        options = question.option_descriptions
        assert all(not key.startswith("a") for key in options)
        expected = "Elira Vale → captain of the royal city guard → Northern Watch"
        return {"action": next(k for k, text in options.items() if text == expected)}

    monkeypatch.setattr(action, "decide", decide)
    args = asyncio.run(action.selection(message, dict(action="connect", endpoints="bc", wording="literal",
        mention_a="label", mention_b="object", mention_c="object")))
    common = dict(managed_world_id="managed", native_world_id="world", binding_version=1,
                  expected_revision_id="rev", operation_id=str(uuid4()))
    request = action.request(args, **common)
    assert (request.source_id, request.target_id, request.predicate) == ("person", "watch", label)
    with pytest.raises(ValueError, match="Unbound directed relationship"):
        action.request(dict(args, target="a"), **common)


def test_binding_direction_ambiguity_and_incomplete_view(explorer):
    ids = _seed_objects(explorer, person="Elira Vale", location="Northern Watch")
    view = _read(explorer).json()["graph"]
    for label in ("led_by", "reports_to"):
        result = connect.bind("Connect Northern Watch to Elira Vale as " + label.replace("_", " ") + ".", view)
        assert result.ids == (ids["alice"], ids["tower"])
        assert label in result.predicates
    assert isinstance(connect.bind(SAVE.replace("Elira Vale", "Elira"), view), str)
    view["completeness"].update(status="partial", reasons=["non_graph_assertions"], omitted_assertions=1)
    assert connect.bind(SAVE, view).ids == (ids["alice"], ids["tower"])
    view["completeness"]["reasons"].append("core_listing_incomplete")
    assert "incomplete" in connect.bind(SAVE, view)
    view["completeness"]["reasons"].pop()
    view["completeness"]["unexamined_assertions"] = 1
    assert "incomplete" in connect.bind(SAVE, view)
    view["completeness"]["unexamined_assertions"] = 0
    view["nodes"].append({"id": "other", "presentation": {"recorded_names": ["Elira Vale"]}})
    assert "several" in connect.bind(SAVE, view)
    assert "several" in connect.bind(SAVE.replace("Elira Vale", "Elira"), view)
    view["completeness"]["omitted_entities"] = 1
    assert "incomplete" in connect.bind(SAVE, view)


@pytest.mark.parametrize("message, choice, expected", [
    (ADD, "add_person", "committed"),
    (ADD, "add_location", "rejected"),
    (ADD, "clarify", "clarify"),
    (SAVE, "graph_connect", "committed"),
    (SAVE, "graph_connect", "rejected"),
    (SAVE, "clarify", "clarify"),
    (SAVE, "discuss", "discuss"),
    (SAVE.replace("Elira Vale", "Missing"), "graph_connect", "unbound"),
])
def test_turn_service_records_pi_result_once(explorer, world_chat, monkeypatch, message, choice, expected):
    from apps.live_control_server.routes import agent
    from apps.live_control_server.services.agent_graph_auth import NativeGraphPrincipal
    from tests.test_saved_turn_recovery import TURN_URL, _outcome

    chat = world_chat
    monkeypatch.setenv("TYPESAFE_JEV_API_KEY", "synthetic-only")
    ids = _seed_objects(explorer, person="Elira Vale", location="Northern Watch")
    principal = NativeGraphPrincipal("test-" + uuid4().hex, "gm", "hosted_owner")

    def access(actor, world):
        assert actor == principal and world == chat.world

    monkeypatch.setattr(graph, "_require_access", access)
    monkeypatch.setattr(graph.native, "binding", lambda world: {**explorer.bound, "managed_world_id": chat.world})
    monkeypatch.setattr(agent, "_chat_turn_principal", lambda *_: principal)
    if expected == "rejected":
        def stale(*args):
            raise graph.NativeGraphExplorerError("stale_revision", "World changed", 409)
        monkeypatch.setattr(graph, "prepare", stale)
    chat.app.state.native_statement_writer_transport = wire = Wire(choice)
    if message != ADD:
        from apps.live_control_server.services.play_jev_harness import WorldPiRuntime
        chat.app.state.agent_turn_runtime = WorldPiRuntime(decision_transport=wire)
    key = str(uuid4())
    payload = {
        **chat.payload, "turn_id": key, "client_thread_id": key,
        "surface": {"surface_id": "plan", "instance_id": key},
        "client_work_state": "none",
        "graph_request": {"mode": "world", "world_id": chat.world, "campaign_id": None, "revision_pin": None,
                          "focus": {"kind": "none", "session_id": None, "campaign_id": None}},
        "message": message,
    }
    for _ in range(2):
        response = chat.client.post(TURN_URL, json=payload)
        assert response.status_code == 200, response.text[:500]
        saved = _outcome(chat.client, chat.world, key).json()["saved_turn"]
        attempt, = graph_attempts(chat, saved["turn_id"])
        assert attempt["terminal_status"] == "completed"
        assert wire.calls == int(message != ADD) + int(expected != "unbound") + int(message == SAVE and choice != "discuss")
        if expected != "committed":
            assert not saved.get("graph_write_receipt")
            stages = [event["stage"] for event in attempt["observations"] if event["kind"] == "pi_action"]
            assert stages == (["selected", "invoked", "rejected"] if expected == "rejected" else [expected])
            continue
        if message == ADD:
            after = graph.graph(graph.NativeGraphExplorerGraphRequest(managed_world_id=chat.world), principal)["graph"]
            node, = [n for n in after["nodes"] if n["name"] == "Corvin Vale"]
            assert node["kind"] == "person" and len(after["nodes"]) == 3 and not after["edges"]
            assert saved["graph_write_receipt"] == {"node_id": node["id"], "assertion_id": None}
            assert saved["assistant_text"] == "Saved in Graph — Corvin Vale."
            assert attempt["observations"][-1]["node_id"] == node["id"]
        else:
            assert saved["graph_write_receipt"]["node_id"] == ids["alice"]
        *providers, decision, invocation, result = attempt["observations"]
        providers = [item for item in providers if item["kind"] == "provider_call" and item["outcome"] == "response_received"]
        assert len({call["provider_attempt_id"] for call in providers}) == wire.calls
        assert all(call["kind"] == "provider_call" and call["outcome"] == "response_received" for call in providers)
        assert [item["stage"] for item in (decision, invocation, result)] == [
            "selected", "invoked", "committed"]
        assert result.get("assertion_id") == saved["graph_write_receipt"]["assertion_id"]
        assert result["operation_id"] == invocation["operation_id"] == decision["operation_id"]


def test_commit_outside_projection_cannot_supply_a_trace_link():
    from application_state.agent_conversation.context_trace import TracePiAction
    events = []
    identity = chat._identity("test", str(uuid4()), step="connect:1")
    connect.record_action(events.append, identity, "recovered", "No longer visible")
    event = TracePiAction(**events[0], sequence=0, elapsed_ms=1)
    assert event.stage == "committed_hidden" and event.assertion_id is None


def graph_attempts(chat, turn_id):
    url = f"/api/live/agent/worlds/{chat.world}/conversation/turns/{turn_id}/context-trace"
    response = chat.client.get(url)
    assert response.status_code == 200, response.text[:300]
    return response.json()["attempts"]


@pytest.mark.parametrize("switched, invalid", [(False, None), (True, None), (False, "mixed"), (False, "forged")])
def test_unrelated_saved_prep_replay(explorer, plan_adapter, monkeypatch, tmp_path, switched, invalid):
    from apps.live_control_server.services.agent_graph_auth import NativeGraphPrincipal
    from apps.live_control_server.services.agent_turn_service import execute_agent_turn

    monkeypatch.setenv("TYPESAFE_JEV_API_KEY", "synthetic-only")
    ids = _seed_objects(explorer, person="Elira Vale", location="Northern Watch")
    principal = NativeGraphPrincipal("test-" + uuid4().hex, "gm", "hosted_owner")
    from dataclasses import replace
    a = plan_adapter
    world = "old-mill"
    work = replace(a.work, world_id=world, owner_id=world,
                   content_basis=a.work.content_basis.model_copy(update={"world_id": world}))
    monkeypatch.setattr(graph, "_require_access", lambda *_: None)
    monkeypatch.setattr(graph.native, "binding", lambda world: {**explorer.bound, "managed_world_id": world})
    from application_state.agent_conversation.types import ConversationCommand, PlanContextPolicyV2
    from apps.live_control_server.services.agent_turn_service import AgentTurnServiceError, defer_plan_sources
    from apps.live_control_server.models.agent_turn import ConversationBaseline

    active = a.service.new_conversation(ConversationCommand(world_id=world, command_id=uuid4(),
        expected_pointer_revision=0, expected_active_conversation_id=None))
    baseline = ConversationBaseline(expected_active_conversation_id=active.conversation_id,
                                    expected_pointer_revision=active.pointer_revision)
    request = a.request.model_copy(update=dict(message=SAVE, conversation_baseline=baseline,
        plan_context_policy=PlanContextPolicyV2(policy="auto_plan_world", graph_source="reviewed_native_graph"),
        owner_scope=a.request.owner_scope.model_copy(update={"world_id": world})))
    wire = Wire()

    def resolve(body, _):
        assert defer_plan_sources(body)
        return work

    from apps.live_control_server.services.plan_jev_harness import PlanJevHarness
    from apps.live_control_server.services.hermes_session_store import HermesSessionPointerStore

    def send():
        return execute_agent_turn(request, runtime=PlanJevHarness(decision_transport=wire), root=tmp_path, pointer_store=HermesSessionPointerStore(tmp_path / "pointers"), native_principal=principal,
            owner_resolver=lambda _: {"kind": "world", "id": world}, work_resolver=resolve,
            native_graph_query_resolver=lambda *_: pytest.fail("unexpected query"),
            graph_resolver=lambda *_: pytest.fail("unrelated graph"), native_statement_transport=wire,
            conversation_service=a.service)

    if switched:
        a.service.new_conversation(ConversationCommand(world_id=world, command_id=uuid4(), **baseline.model_dump()))
        with pytest.raises(AgentTurnServiceError) as error:
            send()
        assert error.value.status_code == 409 and not wire.calls
        return
    for _ in range(2):
        response = send()
        assert response.answer.status == "ok"
        assert response.graph_write_root_turn_id
        assert response.graph_write_receipt.node_id == ids["alice"]
        assert wire.calls == 3
    from types import SimpleNamespace
    fixture = SimpleNamespace(world_id=world, work=work, service=a.service)
    before = _read(explorer).json()["graph"]
    verify_readback(fixture, request, tmp_path, principal, monkeypatch, response.answer.text, invalid)
    assert _read(explorer).json()["graph"] == before


def verify_readback(adapter, request, tmp_path, principal, monkeypatch, saved, invalid):
    from apps.live_control_server.services.agent_turn_service import execute_agent_turn
    from tests.test_plan_jev_harness import route_case, Finish
    from tests.test_plan_jev_writer import WriterWire
    from application_state.agent_conversation.native_plan_opening import prior_graph_save

    harness, _, capture, kwargs = route_case(adapter, tmp_path)
    kwargs.update(native_principal=principal, conversation_service=adapter.service,
                  native_graph_query_resolver=lambda *_: pytest.fail("unexpected query"))
    monkeypatch.setattr("apps.live_control_server.services.plan_source_turn.prepare",
                        lambda *_a, **_kw: pytest.fail("unexpected source preparation"))

    class Discuss(Finish):
        async def handle_async_request(self, req):
            self.calls.append(req)
            body = json.loads(req.content)
            assert saved in json.dumps(body, ensure_ascii=False)
            answers = {}
            for name, choice in (("requested_work", "discuss"), ("source_use", "conversation_only")):
                answers[name] = dict(type="choice", choice=choice, confidence=1,
                    probabilities={k: float(k == choice) for k in body["questions"][name]["criteria"]})
            return httpx2.Response(200, request=req, json=dict(model=body["model"], answers=answers,
                usage=dict(input_tokens=32, output_tokens=10)))

    class Readback(WriterWire):
        async def handle_async_request(self, req):
            self.adapter = capture.adapter
            body = json.loads(req.content)
            schema = body["text"]["format"]["schema"]
            assert "prior_graph_save" in json.dumps(schema)
            assert "prior_graph_save" in body["instructions"]
            assert "prior_graph_save_sha256" not in req.content.decode()
            segments = [dict(kind="prior_graph_save")]
            if invalid == "mixed":
                segments.append(dict(kind="authored_excerpt", selection_id="work0"))
            if invalid == "forged":
                segments[0]["text"] = "Saved something else."
            self.text = json.dumps(dict(schema=schema["properties"]["schema"]["const"],
                answer_segments=segments, limitations=[], requested_detail_gaps=[]))
            return await super().handle_async_request(req)

    harness.decision_transport = decisions = Discuss()
    harness.writer_transport = writer = Readback(None, "")
    followup = request.model_copy(update=dict(turn_id=str(uuid4()), message="What did I just save?"))
    if invalid:
        from apps.live_control_server.services.agent_turn_service import AgentTurnServiceError
        with pytest.raises(AgentTurnServiceError):
            execute_agent_turn(followup, **kwargs)
        turns = adapter.service.list_turns(adapter.world_id, capture.adapter.turn.conversation_id)
        assert len(writer.calls) == 1 and len(turns) == 2
        assert turns[-1].status != "completed" and not turns[-1].graph_write_receipt
        return
    for _ in range(2):
        answer = execute_agent_turn(followup, **kwargs)
        assert answer.answer.text == f"Your previous Graph result was “{saved}”"
        assert not answer.graph_write_receipt
        assert len(decisions.calls) == len(writer.calls) == 1
    turns = adapter.service.list_turns(adapter.world_id, capture.adapter.turn.conversation_id)
    assert len(turns) == 2 and prior_graph_save(turns[:1]) and not prior_graph_save(turns)
    assert not prior_graph_save([turns[0].model_copy(update={"graph_write_receipt": None})])
    from application_state.agent_conversation.native_plan_opening import graph_save_readback
    execution = turns[1].graph_context_execution
    for role, content in [("user", saved), ("assistant", saved + " altered")]:
        assert graph_save_readback(execution, {"dialogue_reference": [{"role": role, "content": content}]}) is None


@pytest.mark.parametrize("name, message", [
    ("Elira", SAVE.replace("Elira Vale", "Elira")),
    ("The Northern Watch", SAVE),
])
def test_short_exact_name_competing_with_full_name_never_dispatches(explorer, monkeypatch, name, message):
    _seed_objects(explorer, person="Elira Vale", location="Northern Watch")
    original = graph.action_candidates

    def competing(*args):
        view = original(*args)
        view["graph"]["nodes"].append({"id": "other", "presentation": {"recorded_names": [name]}})
        return view

    monkeypatch.setattr(graph, "action_candidates", competing)
    wire = Wire()
    answer = chat.execute(connect.ConnectRequest(message), principal=explorer.principal, world_id="managed", turn_id=str(uuid4()),
                          renew=lambda: pytest.fail("unexpected claim renewal"), trace=None, calls=[], transport=wire)
    assert "several" in answer and not wire.calls


@pytest.mark.parametrize("operation", ["connect", "add", "atomic"])
def test_explicit_retry_resumes_only_the_admitted_preparation(explorer, monkeypatch, operation):
    from tests.test_native_graph_explorer import InMemoryExplorerStore
    monkeypatch.setenv("TYPESAFE_JEV_API_KEY", "synthetic-only")
    _seed_objects(explorer, person="Elira Vale", location="Northern Watch")
    wire = Wire("add_person" if operation == "add" else "graph_connect")
    events = []
    context = dict(trace=None, transport=wire, calls=[], renew=lambda: None, observe=events.append)
    request = command(ADD) if operation == "add" else connect.ConnectRequest(SAVE)
    if operation == "atomic":
        request = command("Create a person named Witness and connect it to Northern Watch as located in.")
        wire.selected = request.tool
    turn = dict(principal=explorer.principal, world_id="managed", turn_id=str(uuid4()))

    def lose(*args, **kwargs):
        raise RuntimeError("interrupted before durable preparation")

    with monkeypatch.context() as patch:
        patch.setattr(InMemoryExplorerStore, "mark_prepared", lose)
        with pytest.raises(chat.GraphWriteUnverified):
            chat.execute(request, **turn, **context)
    with pytest.raises(chat.GraphWriteUnverified):
        chat.recover_committed(request, **turn)
    assert not _read(explorer).json()["graph"]["edges"]
    result = chat.execute(request, **turn, **context)
    assert isinstance(result, chat.CommittedGraphWrite)
    assert chat.recover_committed(request, **turn) == result
    assert wire.calls == (2 if operation == "connect" else 1)
    after = _read(explorer).json()["graph"]
    assert len(after["edges"]) == int(operation != "add")
    if operation == "add":
        assert len(after["nodes"]) == 3
        assert result.receipt.assertion_id is None
        assert {e["operation_id"] for e in events if e["kind"] == "pi_action"} == {
            chat._identity("managed", turn["turn_id"], step="add:1").operation_id}


@pytest.mark.parametrize("choice,vote,expected", [
    ("inspect_relationship", "anchored", "source_lookup"),
    ("how_to_connect", "source_lookup", "anchored"),
    ("write_current_page", "source_lookup", "source_lookup"),
])
def test_loaded_build_scope_respects_relationship_intent(choice, vote, expected):
    from types import SimpleNamespace
    from application_state.agent_conversation import build_intentional_response as build
    from application_state.agent_conversation.build_related_pages import PagePointer
    from application_state.agent_conversation.jev_retrieval_contract import MODEL
    from generationengine.types import ChoiceDecisionAnswer, DecisionResult, InferenceObservation

    def reply(wire, **choices):
        return DecisionResult(answers={key: ChoiceDecisionAnswer(selected=choices[key],
            probabilities={k: float(k == choices[key]) for k in q["criteria"]})
            for key, q in wire["questions"].items()}, observation=InferenceObservation(
                provider="typesafe", resolved_model=MODEL, response_model=MODEL,
                latency_ms=1, retry_count=0, state="completed", provider_attempt_count=1)).model_dump(mode="json")

    opening = dict(model=MODEL, state=dict(user_question="The patron?", interaction={}),
                   questions=dict(requested_work=build.opening_work_question(build.WORLD_MENU)))
    response = reply(opening, requested_work=choice)
    pages = (PagePointer(world_id="test", document_id=str(uuid4()), title="Other page",
                         registry_revision=1, visibility="internal"),)
    work = build.verify_build_intent_opening(opening, response, menu_digest=build.WORLD_MENU)
    wire = build.build_source_followup_wire(opening["state"], work, menu_digest=build.WORLD_MENU, related_pages=pages)
    assert wire["state"]["interaction"]["related_page_labels"] == ["Other page"]
    assert build.verify_build_source_followup(opening, response, menu_digest=build.WORLD_MENU, wire=wire,
        response=reply(wire, source_need=vote, related_page_0="skip"), related_pages=pages,
        policy=SimpleNamespace(action=SimpleNamespace(intent=SimpleNamespace(retry_of=None)))) == expected


@pytest.mark.parametrize("mode", ["owner", "no_principal", "question_only"])
def test_loaded_build_catalog_does_not_decide_world_access(mode):
    from types import SimpleNamespace
    from apps.live_control_server.services.agent_graph_auth import NativeGraphPrincipal
    from tests.test_build_source_free_protocol import pending_adapter_driver_case

    adapter, state = pending_adapter_driver_case()
    adapter.pending_build_source_observation = None
    adapter.native_source_authority = SimpleNamespace()
    adapter.build_intent_access = adapter.pending_build_access
    authorized = mode == "owner"
    if mode != "no_principal":
        adapter.native_principal = NativeGraphPrincipal("test", "gm", "hosted_owner")
    request = adapter.request
    request.owner_scope = SimpleNamespace(kind="world", world_id=adapter.world_id)
    request.retry_of = SimpleNamespace(question_only=True) if mode == "question_only" else None
    request.plan_requested_operation = request.clarification_choice = request.native_statement_selection = None
    request.message = "Mira is the Weaver’s patron. Record their relationship."
    catalog = [dict(world_id=adapter.world_id, document_id=str(uuid4()), registry_revision=1,
                    title="Other page", visibility="internal")]
    adapter.budget["buildJevActions"]["related_page_catalog"] = catalog

    driver = adapter.create_build_jev_driver()
    questions = {q.name: q.options for q in driver.step.questions}
    assert ("graph_connect" in questions["requested_work"]) is authorized
    assert "write_current_page" in questions["requested_work"]
    assert driver._interaction["related_page_catalog"] == catalog
    assert state.history_reads == 1
    if authorized:
        assert {"how_to_connect", "inspect_relationship"} <= set(questions["requested_work"])
        assert set(questions) == {"requested_work"}
        assert "related_page_labels" not in driver.step.state["interaction"]
    else:
        assert "related_page_0" in questions


@pytest.mark.parametrize("loaded", [False, True])
def test_saved_build_wire_revision_is_numeric_on_delivery_and_replay(explorer, build_case, monkeypatch, tmp_path, loaded):
    from apps.live_control_server.services.agent_graph_auth import NativeGraphPrincipal
    from tests.test_agent_build_governed_graph import execute

    monkeypatch.setenv("TYPESAFE_JEV_API_KEY", "synthetic-only")
    _seed_objects(explorer, person="Elira Vale", location="Northern Watch")
    principal = NativeGraphPrincipal("test-" + uuid4().hex, "gm", "hosted_owner")
    source, request, bootstrap = build_case
    monkeypatch.setattr(graph, "_require_access", lambda *_: None)
    monkeypatch.setattr(graph.native, "binding", lambda world: {**explorer.bound, "managed_world_id": world})
    request = request.model_copy(update=dict(message=SAVE))
    options = {}
    if loaded:
        from hashlib import sha256
        from application_state.agent_conversation import AgentConversationService, types as t
        from application_state.agent_conversation.build_draft_context import BuildDraftContextRequestV1, BuildDraftSnapshotV1
        from apps.live_control_server.services import agent_turn_service, build_related_pages, plan_source_turn

        service = AgentConversationService()
        world = request.owner_scope.world_id
        active = agent_turn_service._active_or_create_conversation(service, world_id=world, turn_id=request.turn_id)
        snapshot = BuildDraftSnapshotV1(world_id=world, document_id=source.record.document_id,
            registry_revision=source.loaded_revision, content_sha256=source.content_sha256, visibility="internal",
            draft_markdown="Unrelated", draft_sha256=sha256(b"Unrelated").hexdigest(), editor_sha256="c"*64, draft_generation=1)
        request = request.model_copy(update=dict(build_draft_context=BuildDraftContextRequestV1(
            snapshot=snapshot, conversation_id=active.conversation_id,
            expected_pointer_revision=service.get_world_pointer(world).revision)))
        monkeypatch.setattr(agent_turn_service, "_pending_build_startup_eligible", lambda *a, **kw: False)
        monkeypatch.setattr(plan_source_turn, "prepare", lambda *a, **kw: (None,
            t.NativeCorpusUnavailableV1(managed_world_id=world, failure_code="native_source_head_unavailable")))
        options["native_graph_query_resolver"] = lambda *_: (None,
            t.NativePlanQueryUnavailableV1(managed_world_id=world, reason="native_graph_head_unavailable"))
        monkeypatch.setattr(build_related_pages, "discover", lambda _: [dict(world_id=world,
            document_id=str(uuid4()), registry_revision=1, title="Other page", visibility="internal")])
    wire = Wire()
    for _ in range(2):
        from apps.live_control_server.services.build_jev_harness import BuildJevHarness
        from tests.test_build_jev_estimated_continuations import counter
        response = execute((source, request, bootstrap), tmp_path, BuildJevHarness(decision_transport=wire, accounting=counter(), world_context=True, named_citations=True, related_pages=True),
                           authorize_build_world=lambda *_: None, native_principal=principal, native_statement_transport=wire, **options)
        assert response.primary_work.revision_used == request.primary_work.expected_revision
        assert response.graph_write_receipt and response.graph_write_root_turn_id
        assert wire.calls == 3

@pytest.mark.parametrize("message", [f'"{ADD}"', "What if Elira had a brother?", "Do not " + ADD,
    "Create a person called Corvin and connect him to Elira", "Create a person named A and B",
    "Create a new person without any connections", "Add an unknown type without any connections",
    "Create a person without any connections", "Add a location without any connections please",
    "Create a page without any connections", "Create a person if the Watch agrees"])
def test_no_partial_add(message):
    assert not isinstance(command(message), connect.AddRequest)


def test_add_recovery_and_duplicate_name(explorer, monkeypatch):
    monkeypatch.setenv("TYPESAFE_JEV_API_KEY", "synthetic-only")
    _seed_objects(explorer, person="Elira Vale", location="Northern Watch")
    request = command(ADD)
    wire = Wire("add_person")
    turn = dict(principal=explorer.principal, world_id="managed", turn_id=str(uuid4()))
    context = dict(trace=None, transport=wire, calls=[], renew=lambda: None)
    confirm = graph.confirm

    def lose(*args):
        assert confirm(*args)["status"] == "committed"
        raise graph.NativeGraphExplorerError("lost", "lost", 503)

    monkeypatch.setattr(graph, "confirm", lose)
    with pytest.raises(chat.GraphWriteUnverified):
        chat.execute(request, **turn, **context)
    saved = chat.recover_committed(request, **turn)
    assert saved == chat.execute(request, **turn, **context)
    assert saved.receipt.assertion_id is None
    turn["turn_id"] = str(uuid4())
    for message in ("Create a person named Corvin Vale please", "Create an NPC Corvin Vale without any connections"):
        duplicate = command(message)
        assert (duplicate.name, duplicate.object_kind) == ("Corvin Vale", "person")
        assert "already exists" in chat.execute(duplicate, **turn, **context)
    assert wire.calls == 1
    view = _read(explorer).json()["graph"]
    assert not view["edges"] and len(view["nodes"]) == 3


def test_standalone_add_scope():
    from application_state.agent_conversation.types import BuildClarificationChoiceV1
    message = "Please add a location called Willow Lane."
    assert command(message) == connect.AddRequest(message, "Willow Lane", "location")
    choice = BuildClarificationChoiceV1(turn_id=uuid4(), pointer_revision=1, option_index=0)
    assert chat.command_for_turn(_pinned_plan_request().model_copy(
        update=dict(message=message, clarification_choice=choice))) is None

def test_add_hints_are_scoped_to_matching_kinds(explorer):
    _seed_objects(explorer, person="Mae Rivers", location="Dark Hollow")
    graph_view = _read(explorer).json()["graph"]
    for name, kinds in (("Jay Rivers", ("person",)), ("Bright Hollow", ("location",)), ("Tamsin", ())):
        request = command(f"Add {name} without any connections")
        assert connect.bind_add(request, graph_view).shared_ending_kinds == kinds
    explicit = command("Add a location named Rivers")
    assert connect.bind_add(explicit, graph_view).shared_ending_kinds == ()


SIBLING = "Create Corvin Vale, Elira's younger brother, and connect him to her."


@pytest.mark.parametrize("message", [
    SIBLING, SIBLING.replace("Elira's", "Elira Vale’s"),
    "Create a person named Corvin Vale and connect it to Elira Vale as sibling of.",
    'Create a person named "Corvin Vale" and connect from "Elira Vale" to it as sibling_of.',
])
def test_atomic_direction_and_receipts(explorer, monkeypatch, message):
    monkeypatch.setenv("TYPESAFE_JEV_API_KEY", "synthetic-only")
    ids = _seed_objects(explorer, person="Elira Vale", location="Northern Watch")
    before = _read(explorer).json()["graph"]
    request = command(message)
    wire = Wire("graph_create_and_connect")
    events = []
    turn = dict(world_id="managed", principal=explorer.principal, turn_id=str(uuid4()))
    context = dict(trace=None, calls=[], transport=wire, renew=lambda: None, observe=events.append)
    monkeypatch.setattr(graph, "graph", lambda *_: pytest.fail("full-view action scan"))
    reply = chat.execute(request, **turn, **context)
    assert isinstance(reply, chat.CommittedGraphWrite), reply
    assert chat.execute(request, **turn, **context) == chat.recover_committed(request, **turn) == reply
    assert wire.calls == 1
    actions = [e for e in events if e["kind"] == "pi_action"]
    assert [e["stage"] for e in actions] == ["selected", "invoked", "committed", "recovered"]
    assert {e["operation_id"] for e in actions} == {chat._identity("managed", turn["turn_id"]).operation_id}
    assert all(e["tool"] == wire.selected for e in actions)
    after = graph.operation(chat._identity("managed", turn["turn_id"]), explorer.principal)["graph"]["graph"]
    assert len(after["nodes"]) == len(before["nodes"]) + 1
    new, = [n for n in after["nodes"] if n["name"] == "Corvin Vale"]
    edge, = after["edges"]
    assert new["kind"] == "person" and new["id"] == reply.receipt.node_id
    assert edge["id"] == reply.receipt.assertion_id and edge["predicate"] == "sibling_of"
    ends = [new["id"], ids["alice"]]
    assert [edge["source_id"], edge["target_id"]] == (ends[::-1] if "from" in message else ends)


@pytest.mark.parametrize("message", [
    SIBLING.replace("Elira", "Missing"), SIBLING.replace("Elira", "Northern Watch"),
    SIBLING.replace("Corvin", "Elira"), "Create a person Corvin and connect it to Elira Vale.",
])
def test_invalid_atomic_request_never_adds_an_orphan(explorer, message):
    _seed_objects(explorer, person="Elira Vale", location="Northern Watch")
    before = _read(explorer).json()["graph"]
    request = command(message)
    assert isinstance(request, connect.ConnectedRequest)
    answer = chat.execute(request, principal=explorer.principal, world_id="managed", turn_id=str(uuid4()),
                          renew=lambda: pytest.fail("unexpected call"), trace=None, calls=[], transport=None)
    assert isinstance(answer, str)
    assert _read(explorer).json()["graph"] == before


@pytest.mark.parametrize("message", ["What if Elira had a brother?", "Don't " + SIBLING, f'"{SIBLING}"',
                                     SIBLING + " Also link him to the Old Mill as a smuggler there?"])
def test_atomic_contrasts_do_not_authorize_partial_add(message):
    assert command(message) is None


def test_placeholder_is_not_a_recorded_name(explorer):
    _seed_objects(explorer)
    before = _read(explorer).json()["graph"]
    target = next(n["name"] for n in before["nodes"] if n["kind"] == "location")
    request = command(f'Create a person named Corvin and connect it to "{target}" as located in.')
    answer = chat.execute(request, principal=explorer.principal, world_id="managed", turn_id=str(uuid4()),
                          renew=lambda: pytest.fail("unexpected call"), trace=None, calls=[], transport=None)
    assert "Which existing object" in answer
    assert _read(explorer).json()["graph"] == before


@pytest.mark.parametrize("existing, requested", [("Straße", "Strasse"), ("Éowyn", "ÉOWYN")])
def test_casefold_duplicate_is_not_an_add(explorer, existing, requested):
    _seed_objects(explorer, person=existing, location="Other")
    request = command(f"Create a person named {requested}")
    answer = chat.execute(request, principal=explorer.principal, world_id="managed", turn_id=str(uuid4()),
                          renew=lambda: pytest.fail("duplicate Add"), trace=None, calls=[], transport=None)
    assert "already exists" in answer


def test_typographic_sibling_uses_only_admitted_name_candidates(explorer, monkeypatch):
    _seed_objects(explorer, person="Elira Vale", location="Northern Watch")
    monkeypatch.setattr(graph.native_graph_inspection.EntityReadService, "get_complete_entities",
                        lambda *_: pytest.fail("unnecessary complete entity read"))
    request = command(SIBLING.replace("'", "’"))
    view = graph.action_candidates("managed", explorer.principal, request.message)["graph"]
    node, = view["nodes"]
    assert node["presentation"]["recorded_names"] == ["Elira Vale"]
    assert connect.bind_connected(request, view).existing == node["id"]


def test_previous_quoted_save_recovers_root_without_dispatch(monkeypatch):
    request = command('Create a person named "Ask and connect?" and connect it to "High as Heaven" as located in.')
    assert request.name == "Ask and connect?" and request.existing == "High as Heaven"
    turn_id = str(uuid4())
    root = chat._identity("managed", turn_id)

    def committed(identity, principal, *, receipt_only):
        assert identity == root and receipt_only
        return {"status": "committed", "created_node_id": "person", "assertion_id": "saved",
                "graph": {"graph": {"nodes": [{"id": "person", "name": request.name},
                                              {"id": "place", "name": request.existing}],
                                    "edges": [{"id": "saved", "source_id": "person", "target_id": "place",
                                               "predicate": "located_in"}]}}}

    monkeypatch.setattr(graph, "operation", committed)
    reply = chat.recover_committed(request, principal=object(), world_id="managed", turn_id=turn_id)
    assert reply.receipt.node_id == "person" and reply.receipt.assertion_id == "saved"


COMPOUND = SIBLING + " Also link him to the Old Mill as a smuggler there."


@pytest.mark.parametrize("interruption", ["none", "first", "second", "stale"])
def test_pi_graph_connect_composes_only_unfinished_work(explorer, monkeypatch, interruption):
    monkeypatch.setenv("TYPESAFE_JEV_API_KEY", "synthetic-only")
    ids = _seed_objects(explorer, person="Elira Vale", location="Old Mill")
    turn = dict(principal=explorer.principal, world_id="managed", turn_id=str(uuid4()))
    wire, events, confirms = Wire("graph_create_and_connect"), [], []
    context = dict(trace=None, calls=[], transport=wire, renew=lambda: None, observe=events.append)
    request = command(COMPOUND)
    root = chat._identity("managed", turn["turn_id"])
    confirm, prepare = graph.confirm, graph.prepare

    def save(identity, principal):
        confirms.append(identity.operation_id)
        result = confirm(identity, principal)
        if (interruption, len(confirms)) in (("first", 1), ("second", 2)):
            assert result["status"] == "committed"
            raise graph.NativeGraphExplorerError("lost", "lost", 503)
        return result

    def stage(operation, principal):
        if operation.kind == "connect" and interruption == "stale":
            raise graph.NativeGraphExplorerError("stale_revision", "World changed", 409)
        return prepare(operation, principal)

    monkeypatch.setattr(graph, "confirm", save)
    monkeypatch.setattr(graph, "prepare", stage)
    if interruption in {"first", "second"}:
        with pytest.raises(chat.GraphWriteUnverified):
            chat.execute(request, **turn, **context)
        first = chat.recover_committed(request, **turn)
        monkeypatch.setattr(graph, "action_candidates", lambda *_: pytest.fail("rebound names on recovery"))
        result = chat.execute(request, **turn, **context, verified=first)
    else:
        result = chat.execute(request, **turn, **context)
    assert isinstance(result, chat.CommittedGraphWrite), result
    assert wire.calls == 1
    after = _read(explorer).json()["graph"]
    assert len(after["nodes"]) == 3
    corvin, = [node for node in after["nodes"] if node["name"] == "Corvin Vale"]
    assert corvin["id"] == result.receipt.node_id
    assert all(edge["source_id"] == corvin["id"] for edge in after["edges"])
    edges = {edge["predicate"]: (edge["id"], edge["target_id"]) for edge in after["edges"]}
    assert edges["sibling_of"] == (result.receipt.assertion_id, ids["alice"])
    if interruption == "stale":
        assert "couldn't save the additional" in result.text
        assert confirms == [root.operation_id]
        assert len(after["edges"]) == 1 and result.receipt.additional_assertion_id is None
        return
    assert len(after["edges"]) == 2
    assert edges["smuggler_at"] == (result.receipt.additional_assertion_id, ids["tower"])
    assert chat.execute(request, **turn, **context) == result
    assert confirms == [root.operation_id, connect.dependent_id(root)]
    assert _read(explorer).json()["graph"] == after
    assert wire.calls == 1


@pytest.mark.parametrize("variation", ["missing", "duplicate", "ambiguous", "prefix", "pronoun", "reverse", "invalid", "conditional"])
def test_compound_contrasts_never_dispatch_a_partial_request(explorer, monkeypatch, variation):
    _seed_objects(explorer, person="Elira Vale", location="Old Mill")
    before = _read(explorer).json()["graph"]
    text = {
        "missing": COMPOUND.replace("Old Mill", "Workshop"),
        "duplicate": COMPOUND.replace("the Old Mill as a smuggler there", "Elira Vale as sibling of"),
        "ambiguous": COMPOUND,
        "prefix": COMPOUND,
        "pronoun": COMPOUND.replace("Also link him", "Also link her"),
        "reverse": "Create a person named Corvin Vale and connect from Elira Vale to it as sibling of."
                   " Also link her to the Old Mill as a smuggler there.",
        "invalid": COMPOUND.replace("smuggler there", "guard--captain"),
        "conditional": COMPOUND.replace("smuggler there", "guard if possible"),
    }[variation]
    if variation in {"prefix", "ambiguous"}:
        original = graph.action_candidates

        def namesake(*args):
            view = original(*args)
            view["graph"]["nodes"].append({"id": "other", "presentation": {"recorded_names": ["The Old Mill Farm" if variation == "prefix" else "The Old Mill"]}})
            return view
        monkeypatch.setattr(graph, "action_candidates", namesake)
    request = command(text)
    assert request.link
    reply = chat.execute(request, principal=explorer.principal, world_id="managed", turn_id=str(uuid4()),
                         renew=lambda: pytest.fail("unexpected dispatch"), trace=None, calls=[], transport=None)
    assert isinstance(reply, str)
    assert _read(explorer).json()["graph"] == before


@pytest.mark.parametrize("step", [1, 2])
@pytest.mark.parametrize("phase", ["prepare", "confirm"])
def test_compound_resume_before_publication(explorer, monkeypatch, phase, step):
    from tests.test_native_graph_explorer import InMemoryExplorerStore as Store
    monkeypatch.setenv("TYPESAFE_JEV_API_KEY", "synthetic-only")
    _seed_objects(explorer, person="Elira Vale", location="Old Mill")
    turn = dict(principal=explorer.principal, world_id="managed", turn_id=str(uuid4()))
    root = chat._identity("managed", turn["turn_id"])
    key = root.operation_id if step == 1 else connect.dependent_id(root)
    wire = Wire("graph_create_and_connect")
    context = dict(trace=None, calls=[], transport=wire, renew=lambda: None)
    request = command(COMPOUND)
    mark, checkpoint = Store.mark_prepared, Store.checkpoint

    def interrupt_prepare(store, operation_id, **kwargs):
        if operation_id == key:
            raise RuntimeError("interrupted preparation")
        mark(store, operation_id, **kwargs)

    def interrupt_confirm(store):
        checkpoint(store)
        record = store.get_operation(key)
        if record and record["status"] == "unknown" and record["prepared"] is not None:
            raise graph.NativeGraphExplorerError("lost", "interrupted dispatch", 503)

    with monkeypatch.context() as patch:
        if phase == "prepare":
            patch.setattr(Store, "mark_prepared", interrupt_prepare)
        else:
            patch.setattr(Store, "checkpoint", interrupt_confirm)
        with pytest.raises(chat.GraphWriteUnverified):
            chat.execute(request, **turn, **context)
    assert len(_read(explorer).json()["graph"]["edges"]) == step - 1
    if phase == "confirm":
        identity = root.model_copy(update=dict(operation_id=key))
        assert "recovery_action" not in graph.operation(identity, explorer.principal)
        with monkeypatch.context() as patch:
            patch.setattr(graph, "_publication_state", lambda *_: ("uncertain", None))
            state = graph.operation(identity, explorer.principal, resume=True)
            assert state["status"] == "unknown" and "recovery_action" not in state
    monkeypatch.setattr(graph, "action_candidates", lambda *_: pytest.fail("rebound endpoints"))
    result = chat.execute(request, **turn, **context)
    assert result.receipt.additional_assertion_id
    assert chat.execute(request, **turn, **context) == result
    assert wire.calls == 1
    assert len(_read(explorer).json()["graph"]["edges"]) == 2


def test_hidden_initial_commit_reports_unverified_second_link(explorer, monkeypatch):
    monkeypatch.setenv("TYPESAFE_JEV_API_KEY", "synthetic-only")
    _seed_objects(explorer, person="Elira Vale", location="Old Mill")
    turn = dict(principal=explorer.principal, world_id="managed", turn_id=str(uuid4()))
    wire = Wire("graph_create_and_connect")
    context = dict(trace=None, calls=[], transport=wire, renew=lambda: None)
    request = command(COMPOUND)
    monkeypatch.setattr(chat, "committed_reply", lambda *_: "The original save is hidden.")
    answer = chat.execute(request, **turn, **context)
    assert "couldn't verify the additional connection" in answer
    assert chat.execute(request, **turn, **context) == answer
    assert len(_read(explorer).json()["graph"]["edges"]) == 1
