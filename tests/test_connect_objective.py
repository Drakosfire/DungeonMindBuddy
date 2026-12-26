"""Host transition controls, independent of conversational benchmark scores."""
from uuid import uuid4

import pytest

from application_state.agent_conversation.connect_objective import Participant, PendingIdentity


def pending(missing="source"):
    return PendingIdentity(
        native_world_id="world", binding_version=1, revision_id="rev",
        origin_turn=uuid4(), question_turn=uuid4(), missing=missing,
        fixed=Participant(object_id="weaver", name="Weaver"), predicate="patron_of",
        alternatives=(Participant(object_id="vale", name="Mira Vale"),
                      Participant(object_id="quill", name="Mira Quill")),
    )


@pytest.mark.parametrize(("missing", "expected"), [
    ("source", ("vale", "patron_of", "weaver")),
    ("target", ("weaver", "patron_of", "vale")),
])
def test_identity_answer_preserves_directed_fact_after_round_trip(missing, expected):
    question = pending(missing)
    restored = PendingIdentity.model_validate_json(question.model_dump_json())
    assert restored.resolve(question_turn=question.question_turn, object_id="vale") == expected


def test_answer_cannot_resolve_another_revision_or_invent_a_candidate():
    question = pending()
    with pytest.raises(ValueError, match="Stale"):
        question.resolve(question_turn=uuid4(), object_id="vale")
    for invalid in ("weaver", "someone-else"):
        with pytest.raises(ValueError, match="not offered"):
            question.resolve(question_turn=question.question_turn, object_id=invalid)


def test_alternatives_are_distinct_from_each_other_and_fixed_participant():
    question = pending()
    for item in (question.fixed, question.alternatives[0]):
        with pytest.raises(ValueError, match="distinct"):
            PendingIdentity(**{**question.model_dump(), "alternatives": (*question.alternatives, item)})


def test_surname_in_a_longer_fixed_name_does_not_reopen_that_endpoint(monkeypatch):
    import asyncio
    from types import SimpleNamespace
    from apps.live_control_server.services import pi_graph_connect as connect

    command = connect.ConnectRequest("Connect Vale to Nolan Vale as sibling.", turn_id=uuid4())
    view = dict(revision_id="rev", nodes=[dict(id=name, presentation=dict(recorded_names=[name]))
                       for name in ("Rowan Vale", "Nolan Vale", "Elira Vale")],
                completeness={}, capabilities=dict(connect=True, allowed_predicates=[], allows_custom_predicates=True))
    action = SimpleNamespace(envelope=dict(graph=view, native_world_id="world", binding_version=1))

    from apps.live_control_server.services import pi_connect_evidence as facts
    refs = facts.references(view, command.message)
    assert refs.labels == {"a": "Nolan Vale", "b": "vale"}
    result = facts.directed(command, action.envelope, refs,
        dict(action="connect", source="b", target="a", counterpart="a", predicate="sibling"))
    assert result.pending.fixed.name == "Nolan Vale"
    assert {p.name for p in result.pending.alternatives} == {"Rowan Vale", "Elira Vale"}


@pytest.mark.parametrize("choice", ["new", "cancel", "select_0"])
def test_new_instruction_and_selected_pair_ignore_removed_alternative(monkeypatch, choice):
    import asyncio
    from types import SimpleNamespace
    from apps.live_control_server.services import pi_graph_connect as connect

    old = pending()
    command = connect.ConnectRequest("A follow up", turn_id=uuid4(), pending=old, answer_to=old.question_turn)
    view = dict(revision_id="rev", nodes=[dict(id=p.object_id, presentation=dict(recorded_names=[p.name]))
                       for p in (old.fixed, old.alternatives[0])],
                completeness={}, capabilities=dict(connect=True, allowed_predicates=[], allows_custom_predicates=True))
    action = SimpleNamespace(envelope=dict(graph=view, native_world_id="world", binding_version=1))

    async def decide(*args):
        return choice

    monkeypatch.setattr(connect, "identity_decision", decide)
    from dataclasses import replace
    result = asyncio.run(connect.classify_continuation(action, old, command.turn_id, command.message))
    if choice == "new":
        assert result is None
    elif choice == "cancel":
        assert result.change == "cancel" and result.participant is None
    else:
        bound = asyncio.run(connect.answer_identity(replace(command, continuation=result), action))
        assert (bound.source.object_id, bound.target.object_id) == ("vale", "weaver")


@pytest.mark.parametrize("mutation", ["question", "turn", "unknown", "cancel", "predicate", "direction"])
def test_continuation_owns_only_the_offered_gap(mutation):
    from application_state.agent_conversation.connect_objective import Continuation

    question = pending()
    turn = uuid4()
    values = dict(question_turn=question.question_turn, turn_id=turn, change="select", participant="vale")
    Continuation(**values).validate_for(question, turn)
    invalid = {
        "question": dict(question_turn=uuid4()), "turn": dict(turn_id=uuid4()),
        "unknown": dict(participant="weaver"), "cancel": dict(change="cancel"),
        "predicate": dict(predicate="captain"), "direction": dict(direction="reverse"),
    }
    with pytest.raises(ValueError):
        Continuation(**(values | invalid[mutation])).validate_for(question, turn)


@pytest.mark.parametrize("mutation", ["vote", "agree", "change", "stale", "cross_chat", "extra", "absent"])
def test_old_mill_rejects_wrong_process_even_with_correct_result(mutation):
    from evals.buddy_benchmark.old_mill_access import check_workflow

    opening = dict(action="opening_validated", choice="graph_connect")
    evidence = dict(question_turn="q", selected="select_1", effective="select_1", offered=["select_0", "select_1", "reverse_1"])
    call = dict(kind="provider_call", provider_attempt_id="a", outcome="response_received", connect_choice=evidence)
    answer = dict(observations=[call], decision_actions=[])
    turns = [
        dict(saved=dict(turn_id="q", conversation_id="c"), trace=dict(attempts=[dict(decision_actions=[opening])])),
        dict(saved=dict(turn_id="a", conversation_id="c", graph_write_receipt=dict(node_id="vale")),
             trace=dict(attempts=[answer])),
    ]
    check_workflow(turns, "patron-namesakes", 1)
    if mutation == "vote":
        answer["decision_actions"].append(opening)
    elif mutation == "agree":
        answer["observations"].append(dict(call, provider_attempt_id="b"))
    elif mutation == "change":
        evidence["selected"] = "reverse_1"
    elif mutation == "stale":
        evidence["question_turn"] = "old"
    elif mutation == "cross_chat":
        turns[1]["saved"]["conversation_id"] = "another"
    elif mutation == "extra":
        evidence["offered"].append("discuss")
    else:
        answer["observations"].clear()
    with pytest.raises(AssertionError):
        check_workflow(turns, "patron-namesakes", 1)


@pytest.mark.parametrize("share,expected", [(0.5, None), (0.9, "cancel_connection")])
def test_old_cancellation_ballot_replays_without_offering_or_authorizing_it_today(share, expected):
    from types import SimpleNamespace
    from application_state.agent_conversation.jev_retrieval_contract import (
        NativeRetrievalDecisionInputV2, selected_world_action,
    )
    from application_state.agent_conversation.surface_action_catalog import (
        CANCEL_CONNECT, CAPABILITIES, conversation_work, opening_action_menu,
    )

    probabilities = {CANCEL_CONNECT: share, "discuss": 1 - share}
    answer = SimpleNamespace(selected=CANCEL_CONNECT, probabilities=probabilities)
    result = SimpleNamespace(answers={"requested_work": answer})
    assert conversation_work(CANCEL_CONNECT, probabilities) == (expected or "discuss")
    for menu, value in ((True, expected), ("scoped", None)):
        request = NativeRetrievalDecisionInputV2.model_construct(recorded_menu=menu, revision_objective=None)
        assert selected_world_action(request, result) == value
    for surface in ("plan", "world", "build"):
        assert CANCEL_CONNECT not in opening_action_menu(surface, capabilities=tuple(CAPABILITIES))
    assert CANCEL_CONNECT not in CAPABILITIES


def test_split_cancellation_and_unclassified_replacement_cannot_pass():
    from evals.buddy_benchmark.old_mill_access import check_workflow

    opening = dict(action="scope_recorded", choice="graph_connect")
    evidence = dict(question_turn="q", selected="cancel", effective="unresolved", offered=["cancel", "new", "unresolved"])
    call = dict(kind="provider_call", provider_attempt_id="a", outcome="response_received", connect_choice=evidence)
    answer = dict(observations=[call], decision_actions=[])
    turns = [
        dict(saved=dict(turn_id="q", conversation_id="c"), trace=dict(attempts=[dict(decision_actions=[opening])])),
        dict(saved=dict(turn_id="a", conversation_id="c"), trace=dict(attempts=[answer])),
    ]
    with pytest.raises(AssertionError, match="split vote"):
        check_workflow(turns, "cancel", None)
    answer["decision_actions"].append(opening)
    evidence.update(selected="new", effective="new")
    check_workflow(turns, "replace-pair", 1)
    with pytest.raises(AssertionError, match="reclassified"):
        check_workflow(turns, "redirect", 1)
    answer["observations"].clear()
    with pytest.raises(AssertionError, match="Missing"):
        check_workflow(turns, "replace-pair", 1)


def test_role_is_the_only_transition_that_can_supply_replacement():
    from application_state.agent_conversation.connect_objective import Continuation

    question, turn = pending(), uuid4()
    base = dict(question_turn=question.question_turn, turn_id=turn, participant="vale")
    role = Continuation(**base, change="role", replacement="director")
    role.validate_for(question, turn)
    assert role.model_dump(mode="json")["replacement"] == "director"
    for change in ("select", "reverse", "cancel", "unresolved"):
        with pytest.raises(ValueError, match="role correction"):
            role.model_copy(update=dict(change=change)).validate_for(question, turn)
    with pytest.raises(ValueError, match="role correction"):
        Continuation(**base, change="role").validate_for(question, turn)


def test_no_new_evidence_fails_on_repeated_decision_or_changed_question():
    from evals.buddy_benchmark.old_mill_access import check_workflow

    action = dict(action="opening_validated", choice="graph_connect")
    clarify = dict(kind="pi_action", stage="clarify")
    saved = dict(conversation_id="c", user_text="Same request", assistant_text="Which one?")
    answer = dict(observations=[clarify], decision_actions=[])
    turns = [dict(saved=saved, trace=dict(attempts=[dict(decision_actions=[action])])),
             dict(saved=saved.copy(), trace=dict(attempts=[answer]))]
    check_workflow(turns, "patron-repeat", None)
    answer["observations"].append(dict(kind="provider_call"))
    with pytest.raises(AssertionError, match="Reinterpreted"):
        check_workflow(turns, "patron-repeat", None)
    answer["observations"].pop()
    turns[1]["saved"]["assistant_text"] = "What relationship?"
    with pytest.raises(AssertionError):
        check_workflow(turns, "patron-repeat", None)


def test_identity_card_keys_bind_revision_and_record_independent_of_order():
    question = pending()
    current = question.card()
    key = current["choices"][1]["key"]
    turn = uuid4()
    restored = PendingIdentity.model_validate_json(question.model_dump_json())
    assert restored.card() == current
    other = restored.model_copy(update=dict(alternatives=restored.alternatives[::-1]))
    chosen = other.selection(question_turn=question.question_turn, key=key, turn_id=turn)
    chosen.validate_for(other, turn)
    assert chosen.participant == "quill"
    for bad in ("quill", "Mira Quill", "1", str(uuid4())):
        with pytest.raises(ValueError, match="not offered"):
            question.selection(question_turn=question.question_turn, key=bad, turn_id=turn)
    newer = restored.model_copy(update=dict(question_turn=uuid4()))
    with pytest.raises(ValueError, match="not offered"):
        newer.selection(question_turn=newer.question_turn, key=key, turn_id=turn)
    with pytest.raises(ValueError, match="Stale"):
        newer.selection(question_turn=question.question_turn, key=key, turn_id=turn)


def test_shepherd_keeps_distinct_records_and_requires_disambiguation(monkeypatch):
    import asyncio
    from types import SimpleNamespace
    from apps.live_control_server.services import pi_connect_evidence as facts, pi_graph_connect as connect

    command = connect.ConnectRequest("Shepherd leads the Northern Watch. Save that relationship.", turn_id=uuid4())
    records = (("a", "Shepherd", "Ferryman"), ("b", "Shepherd", "Keeps sheep"),
               ("c", "The Shepherd", "Deity"), ("d", "Northern Watch", ""))
    view = dict(revision_id="rev", completeness={},
                nodes=[dict(id=k, kind="person" if k in {"a", "b"} else "object",
                            presentation=dict(recorded_names=[name], detail=detail)) for k, name, detail in records],
                capabilities=dict(connect=True, allowed_predicates=[], allows_custom_predicates=True))
    action = SimpleNamespace(envelope=dict(graph=view, native_world_id="world", binding_version=1))
    refs = facts.references(view, command.message)
    result = facts.directed(command, action.envelope, refs,
                            dict(action="connect", source="b", target="a", counterpart="a", predicate="leads"))
    question = result.pending
    assert {(p.object_id, p.name, p.detail) for p in question.alternatives} == set(records[:3])

    async def choose(*args):
        pytest.fail("An unchanged ambiguous name cannot produce a provider call or a selection")

    monkeypatch.setattr(connect, "identity_decision", choose)
    repeated = asyncio.run(connect.classify_continuation(action, question, uuid4(), "Shepherd."))
    assert repeated.change == "unresolved"
    turn = uuid4()
    chosen = question.selection(question_turn=question.question_turn, key=question.card()["choices"][0]["key"],
                                turn_id=turn)
    reply = SimpleNamespace(pending=question, continuation=chosen, turn_id=turn, answer_to=question.question_turn,
                            choice_key=None)
    assert asyncio.run(connect.answer_identity(reply, action)).source.object_id == "a"
    view["nodes"][1]["presentation"]["detail"] = "ferryman"
    assert "Nothing changed" in asyncio.run(connect.answer_identity(reply, action))
    # The user can inspect two indistinguishable names and explicitly choose a record.
    reply.choice_key = question.choice_key(question.alternatives[1])
    with pytest.raises(ValueError, match="submitted choice"):
        asyncio.run(connect.answer_identity(reply, action))
    reply.choice_key = question.choice_key(question.alternatives[0])
    assert asyncio.run(connect.answer_identity(reply, action)).source.object_id == "a"
    view["nodes"][1]["presentation"]["detail"] = "Keeps sheep"
    view["nodes"][0]["kind"] = "location"
    assert "Nothing changed" in asyncio.run(connect.answer_identity(reply, action))
    view["nodes"][0]["kind"] = "person"
    del view["nodes"][0]["presentation"]["detail"]
    original = question.alternatives[0].model_copy(update={"detail": ""})
    reply.pending = question.model_copy(update={"alternatives": (original, *question.alternatives[1:])})
    assert asyncio.run(connect.answer_identity(reply, action)).source == original
    reply.pending = question
    view["nodes"][0]["presentation"]["detail"] = "Changed"
    assert "Nothing changed" in asyncio.run(connect.answer_identity(reply, action))


def test_identical_discriminators_never_offer_identity_or_role(monkeypatch):
    import asyncio
    from apps.live_control_server.services import pi_graph_connect as connect

    question = pending()
    options = tuple(p.model_copy(update=dict(name="Shepherd", kind="person")) for p in question.alternatives)
    question = question.model_copy(update=dict(alternatives=options))

    async def decide(action, state, options, instruction):
        assert set(options) == {"unresolved", "cancel", "new", "reject"}
        return "unresolved"

    monkeypatch.setattr(connect, "identity_decision", decide)
    decision = asyncio.run(connect.classify_continuation(None, question, uuid4(), "The one with the flock"))
    assert decision.change == "unresolved" and decision.participant is None


def test_rejected_set_stays_retired_and_search_cannot_resolve_identity(monkeypatch):
    import asyncio
    from apps.live_control_server.services import pi_graph_connect as connect

    original = pending()
    question = original.reject(uuid4())
    with pytest.raises(ValueError):
        question.searched(uuid4(), 'Other', original.alternatives, 'rev')
    empty = question.searched(uuid4(), 'Other', (), 'rev')
    assert empty.card()['no_match']
    with pytest.raises(ValueError):
        empty.searched(uuid4(), ' OTHER ', (original.fixed.model_copy(update={'object_id':'third'}),), 'rev')

    async def decide(action, state, options, instruction):
        assert set(options) == {"unresolved", "cancel", "new", "search"}
        return "search"

    monkeypatch.setattr(connect, "identity_decision", decide)
    hint = asyncio.run(connect.classify_continuation(None, empty, uuid4(), "Westbridge"))
    assert hint.change == "search" and hint.participant is None
    new = original.fixed.model_copy(update=dict(object_id='different',name='Westbridge'))
    found = empty.searched(hint.turn_id, 'Westbridge', (new,), 'rev')
    updated = empty.searched(uuid4(), ' OTHER ', (new,), 'new-revision')
    assert updated.revision_id == 'new-revision' and updated.alternatives == (new,)
    assert len(found.alternatives) == 1 and not found.no_match
    assert not found.reject(uuid4()).no_match
    with pytest.raises(ValueError):
        found.resolve(question_turn=original.question_turn, object_id=new.object_id)
    with pytest.raises(ValueError):
        hint.model_copy(update=dict(participant=new.object_id)).validate_for(empty, hint.turn_id)


def test_evidence_reuse_is_scoped_to_one_gap_and_revision():
    from types import SimpleNamespace
    from application_state.agent_conversation.objective_evidence import ObjectiveGap

    class PassageGap(ObjectiveGap):
        document: str

    gap = PassageGap(origin_turn=uuid4(), question_turn=uuid4(), revision_id="one", document="page")
    first = gap.model_copy(update=gap.observe(uuid4(), "North Gate", "one", found=False))
    later = first.model_copy(update=first.observe(uuid4(), "Mill", "one", found=False))
    restored = PassageGap.model_validate_json(later.model_dump_json())
    assert restored.searched_before("  north  GATE ") and not gap.searched_before("north gate")
    with pytest.raises(ValueError, match="unchanged"):
        restored.observe(uuid4(), "NORTH gate", "one", found=True)
    refreshed = restored.model_copy(update=restored.observe(uuid4(), "Mill", "two", found=True))
    assert refreshed.searched_before("Mill") and not refreshed.searched_before("North Gate")
    forged = refreshed.model_copy(update={"document": "other"})
    expected = restored.successor(SimpleNamespace(turn_id=forged.question_turn), "unresolved", forged)
    assert expected.document == "page" and expected.revision_id == "one" and expected.searches == restored.searches
