"""OM03 boundary controls. Synthetic Jev is not a benchmark pass."""
import asyncio
import json
from uuid import uuid4

import httpx2
import pytest

from apps.live_control_server.services import conversation_graph_write as chat
from apps.live_control_server.services import pi_graph_connect as connect
from apps.live_control_server.services import native_graph_explorer as graph
from apps.live_control_server.services import pi_connect_evidence as facts
from tests.test_saved_turn_recovery import world_chat  # noqa: F401
from tests.test_plan_jev_dispatch import plan_adapter  # noqa: F401
from tests.test_agent_build_governed_graph import build_case  # noqa: F401
from tests.test_agent_turn_service import _pinned_plan_request
from tests.test_native_graph_explorer import explorer, recap_lane, _seed_objects, _read  # noqa: F401
from tests.test_native_graph_explorer import _converted_explorer_repo, _create_test_object
from tests.test_native_graph_explorer import native_core_dsn as native_core_dsn

SAVE = "Elira Vale is allied with the Northern Watch. Save that relationship."


ADD = "Create Corvin Vale without any connections"
SIBLING = "Create Corvin Vale, Elira's younger brother, and connect him to her."
REVERSE = 'Create a person named "Corvin Vale" and connect from "Elira Vale" to it as sibling_of.'
OM04_VARIANT = "Give Elira Vale a younger brother named Corvin Vale and record their sibling relationship."
COMPOUND = SIBLING + " Also link him to the Old Mill as a smuggler there."


class Wire(httpx2.AsyncBaseTransport):
    def __init__(self, selected="graph_connect", *, opening=None, dialogue=()):
        self.dialogue = dialogue
        self.opening = opening
        self.selected = selected
        self.calls = 0

    async def handle_async_request(self, request):
        self.calls += 1
        body = json.loads(request.content)
        if list(body["questions"]) == ["domain"]:
            criteria = body["questions"]["domain"]["criteria"]
            self.domain_criteria = criteria
            work = self.opening or self.selected
            domain = ("make" if work in {"graph_create_and_connect", "graph_add"}
                      else "understand" if work == "how_to_connect" else "change")
            assert domain in criteria
            return httpx2.Response(200, request=request, json={"model": body["model"],
                "usage": {"input_tokens": 80, "output_tokens": 10},
                "answers": {"domain": {"type": "choice", "choice": domain, "confidence": 1,
                    "probabilities": {k: float(k == domain) for k in criteria}}}})
        if list(body["questions"]) == ["relationship_binding"]:
            question = body["questions"]["relationship_binding"]
            assert set(question["criteria"]) == {"matched", "clarify"}
            state = body["state"]
            if state["request"] == COMPOUND:
                assert state["existing_name"] == "Elira"
                assert state["additional_target_name"] == "the Old Mill"
                assert state["new_object_end"] == "source"
                assert state["additional_relationship_from_new_object"] == "smuggler at"
            if state["request"] == REVERSE:
                assert state["new_object_end"] == "target"
                assert state["existing_name"] == "Elira Vale"
                assert not any(k.startswith("additional_") for k in state)
            choice = "clarify" if self.selected == "clarify" else "matched"
            return httpx2.Response(200, request=request, json={"model": body["model"],
                "usage": {"input_tokens": 103, "output_tokens": 11},
                "answers": {"relationship_binding": {"type": "choice", "choice": choice, "confidence": 1,
                    "probabilities": {k: float(k == choice) for k in question["criteria"]}}}})
        if "action" not in body["questions"]:
            work = self.opening or (self.selected if self.selected in {
                "preview_graph_connect", "graph_create_and_connect"} else "graph_connect")
            assert work in body["questions"].get("requested_work", body["questions"].get("operation"))["criteria"]
            assert "cancel_connection" not in body["questions"].get("requested_work", body["questions"].get("operation"))["criteria"]
            choices = {"operation": work, "requested_work": work, "source_scope": "exclude",
                       "source_use": "conversation_only", "source_need": "anchored"}
            if "requested_work" in body["questions"]:
                assert ("graph_connect" in body["questions"]["requested_work"]["criteria"]) == (
                    work not in {"graph_create_and_connect", "graph_add", "how_to_connect"})
            return httpx2.Response(200, request=request, json={"model": body["model"],
                "usage": {"input_tokens": 132, "output_tokens": 14},
                "answers": {name: {"type": "choice", "choice": choices[name], "confidence": 1,
                    "probabilities": {k: float(k == choices[name]) for k in question["criteria"]}}
                    for name, question in body["questions"].items()}})
        labels = body["questions"]["action"]["criteria"]
        selected = self.selected
        if "graph_create_and_connect" in labels:
            assert self.opening is None
            fields = {"request", "new_name", "new_kind", "relationship", "new_object_end"}
            if "Also link" in body["state"]["request"]:
                fields.add("additional_relationship_from_new_object")
                assert body["state"]["additional_relationship_from_new_object"] == "smuggler at"
            assert set(body["state"]) == fields
            assert set(labels) == {"graph_create_and_connect", "discuss", "clarify"}
        elif self.selected == "interpret":
            assert body["state"]["objects"] == {"a": "Harbor", "b": "Zara"}
            assert {"interpret", "unknown"} < labels.keys()
            assert "Harbor → allied with → Zara" in labels.values()
        elif body["state"]["request"] == ADD:
            assert self.opening is None  # Only a standalone legacy request may ask about action here.
            assert body["state"] == {"request": ADD, "name":"Corvin Vale", "existing_kinds_sharing_last_word": ["person"]}
            assert set(labels) == {"add_person", "add_location", "discuss", "clarify"}
        else:
            assert body["state"] == dict(request=SAVE, objects={"a":"Elira Vale","b":"Northern Watch"},
                                         **(dict(dialogue=list(self.dialogue)) if self.dialogue else dict(previous_user_messages=[])))
            if selected == "graph_connect":
                selected = next(k for k, text in labels.items() if text == "Elira Vale → allied with → Northern Watch")
            else:
                selected = "unknown"
        choices = {"action": selected, "counterpart":"b", "role_source":"request"}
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


@pytest.mark.parametrize("share,expected", [(0.31, "discuss"), (0.40, "graph_connect"), (0.5, "graph_connect"), (0.81, "graph_connect")])
def test_shared_opening_split_vote_never_creates_another_effect(share, expected):
    from application_state.agent_conversation.surface_action_catalog import conversation_work
    votes = {"graph_connect": share, "discuss": (1-share)/3,
             "how_to_connect": (1-share)/3, "inspect_relationship": (1-share)/3}
    assert conversation_work("graph_connect", votes) == expected
    assert conversation_work("discuss", votes) == "discuss"
    assert conversation_work("graph_connect", None) == "discuss"


def _seed_record_pair(explorer, monkeypatch, native_core_dsn, *, person, location):
    _converted_explorer_repo(explorer, monkeypatch, native_core_dsn)
    return {
        "alice": _create_test_object(explorer, person, "person"),
        "tower": _create_test_object(explorer, location, "location"),
    }


# These ballots need the canonical dnd5e:allied_with option. The base
# profile retains the retired dungeonbuddy label for historical reads only.
ALLIANCE_PROFILE = "reviewed_observation_manual"
alliance_profile = pytest.mark.parametrize("recap_lane", [ALLIANCE_PROFILE], indirect=True)


@alliance_profile
def test_complete_connect_ignores_unrelated_prior_label_spans(recap_lane, explorer, monkeypatch, native_core_dsn):
    monkeypatch.setenv("TYPESAFE_JEV_API_KEY", "synthetic-only")
    _seed_record_pair(
        explorer, monkeypatch, native_core_dsn,
        person="Elira Vale", location="Northern Watch",
    )
    prior = "Please give me a short overview of the political situation across all three coastal provinces."
    request = connect.ConnectRequest(SAVE, (
        dict(role="user", content=prior), dict(role="assistant", content="The provinces are at peace."),
    ))
    wire = Wire(dialogue=request.dialogue)
    result = chat.execute(request, principal=explorer.principal, world_id="managed", turn_id=str(uuid4()),
                          trace=None, transport=wire, calls=[], renew=lambda: None)
    assert isinstance(result, chat.CommittedGraphWrite)
    assert result.receipt.assertion_id and wire.calls == 1


@pytest.mark.parametrize("choice", ["graph_connect", "clarify"])
@alliance_profile
def test_named_pi_connect_and_recover(recap_lane, explorer, monkeypatch, choice, native_core_dsn):
    monkeypatch.setenv("TYPESAFE_JEV_API_KEY", "synthetic-only")
    ids = _seed_record_pair(
        explorer, monkeypatch, native_core_dsn,
        person="Elira Vale", location="Northern Watch",
    )
    before = _read(explorer).json()["graph"]
    turn = dict(principal=explorer.principal, world_id="managed", turn_id=str(uuid4()))
    wire, calls, renewed = Wire(choice), [], []
    context = dict(trace=None, transport=wire, calls=calls, renew=lambda: renewed.append(True))
    request = connect.ConnectRequest(SAVE)
    assert isinstance(request, connect.ConnectRequest)
    if choice != "graph_connect":
        assert chat.execute(request, **turn, **context) == connect.GraphConnect.declined
        assert _read(explorer).json()["graph"] == before
        assert wire.calls == 1
        return
    confirm = graph.confirm

    def lose(*args, receipt_only):
        assert receipt_only and confirm(*args, receipt_only=receipt_only)["status"] == "committed"
        raise graph.NativeGraphExplorerError("lost", "lost", 503)

    monkeypatch.setattr(graph, "confirm", lose)
    with pytest.raises(chat.GraphWriteUnverified, match="original operation"):
        chat.execute(request, **turn, **context)
    reply = chat.recover_committed(request, **turn)
    assert reply == chat.execute(request, **turn, **context)
    assert wire.calls == len(calls) == 1 and len(renewed) == 3
    after = _read(explorer).json()["graph"]
    assert after["nodes"] == before["nodes"]
    edge, = after["edges"]
    assert (edge["source_id"], edge["predicate"], edge["target_id"]) == (ids["alice"], "allied_with", ids["tower"])
    assert reply.receipt.node_id == ids["alice"] and reply.receipt.assertion_id == edge["id"]
    assert "already exists" in chat.execute(request, **(turn | dict(turn_id=str(uuid4()))), **context)
    assert _read(explorer).json()["graph"] == after


@alliance_profile
def test_unconfirmed_operation_keeps_one_invocation_and_no_assertion(
    recap_lane, explorer, monkeypatch, native_core_dsn,
):
    monkeypatch.setenv("TYPESAFE_JEV_API_KEY", "synthetic-only")
    _seed_record_pair(
        explorer, monkeypatch, native_core_dsn,
        person="Elira Vale", location="Northern Watch",
    )
    events, confirmations, wire = [], [], Wire()
    def uncertain(identity, principal, *, receipt_only):
        assert receipt_only
        confirmations.append(identity)
        return {"status": "unknown"}

    monkeypatch.setattr(graph, "confirm", uncertain)
    monkeypatch.setattr(graph, "operation", lambda *_, **kwargs: {"status": "unknown" if confirmations else "not_found"})
    key = str(uuid4())
    for _ in range(2):
        with pytest.raises(chat.GraphWriteUnverified):
            chat.execute(connect.ConnectRequest(SAVE), principal=explorer.principal, world_id="managed", turn_id=key,
                         trace=None, transport=wire, calls=[], renew=lambda: None, observe=events.append)
    assert len(confirmations) == 1 and wire.calls == 1
    actions = [event for event in events if event["kind"] == "pi_action"]
    assert [event["stage"] for event in actions] == ["selected", "invoked", "unknown", "unknown"]
    assert all(event["assertion_id"] is None for event in actions)


@pytest.mark.parametrize("fact", ["b_patron_of", "inverted", "none", "missing"])
@alliance_profile
def test_connect_binding_from_ordinary_language(recap_lane, explorer, monkeypatch, fact, native_core_dsn):
    """Exercise the effect boundary directly. Discovery is a separate browser gate."""
    monkeypatch.setenv("TYPESAFE_JEV_API_KEY", "synthetic-only")
    ids = _seed_record_pair(explorer, monkeypatch, native_core_dsn, person="Zara", location="Harbor")
    message = "Add a connection between Harbor and Zara that Zara is Harbor’s patron."
    if fact == "missing":
        message = "Connect Zara to Missing Watch as harbor."

    interpretations = []

    async def interpret(action, state):
        interpretations.append(state)
        assert state["objects"] == {"a": "Harbor", "b": "Zara"}
        if fact == "inverted":
            return dict(action="connect", source="a", target="b", counterpart="a", predicate="patron_of")
        if fact == "b_patron_of":
            return dict(action="connect", source="b", target="a", counterpart="a", predicate="patron_of")
        return dict(action="missing_relationship")

    monkeypatch.setattr(facts, "interpret", interpret)
    before = _read(explorer).json()["graph"]
    turn = dict(principal=explorer.principal, world_id="managed", turn_id=str(uuid4()))
    calls, events = [], []
    context = dict(trace=None, transport=Wire("interpret"), calls=calls, renew=lambda: None, observe=events.append)
    request = connect.ConnectRequest(message)
    reply = chat.execute(request, **turn, **context)
    after = _read(explorer).json()["graph"]
    if fact == "missing":
        assert reply == connect.GraphConnect.declined and before == after
        assert [e["stage"] for e in events if e["kind"] == "pi_action"] == ["clarify"]
    elif fact == "inverted":
        assert "Nothing changed" in reply and before == after
        assert [e["stage"] for e in events if e["kind"] == "pi_action"] == ["unbound"]
    elif fact == "none":
        assert reply == connect.GraphConnect.declined and before == after
        assert [e["stage"] for e in events if e["kind"] == "pi_action"] == ["clarify"]
    else:
        assert chat.execute(request, **turn, **context) == reply
        edge, = after["edges"]
        assert edge == dict(source_id=ids["alice"], target_id=ids["tower"],
                            predicate="patron_of", id=reply.receipt.assertion_id)
        assert before["nodes"] == after["nodes"]
    assert len(interpretations) == 1 and len(calls) == context["transport"].calls == 1


def test_binding_requires_independent_mentions_and_keeps_long_labels():
    view = dict(nodes=[dict(id=name, presentation=dict(recorded_names=[name]))
                       for name in ("Mary Jane", "Jane", "Tower", "Jane Smith")],
                completeness={}, capabilities=dict(connect=True, allowed_predicates=[], allows_custom_predicates=True))
    assert len(facts.references(view, "Connect Mary Jane to Missing as led by.").groups) == 1
    assert "overlap" in facts.references(view, "Connect Mary Jane Smith to Tower as leader.")
    view["nodes"].pop()
    assert facts.references(view, "Jane leads Mary Jane.").labels == {"a": "Jane", "b": "Mary Jane"}


@pytest.mark.parametrize("dash", ["-", "‐", "‑", "–"])
def test_hyphenated_identity_is_not_two_names(dash):
    view = dict(nodes=[dict(id=name, presentation=dict(recorded_names=[name]))
                       for name in ("Mira", "Jane", "Tower")],
                completeness={}, capabilities=dict(connect=True, allowed_predicates=[], allows_custom_predicates=True))
    compound = f"Mira{dash}Jane"
    message = f"Connect {compound} to Tower as led by."
    assert len(facts.references(view, message).groups) == 1
    view["nodes"].append(dict(id="full", presentation=dict(recorded_names=[compound])))
    assert facts.references(view, message).labels == {"a": compound, "b": "Tower"}


@pytest.mark.parametrize("answer,choice,expected", [
    ("Elira Vale, not Elira Reed.", "select", ("person", "leads", "watch")),
    ("Elira Vale, but reverse it.", "reverse", ("watch", "leads", "person")),
    ("Elira Vale as director instead.", "role", ("person", "director", "watch")),
    ("The Northern Watch.", "unresolved", None),
    ("Never mind.", "cancel", None),
])
def test_scoped_answer(answer, choice, expected, monkeypatch):
    import asyncio
    from types import SimpleNamespace
    from application_state.agent_conversation.connect_objective import Participant, PendingIdentity

    people = [Participant(object_id=key, name=name) for key, name in
              (("person", "Elira Vale"), ("other", "Elira Reed"), ("watch", "Northern Watch"))]
    pending = PendingIdentity(origin_turn=uuid4(), question_turn=uuid4(), missing="source", fixed=people[-1],
        predicate="leads", alternatives=tuple(people[:2]), native_world_id="world", binding_version=1, revision_id="rev")
    command = connect.ConnectRequest(answer, turn_id=uuid4(), pending=pending, answer_to=pending.question_turn)
    view = dict(nodes=[dict(id=item.object_id, presentation=dict(recorded_names=[item.name])) for item in people],
                completeness={}, capabilities=dict(connect=True, allowed_predicates=[], allows_custom_predicates=True))
    action = SimpleNamespace(envelope=dict(graph=view, native_world_id="world", binding_version=1))
    calls = []

    async def decide(action, state, options, instruction):
        calls.append(options)
        assert state == dict(request=answer, question="Which record do you mean?",
                             candidates=["Elira Vale", "Elira Reed"], fixed_object="Northern Watch",
                             missing="source", relationship="leads")
        assert options["select_0"] == "Choose Elira Vale only. Keep the role and direction unchanged."
        assert "replace the existing relationship" in options["role"]
        assert options["reverse_0"] == "Choose Elira Vale and reverse the direction. Keep the role. Result: Northern Watch → leads → Elira Vale"
        assert not any("leads" in value for key, value in options.items() if not key.startswith("reverse_"))
        return choice if choice in options else choice + "_0"

    async def role(action, state):
        calls.append(state)
        assert choice == "role" and state == dict(request=answer, objects={"person_0":"Elira Vale","person_1":"Elira Reed"}, actions=["role", "missing_relationship"])
        return dict(action="role", person="person_0", predicate="director")

    monkeypatch.setattr(connect, "identity_decision", decide)
    monkeypatch.setattr(facts, "identity_decision", decide)
    monkeypatch.setattr("apps.live_control_server.services.pi_connect_reasoning.interpret", role)
    from dataclasses import replace
    decision = asyncio.run(connect.classify_continuation(action, pending, command.turn_id, answer))
    if choice == "cancel":
        assert decision.change == "cancel" and decision.participant is None
        return
    result = asyncio.run(connect.answer_identity(replace(command, continuation=decision), action))
    assert len(calls) == 1 + (choice == "role")
    if expected:
        assert (result.source.object_id, result.predicate, result.target.object_id) == expected
    elif choice == "cancel":
        assert result.pending is None
    else:
        assert result.pending == pending.model_copy(update={"question_turn": command.turn_id})


@pytest.mark.parametrize("scenario", ["answer", "rollback", "cancel", "repeat", "upgrade", "supersede", "withheld", "preview_apply", "preview_dismiss", "preview_changed", "preview_reverse", "preview_loss", "question_loss", "restart", "receipt", "lost_cancel", "click", "cross_click", "workspace_click", "cancel_click", "hint", "rebind_hint",
                                      "rejected_before", "rejected_during", "hidden", "lost_hidden"])
@alliance_profile
def test_question_and_objective_share_transaction(
    recap_lane, explorer, world_chat, monkeypatch, scenario, application_state_database, application_state_dsn,
    native_core_dsn,
):
    from application_state.native_graph_explorer.store import NativeGraphExplorerStore
    monkeypatch.setattr(graph, "NativeGraphExplorerStore", NativeGraphExplorerStore)
    from hashlib import sha256
    from types import SimpleNamespace
    from application_state.agent_conversation import AgentConversationService, repository
    from apps.live_control_server.routes import agent
    from apps.live_control_server.services.agent_graph_auth import NativeGraphPrincipal
    from apps.live_control_server.services.play_jev_harness import WorldPiRuntime
    from tests.test_saved_turn_recovery import TURN_URL, _outcome

    session = world_chat
    monkeypatch.setenv("TYPESAFE_JEV_API_KEY", "synthetic-only")
    if scenario in {"hint", "rebind_hint"}:
        ids = _seed_objects(explorer, person="Elira Vale", location="Northern Watch")
    else:
        ids = _seed_record_pair(
            explorer, monkeypatch, native_core_dsn, person="Elira Vale", location="Northern Watch",
        )
    principal = NativeGraphPrincipal("test-" + uuid4().hex, "gm", "hosted_owner")
    monkeypatch.setattr(graph, "_require_access", lambda actor, world: None)
    monkeypatch.setattr(graph.native, "binding", lambda world: {**explorer.bound, "managed_world_id": session.world})
    monkeypatch.setattr(agent, "_chat_turn_principal", lambda *_: principal)
    candidates = graph.action_candidates

    def competing(*args):
        result = candidates(*args)
        result["graph"]["nodes"].append(dict(id="other", presentation=dict(recorded_names=["Elira Reed"])))
        return result

    monkeypatch.setattr(graph, "action_candidates", competing)
    offers = []

    async def decide(action, state, options, instruction, *, counterparts=None):
        offers.append(options)
        if "unknown" in options:
            return next(k for k, value in options.items() if value == "elira → allied with → Northern Watch"), next(k for k,v in counterparts.items() if v=="Northern Watch"), "request"
        if scenario == "preview_reverse":
            return "reverse"
        if scenario in {"cancel", "lost_cancel"}:
            return "cancel"
        if scenario == "repeat" and len(offers) == 2:
            return "unresolved"
        return next(k for k, value in options.items() if value.startswith("Choose Elira Vale only."))

    monkeypatch.setattr(connect, "identity_decision", decide)
    monkeypatch.setattr(facts, "identity_decision", decide)
    opening_wire = Wire("preview_graph_connect" if scenario.startswith("preview_") else "graph_connect")
    session.app.state.agent_turn_runtime = WorldPiRuntime(decision_transport=opening_wire)
    key = str(uuid4())
    payload = {
        **session.payload, "turn_id": key, "client_thread_id": key,
        "surface": {"surface_id": "plan", "instance_id": key},
        "client_work_state": "none",
        "graph_request": {"mode": "world", "world_id": session.world, "campaign_id": None, "revision_pin": None,
                          "focus": {"kind": "none", "session_id": None, "campaign_id": None}},
        "message": SAVE.replace("Elira Vale", "Elira"),
    }
    if scenario in {"preview_loss", "question_loss"}:
        import os
        import signal
        import psycopg
        from tests.turn_worker_loss import kill_worker_at
        from tests.test_saved_turn_recovery import _status

        def stop_before_reply(self, result, transition):
            assert transition.outcome == "question"
            os.kill(os.getpid(), signal.SIGKILL)

        with monkeypatch.context() as patch:
            patch.setattr(AgentConversationService, "complete_objective_turn", stop_before_reply)
            kill_worker_at(lambda: session.client.post(TURN_URL, json=payload))
        live = _status(session.client, session.world, key).json()
        assert live["status"] == "running"
        with psycopg.connect(application_state_dsn) as conn:
            assert conn.execute("UPDATE agent.turn SET claim_expires_at=clock_timestamp()-interval '1 second' "
                                "WHERE turn_id=%s AND status='running'", (live["turn_id"],)).rowcount == 1
            assert not conn.execute("SELECT 1 FROM agent.turn_graph_write WHERE turn_id=%s", (live["turn_id"],)).fetchone()
            assert not conn.execute("SELECT 1 FROM application_state.native_graph_explorer_operations "
                                    "WHERE managed_world_id=%s", (session.world,)).fetchone()
        lost = _status(session.client, session.world, key).json()
        assert lost["status"] == "expired" and not lost.get("continuation")
        return
    if scenario == "rollback":
        monkeypatch.setattr(repository, "complete_claimed_turn", lambda *a, **kw: None)
    if scenario == "restart":
        import os
        import signal
        from tests.turn_worker_loss import kill_worker_at

        def send_question():
            result = session.client.post(TURN_URL, json=payload)
            assert result.status_code == 200
            os.kill(os.getpid(), signal.SIGKILL)

        kill_worker_at(send_question)
    else:
        response = session.client.post(TURN_URL, json=payload, headers={"Prefer": "return=saved-turn"})
    service = AgentConversationService()
    pointer = service.get_world_pointer(session.world)
    scope = SimpleNamespace(world_id=session.world, conversation_id=pointer.active_conversation_id)
    actor = sha256(principal.subject.encode()).hexdigest()
    pending = service.pending_objective(scope, actor)[0]
    assert len(offers) == int(scenario != "restart"), response.text[:330] if scenario != "restart" else offers
    if scenario == "rollback":
        assert response.status_code != 200 and pending is None
        return
    if scenario != "restart":
        assert response.status_code == 200, response.text[:500]
    saved = _outcome(session.client, session.world, key).json()["saved_turn"]
    assert str(pending.question_turn) == saved["turn_id"]
    from application_state.agent_conversation.library import read_active_messages
    history = read_active_messages(session.world, limit=10, before_sequence=None)
    preview = scenario.startswith("preview_")
    assert history["messages"][-1]["user_question"] == {**pending.card(preview=preview), "surfaces": ["build", "plan", "index", "workspace"]}
    assert saved["user_question"] == history["messages"][-1]["user_question"]
    if scenario == "click":
        assert response.json()["saved_turn"] == saved
    if scenario == "upgrade":
        import psycopg
        from alembic import command
        from psycopg.types.json import Jsonb
        from tests.application_state.test_agent_conversation_postgres import _historical_turn
        from application_state.agent_conversation.conversation_objective import current_question, visible_question

        with service._transaction() as conn:
            opening, = conn.execute("SELECT opening FROM agent.capability_claim WHERE turn_id=%s",
                                    (pending.question_turn,)).fetchone()
        with _historical_turn(application_state_database, pending.question_turn, "20261216_0248") as (dsn, config):
            with psycopg.connect(dsn) as conn:
                conn.execute("INSERT INTO agent.turn_graph_write (turn_id,root_turn_id,opening) VALUES (%s,%s,%s)",
                             (pending.question_turn, pending.question_turn, Jsonb(opening)))
                conn.execute("""INSERT INTO agent.connect_transition(turn_id,actor_key,outcome,pending)
                                VALUES (%s,%s,'question',%s)""",
                             (pending.question_turn, actor, Jsonb(pending.model_dump(mode="json"))))
            command.upgrade(config, "20261216_0249")
            with psycopg.connect(dsn) as conn:
                assert visible_question(conn, session.world, scope.conversation_id, actor, pending.question_turn) == (
                    pending.question_turn, "graph_connect")
                assert current_question(conn, session.world, scope.conversation_id, actor) == (pending, payload["message"])
                assert conn.execute(
                    "SELECT opening, grant_basis, origin_turn FROM agent.capability_claim WHERE turn_id=%s",
                    (pending.question_turn,)).fetchone() == (opening, "instruction", pending.origin_turn)
        return
    assert pending.fixed.object_id == ids["tower"] and pending.predicate == "allied_with"
    assert service.pending_objective(scope, "another actor")[0] is None
    assert service.pending_objective(SimpleNamespace(world_id=session.world, conversation_id=uuid4()), actor)[0] is None
    assert service.pending_objective(SimpleNamespace(world_id="another", conversation_id=scope.conversation_id), actor)[0] is None
    session.app.state.agent_conversation_service = service

    def next_message(message):
        current = service.get_world_pointer(session.world)
        payload.update(turn_id=str(uuid4()), message=message, conversation_baseline={
            "observed_reply_id": str(service.pending_objective(scope, actor)[0].question_turn),
            "expected_pointer_revision": current.revision, "expected_active_conversation_id": str(scope.conversation_id)})

    if preview:
        assert "preview" in pending.card(preview=True)["consequence"]
        next_message("Apply")
        payload["conversation_baseline"]["question_answer"] = dict(
            question_turn=str(pending.question_turn), action="apply")
        assert session.client.post(TURN_URL, json=payload).status_code == 409
        item = next(p for p in pending.alternatives if p.object_id == ids["alice"])
        next_message(item.label())
        payload["conversation_baseline"]["question_answer"] = dict(
            question_turn=str(pending.question_turn), action="select", key=pending.choice_key(item))
        result = session.client.post(TURN_URL, json=payload)
        assert result.status_code == 200, result.text[:360]
        proposal = service.pending_objective(scope, actor)[0]
        assert proposal.origin_turn == pending.origin_turn and proposal.source == item
        card = read_active_messages(session.world, limit=10, before_sequence=None)["messages"][-1]["user_question"]
        assert card["mode"] == "preview" and card == {**proposal.card(), "surfaces": ["build", "plan", "index", "workspace"]}
        updated = _outcome(session.client, session.world, payload["turn_id"]).json()["saved_turn"]
        assert updated["user_question"] == card
        assert updated["previous_question"] == str(pending.question_turn)
        assert "user_question" not in _outcome(session.client, session.world, key).json()["saved_turn"]
        assert not _outcome(session.client, session.world, payload["turn_id"]).json()["saved_turn"].get("graph_write_receipt")
        if scenario == "preview_reverse":
            next_message("Show the opposite direction instead")
            result = session.client.post(TURN_URL, json=payload)
            assert result.status_code == 200, result.text[:360]
            reversed_fact = service.pending_objective(scope, actor)[0]
            assert (reversed_fact.source, reversed_fact.target) == (proposal.target, proposal.source)
            assert not _outcome(session.client, session.world, payload["turn_id"]).json()["saved_turn"].get("graph_write_receipt")
            next_message("Apply")
            payload["conversation_baseline"]["question_answer"] = dict(
                question_turn=str(proposal.question_turn), action="apply")
            assert session.client.post(TURN_URL, json=payload).status_code == 409
            assert service.pending_objective(scope, actor)[0] == reversed_fact
            return
        if scenario == "preview_changed":
            def changed(*args):
                current = competing(*args)
                for node in current["graph"]["nodes"]:
                    if node["id"] == item.object_id:
                        node["presentation"]["recorded_names"] = ["Someone else"]
                return current
            monkeypatch.setattr(graph, "action_candidates", changed)
        apply = scenario != "preview_dismiss"
        next_message("Apply" if apply else "Dismiss")
        payload["conversation_baseline"]["question_answer"] = dict(
            question_turn=str(proposal.question_turn), action="apply" if apply else "cancel")
        for _ in range(2):
            result = session.client.post(TURN_URL, json=payload)
            assert result.status_code == 200, result.text[:360]
        saved = _outcome(session.client, session.world, payload["turn_id"]).json()["saved_turn"]
        assert bool(saved.get("graph_write_receipt")) == (scenario == "preview_apply")
        assert service.pending_objective(scope, actor)[0] is None
        assert len(offers) == 1
        return

    if scenario in {"supersede", "withheld"}:
        from dataclasses import replace
        from application_state.agent_conversation import conversation_objective as objectives
        from application_state.agent_conversation.surface_action_catalog import CONNECT

        # Stand in for another owner. Its old payload must never reach Graph.
        next_message(SAVE)
        other = replace(CONNECT, key="other")
        if scenario == "supersede":
            # Add the older owner without removing the live operations offered on this Send.
            monkeypatch.setattr(objectives.catalog, "CAPABILITIES", {**objectives.catalog.CAPABILITIES, other.key: other})
        with service._transaction() as conn:
            for table in ("capability_claim", "objective_transition"):
                conn.execute(f"UPDATE agent.{table} SET capability=%s WHERE turn_id=%s",
                             (other.key, pending.question_turn))
        if scenario == "withheld":
            visible = read_active_messages(session.world, limit=10, before_sequence=None)["messages"][-1]
            assert visible["assistant_text"] == history["messages"][-1]["assistant_text"]
            assert "user_question" not in visible
            old = dict(payload["conversation_baseline"], question_answer=dict(
                question_turn=str(pending.question_turn), action="cancel"))
            denied = session.client.post(TURN_URL, json={**payload, "turn_id": str(uuid4()),
                "conversation_baseline": old, "message": "Cancel request"})
            assert denied.status_code == 409
        seen = []

        def execute(command, **kwargs):
            assert command.pending is command.continuation is None
            assert command.answer_to == pending.question_turn
            seen.append(command.turn_id)
            root = SimpleNamespace(world_id=scope.world_id, conversation_id=scope.conversation_id,
                                   effect_root=command.turn_id)
            with service._transaction() as conn:
                change = objectives.recovered_transition(conn, root, outcome="rejected")
                assert change.capability == CONNECT.key and change.previous_question == pending.question_turn
                assert conn.execute(
                    "SELECT origin_turn FROM agent.capability_claim WHERE turn_id=%s",
                    (command.turn_id,)).fetchone() == (command.turn_id,)
            return "No change."

        monkeypatch.setattr(chat, "execute", execute)
        response = session.client.post(TURN_URL, json=payload)
        assert response.status_code == 200, response.text[:400]
        assert len(seen) == 1 and service.pending_objective(scope, actor)[0] is None
        return

    if scenario in {"hint", "rebind_hint"}:
        queries = []

        def lookup(envelope, world, principal, query):
            queries.append(query)
            return SimpleNamespace(outcome="empty", matched_node_ids=[], nodes=[])

        monkeypatch.setattr(facts, "search", lookup)
        original = pending

        def submit(action, message, status=200):
            next_message(message)
            baseline = payload["conversation_baseline"]
            baseline["question_answer"] = dict(action=action, question_turn=baseline["observed_reply_id"])
            for _ in range(2):
                reply = session.client.post(TURN_URL, json=payload)
                assert reply.status_code == status, reply.text[:500]
            return service.pending_objective(scope, actor)[0]

        pending = submit("reject", "None of these")
        assert not pending.alternatives and not queries
        assert set(pending.rejected) == {p.object_id for p in original.alternatives}
        assert submit("reject", "None of these", 409) == pending
        pending = submit("search", "Westbridge")
        assert pending.card()["no_match"] and pending.fixed == original.fixed
        assert pending.predicate == original.predicate and pending.origin_turn == original.origin_turn
        checks = []

        def unchanged(*args, **kwargs):
            checks.append(kwargs["if_changed_from"])
            assert kwargs["if_changed_from"] == (pending.native_world_id, pending.binding_version, pending.revision_id)
            assert candidates(*args, **kwargs) is None

        with monkeypatch.context() as reuse:
            reuse.setattr(graph, "action_candidates", unchanged)
            repeated = submit("search", "WESTBRIDGE")
        assert len(checks) == 1
        with monkeypatch.context() as denied:
            def revoked(*args, **kwargs):
                assert kwargs["authorize_after_read"]
                raise graph.NativeGraphExplorerError("denied", "Access revoked", 403)

            denied.setattr(graph, "_assert_binding", revoked)
            with pytest.raises(graph.NativeGraphExplorerError, match="Access revoked"):
                candidates(session.world, principal, "WESTBRIDGE", if_changed_from=checks[0])
        assert repeated == pending.model_copy(update={"question_turn": repeated.question_turn})
        assert queries == ["Westbridge"] and len(offers) == 1

        # The first result races an unrelated publication. The new pin can
        # resolve the very same hint without trusting the previous hit.
        revisions = iter(["old", "later", "later"])

        def updated(*args, if_changed_from=None):
            result = competing(*args)
            result["graph"]["revision_id"] = next(revisions, "later")
            result["graph"]["nodes"].append(dict(id="new", presentation=dict(recorded_names=["Mara Westbridge"])))
            return result

        def now_present(envelope, world, principal, query):
            queries.append(query)
            if envelope["graph"]["revision_id"] == "old":
                return SimpleNamespace(outcome="enough", matched_node_ids=["expired"],
                                       nodes=[SimpleNamespace(node_id="expired", label="Old Westbridge")])
            assert envelope["graph"]["revision_id"] == "later"
            return SimpleNamespace(outcome="enough", matched_node_ids=["new"],
                                   nodes=[SimpleNamespace(node_id="new", label="Mara Westbridge")])

        monkeypatch.setattr(graph, "action_candidates", updated)
        monkeypatch.setattr(facts, "search", now_present)
        refreshed = submit("search", "Westbridge")
        assert [p.object_id for p in refreshed.alternatives] == ["new"]
        assert refreshed.revision_id == "later" and queries == ["Westbridge"] * 3
        submit("reject", "None of these")

        def namesakes(*args):
            result = updated(*args)
            excluded = {original.fixed.object_id, "new"}
            for node in result["graph"]["nodes"]:
                if node["id"] in excluded:
                    node["presentation"]["recorded_names"].append("Nolan Vale")
                    excluded.remove(node["id"])
            assert not excluded
            for key in ("one", "two"):
                result["graph"]["nodes"].append(dict(id=key, presentation=dict(recorded_names=["Nolan Vale"])))
            return result

        monkeypatch.setattr(graph, "action_candidates", namesakes)
        exact = submit("search", "nOLAN   VALE")
        assert {p.object_id for p in exact.alternatives} == {"one", "two"}
        assert exact.fixed == original.fixed and exact.predicate == original.predicate
        assert queries == ["Westbridge"] * 3 and len(offers) == 1
        submit("reject", "None of these")
        revisions = iter(["old", "later", "newest"])
        monkeypatch.setattr(graph, "action_candidates", updated)
        raced = submit("search", "Southbridge")
        assert raced.fixed == original.fixed and raced.predicate == original.predicate
        assert raced.missing == original.missing and raced.origin_turn == original.origin_turn
        assert not raced.alternatives and raced.no_match and raced.revision_id == "later"
        assert queries[-2:] == ["Southbridge"] * 2 and len(queries) == 5
        revisions = iter(["newest"])
        monkeypatch.setattr(facts, "search", lookup)
        latest = submit("search", "Southbridge")
        assert latest.revision_id == "newest" and latest.no_match
        assert queries[-3:] == ["Southbridge"] * 3 and len(queries) == 6

        if scenario == "hint":
            assert submit("cancel", "Cancel request") is None
            return

        def rebound(*args):
            result = updated(*args)
            if result["graph"]["revision_id"] == "rebound":
                result["binding_version"] += 1
            return result

        revisions = iter(["old", "rebound"])
        monkeypatch.setattr(graph, "action_candidates", rebound)
        monkeypatch.setattr(facts, "search", now_present)
        assert submit("search", "Eastbridge") is None
        assert queries[-1] == "Eastbridge" and len(queries) == 7
        assert not graph.graph(graph.NativeGraphExplorerGraphRequest(managed_world_id=session.world),
                               principal)["graph"]["edges"]
        return
    if scenario == "answer":
        from application_state.errors import ApplicationStateConflictError
        from application_state.agent_conversation.types import ConversationBaseline

        next_message("Choose Elira Vale")
        baseline = ConversationBaseline.model_validate(payload["conversation_baseline"])
        admission = service.admit_conversation(session.world, actor, payload["turn_id"], baseline)
        assert admission.question_turn == pending.question_turn
        other_actor = sha256(b"someone-else").hexdigest()
        assert service.admit_conversation(session.world, other_actor, payload["turn_id"], baseline).question_turn is None
        for field, value in (("expected_pointer_revision", pointer.revision + 1),
                             ("expected_active_conversation_id", uuid4()), ("observed_reply_id", uuid4())):
            with pytest.raises(ApplicationStateConflictError):
                service.admit_conversation(session.world, actor, payload["turn_id"],
                                           baseline.model_copy(update={field: value}))
        with pytest.raises(ApplicationStateConflictError):
            service.admit_conversation("wrong-world", actor, payload["turn_id"], baseline)
        for bad in (None, baseline.model_dump(mode="json", exclude={"observed_reply_id"})):
            rejected = session.client.post(TURN_URL, json={**payload, "conversation_baseline": bad})
            assert rejected.status_code == 422, rejected.text[:250]
        assert session.client.post(TURN_URL, json={**payload, "observed_reply_id": saved["turn_id"]}).status_code == 422
        assert service.pending_objective(scope, actor)[0] == pending and len(offers) == 1
    if scenario == "restart":
        next_message("What is a good name for a bakery?")
        with monkeypatch.context() as ordinary:
            ordinary.setattr(session.app.state, "agent_turn_runtime", session.runtime)
            result = session.client.post(TURN_URL, json={**session.payload,
                "turn_id": payload["turn_id"], "message": payload["message"],
                "conversation_baseline": payload["conversation_baseline"]})
            assert result.status_code == 200, result.text[:500]
            intervening = _outcome(session.client, session.world, payload["turn_id"]).json()["saved_turn"]["turn_id"]
        assert service.pending_objective(scope, actor)[0] == pending
    if scenario == "repeat":
        pending, original = service.pending_objective(scope, actor)
        assert original == payload["message"]
        next_message(original)
        with monkeypatch.context() as repeat:
            repeat.setattr(graph, "action_candidates", lambda *args: pytest.fail("repeated instruction read Graph"))
            response = session.client.post(TURN_URL, json=payload)
            assert response.status_code == 200 and len(offers) == 1
        pending, repeated = service.pending_objective(scope, actor)
        assert repeated == original and pending.question_turn != pending.origin_turn
        next_message("I'm still deciding.")
        response = session.client.post(TURN_URL, json=payload)
        assert response.status_code == 200, response.text[:500]
        newer = service.pending_objective(scope, actor)[0]
        assert newer.question_turn != pending.question_turn
        # A recovery opening at sequence 2 must not consume either the
        # earlier answer itself or a later clarification already in history.
        prefix = service.list_turns(session.world, scope.conversation_id, opening=True, before_sequence=2)
        assert [turn.turn_id for turn in prefix] == [pending.origin_turn]
        assert not service.list_turns(session.world, scope.conversation_id, opening=True, before_sequence=1)
        assert newer == pending.model_copy(update={"question_turn": newer.question_turn})
        from application_state.agent_conversation.conversation_objective import append_transition, claim_question, Transition
        from application_state.errors import ApplicationStateConflictError
        with service._transaction() as conn, pytest.raises(ApplicationStateConflictError, match="question has changed"):
            append_transition(conn, scope, Transition(capability="graph_connect", actor_key=actor, previous_question=pending.question_turn,
                                                       outcome="cancelled"))
        from datetime import datetime, timezone
        late = SimpleNamespace(world_id=scope.world_id, conversation_id=scope.conversation_id,
                               sequence=3, accepted_at=datetime.now(timezone.utc))
        with service._transaction() as conn:
            for stale in (pending.question_turn, None, uuid4()):
                with pytest.raises(ApplicationStateConflictError, match="does not belong"):
                    claim_question(conn, late, actor, stale)
            assert claim_question(conn, late, actor, newer.question_turn) == (newer, newer.question_turn)
            late.user_text = original
            forged = connect.Continuation(question_turn=newer.question_turn, turn_id=uuid4(),
                                          change="select", participant=newer.alternatives[0].object_id)
            with pytest.raises(ApplicationStateConflictError, match="unchanged"):
                claim_question(conn, late, actor, newer.question_turn, continuation=forged)
    if scenario == "receipt":
        # Only the owner receipt and durable root survive a lost response.
        def receipt_only(result, transition):
            assert result.graph_write_receipt
            return service.complete_turn(result)

        monkeypatch.setattr(service, "complete_objective_turn", receipt_only)
    cancelling = scenario in {"cancel", "lost_cancel", "cancel_click"}
    if cancelling:
        # The ordinary opening cannot authorize this cancellation.
        monkeypatch.setattr(graph, "action_candidates", lambda *args: pytest.fail("cancel cannot read Graph"))
    next_message("Never mind." if cancelling else "Elira Vale, not Elira Reed.")
    hidden = scenario in {"hidden", "lost_hidden"}
    clicked = hidden or scenario in {"click", "cross_click", "workspace_click", "cancel_click", "rejected_before", "rejected_during"}
    if clicked:
        choice = next(c for c in pending.card()["choices"] if c["view"]["id"] == ids["alice"])
        answer = {"question_turn": str(pending.question_turn), "action": "select", "key": choice["key"]}
        payload["message"] = "Cancel request" if cancelling else " · ".join(filter(None, (choice["name"], choice["kind"], choice["detail"])))
        payload["conversation_baseline"]["question_answer"] = answer
        if scenario in {"cross_click", "workspace_click"}:
            # An unavailable effect in Run must leave the original Prep choice intact.
            denied = session.client.post(TURN_URL, json={**payload, "turn_id": str(uuid4()),
                "surface": {"surface_id": "play", "instance_id": "run"}})
            assert denied.status_code == 403 and denied.json()["detail"]["code"] == "question_denied"
            assert service.pending_objective(scope, actor)[0] == pending
            destination = "workspace" if scenario == "workspace_click" else "build"
            payload["surface"] = {"surface_id": destination, "instance_id": "page"}
        for patch in ({"key": str(uuid4())}, {"question_turn": str(uuid4())}):
            forged = {**payload, "conversation_baseline": {**payload["conversation_baseline"],
                                                          "question_answer": {**answer, **patch}}}
            response = session.client.post(TURN_URL, json=forged)
            assert response.status_code == 409, response.text[:300]
        if cancelling:
            answer.update(action="cancel")
            del answer["key"]
        assert session.client.post(TURN_URL, json={**payload, "message": "A different choice"}).status_code == 409
        monkeypatch.setattr(connect, "classify_continuation", lambda *a: pytest.fail("Reopened choice"))
    rejected = scenario in {"rejected_before", "rejected_during"}
    if hidden:
        from apps.live_control_server.services import native_graph_record_commit as record_commit

        monkeypatch.setattr(record_commit, "read_admitted_link_strings", lambda *args, **kwargs: None)
        if scenario == "lost_hidden":
            from tests.test_saved_turn_recovery import _status
            confirm = graph.confirm

            def drop(identity, principal, *, receipt_only):
                assert receipt_only
                result = confirm(identity, principal, receipt_only=receipt_only)
                assert result["status"] == "committed"
                raise graph.NativeGraphExplorerError("lost", "Lost acknowledgement", 503)

            monkeypatch.setattr(graph, "confirm", drop)
            response = session.client.post(TURN_URL, json=payload)
            assert response.status_code == 503, response.text[:400]
            status = _status(session.client, session.world, payload["turn_id"]).json()
            payload["continuation"] = {k: status[k] for k in ("conversation_id", "turn_id", "revision")}
            monkeypatch.setattr(graph, "confirm", lambda *a: pytest.fail("Reconfirmed a hidden commit"))
    if rejected:
        from tests.test_saved_turn_recovery import _status
        from application_state.agent_conversation import conversation_objective

        def reject(identity, principal, *, receipt_only):
            assert receipt_only
            with graph._open_store(principal, session.world) as store, store.atomic():
                store.mark_rejected(str(identity.operation_id), code="stale", error="Stale", updated_at=graph._now())
            return graph.operation(identity, principal, receipt_only=receipt_only)

        def interrupt(identity, principal, *, receipt_only):
            assert receipt_only
            if scenario == "rejected_before":
                reject(identity, principal, receipt_only=receipt_only)
            raise graph.NativeGraphExplorerError("lost", "Lost acknowledgement", 503)

        monkeypatch.setattr(graph, "confirm", interrupt)
        response = session.client.post(TURN_URL, json=payload)
        assert response.status_code == 503, response.text[:400]
        status = _status(session.client, session.world, payload["turn_id"]).json()
        payload["continuation"] = {k: status[k] for k in ("conversation_id", "turn_id", "revision")}
        assert service.pending_objective(scope, actor)[0] == pending
        with service._transaction() as conn, monkeypatch.context() as patch:
            root = SimpleNamespace(world_id=scope.world_id, conversation_id=scope.conversation_id,
                                   effect_root=status["turn_id"])
            assert conversation_objective.recovered_transition(conn, root, outcome="rejected")
            newer = pending.model_copy(update={"question_turn": uuid4()})
            patch.setattr(conversation_objective, "current_question", lambda *a: (newer, None))
            assert conversation_objective.recovered_transition(conn, root, outcome="rejected") is None
        monkeypatch.setattr(graph, "confirm", reject if scenario == "rejected_during"
                            else lambda *a: pytest.fail("Reconfirmed a rejection"))
    if scenario == "lost_cancel":
        import os
        import signal
        from tests.turn_worker_loss import kill_worker_at

        def lose_handoff():
            claim = service.claim_capability

            def stop_after_transfer(*args, **kwargs):
                result = claim(*args, **kwargs)
                assert result[0].status == "completed"
                os.kill(os.getpid(), signal.SIGKILL)

            service.claim_capability = stop_after_transfer
            session.client.post(TURN_URL, json=payload)

        kill_worker_at(lose_handoff)
        assert service.pending_objective(scope, actor)[0] is None
    if scenario == "restart":
        payload["conversation_baseline"]["observed_reply_id"] = intervening
    for _ in range(2):
        response = session.client.post(TURN_URL, json=payload)
        assert response.status_code == 200, response.text[:500]
        saved = _outcome(session.client, session.world, payload["turn_id"]).json()["saved_turn"]
        if hidden:
            assert not saved.get("graph_write_receipt") and "committed" in saved["assistant_text"]
            request = graph.NativeGraphExplorerGraphRequest(managed_world_id=session.world)
            edge, = graph.graph(request, principal)["graph"]["edges"]
            assert edge["source_id"] == ids["alice"] and edge["target_id"] == ids["tower"]
            with service._transaction() as conn:
                assert conn.execute("SELECT outcome FROM agent.objective_transition WHERE turn_id=%s",
                                    (saved["turn_id"],)).fetchone()[0] == "committed"
        elif rejected:
            assert not saved.get("graph_write_receipt") and "rejected" in saved["assistant_text"]
            request = graph.NativeGraphExplorerGraphRequest(managed_world_id=session.world)
            assert not graph.graph(request, principal)["graph"]["edges"]
        elif cancelling:
            assert not saved.get("graph_write_receipt") and "Cancelled" in saved["assistant_text"]
        else:
            assert saved["graph_write_receipt"]["node_id"] == ids["alice"]
        assert service.pending_objective(scope, actor)[0] is None
        history = read_active_messages(session.world, limit=10, before_sequence=None)
        assert not any("user_question" in m for m in history["messages"])
        if scenario in {"cross_click", "workspace_click"}:
            assert saved["provenance"]["surface_id"] == destination
            assert saved["graph_write_receipt"]["node_id"] == ids["alice"]
        if clicked:
            assert saved["previous_question"] == str(pending.question_turn)
            assert "user_question" not in _outcome(session.client, session.world, key).json()["saved_turn"]
        assert opening_wire.calls == (0 if scenario == "restart" else 2)
        assert len(offers) == 2 + (scenario == "repeat") - (scenario in {"restart", "lost_cancel"}) - clicked
    if clicked:
        payload.pop("continuation", None)
        payload["conversation_baseline"]["question_answer"] = {
            "action": "select", "key": str(uuid4()), "question_turn": str(pending.question_turn)}
        assert session.client.post(TURN_URL, json=payload).status_code == 409
        stale = session.client.post(TURN_URL, json={**payload, "turn_id": str(uuid4())})
        assert stale.status_code == 409 and stale.json()["detail"]["code"] == "question_answer_stale"

    if scenario in {"answer", "cancel"}:
        # A new client request can still be answering the old question in another tab.
        from datetime import datetime, timezone
        from application_state.agent_conversation.conversation_objective import claim_question
        from application_state.errors import ApplicationStateConflictError
        late = SimpleNamespace(world_id=scope.world_id, conversation_id=scope.conversation_id,
                               sequence=3, accepted_at=datetime.now(timezone.utc))
        with service._transaction() as conn:
            with pytest.raises(ApplicationStateConflictError, match="does not belong"):
                claim_question(conn, late, actor, pending.question_turn)
            assert claim_question(conn, late, actor, None) == (None, None)
            evidence, = conn.execute(
                "SELECT opening->'continuation' FROM agent.capability_claim WHERE turn_id=%s",
                (saved["turn_id"],),
            ).fetchone()
            assert evidence == {
                "turn_id": saved["turn_id"], "question_turn": str(pending.question_turn),
                "change": "cancel" if cancelling else "select", "participant": None if cancelling else ids["alice"],
            }
        from application_state.agent_conversation.types import ConversationDeleteCommand
        service.delete_conversation(ConversationDeleteCommand(
            command_id=uuid4(), world_id=scope.world_id, conversation_id=scope.conversation_id,
            expected_pointer_revision=pointer.revision, expected_active_conversation_id=scope.conversation_id,
        ))
        assert service.pending_objective(scope, actor)[0] is None


def test_role_name_is_available_only_on_independent_pairs(monkeypatch):
    import asyncio

    view = dict(nodes=[dict(id=key, presentation=dict(recorded_names=[name]))
                       for key, name in (("person", "Elira Vale"), ("role", "Captain"), ("watch", "Northern Watch"))],
                completeness={}, capabilities=dict(connect=True, allowed_predicates=[], allows_custom_predicates=True))
    message = "Connect Elira Vale to Northern Watch as captain of the royal city guard."
    label = "captain_of_the_royal_city_guard"
    command = connect.ConnectRequest(message)
    refs = facts.references(view, message)
    proposal = dict(action="connect", source="b", target="c", counterpart="c", predicate=label)
    binding = facts.directed(command, dict(graph=view), refs, proposal)
    assert isinstance(facts.directed(command, dict(graph=view), refs, dict(proposal, predicate="leads")), str)
    action = connect.GraphConnect({}, binding, None, None, lambda: None, None, [])
    args = asyncio.run(action.choose(message)).arguments
    common = dict(managed_world_id="managed", native_world_id="world", binding_version=1,
                  expected_revision_id="rev", operation_id=str(uuid4()))
    request = action.request(args, **common)
    assert (request.source_id, request.target_id, request.predicate) == ("person", "watch", label)
    with pytest.raises(ValueError, match="Unbound directed relationship"):
        action.request(dict(args, target="a"), **common)


def test_binding_direction_ambiguity_and_incomplete_view(explorer):
    ids = _seed_objects(explorer, person="Elira Vale", location="Northern Watch")
    view = _read(explorer).json()["graph"]
    assert facts.references(view, SAVE).labels == {"a":"Elira Vale", "b":"Northern Watch"}
    assert len(facts.references(view, SAVE.replace("Elira Vale", "Elira")).groups) == 1
    view["completeness"].update(status="partial", reasons=["non_graph_assertions"], omitted_assertions=1)
    assert len(facts.references(view, SAVE).groups) == 2
    view["completeness"]["reasons"].append("core_listing_incomplete")
    assert "incomplete" in facts.references(view, SAVE)
    view["completeness"]["reasons"].pop()
    view["completeness"]["unexamined_assertions"] = 1
    assert "incomplete" in facts.references(view, SAVE)
    view["completeness"]["unexamined_assertions"] = 0
    view["nodes"].append({"id":"other","presentation":{"recorded_names":["Elira Vale"]}})
    for message in (SAVE, SAVE.replace("Elira Vale", "Elira")):
        assert len(facts.references(view, message).groups["a"]) == 2
    view["completeness"]["omitted_entities"] = 1
    assert "incomplete" in facts.references(view, SAVE)


@pytest.mark.parametrize("surface", ["plan", "workspace"])
@pytest.mark.parametrize("message, choice, expected, recap_lane", [
    (OM04_VARIANT, "graph_create_and_connect", "sibling", None),
    (REVERSE, "graph_create_and_connect", "linked", None),
    (COMPOUND, "graph_create_and_connect", "hidden", None),
    (COMPOUND, "graph_create_and_connect", "linked", None),
    (COMPOUND, "clarify", "clarify", None),
    ("Add him", "add_person", "committed", None),
    (ADD, "add_person", "committed", None),
    (ADD, "add_location", "rejected", None),
    (ADD, "clarify", "clarify", None),
    (SAVE, "graph_connect", "committed", ALLIANCE_PROFILE),
    (SAVE, "graph_connect", "rejected", ALLIANCE_PROFILE),
    (SAVE, "clarify", "clarify", ALLIANCE_PROFILE),
    (SAVE.replace("Elira Vale", "Missing"), "graph_connect", "clarify", None),
], indirect=["recap_lane"])
def test_turn_service_records_pi_result_once(
    recap_lane, surface, explorer, world_chat, monkeypatch, message, choice, expected, native_core_dsn,
):
    from application_state.native_graph_explorer.store import NativeGraphExplorerStore
    monkeypatch.setattr(graph, "NativeGraphExplorerStore", NativeGraphExplorerStore)
    from apps.live_control_server.routes import agent
    from apps.live_control_server.services.agent_graph_auth import NativeGraphPrincipal
    from tests.test_saved_turn_recovery import TURN_URL, _outcome

    chat = world_chat
    async def missing(action, state):
        assert "Missing" in message and "connect" not in state["actions"]
        return dict(action="missing_relationship")
    monkeypatch.setattr(facts, "interpret", missing)
    monkeypatch.setenv("TYPESAFE_JEV_API_KEY", "synthetic-only")
    ids = _seed_record_pair(
        explorer, monkeypatch, native_core_dsn,
        person="Elira Vale", location="Old Mill" if message == COMPOUND else "Northern Watch",
    )
    if expected == "hidden":
        from apps.live_control_server.services import native_graph_record_commit as record_commit

        monkeypatch.setattr(record_commit, "read_admitted_connected_strings", lambda *args, **kwargs: None)
    principal = NativeGraphPrincipal("test-" + uuid4().hex, "gm", "hosted_owner")

    def access(actor, world):
        assert actor == principal and world == chat.world

    monkeypatch.setattr(graph, "_require_access", access)
    monkeypatch.setattr(graph.native, "binding", lambda world: {**explorer.bound, "managed_world_id": chat.world})
    monkeypatch.setattr(agent, "_chat_turn_principal", lambda *_: principal)
    if expected == "rejected":
        def stale(*args, **kwargs):
            raise graph.NativeGraphExplorerError("stale_revision", "World changed", 409)
        monkeypatch.setattr(graph, "prepare", stale)
    from apps.live_control_server.services.play_jev_harness import WorldPiRuntime
    monkeypatch.setattr(connect.pi_world_loop, "run_loop", lambda **_: pytest.fail("second Pi invocation"))
    events, terminals = [], []
    exchange = connect.pi_world_loop._Worker.exchange

    def record(worker, *args, **kwargs):
        event = exchange(worker, *args, **kwargs)
        if event == "complete":
            terminals.append(json.loads(args[0])["result"])
        events.append(event)
        return event

    monkeypatch.setattr(connect.pi_world_loop._Worker, "exchange", record)
    opening = "graph_create_and_connect" if message in (COMPOUND, REVERSE, OM04_VARIANT) else "graph_add" if message in (ADD, "Add him") else None
    chat.app.state.native_statement_writer_transport = wire = Wire(choice, opening=opening)
    chat.app.state.agent_turn_runtime = WorldPiRuntime(decision_transport=wire)
    key = str(uuid4())
    payload = {
        **chat.payload, "turn_id": key, "client_thread_id": key,
        "surface": {"surface_id": surface, "instance_id": key},
        "client_work_state": "none",
        "graph_request": {"mode": "world", "world_id": chat.world, "campaign_id": None, "revision_pin": None,
                          "focus": {"kind": "none", "session_id": None, "campaign_id": None}},
        "message": message,
    }
    payload["client_thread_id"] = str(uuid4())
    extractions = []
    if opening:
        def arguments(state):
            extractions.append(state["request"])
            if opening == "graph_add":
                kind = None if wire.selected == "clarify" else wire.selected.removeprefix("add_")
                if state["request"] == "Add him":
                    assert state["dialogue"][0]["content"] == ADD
                    assert state["dialogue"][1]["content"] == first["assistant_text"]
                return dict(name="Corvin Vale", kind=kind, requires_other_work=False)
            if message == COMPOUND:
                return sibling_arguments(existing="Elira", additional_target="the Old Mill",
                                         additional_predicate="smuggler_at")
            return sibling_arguments(new_object_end="target" if message == REVERSE else "source")

        mock_creation_writer(monkeypatch, arguments)
    if message == "Add him":
        from apps.live_control_server.services import action_arguments
        wire.selected = "clarify"
        prior = chat.client.post(TURN_URL, json=dict(payload, message=ADD, turn_id=str(uuid4())),
                                 headers={"Prefer": "return=saved-turn"})
        assert prior.status_code == 200, prior.text[:500]
        first = prior.json()["saved_turn"]
        payload["conversation_baseline"] = dict(observed_reply_id=first["turn_id"],
            expected_pointer_revision=chat.service.get_world_pointer(chat.world).revision,
            expected_active_conversation_id=first["conversation_id"])
        events.clear()
        wire.selected, wire.calls = choice, 0

        assert extractions == [ADD]
        extractions.clear()
    for _ in range(2):
        response = chat.client.post(TURN_URL, json=payload, headers={"Prefer": "return=saved-turn"})
        assert response.status_code == 200, response.text[:500]
        saved = _outcome(chat.client, chat.world, key).json()["saved_turn"]
        assert response.json()["saved_turn"] == saved
        assert "capability_key" not in saved["provenance"]
        assert saved["client_thread_id"] == payload["client_thread_id"]
        assert response.json().get("capability_reply") == saved["provenance"].get("capability_reply")
        if expected == "clarify" and message != ADD:
            assert response.json()["capability_reply"] is True
            assert "graph_write_root_turn_id" not in response.json()
        attempt, = graph_attempts(chat, saved["turn_id"])
        assert attempt["terminal_status"] == "completed"
        assert wire.calls == 2 + int(message in (SAVE, COMPOUND, REVERSE, OM04_VARIANT))
        assert extractions == ([message] if opening else [])
        assert events.count("world") == events.count("action") == events.count("complete") == 1
        assert events[:3] == ["domain", "world", "action"] and events[-1] == "complete"
        assert not set(events).intersection({"handoff", "write", "context"})
        if message == OM04_VARIANT:
            assert len(extractions) == 1
            after = graph.graph(graph.NativeGraphExplorerGraphRequest(managed_world_id=chat.world), principal)["graph"]
            new, = [n for n in after["nodes"] if n["name"] == "Corvin Vale"]
            edge, = after["edges"]
            assert (edge["source_id"], edge["target_id"]) == (new["id"], ids["alice"])
            assert edge["id"] == saved["graph_write_receipt"]["assertion_id"]
            assert events.count("invoke") == 1
            continue
        if message == REVERSE:
            after = graph.graph(graph.NativeGraphExplorerGraphRequest(managed_world_id=chat.world), principal)["graph"]
            new, = [n for n in after["nodes"] if n["name"] == "Corvin Vale"]
            edge, = after["edges"]
            assert (edge["source_id"], edge["target_id"]) == (ids["alice"], new["id"])
            assert edge["id"] == saved["graph_write_receipt"]["assertion_id"]
            assert events.count("invoke") == 1
            continue
        if message == COMPOUND and expected == "clarify":
            assert "invoke" not in events
            assert not saved.get("graph_write_receipt")
            assert attempt["observations"][-1]["stage"] == "clarify"
            continue
        if message == COMPOUND:
            assert terminals == [dict(owner=choice, outcome="committed")]
            after = graph.graph(graph.NativeGraphExplorerGraphRequest(managed_world_id=chat.world), principal)["graph"]
            assert events.count("invoke") == len(after["edges"]) == (1 if expected == "hidden" else 2)
            if expected == "hidden":
                assert "couldn't verify the additional connection" in saved["assistant_text"]
                assert not saved.get("graph_write_receipt")
                assert attempt["observations"][-1]["stage"] == "committed_hidden"
            else:
                assert saved["graph_write_receipt"]["additional_assertion_id"]
            continue
        if expected == "committed":
            assert "invoke" in events
        if expected != "committed":
            assert not saved.get("graph_write_receipt")
            stages = [event["stage"] for event in attempt["observations"] if event["kind"] == "pi_action"]
            assert stages == (["selected", "invoked", "rejected"] if expected == "rejected" else ["unbound" if message == ADD else expected])
            continue
        if message in (ADD, "Add him"):
            after = graph.graph(graph.NativeGraphExplorerGraphRequest(managed_world_id=chat.world), principal)["graph"]
            node, = [n for n in after["nodes"] if n["name"] == "Corvin Vale"]
            assert node["kind"] == "person" and len(after["nodes"]) == 3 and not after["edges"]
            assert saved["graph_write_receipt"] == {"node_id": node["id"], "assertion_id": None}
            assert saved["assistant_text"] == "Saved in Graph — Corvin Vale."
            assert attempt["observations"][-1]["node_id"] == node["id"]
        else:
            assert saved["graph_write_receipt"]["node_id"] == ids["alice"]
            assert saved["provenance"]["graph_write_root_turn_id"] == saved["turn_id"]
        *providers, decision, invocation, result = attempt["observations"]
        providers = [item for item in providers if item["kind"] == "provider_call" and item["outcome"] == "response_received"]
        assert len({call["provider_attempt_id"] for call in providers}) == wire.calls + len(extractions)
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


@pytest.mark.parametrize("switched, invalid", [(False, None), (True, None), (False, "mixed"), (False, "forged"), (False, "withdrawn")])
@alliance_profile
def test_unrelated_saved_prep_replay(
    recap_lane, explorer, plan_adapter, monkeypatch, tmp_path, switched, invalid, application_state_dsn,
    native_core_dsn,
):
    from application_state.native_graph_explorer.store import NativeGraphExplorerStore
    monkeypatch.setattr(graph, "NativeGraphExplorerStore", NativeGraphExplorerStore)
    from apps.live_control_server.services.agent_graph_auth import NativeGraphPrincipal
    from apps.live_control_server.services.agent_turn_service import execute_agent_turn

    monkeypatch.setenv("TYPESAFE_JEV_API_KEY", "synthetic-only")
    ids = _seed_record_pair(
        explorer, monkeypatch, native_core_dsn,
        person="Elira Vale", location="Northern Watch",
    )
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
                                    expected_pointer_revision=active.pointer_revision, observed_reply_id=None)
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
        return execute_agent_turn(request, runtime=PlanJevHarness(decision_transport=wire), root=tmp_path, pointer_store=HermesSessionPointerStore(tmp_path / "pointers"), native_principal=principal, operator_subject=principal.subject,
            owner_resolver=lambda _: {"kind": "world", "id": world}, work_resolver=resolve,
            native_graph_query_resolver=lambda *_: pytest.fail("unexpected query"),
            historical_work_resolver=lambda *_args, **_kwargs: work, authorize_build_world=lambda _: None,
            graph_resolver=lambda *_: pytest.fail("unrelated graph"), native_statement_transport=wire,
            conversation_service=a.service)

    if invalid == "withdrawn":
        import psycopg
        from apps.live_control_server.services import conversation_opening as opening

        class Lost(Exception):
            pass

        before = _read(explorer).json()["graph"]

        def interrupt(harness, adapter, *, owner, trace, dialogue=(), retained_navigation=()):
            adapter.claim_native_plan_request(dialogue=dialogue)
            harness._interpret_opening_intent(adapter, dialogue, [])
            adapter.stop()
            turn = adapter.fence.turn
            assert len(turn.graph_context_execution.events) == 4
            with psycopg.connect(application_state_dsn) as conn:
                conn.execute("UPDATE agent.turn SET claim_expires_at=clock_timestamp()-interval '1 second' "
                             "WHERE turn_id=%s", (turn.turn_id,))
            raise Lost()

        with monkeypatch.context() as patch:
            patch.setattr(PlanJevHarness, "execute_response", interrupt)
            with pytest.raises(Lost):
                send()
        monkeypatch.setattr(opening, "bindings", lambda: ())
        for _ in range(2):
            denied = send()
            assert denied.answer.status == "ok" and not denied.graph_write_root_turn_id
        assert wire.calls == 1 and _read(explorer).json()["graph"] == before
        return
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
        assert wire.calls == 2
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
    kwargs.update(native_principal=principal, operator_subject=principal.subject, conversation_service=adapter.service,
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


@pytest.mark.parametrize("boundary", ["absent", "checkpoint", "uncertain", "committed"])
@alliance_profile
def test_recover_connect_uses_only_the_frozen_operation(
    recap_lane, explorer, monkeypatch, boundary, application_state_dsn, native_core_dsn,
):
    from application_state.native_graph_explorer.store import NativeGraphExplorerStore
    monkeypatch.setattr(graph, "NativeGraphExplorerStore", NativeGraphExplorerStore)

    monkeypatch.setenv("TYPESAFE_JEV_API_KEY", "synthetic-only")
    ids = _seed_record_pair(
        explorer, monkeypatch, native_core_dsn,
        person="Elira Vale", location="Northern Watch",
    )
    turn = dict(principal=explorer.principal, world_id="managed", turn_id=str(uuid4()))
    identity = chat._identity("managed", turn["turn_id"], step=connect.ConnectRequest.step)
    context = dict(trace=None, transport=Wire(), calls=[], renew=lambda: None)
    if boundary != "absent":
        with monkeypatch.context() as patch:
            class LostWorker(BaseException):
                pass

            if boundary == "checkpoint":
                checkpoint = NativeGraphExplorerStore.checkpoint

                def stop(store):
                    checkpoint(store)
                    raise LostWorker()

                patch.setattr(NativeGraphExplorerStore, "checkpoint", stop)
            else:
                confirm = graph.confirm

                def lose_ack(*args, receipt_only):
                    assert receipt_only and confirm(*args, receipt_only=receipt_only)["status"] == "committed"
                    raise LostWorker()

                patch.setattr(graph, "confirm", lose_ack)
            with pytest.raises(LostWorker):
                chat.execute(connect.ConnectRequest(SAVE), **turn, **context)
        assert len(context["calls"]) == 1
    if boundary != "checkpoint":
        monkeypatch.setattr(graph, "prepare", lambda *_: pytest.fail("prepared again"))
        monkeypatch.setattr(graph, "confirm", lambda *_: pytest.fail("confirmed again"))
    monkeypatch.setattr(graph, "action_candidates", lambda *_: pytest.fail("rediscovered candidates"))
    monkeypatch.setattr(connect.pi_world_loop, "run_loop", lambda **_: pytest.fail("redispatched Pi"))
    recovery = connect.ConnectRecovery()
    if boundary == "absent":
        with pytest.raises(chat.GraphWriteUnverified, match="No frozen"):
            chat.execute(recovery, **turn, **context)
        assert not context["calls"] and not _read(explorer).json()["graph"]["edges"]
        return
    if boundary == "uncertain":
        with monkeypatch.context() as patch:
            patch.setattr(graph, "operation", lambda *args, **kwargs: {"status": "unknown"})
            with pytest.raises(chat.GraphWriteUnverified):
                chat.execute(recovery, **turn, **context)
    reply = chat.execute(recovery, **turn, **context)
    assert chat.execute(recovery, **turn, **context) == reply
    assert graph.operation(identity, explorer.principal, receipt_only=True)["assertion_id"] == reply.receipt.assertion_id
    edge, = _read(explorer).json()["graph"]["edges"]
    assert (edge["source_id"], edge["predicate"], edge["target_id"]) == (ids["alice"], "allied_with", ids["tower"])
    assert len(context["calls"]) == 1


@pytest.mark.parametrize("operation,recap_lane", [
    ("connect", ALLIANCE_PROFILE), ("add", None), ("atomic", None),
], indirect=["recap_lane"])
def test_explicit_retry_resumes_only_the_admitted_preparation(
    recap_lane, explorer, monkeypatch, operation, native_core_dsn,
):
    from tests.test_native_graph_explorer import InMemoryExplorerStore
    monkeypatch.setenv("TYPESAFE_JEV_API_KEY", "synthetic-only")
    _seed_record_pair(
        explorer, monkeypatch, native_core_dsn,
        person="Elira Vale", location="Northern Watch",
    )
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
    assert wire.calls == 1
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
    request._admission = SimpleNamespace(pointer=state.pointer, question_turn=None)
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


@pytest.mark.parametrize("loaded", [False, True, "new_after_question"])
@alliance_profile
def test_saved_build_wire_revision_is_numeric_on_delivery_and_replay(
    recap_lane, explorer, build_case, monkeypatch, tmp_path, loaded, native_core_dsn,
):
    from application_state.native_graph_explorer.store import NativeGraphExplorerStore
    monkeypatch.setattr(graph, "NativeGraphExplorerStore", NativeGraphExplorerStore)
    from apps.live_control_server.services.agent_graph_auth import NativeGraphPrincipal
    from tests.test_agent_build_governed_graph import execute

    monkeypatch.setenv("TYPESAFE_JEV_API_KEY", "synthetic-only")
    _seed_record_pair(
        explorer, monkeypatch, native_core_dsn,
        person="Elira Vale", location="Northern Watch",
    )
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
        active = service.new_conversation(t.ConversationCommand(
            world_id=world, command_id=uuid4(), expected_active_conversation_id=None, expected_pointer_revision=0))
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
    from application_state.agent_conversation import AgentConversationService, types as t
    pointer = AgentConversationService().get_world_pointer(request.owner_scope.world_id)
    request = request.model_copy(update=dict(conversation_baseline=t.ConversationBaseline(
        expected_active_conversation_id=pointer.active_conversation_id,
        expected_pointer_revision=pointer.revision, observed_reply_id=None)))
    resolutions = []
    if loaded == "new_after_question":
        from apps.live_control_server.services import conversation_opening

        async def new_request(adapter, calls, transport):
            assert adapter.fence is not None
            resolutions.append(adapter.turn.turn_id)
            return None

        monkeypatch.setattr(conversation_opening.Opening, "pending", lambda self: True)
        monkeypatch.setattr(conversation_opening, "resolve_question", new_request)
    wire = Wire()
    for _ in range(2):
        from apps.live_control_server.services.build_jev_harness import BuildJevHarness
        from tests.test_build_jev_estimated_continuations import counter
        response = execute((source, request, bootstrap), tmp_path, BuildJevHarness(decision_transport=wire, accounting=counter(), world_context=True, named_citations=True, related_pages=True),
                           authorize_build_world=lambda *_: None, native_principal=principal, operator_subject=principal.subject, native_statement_transport=wire, **options)
        assert response.primary_work.revision_used == request.primary_work.expected_revision
        assert response.graph_write_receipt and response.graph_write_root_turn_id
        assert wire.calls == 2
        assert len(resolutions) == int(loaded == "new_after_question")

@pytest.mark.parametrize("message", [f'"{ADD}"', "What if Elira had a brother?", "Do not " + ADD,
    "Create a person called Corvin and connect him to Elira", "Create a person named A and B",
    "Create a new person without any connections", "Add an unknown type without any connections",
    "Create a person without any connections", "Add a location without any connections please",
    "Create a page without any connections", "Create a person if the Watch agrees"])
def test_no_partial_add(message):
    assert not isinstance(command(message), connect.AddRequest)


def test_add_recovery_and_duplicate_name(explorer, monkeypatch, native_core_dsn):
    monkeypatch.setenv("TYPESAFE_JEV_API_KEY", "synthetic-only")
    _seed_record_pair(
        explorer, monkeypatch, native_core_dsn,
        person="Elira Vale", location="Northern Watch",
    )
    request = command(ADD)
    wire = Wire("add_person")
    turn = dict(principal=explorer.principal, world_id="managed", turn_id=str(uuid4()))
    context = dict(trace=None, transport=wire, calls=[], renew=lambda: None)
    confirm = graph.confirm

    def lose(*args, **kwargs):
        assert kwargs.get("receipt_only") is True
        assert confirm(*args, **kwargs)["status"] == "committed"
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




@pytest.mark.parametrize("message", [
    SIBLING, SIBLING.replace("Elira's", "Elira Vale’s"),
    "Create a person named Corvin Vale and connect it to Elira Vale as sibling of.",
    'Create a person named "Corvin Vale" and connect from "Elira Vale" to it as sibling_of.',
])
def test_atomic_direction_and_receipts(explorer, monkeypatch, message, native_core_dsn):
    monkeypatch.setenv("TYPESAFE_JEV_API_KEY", "synthetic-only")
    ids = _seed_record_pair(
        explorer, monkeypatch, native_core_dsn,
        person="Elira Vale", location="Northern Watch",
    )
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




@pytest.mark.parametrize("interruption", ["none", "first", "second", "stale", "binding", "denied"])
def test_pi_graph_connect_composes_only_unfinished_work(
    explorer, monkeypatch, interruption, native_core_dsn,
):
    monkeypatch.setenv("TYPESAFE_JEV_API_KEY", "synthetic-only")
    ids = _seed_record_pair(
        explorer, monkeypatch, native_core_dsn,
        person="Elira Vale", location="Old Mill",
    )
    turn = dict(principal=explorer.principal, world_id="managed", turn_id=str(uuid4()))
    wire, events, confirms = Wire("graph_create_and_connect"), [], []
    context = dict(trace=None, calls=[], transport=wire, renew=lambda: None, observe=events.append)
    request = command(COMPOUND)
    root = chat._identity("managed", turn["turn_id"])
    confirm, prepare = graph.confirm, graph.prepare

    def save(identity, principal, **options):
        assert options.get("receipt_only") is True
        confirms.append(identity.operation_id)
        result = confirm(identity, principal, **options)
        if len(confirms) == 2 and interruption in {"binding", "denied"}:
            assert result["status"] == "committed"
            status = 409 if interruption == "binding" else 403
            raise graph.NativeGraphOutcomeUnverified(interruption, "Unverified after dispatch", status)
        if (interruption, len(confirms)) in (("first", 1), ("second", 2)):
            assert result["status"] == "committed"
            raise graph.NativeGraphExplorerError("lost", "lost", 503)
        return result

    def stage(operation, principal, **options):
        assert options.get("receipt_only") is True
        if operation.kind == "connect" and interruption == "stale":
            raise graph.NativeGraphExplorerError("stale_revision", "World changed", 409)
        return prepare(operation, principal, **options)

    monkeypatch.setattr(graph, "confirm", save)
    monkeypatch.setattr(graph, "prepare", stage)
    if interruption in {"first", "second", "binding", "denied"}:
        with pytest.raises(chat.GraphWriteUnverified):
            chat.execute(request, **turn, **context)
        recovery = connect.CreationRecovery(request.tool, request.kind, request.step)
        first = chat.recover_committed(recovery, **turn)
        monkeypatch.setattr(graph, "action_candidates", lambda *_: pytest.fail("rebound names on recovery"))
        result = chat.execute(recovery, **turn, **context, verified=first)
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
def test_compound_resume_before_publication(explorer, monkeypatch, phase, step, native_core_dsn):
    from tests.test_native_graph_explorer import InMemoryExplorerStore as Store
    monkeypatch.setenv("TYPESAFE_JEV_API_KEY", "synthetic-only")
    _seed_record_pair(explorer, monkeypatch, native_core_dsn, person="Elira Vale", location="Old Mill")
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
            patch.setattr(graph, "operation", lambda *args, **kwargs: {"status": "unknown"})
            state = graph.operation(identity, explorer.principal, resume=True)
            assert state["status"] == "unknown" and "recovery_action" not in state
    monkeypatch.setattr(graph, "action_candidates", lambda *_: pytest.fail("rebound endpoints"))
    recovery = connect.CreationRecovery(request.tool, request.kind, request.step)
    result = chat.execute(recovery, **turn, **context)
    assert result.receipt.additional_assertion_id
    assert chat.execute(request, **turn, **context) == result
    assert wire.calls == 1
    assert len(_read(explorer).json()["graph"]["edges"]) == 2


def test_hidden_initial_commit_reports_unverified_second_link(explorer, monkeypatch, native_core_dsn):
    monkeypatch.setenv("TYPESAFE_JEV_API_KEY", "synthetic-only")
    _seed_record_pair(explorer, monkeypatch, native_core_dsn, person="Elira Vale", location="Old Mill")
    turn = dict(principal=explorer.principal, world_id="managed", turn_id=str(uuid4()))
    wire = Wire("graph_create_and_connect")
    context = dict(trace=None, calls=[], transport=wire, renew=lambda: None)
    request = command(COMPOUND)
    monkeypatch.setattr(chat, "committed_reply", lambda *_: "The original save is hidden.")
    answer = chat.execute(request, **turn, **context)
    assert "couldn't verify the additional connection" in answer
    assert chat.execute(request, **turn, **context) == answer
    assert len(_read(explorer).json()["graph"]["edges"]) == 1


def test_conflicting_references_cannot_drop_an_identity():
    message = "Connect the Weaver and Mira because Myra is the Weaver’s patron."
    request = connect.ConnectRequest(message, turn_id=uuid4())
    view = dict(revision_id="rev", nodes=[dict(id="id-"+name, presentation=dict(recorded_names=[name]))
                for name in ("Mira", "Myra", "Weaver")], completeness={},
                capabilities=dict(connect=True, allowed_predicates=[], allows_custom_predicates=True))
    view["nodes"][1]["presentation"]["recorded_names"].append("Myra the Grey")
    envelope = dict(graph=view, native_world_id="world", binding_version=1)
    refs = facts.references(view, message)
    assert refs.labels == dict(a="Mira", b="Myra", c="Weaver")
    for participant in ("a", "b"):
        dropped = facts.directed(request, envelope, refs,
            dict(action="connect", source=participant, target="c", counterpart="c", predicate="patron_of"))
        assert isinstance(dropped, str) and "Nothing changed" in dropped
    question = facts.directed(request, envelope, refs, dict(action="identify", alternatives=["a","b"],
                              common="c", counterpart="c", predicate="patron_of", missing="source"))
    inverted = facts.directed(request, envelope, refs, dict(action="identify", alternatives=["a", "b"],
                              common="c", counterpart="c", predicate="patron_of", missing="target"))
    assert "Nothing changed" in inverted
    assert question.pending.question_turn == request.turn_id
    assert question.pending.fixed.name == "Weaver" and question.pending.predicate == "patron_of"
    assert [p.name for p in question.pending.alternatives] == ["Mira", "Myra"]


@pytest.mark.parametrize("outcome", ["partial", "changed", "empty", "resolved", "same", "multiple", "namesakes", "subset", "unverified"])
def test_pi_search_observation_controls_write_offer(monkeypatch, outcome):
    from types import SimpleNamespace

    def envelope(rev, names):
        return dict(native_world_id="native", binding_version=1, graph=dict(revision_id=rev, completeness={},
            nodes=[dict(id="id-"+name, presentation=dict(recorded_names=[name])) for name in names],
            capabilities=dict(connect=True, allowed_predicates=[], allows_custom_predicates=True)))

    reads, queries, states = [], [], []
    def candidates(world, principal, mentions):
        reads.append(mentions)
        if len(reads) == 1:
            return envelope("rev", ["Dara"])
        result = envelope("new" if outcome == "changed" else "rev", ["Dara", "Lio", "Nia"])
        if outcome in {"namesakes", "subset"}:
            result["graph"]["nodes"][-1]["presentation"]["recorded_names"] = ["Lio"]
        return result

    async def interpret(action, state):
        states.append(state)
        assert "id-" not in json.dumps(state)
        if len(states) == 1:
            assert "connect" not in state["actions"]
            return dict(action="search", query="the local guildmaster")
        assert "search" not in state["actions"] and state["search_matches"] == ["b"]
        return dict(action="connect", source="a", target="b", counterpart="b", predicate="advises")

    def search(previous, world, principal, query):
        queries.append(query)
        hits = {"same": ["Dara"], "namesakes": ["Lio", "Nia"], "multiple": ["Lio", "Nia"], "unverified": ["Lio", "Ines"],
                "empty": []}.get(outcome, ["Lio"])
        return SimpleNamespace(outcome="partial" if outcome == "partial" else "enough",
            nodes=[SimpleNamespace(node_id="id-"+name, label="Lio" if outcome == "namesakes" else name) for name in hits],
            matched_node_ids=["id-"+name for name in hits])

    monkeypatch.setattr(facts, "interpret", interpret)
    monkeypatch.setattr(facts, "search", search)
    monkeypatch.setattr(graph, "action_candidates", candidates)
    action = connect.GraphConnect({}, None, SimpleNamespace(managed_world_id="world"), None, lambda: None, None, [])
    action.command = connect.ConnectRequest("Dara advises the local guildmaster. Record it.", turn_id=uuid4())

    async def invoke():
        assert action.offer["name"] == "inspect_graph"
        first = await action.invoke(await action.choose(action.command.message))
        assert [o["name"] for o in first.offers] == ["search_graph"]
        second = await action.invoke(await action.choose(action.command.message))
        if outcome == "resolved":
            assert [o["name"] for o in second.offers] == ["graph_connect"]
            assert second.evidence == dict(source="Dara", predicate="advises", target="Lio")
            assert action.binding.target.object_id == "id-Lio"
        elif outcome in {"multiple", "namesakes"}:
            assert action.binding is None and [o["name"] for o in second.offers] == ["ask_user"]
            last = await action.invoke(await action.choose(action.command.message))
            assert last[0] == "awaiting_user"
            assert {p.object_id for p in last[1].pending.alternatives} == {"id-Lio", "id-Nia"}
            assert {p.name for p in last[1].pending.alternatives} == ({"Lio"} if outcome == "namesakes" else {"Lio", "Nia"})
        else:
            assert second[0] == "unbound" and action.binding is None

    asyncio.run(invoke())
    assert queries == ["the local guildmaster"]
    assert len(states) == (2 if outcome in {"resolved", "multiple", "namesakes"} else 1)
    assert len(reads) == (1 if outcome in {"partial", "empty"} else 2)


@pytest.mark.parametrize(
    "decision",
    [
        dict(action="connect", pair="Subject/role holder: Raven → counterpart: Taylor (b,a)", counterpart="a", predicate="reports_to"),
        dict(action="connect", pair="Subject/role holder: Raven → counterpart: Taylor (b,a)", counterpart="a", predicate="report_to"),
        dict(action="connect", pair="Subject/role holder: Raven → counterpart: Taylor (b,a)", counterpart="a", predicate="patron_of"),
        dict(action="replace_predicate", predicate="mentors"),
        dict(action="role", person="b", predicate="tutor"),
        dict(action="role", person="b", predicate="tutor_of"),
        dict(action="missing_relationship"),
        dict(action="missing_relationship", question="Saved in Graph"),
        dict(action="connect", pair="Subject/role holder: "+("R"*160)+" → counterpart: Taylor (b,a)", counterpart="a", predicate="reports_to"),
    ],
)
def test_reasoning_transport_is_scoped_and_metered(monkeypatch, decision):
    from types import SimpleNamespace
    import httpx
    from apps.live_control_server.services import plan_jev_writer, pi_connect_reasoning as reasoning

    provider = plan_jev_writer.PlanWriterProvider
    calls, renewals = [], []
    state = dict(request="Raven reports to Taylor" if decision.get("predicate") != "patron_of" else "Raven is Taylor’s patron", objects={"a": "Taylor", "b": "Raven"}, actions=["connect", "missing_relationship"])

    if decision["action"] == "role":
        reply = "Raven, as Taylor’s tutor instead." if decision["predicate"] == "tutor_of" else "Raven, as tutor instead."
        state.update(request=reply, objects={"a": "Robin", "b": "Raven"}, actions=["role", "missing_relationship"])
    if decision["action"] == "replace_predicate":
        state = dict(request="Use mentors instead.", actions=["replace_predicate", "missing_relationship"])
    if len(decision.get("pair", "")) > 160:
        state["objects"]["b"] = "R"*532

    def respond(request):
        body = json.loads(request.content)
        assert json.loads(body["input"][0]["content"]) == state
        options = body["text"]["format"]["schema"]["properties"]["decision"]["anyOf"]
        if decision["action"] == "replace_predicate":
            assert body["instructions"] == reasoning.PREDICATE_INSTRUCTIONS
            assert set(options[0]["properties"]) == {"action", "predicate"}
        elif decision["action"] == "role":
            assert body["instructions"] == reasoning.ROLE_INSTRUCTIONS
            assert "guide_of" in body["instructions"]
            assert set(options[0]["properties"]) == {"action", "person", "predicate"}
        else:
            name = state["objects"]["b"][:160]
            assert body["instructions"] == reasoning.INSTRUCTIONS
            assert list(options[0]["properties"]) == ["action", "predicate", "pair", "counterpart"]
            assert options[0]["properties"]["pair"]["enum"] == [
                f"Subject/role holder: Taylor → counterpart: {name} (a,b)",
                f"Subject/role holder: {name} → counterpart: Taylor (b,a)",
            ]
        assert not body["tools"]
        return httpx.Response(
            200,
            json=dict(
                id="resp_test",
                object="response",
                created_at=1,
                status="completed",
                model=reasoning.MODEL,
                output=[
                    dict(
                        type="message",
                        id="msg_test",
                        role="assistant",
                        status="completed",
                        content=[
                            dict(type="output_text", text=json.dumps({"decision": decision}), annotations=[])
                        ],
                    )
                ],
                usage=dict(
                    input_tokens=60,
                    output_tokens=30,
                    total_tokens=90,
                    input_tokens_details=dict(cached_tokens=0),
                    output_tokens_details=dict(reasoning_tokens=0),
                ),
            ),
        )

    monkeypatch.setattr(
        plan_jev_writer,
        "PlanWriterProvider",
        lambda **kwargs: provider(api_key="test", transport=httpx.MockTransport(respond), **kwargs),
    )
    from application_state.agent_conversation.context_trace import TraceProviderCall
    events = []

    def observe(event):
        events.append(TraceProviderCall(sequence=0, elapsed_ms=1, **event))

    action = SimpleNamespace(renew=lambda: renewals.append(True), calls=calls, trace=None, observe=observe)
    if "question" in decision:
        from generationengine import GenerationEngineError

        with pytest.raises(GenerationEngineError, match="schema"):
            asyncio.run(reasoning.interpret(action, state))
    else:
        result = asyncio.run(reasoning.interpret(action, state))
        assert len(events) == 1
        if decision["action"] == "replace_predicate":
            assert events[0].connect_resolution == "replace_predicate"
        if decision["action"] in {"role", "replace_predicate"}:
            assert result == decision
        elif decision.get("predicate") in {"reports_to", "patron_of"}:
            expected = "patron_of" if decision["predicate"] == "patron_of" else "reports_to"
            assert result == dict(action="connect", source="b", target="a", counterpart="a", predicate=expected)
        else:
            assert result == dict(action="missing_relationship")
    assert renewals == [True] and len(calls) == 1
    if "question" not in decision:
        assert calls[0]["usage"]["output_tokens"] == 30


def test_incidental_shared_word_is_not_a_required_participant():
    command = connect.ConnectRequest("Connect the Weaver and Mira because Mira is the Weaver’s patron.", turn_id=uuid4())
    view = dict(revision_id="rev", nodes=[dict(id=name, presentation=dict(recorded_names=[name]))
                for name in ("Mira Vale", "Mira Quill", "Weaver", "The Forge", "The Docks")],
                completeness={}, capabilities=dict(connect=True, allowed_predicates=[], allows_custom_predicates=True))
    refs = facts.references(view, command.message)
    aliases = {label:key for key, label in refs.labels.items()}
    assert aliases["the"] not in refs.explicit
    result = facts.directed(command, dict(graph=view, native_world_id="world", binding_version=1), refs,
        dict(action="connect", source=aliases["mira"], target=aliases["Weaver"], counterpart=aliases["Weaver"], predicate="patron_of"))
    assert {p.name for p in result.pending.alternatives} == {"Mira Vale", "Mira Quill"}
    assert result.pending.fixed.name == "Weaver"


@pytest.mark.parametrize("context", ["Tell me about Nia.", "Tell me about Lio.", ""])
def test_prior_dialogue_cannot_break_a_search_tie(context):
    command = connect.ConnectRequest("Dara advises the guildmaster. Record it.", turn_id=uuid4())
    view = dict(revision_id="rev", nodes=[dict(id=name, presentation=dict(recorded_names=[name]))
                for name in ("Dara", "Nia", "Lio")], completeness={},
                capabilities=dict(connect=True, allowed_predicates=[], allows_custom_predicates=True))
    refs = facts.references(view, command.message, context=context, hits={"Nia": "Nia", "Lio": "Lio"})
    assert {p.name for p in refs.groups[refs.search_alias]} == {"Nia", "Lio"}
    dara, = refs.explicit
    result = facts.directed(command, dict(graph=view, native_world_id="world", binding_version=1), refs,
        dict(action="connect", source=dara, target=refs.search_alias, counterpart=refs.search_alias, predicate="advises"))
    assert {p.name for p in result.pending.alternatives} == {"Nia", "Lio"}


def test_three_explicit_references_require_accounting_for_the_third(monkeypatch):
    from types import SimpleNamespace

    message = "Link the Weaver and Mira because Myra is the Weaver’s patron."
    view = dict(revision_id="rev", nodes=[dict(id=name, presentation=dict(recorded_names=[name]))
                for name in ("Mira", "Myra", "Weaver")], completeness={},
                capabilities=dict(connect=True, allowed_predicates=[], allows_custom_predicates=True))
    envelope = dict(graph=view, native_world_id="world", binding_version=1)
    action = SimpleNamespace(envelope=envelope, previous_user_messages=())
    command = connect.ConnectRequest(message, turn_id=uuid4())

    async def interpret(action, state):
        assert set(state["actions"]) == {"identify", "named_role", "search", "missing_relationship"}
        return dict(action="identify", alternatives=["a", "b"], common="c", missing="source", counterpart="c", predicate="patron_of")

    monkeypatch.setattr(facts, "interpret", interpret)
    result = asyncio.run(facts.resolve(action, command))
    assert {p.name for p in result.pending.alternatives} == {"Myra", "Mira"}
    refs = facts.references(view, message)
    assert isinstance(facts.directed(command, envelope, refs, dict(action="named_role", source="a",
        target="c", role_alias="b", counterpart="c", predicate="patron_of")), str)


def test_whole_group_offer_never_loses_a_competing_name():
    from apps.live_control_server.services.pi_connect_reasoning import directed_options
    objects = {"a": "Tessa", "b": "Tisa", "c": "Warden"}
    options = directed_options(objects, list(objects))
    assert len(options) == 6
    for key, fact in options.items():
        assert {fact["common"], *fact["alternatives"]} == set(objects)
        assert len(fact["alternatives"]) == 2
    assert options["(Tessa or Tisa) → Warden ((Tessa or Tisa) is Warden’s ROLE, fixed c)"] == dict(
        common="c", missing="source", alternatives=["a", "b"])
    assert options["Warden → (Tessa or Tisa) (Warden is (Tessa or Tisa)’s ROLE, fixed c)"] == dict(
        common="c", missing="target", alternatives=["a", "b"])


def test_group_orientation_survives_equal_and_truncated_display_names():
    from apps.live_control_server.services.pi_connect_reasoning import directed_options
    objects = {key: "N" * 161 for key in "abcdefgh"}
    options = directed_options(objects, list(objects))
    assert len(options) == 2 * len(objects)
    for key, fact in options.items():
        fixed = fact["common"]
        assert key.endswith(f", fixed {fixed})") and len(key) <= 512
        assert key.startswith("(") == (fact["missing"] == "source")
        assert set(fact["alternatives"]) == set(objects) - {fixed}


def test_literal_group_label_cannot_collapse_opposite_choices():
    from apps.live_control_server.services.pi_connect_reasoning import directed_options
    objects = {"a": "Lark", "b": "Finch", "c": "(Lark or Finch)"}
    options = directed_options(objects, list(objects))
    assert len(options) == 6
    assert {p["missing"] for p in options.values() if p["common"] == "c"} == {"source", "target"}


def test_overlapping_names_in_group_have_one_option_per_record():
    command = connect.ConnectRequest("Connect the Northern Watch and Elira because Elira Vale leads the Northern Watch.", turn_id=uuid4())
    view = dict(revision_id="rev", nodes=[dict(id=name, presentation=dict(recorded_names=[name]))
                for name in ("Elira", "Elira Vale", "Northern Watch")], completeness={},
                capabilities=dict(connect=True, allowed_predicates=["leads"], allows_custom_predicates=True))
    refs = facts.references(view, command.message)
    question = facts.directed(command, dict(graph=view, native_world_id="world", binding_version=1), refs,
        dict(action="identify", alternatives=["a", "b"], common="c", missing="source", counterpart="c", predicate="leads"))
    assert sorted(p.name for p in question.pending.alternatives) == ["Elira", "Elira Vale"]


@pytest.mark.parametrize("message", [
    "At the Orchard, record that Dara mentors Leon.",
    "Orchard\nRecord that Dara mentors Leon.",
    "Record that Dara mentors Leon at the Orchard",
    "Record that Dara mentors Leon as discussed at the Orchard",
    "At the Orchard record that relationship between Dara and Leon.",
])
def test_contextual_name_can_only_propose_a_question(monkeypatch, message):
    from types import SimpleNamespace
    from apps.live_control_server.services import pi_connect_reasoning as reasoning

    view = dict(revision_id="rev", nodes=[dict(id=name, kind="location" if name == "Orchard" else "person",
                presentation=dict(recorded_names=[name])) for name in ("Dara Reed", "Dara Holt", "Leon", "Orchard")],
                completeness={}, capabilities=dict(connect=True, allowed_predicates=[], allows_custom_predicates=True))
    envelope = dict(graph=view, native_world_id="world", binding_version=1)
    dialogue = (dict(role="user", content="Dara mentors Leon."),
                dict(role="assistant", content="They practice together."))
    command = connect.ConnectRequest(message, turn_id=uuid4(), dialogue=dialogue)
    refs = facts.references(view, message)

    async def answer(action, state, *, schema, validate, **kwargs):
        assert state["dialogue"] == list(dialogue)
        assert state["possible_settings"] == ["c"]
        variants = schema["properties"]["decision"]["anyOf"]
        fields = next(v["properties"] for v in variants if v["properties"]["action"]["enum"] == ["resolve"])
        assert set(fields) == {"action", "pair", "counterpart", "predicate"}
        pairs = fields["pair"]["enum"]
        assert len(pairs) == 2 and all("setting: Orchard, c" in label for label in pairs)
        # The location may actually be a competing participant.
        competing = next(v["properties"] for v in variants if v["properties"]["action"]["enum"] == ["identify"])
        assert any("Orchard" in label for label in competing["pair"]["enum"])
        selected = next(label for label in pairs if label.endswith("(a,b) (setting: Orchard, c)"))
        row = dict(action="resolve", pair=selected, counterpart="b", predicate="mentors")
        for bad in (dict(pair="invented"), dict(context_phrase="At the Orchard")):
            with pytest.raises(ValueError):
                validate(dict(decision=row | bad))
        return validate(dict(decision=row))[0]

    monkeypatch.setattr(reasoning, "resolve_arguments", answer)
    result = asyncio.run(facts.resolve(SimpleNamespace(envelope=envelope, previous_user_messages=()), command))
    assert result.pending.fixed.name == "Leon"
    assert {p.name for p in result.pending.alternatives} == {"Dara Reed", "Dara Holt"}
    decision = dict(action="resolve", source="a", target="b", setting="c", counterpart="b", predicate="mentors")
    for invalid in (dict(setting="b"), dict(action="connect"), dict(source="c", setting="a")):
        assert isinstance(facts.directed(command, envelope, refs, decision | invalid), str)
    view["nodes"][-1]["kind"] = "object"
    assert not facts.setting_aliases(view, refs)
    assert isinstance(facts.directed(command, envelope, refs, decision), str)


@pytest.mark.parametrize("message", [
    "Add a connection between the Weaver and Mira that Myra is the Weaver’s patron.",
    "Connect Myra and the Weaver because Mira is the Weaver’s patron.",
])
def test_spelling_conflict_including_namesakes_cannot_drop_either_spelling(message):
    view = dict(revision_id="rev", nodes=[dict(id=name, presentation=dict(recorded_names=[name]))
                for name in ("Mira Vale", "Mira Quill", "Myra", "Weaver")], completeness={},
                capabilities=dict(connect=True, allowed_predicates=[], allows_custom_predicates=True))
    envelope = dict(graph=view, native_world_id="world", binding_version=1)
    command = connect.ConnectRequest(message, turn_id=uuid4())
    refs = facts.references(view, message)
    for decision in (dict(source="a", target="c", setting="b"),
                     dict(source="b", target="c")):
        rejected = facts.directed(command, envelope, refs, dict(action="resolve", counterpart="c", predicate="patron_of", **decision))
        assert isinstance(rejected, str)
    result = facts.directed(command, envelope, refs, dict(action="identify", counterpart="c", predicate="patron_of",
        alternatives=["a", "b"], common="c", missing="source"))
    assert {p.name for p in result.pending.alternatives} == {"Mira Vale", "Mira Quill", "Myra"}

def test_shared_prefix_before_a_full_reference_is_not_a_required_third_party():
    command = connect.ConnectRequest("Connect Dara to the Orchard as caretaker.", turn_id=uuid4())
    view = dict(revision_id="rev", nodes=[dict(id=name, presentation=dict(recorded_names=[name]))
                for name in ("Dara", "Orchard", "The Inn", "The Queen")], completeness={},
                capabilities=dict(connect=True, allowed_predicates=[], allows_custom_predicates=True))
    refs = facts.references(view, command.message)
    assert len(refs.competing) == 2
    fact = facts.directed(command, dict(graph=view), refs,
                          dict(action="resolve", source="a", target="b", counterpart="b", predicate="caretaker"))
    assert fact.source.name == "Dara" and fact.target.name == "Orchard"


@pytest.mark.parametrize(("message", "mentions"), [
    ("Between Dara and the Mill, Dera protects the Mill.", ["a", "c", "b", "c"]),
    ("Connect the Mill and Dera because Dara protects the Mill.", ["c", "b", "a", "c"]),
])
def test_identity_interpretation_retains_each_mention_without_choosing_a_winner(monkeypatch, message, mentions):
    from types import SimpleNamespace

    view = dict(revision_id="rev", nodes=[dict(id=name, presentation=dict(recorded_names=[name]))
                for name in ("Mill", "Dera", "Dara")], completeness={},
                capabilities=dict(connect=True, allowed_predicates=[], allows_custom_predicates=True))
    action = SimpleNamespace(envelope=dict(graph=view, native_world_id="world", binding_version=1),
                             previous_user_messages=())

    async def interpret(action, state):
        assert state["mentions"] == mentions
        assert set(state["competing_aliases"]) == {"a", "b", "c"}
        return dict(action="identify", alternatives=["a", "b"], common="c", missing="source", counterpart="c", predicate="protects")

    monkeypatch.setattr(facts, "interpret", interpret)
    result = asyncio.run(facts.resolve(action, connect.ConnectRequest(message, turn_id=uuid4())))
    assert result.pending.fixed.name == "Mill"
    assert {p.name for p in result.pending.alternatives} == {"Dara", "Dera"}


@pytest.mark.parametrize("message", [
    "Ash and Blue Hills. Blue Hills’s chief surveyor is Ash.",
    "Ash is Blue Hills' chief_surveyor.",
    "Ash's mentor retired. Record Ash as Blue Hills’ chief surveyor.",
    "Ash’s mentor retired. Connect Ash to Blue Hills as chief_surveyor_of.",
    "Ash’s mentor retired. Connect Ash to Blue Hills as chief surveyor of.",
    "Connect Ash and Blue Hills. Ash is Blue Hills's chief surveyor.",
    "Chief surveyor for Blue Hills? That's Ash.",
])
def test_typed_counterpart_is_bound_to_the_directed_pair(message):
    view = dict(nodes=[dict(id=n, presentation=dict(recorded_names=[n]))
                       for n in ("Ash", "Blue Hills")], completeness={}, revision_id="rev",
                capabilities=dict(connect=True, allowed_predicates=[], allows_custom_predicates=True))
    refs = facts.references(view, message)
    aliases = {v:k for k,v in refs.labels.items()}
    left, right = aliases["Ash"], aliases["Blue Hills"]
    command = connect.ConnectRequest(message)
    row = dict(action="connect", source=left, target=right, predicate="chief_surveyor_of")
    def resolve(data):
        return facts.directed(command, dict(graph=view), refs, data)
    assert resolve(dict(row, counterpart=right)).target.name == "Blue Hills"
    for bad in (row, dict(row, counterpart=left), dict(row, source=right, target=left, counterpart=right)):
        assert "Nothing changed" in resolve(bad)


@pytest.mark.parametrize("text, labels, expected", [
    (SIBLING, ["allied_with", "located_in"], "doesn’t support “sibling of”"),
    (COMPOUND, ["sibling_of"], "doesn’t support “smuggler at”"),
    (SIBLING, [], "doesn’t support Graph connections"),
    ("Create a person named Corvin Vale and connect it to Elira Vale.", ["located_in"], "Which relationship"),
    (COMPOUND.replace("smuggler there", "guard if possible"), ["sibling_of"], "Which additional"),
])
def test_relationship_feedback_precedes_any_write(explorer, monkeypatch, text, labels, expected):
    _seed_objects(explorer, person="Elira Vale", location="Old Mill")
    before = _read(explorer).json()["graph"]
    original = graph.action_candidates

    def restricted(*args):
        view = original(*args)
        view["graph"]["capabilities"].update(connect=bool(labels), allowed_predicates=labels,
                                             allows_custom_predicates=False)
        return view

    monkeypatch.setattr(graph, "action_candidates", restricted)
    reply = chat.execute(command(text), principal=explorer.principal, world_id="managed", turn_id=str(uuid4()),
                         renew=lambda: pytest.fail("unexpected dispatch"), trace=None, calls=[], transport=None)
    assert expected in reply and "Nothing changed." in reply
    if "support “" in expected:
        assert all(f"“{label.replace('_', ' ')}”" in reply for label in labels)
    else:
        assert "You can use" not in reply
    assert _read(explorer).json()["graph"] == before

def test_relationship_feedback_only_lists_usable_choices():
    caps = dict(connect=True, allows_custom_predicates=False,
                allowed_predicates=["part_of_and_owned_by", "guard_later", "guard--captain"])
    primary = connect.relationship_problem(caps, "sibling_of", "ambiguous")
    assert "You can use “guard later”." in primary
    assert "part of" not in primary and "guard--captain" not in primary
    secondary = connect.relationship_problem(caps, "guard_at", "ambiguous", additional=True)
    assert "No supported relationship" in secondary and "guard later" not in secondary


@pytest.mark.parametrize("name,extra,accepted", [
    ("Corvin Vale", False, True), (None, False, False), ("Corvin Vale", True, False),
    ("Invented", False, False), ("Corv", False, False), ("him", False, False),
])
def test_selected_add_reference(monkeypatch, name, extra, accepted):
    from apps.live_control_server.services import action_arguments
    rows = (dict(role="assistant", content="How about Corvin Vale?"),) + (
        dict(role="user", content="Keep talking."), dict(role="assistant", content="Of course.")) * 5
    command = connect.selected_add("Add a person", rows)
    assert not command.name
    grant = connect.Dispatch(capability=command.tool, turn_id=uuid4(), attempt=1)
    command = connect.replace(command, dispatch=grant)

    async def resolve(action, state, **kwargs):
        assert state == dict(request=command.message, dialogue=rows)
        assert kwargs["name"] == "graph_add_arguments"
        return kwargs["validate"](dict(name=name, kind="person", requires_other_work=extra))[0]

    monkeypatch.setattr(action_arguments, "resolve_arguments", resolve)
    result = asyncio.run(connect.resolve_add(None, command))
    assert bool(result) == accepted
    if accepted:
        assert result.name == name and result.dispatch is grant
        action = connect.GraphAdd({}, result, None, None, None, None, [])
        assert asyncio.run(action.choose(command.message)).arguments == dict(name="requested", kind="person")


def test_selected_add_no_partial_compound(monkeypatch):
    from apps.live_control_server.services import action_arguments

    async def resolve(action, state, **kwargs):
        return kwargs["validate"](dict(name="Corvin Vale", kind="person", requires_other_work=True))[0]

    monkeypatch.setattr(action_arguments, "resolve_arguments", resolve)
    command = connect.selected_add(COMPOUND, ())
    assert not command.name
    assert asyncio.run(connect.resolve_add(None, connect.replace(command, dispatch=object()))) is None



def test_selected_add_prior_name_duplicate(explorer, monkeypatch):
    from apps.live_control_server.services import action_arguments
    _seed_objects(explorer, person="Corvin Vale", location="Northern Watch")
    key = uuid4()
    request = connect.selected_add("Add him", (dict(role="assistant", content="Corvin Vale"),))
    grant = connect.Dispatch(capability=request.tool, turn_id=key, attempt=1)

    async def resolve(action, state, **kwargs):
        return kwargs["validate"](dict(name="Corvin Vale", kind="person", requires_other_work=False))[0]

    monkeypatch.setattr(action_arguments, "resolve_arguments", resolve)
    result = chat.execute(connect.replace(request, dispatch=grant), principal=explorer.principal,
                          world_id="managed", turn_id=str(key), trace=None, transport=None,
                          calls=[], renew=lambda: None, run_action=lambda _: pytest.fail("duplicate write"))
    assert "already exists" in result

def sibling_arguments(**override):
    return dict(name="Corvin Vale", kind="person", existing="Elira Vale", new_object_end="source",
                predicate="sibling_of", additional_target=None, additional_predicate=None, complete=True) | override


@pytest.mark.parametrize("override", [
    {"complete": False}, {"existing": "Invented"}, {"name": "Corv"}, {"kind": "location"},
    {"additional_target": "Old Mill"}, {"additional_predicate": "smuggler_at"},
    {"new_object_end": None}, {"predicate": None},
])
def test_connected_missing_argument(monkeypatch, override):
    from apps.live_control_server.services import action_arguments
    command = connect.selected_connected(OM04_VARIANT, ())

    async def resolve(action, state, **kwargs):
        return kwargs["validate"](sibling_arguments(**override))[0]

    monkeypatch.setattr(action_arguments, "resolve_arguments", resolve)
    assert asyncio.run(connect.resolve_connected(None, connect.replace(command, dispatch=object()))) is None


def test_connected_prior_endpoints(explorer, monkeypatch):
    from apps.live_control_server.services import action_arguments
    _seed_objects(explorer, person="Elira Vale", location="Old Mill")
    rows = (dict(role="assistant", content=OM04_VARIANT), dict(role="user", content="Also a smuggler at Old Mill."))
    command = connect.selected_connected("Yes, save him with both connections.", rows)
    key = uuid4()
    grant = connect.Dispatch(capability=command.tool, turn_id=key, attempt=1)

    async def extract(action, state, **kwargs):
        assert state["dialogue"] == rows
        return kwargs["validate"](sibling_arguments(additional_target="Old Mill",
                                                     additional_predicate="smuggler_at"))[0]

    async def inspect(action):
        assert action.binding.name == "Corvin Vale"
        assert action.binding.link[0] != "Old Mill"
        decision = action.binding_decision(command.message)
        assert decision.state["dialogue"] == list(rows)
        assert decision.state["additional_target_name"] == "Old Mill"
        assert decision.state["existing_name"] == "Elira Vale"
        return "checked"

    monkeypatch.setattr(action_arguments, "resolve_arguments", extract)
    result = chat.execute(connect.replace(command, dispatch=grant), principal=explorer.principal,
                          world_id="managed", turn_id=str(key), trace=None, transport=None,
                          calls=[], renew=lambda: None, run_action=inspect)
    assert result == "checked"


@pytest.mark.parametrize("message", [SIBLING, COMPOUND])
@pytest.mark.parametrize("apostrophe", ["'", "’"])
def test_direct_sibling_uses_typed_arguments(message, apostrophe, monkeypatch):
    from apps.live_control_server.services import action_arguments

    async def resolve(action, state, **kwargs):
        assert state["request"] == message.replace("'", apostrophe)
        return kwargs["validate"](sibling_arguments(existing="Elira",
            additional_target="the Old Mill" if message == COMPOUND else None,
            additional_predicate="smuggler_at" if message == COMPOUND else None))[0]

    monkeypatch.setattr(action_arguments, "resolve_arguments", resolve)
    monkeypatch.setattr(connect, "connected_offer", lambda *_: pytest.fail("legacy grammar"))
    command = connect.selected_connected(message.replace("'", apostrophe), ())
    result = asyncio.run(connect.resolve_connected(None, connect.replace(command, dispatch=object())))
    assert result.existing == "Elira" and bool(result.link) == (message == COMPOUND)


@pytest.mark.parametrize("name", ["O'Neil", "O’Neil"])
def test_supplied_name_is_not_a_surname_fragment(name):
    command = connect.selected_connected(f"Connect him to {name}", ())
    assert connect.supplied_name(command, name)
    assert not connect.supplied_name(command, "Neil")
    assert not connect.supplied_name(command, "O")
    assert not connect.supplied_name(command, "him")

def mock_creation_writer(monkeypatch, arguments):
    import httpx
    from apps.live_control_server.services import plan_jev_writer

    def respond(request):
        body = json.loads(request.content)
        schema = body["text"]["format"]
        assert schema["name"] in ("graph_add_arguments", "graph_connected_arguments")
        assert schema["strict"] and not schema["schema"]["additionalProperties"]
        assert not body["tools"]
        answer = arguments(json.loads(body["input"][0]["content"]))
        return httpx.Response(200, request=request, json=dict(
            id="resp_graph", object="response", created_at=1, status="completed", model=body["model"],
            output=[dict(type="message", id="msg_graph", role="assistant", status="completed",
                         content=[dict(type="output_text", text=json.dumps(answer), annotations=[])])],
            usage=dict(input_tokens=90, output_tokens=32, total_tokens=122,
                       input_tokens_details=dict(cached_tokens=0), output_tokens_details=dict(reasoning_tokens=0))))

    provider = plan_jev_writer.PlanWriterProvider
    monkeypatch.setattr(plan_jev_writer, "PlanWriterProvider",
                        lambda **kw: provider(api_key="offline", transport=httpx.MockTransport(respond), **kw))


def test_graph_argument_contract():
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        connect.ConnectedArguments.model_validate(sibling_arguments(new_object_end="either"))
    with pytest.raises(ValidationError):
        connect.AddArguments.model_validate(dict(name="Alice", kind="person", requires_other_work="false"))

def test_no_creation_with_invalid_second_sibling(explorer):
    _seed_objects(explorer, person="Elira Vale", location="Old Mill")
    view = _read(explorer).json()["graph"]
    command = connect.ConnectedRequest("save", "Corvin Vale", "person", "Elira Vale", "source",
                                       "sibling_of", kinship=True, link=("Old Mill", "sibling_of"))
    assert "two people" in connect.bind_connected(command, view)


def test_argument_schema_retains_canonical_field_meaning():
    add = connect.argument_schema(connect.AddArguments)["properties"]
    connected = connect.argument_schema(connect.ConnectedArguments)["properties"]
    assert add["kind"] == connected["kind"]
    assert "surname" in add["kind"]["description"]
    assert connected["predicate"] == connected["additional_predicate"]
    assert "sibling_of" in connected["predicate"]["description"]


@pytest.mark.parametrize("request_text", ["Connect Dara and Nia as discussed.", "Record that link between Nia and Dara."])
@pytest.mark.parametrize("role", ["mentor", "patron"])
def test_connect_history_with_two_named_endpoints(monkeypatch, request_text, role):
    from types import SimpleNamespace
    from apps.live_control_server.services import pi_connect_reasoning as reasoning

    dialogue = (dict(role="user", content="Dara is the mentor of Nia."),
                dict(role="assistant", content="Or perhaps her patron?"),
                dict(role="user", content="Keep the original relationship."),
                dict(role="assistant", content="Understood."))
    command = connect.ConnectRequest(request_text, dialogue=dialogue, turn_id=uuid4())
    view = dict(revision_id="rev", nodes=[dict(id=name, presentation=dict(recorded_names=[name]))
                for name in ("Dara", "Nia")], completeness={},
                capabilities=dict(connect=True, allowed_predicates=[], allows_custom_predicates=True))
    action = SimpleNamespace(envelope=dict(graph=view), previous_user_messages=tuple(
        row["content"] for row in dialogue if row["role"] == "user"), declined="clarify")

    async def answer(action, state, *, schema, validate, **kwargs):
        assert state["dialogue"] == list(dialogue)
        assert "previous_user_messages" not in state
        choices = schema["properties"]["decision"]["anyOf"]
        pairs = next(item["properties"]["pair"]["enum"] for item in choices if "pair" in item["properties"])
        pair = next(label for label in pairs if label.index("Dara") < label.index("Nia"))
        return validate(dict(decision=dict(action="connect", pair=pair, counterpart=next(k for k,v in state["objects"].items() if v == "Nia"), role_source="gm_1", predicate=role + "_of")))[0]

    monkeypatch.setattr(reasoning, "resolve_arguments", answer)
    result = asyncio.run(facts.resolve(action, command))
    if role == "patron":
        assert result == "clarify"
    else:
        assert result.predicate == "mentor_of"


def test_catalog_fact_direction_must_match_independent_same_call_selection():
    from types import SimpleNamespace
    graph = dict(revision_id="rev", nodes=[dict(id=n, presentation=dict(recorded_names=[n]))
                 for n in ("Ash", "Briar")], completeness={},
                 capabilities=dict(connect=True, allowed_predicates=["mentor_of"], allows_custom_predicates=False))
    calls = []
    async def decide(request):
        calls.append(request)
        fact, target = request.questions
        assert target.name == "counterpart"
        return {"action":next(k for k,v in fact.option_descriptions.items() if v == "Briar → mentor of → Ash"),
                "counterpart":next(k for k,v in target.option_descriptions.items() if v == "Briar")}
    action = SimpleNamespace(envelope=dict(graph=graph), decide=decide, previous_user_messages=())
    output = asyncio.run(facts.resolve(action, connect.ConnectRequest("Connect Ash as mentor of Briar.")))
    assert len(calls) == 1 and "Nothing changed" in output

@pytest.mark.parametrize(("message", "earlier", "expected"), [
    ("Connect Ash as mentor of Briar.", "", "mentor_of"),
    ("Briar’s mentor is Ash. Record it.", "", "mentor_of"),
    ("Link Ash and Briar as discussed.", "Ash is the mentor of Briar.", "mentor_of"),
    ("Record that relationship between Ash and Briar.", "Ash is Briar's mentor.", "mentor_of"),
    ("Record that relationship between Ash and Briar.", "Tell me about Ash.", None),
    ("Link Ash and Briar as discussed.", "Ash is a tormentor of Briar.", None),
    ("Link Ash and Briar as discussed.", "Elm is the mentor of Oak.", None),
    ("Link Ash and Briar as discussed.", "Ash is the mentor of Oak.", None),
])
def test_catalog_offers_do_not_depend_on_label_wording(monkeypatch, message, earlier, expected):
    async def unexpected(*args):
        pytest.fail("Catalog resolution unexpectedly reached the open resolver")
    monkeypatch.setattr(facts, "interpret", unexpected)
    from types import SimpleNamespace

    graph = dict(revision_id="rev", nodes=[dict(id=n, presentation=dict(recorded_names=[n]))
                 for n in ("Ash", "Briar", "Oak", "Elm")], completeness={},
                 capabilities=dict(connect=True, allowed_predicates=["mentor_of", "allied_with"],
                                   allows_custom_predicates=False))
    dialogue = (dict(role="user", content=earlier),
                dict(role="assistant", content="Ash could be the mentor of Briar.")) if earlier else ()
    calls = []
    async def decide(request):
        calls.append(request)
        fact, target, *sources = request.questions
        if dialogue:
            assert sources[0].name == "role_source" and set(sources[0].options) == {"gm_1", "request"}
            assert request.state["dialogue"] == list(dialogue)
        assert set(fact.option_descriptions.values()) >= {
            "Ash → mentor of → Briar", "Briar → mentor of → Ash",
            "Ash → allied with → Briar", "Briar → allied with → Ash",
        }
        return {**({"role_source":"gm_1"} if dialogue else {}),
                "action": next(k for k,v in fact.option_descriptions.items() if v == "Ash → mentor of → Briar"),
                "counterpart": next(k for k,v in target.option_descriptions.items() if v == "Briar")}

    action = SimpleNamespace(envelope=dict(graph=graph), decide=decide, previous_user_messages=(), declined="clarify")
    result = asyncio.run(facts.resolve(action, connect.ConnectRequest(message, dialogue=dialogue)))
    assert len(calls) == 1
    if expected:
        assert (result.source.name, result.predicate, result.target.name) == ("Ash", expected, "Briar")
    else:
        assert result == "clarify"


def test_open_resolver_cannot_borrow_another_pairs_predicate(monkeypatch):
    from types import SimpleNamespace

    graph = dict(revision_id="rev", nodes=[dict(id=n, presentation=dict(recorded_names=[n]))
                 for n in ("Ash", "Briar", "Oak", "Elm")], completeness={},
                 capabilities=dict(connect=True, allowed_predicates=[], allows_custom_predicates=True))
    dialogue = (dict(role="user", content="Elm is the mentor of Oak."),
                dict(role="assistant", content="Perhaps Ash is the mentor of Briar."))
    async def interpret(action, state):
        assert state["dialogue"] == list(dialogue)
        return dict(action="connect", source="a", target="b", predicate="mentor_of", counterpart="b", role_source="gm_1")

    monkeypatch.setattr(facts, "interpret", interpret)
    action = SimpleNamespace(envelope=dict(graph=graph), previous_user_messages=(), declined="clarify")
    command = connect.ConnectRequest("Connect Ash and Briar as discussed.", dialogue=dialogue)
    assert asyncio.run(facts.resolve(action, command)) == "clarify"


@pytest.mark.parametrize("catalog", [True, False])
@pytest.mark.parametrize(("label", "source", "expected"), [
    ("patron_of", "gm_2", True),
    ("mentor_of", "gm_2", False),
    ("patron_of", "gm_1", False),
])
def test_role_correction_uses_selected_gm_turn(monkeypatch, catalog, label, source, expected):
    from types import SimpleNamespace
    from apps.live_control_server.services import pi_connect_reasoning as reasoning

    graph = dict(revision_id="rev", nodes=[dict(id=n, presentation=dict(recorded_names=[n]))
                 for n in ("Ash", "Briar")], completeness={},
                 capabilities=dict(connect=True, allowed_predicates=["mentor_of", "patron_of"] if catalog else [],
                                   allows_custom_predicates=not catalog))
    dialogue = (dict(role="user", content="Ash is Briar’s mentor."),
                dict(role="assistant", content="A mentor?"),
                dict(role="user", content="Correction, patron."))
    async def decide(request):
        fact, target, basis = request.questions
        assert basis.name == "role_source" and set(basis.options) == {"gm_1", "gm_2", "request"}
        offered = f"Ash → {label.replace('_', ' ')} → Briar"
        return dict(action=next(k for k,v in fact.option_descriptions.items() if v == offered),
                    counterpart="b", role_source=source)

    async def answer(action, state, *, schema, validate, **kwargs):
        fields = next(v["properties"] for v in schema["properties"]["decision"]["anyOf"]
                      if "pair" in v["properties"])
        assert set(fields["role_source"]["enum"]) == {"gm_1", "gm_2", "request"}
        pair = next(k for k in fields["pair"]["enum"] if k.endswith("(a,b)"))
        return validate(dict(decision=dict(action="connect", pair=pair, predicate=label,
                                           counterpart="b", role_source=source)))[0]

    monkeypatch.setattr(reasoning, "resolve_arguments", answer)
    action = SimpleNamespace(envelope=dict(graph=graph), previous_user_messages=(), declined="clarify", decide=decide)
    command = connect.ConnectRequest("Record that link between Ash and Briar.", dialogue=dialogue)
    result = asyncio.run(facts.resolve(action, command))
    if expected:
        assert result.predicate == "patron_of"
    else:
        assert result == "clarify"


@pytest.mark.parametrize(("message", "prior", "expected"), [
    ("Connect Ash to Briar as an ally.", "", True),
    ("Briar and Ash are allies. Record it.", "", True),
    ("Save that link between Ash and Briar.", "Ash is Briar’s ally.", True),
    ("Save that link between Ash and Briar.", "Oak is Elm’s ally.", False),
    ("Connect Ash to Briar.", "", False),
    ("Connect Ash to Briar as a rally leader.", "", False),
    ("Connect Ash to Briar as an ex-ally.", "", False),
    ("Connect Ash to Briar as an ex‑ally.", "", False),
    ("Save that link between Ash and Briar.", "Connect Ally and Briar.", False),
    ("Connect Ash (Ally) to Briar.", "", False),
])
def test_catalog_ally_evidence(message, prior, expected):
    from types import SimpleNamespace

    snapshot = dict(revision_id="rev", nodes=[dict(id=n, presentation=dict(recorded_names=[n]))
                    for n in ("Ash", "Briar", "Oak", "Elm")], completeness={},
                    capabilities=dict(connect=True, allowed_predicates=["allied_with"], allows_custom_predicates=False))
    if "Ally" in message or "Ally" in prior:
        snapshot["nodes"][0]["presentation"]["recorded_names"].append("Ally")
    dialogue = (dict(role="user", content=prior or "Tell me about Ash."),
                dict(role="assistant", content="Ash could be Briar’s ally."))

    async def decide(request):
        fact, target, source = request.questions
        return {"action": next(k for k, v in fact.option_descriptions.items() if v in ("Ash → allied with → Briar", "Ally → allied with → Briar")),
                "counterpart": next(k for k, v in target.option_descriptions.items() if v == "Briar"),
                "role_source": "gm_1" if prior else "request"}

    action = SimpleNamespace(envelope=dict(graph=snapshot), decide=decide, previous_user_messages=(), declined="clarify")
    result = asyncio.run(facts.resolve(action, connect.ConnectRequest(message, dialogue=dialogue)))
    if expected:
        assert (result.source.name, result.predicate, result.target.name) == ("Ash", "allied_with", "Briar")
    else:
        assert result == "clarify"
