"""Synthetic mutations of a correct directed result. Never count these as product passes."""
from copy import deepcopy

import pytest

from evals.buddy_benchmark.old_mill_decisions import check_turn, dispatches


def answer():
    previous = dict(question_turn="question", missing="source", predicate="patron_of",
                    alternatives=[dict(object_id="vale"), dict(object_id="quill")],
                    fixed=dict(object_id="weaver"))
    decision = dict(turn_id="answer", question_turn="question", change="select", participant="vale")
    choice = dict(selected="select_0", effective="select_0", offered=["select_0", "select_1", "role"],
                  question_turn="question")
    response = dict(kind="provider_call", provider_attempt_id="one", provider="typesafe",
                    outcome="response_received", model="jev", connect_choice=choice)
    attempt = dict(attempt=1, capture_status="complete", turn_id="answer",
                   observations=[response], decision_actions=[])
    fact = ["vale", "patron_of", "weaver"]
    edge = dict(id="edge", source_id="vale", predicate="patron_of", target_id="weaver")
    receipt = dict(node_id="vale", assertion_id="edge")
    turn = dict(saved=dict(turn_id="answer", graph_write_receipt=receipt), after=dict(edges=[edge]),
                trace=dict(attempts=[attempt]))
    events = [dict(turn="answer", operation="op", tool=tool, offered=dict(name=tool, choices={}), arguments={}, fact=fact.copy())
              for tool in ("inspect_graph", "graph_connect")]
    objective = dict(previous="question", continuation=decision, outcome="committed", pending=None)
    return dict(turn=turn, events=events, operations={"op": "committed"}, objective=objective,
                previous=previous, change="select", expected=fact)


def test_one_dispatch_can_have_two_observers():
    case = answer()
    attempt, = case["turn"]["trace"]["attempts"]
    response, = attempt["observations"]
    attempt["observations"].extend([dict(response, outcome="authorized"), response.copy()])
    assert check_turn(**case) == 1
    attempt["observations"][-1]["model"] = "other"
    with pytest.raises(AssertionError, match="Contradictory"):
        dispatches([attempt])


@pytest.mark.parametrize("mutation", [
    "reclassify", "agree", "predicate_vote", "reverse_identity", "replace_on_reverse",
    "change_fixed", "repeat_search", "fake_invalidation", "stale", "recovery_inference",
    "intermediate", "no_commit", "no_receipt", "missing_trace", "extra_write",
])
def test_even_a_correct_final_edge_cannot_mask_a_bad_path(mutation):
    case = answer()
    assert check_turn(**case) == 1
    turn, events = case["turn"], case["events"]
    attempt, = turn["trace"]["attempts"]
    calls = attempt["observations"]
    decision = case["objective"]["continuation"]
    if mutation == "reclassify":
        attempt["decision_actions"].append(dict(action="scope_recorded", choice="graph_connect"))
    elif mutation == "agree":
        calls.append(dict(calls[0], provider_attempt_id="two"))
    elif mutation == "predicate_vote":
        calls.append(dict(calls[0], provider_attempt_id="two", connect_choice=None, connect_resolution="role"))
    elif mutation == "reverse_identity":
        events[0]["fact"].reverse()
    elif mutation == "replace_on_reverse":
        case["change"] = decision["change"] = "reverse"
        decision["replacement"] = "captain"
    elif mutation == "change_fixed":
        events[0]["fact"][2] = "someone_else"
    elif mutation == "repeat_search":
        search = dict(events[0], tool="search_graph", offered=dict(name="search_graph", choices={}),
                      revision="pin", query="Mira")
        del search["fact"]
        events[:0] = [search, dict(search, query=" MIRA ")]
    elif mutation == "fake_invalidation":
        decision.update(change="role", replacement="patron_of")
    elif mutation == "stale":
        decision["question_turn"] = "older"
    elif mutation == "recovery_inference":
        turn["trace"]["attempts"].append(dict(deepcopy(attempt), attempt=2))
    elif mutation == "intermediate":
        events[0]["fact"][1] = "captain"
    elif mutation == "no_commit":
        case["operations"]["op"] = "unknown"
    elif mutation == "no_receipt":
        del turn["saved"]["graph_write_receipt"]
    elif mutation == "missing_trace":
        attempt["capture_status"] = "incomplete"
    elif mutation == "extra_write":
        events.append(events[-1].copy())
    with pytest.raises(AssertionError):
        check_turn(**case)


def test_duplicate_workflow_vote_even_if_both_agree():
    from evals.buddy_benchmark.old_mill_decisions import check_run

    case = answer()
    turn = case["turn"]
    attempt, = turn["trace"]["attempts"]
    call, = attempt["observations"]
    del call["connect_choice"]
    vote = dict(action="opening_validated", choice="graph_connect", provider_attempt_id="one")
    attempt["decision_actions"] = [vote]
    edge, = turn["after"]["edges"]
    result = dict(turns=[turn], after=turn["after"])
    state = dict(operations=case["operations"], protected=True)
    offers = {"one": [{"requested_work": ["graph_connect", "discuss"]}]}
    audit = dict(events=case["events"], votes={}, offers=offers, journal={"op": edge},
                 objectives={"answer": dict(previous=None, continuation=None, pending=None, outcome=None)})
    proposal = dict(call, provider="openai", provider_attempt_id="proposal", connect_resolution="connect")
    attempt["observations"].append(proposal)
    assert check_run(result, state, audit, ["open"]) == 2
    offers["one"][0]["requested_result"] = ["develop_in_chat", "answer_in_chat", "use_action"]
    assert check_run(result, state, audit, ["open"]) == 2
    offers["one"][0]["requested_result"].append("override")
    with pytest.raises(AssertionError, match="Unexpected World result options"):
        check_run(result, state, audit, ["open"])
    del offers["one"][0]["requested_result"]
    attempt["observations"].pop()
    offers["one"][0]["predicate"] = ["patron_of", "captain"]
    with pytest.raises(AssertionError, match="opening election"):
        check_run(result, state, audit, ["open"])
    del offers["one"][0]["predicate"]
    offers["lost"] = offers["one"]
    with pytest.raises(AssertionError, match="Unaccounted"):
        check_run(result, state, audit, ["open"])
    del offers["lost"]
    offers["one"].append(offers["one"][0])
    with pytest.raises(AssertionError, match="repeated dispatch"):
        check_run(result, state, audit, ["open"])
    offers["one"].pop()
    attempt["observations"].append(proposal)
    attempt["decision_actions"].append(vote.copy())
    with pytest.raises(AssertionError, match="one opening"):
        check_run(result, state, audit, ["open"])
    attempt["decision_actions"].pop()
    attempt["observations"].pop()
    attempt["observations"].append(dict(call, provider_attempt_id="two"))
    attempt["observations"].pop()
    search = dict(call, provider="openai", provider_attempt_id="search", connect_resolution="search")
    attempt["observations"].append(search)
    attempt["observations"].append(proposal)
    with pytest.raises(AssertionError, match="Unmatched search"):
        check_run(result, state, audit, ["open"])
    attempt["observations"].pop()
    attempt["observations"].pop()
    attempt["observations"].append(proposal)
    redundant = dict(case["events"][0])
    del redundant["fact"]
    case["events"].insert(0, redundant)
    with pytest.raises(AssertionError, match="Repeated inspection"):
        check_run(result, state, audit, ["open"])
    case["events"].pop(0)
    attempt["observations"].pop()
    attempt["observations"].append(dict(call, provider_attempt_id="two"))
    offers["two"] = [{"action": ["fact_0", "fact_1", "interpret", "unknown"]}]
    audit["votes"] = {"answer": [dict(selected="fact_0", descriptions={
        "fact_0": "Vale → patron of → Weaver", "fact_1": "Weaver → patron of → Vale"})]}
    case["events"][0]["proposal"] = dict(
        labels={"a": "Vale", "b": "Weaver"}, groups={"a": ["vale"], "b": ["weaver"]},
        decision=dict(source="a", target="b", predicate="patron_of"))
    audit["votes"]["answer"][0]["selected"] = "fact_1"
    with pytest.raises(AssertionError, match="Ignored selected"):
        check_run(result, state, audit, ["open"])
    audit["votes"]["answer"][0]["selected"] = "interpret"
    with pytest.raises(AssertionError, match="Missing interpretation"):
        check_run(result, state, audit, ["open"])
    for outcome in ("missing_relationship", "ungrounded_predicate", "search"):
        attempt["observations"].append(dict(proposal, connect_resolution=outcome))
        with pytest.raises(AssertionError, match="Missing grounded interpretation"):
            check_run(result, state, audit, ["open"])
        attempt["observations"].pop()
    audit["votes"]["answer"][0]["selected"] = "fact_0"
    attempt["observations"].insert(1, search)
    event = case["events"][0]
    case["events"].insert(0, redundant)
    event.update(tool="search_graph", offered=dict(name="search_graph", choices={}), revision="pin", query="Vale")
    assert check_run(result, state, audit, ["open"]) == 3
    attempt["observations"].pop(1)
    case["events"].pop(0)
    event.update(tool="inspect_graph", offered=dict(name="inspect_graph", choices={}))
    assert check_run(result, state, audit, ["open"]) == 2
    attempt["observations"].append(dict(call, provider="openai", provider_attempt_id="three",
                                        connect_resolution="connect"))
    with pytest.raises(AssertionError, match="Reinterpreted settled fact"):
        check_run(result, state, audit, ["open"])
    attempt["observations"].pop()
    offers["two"] = offers["one"]
    with pytest.raises(AssertionError, match="workflow menu"):
        check_run(result, state, audit, ["open"])


def test_wrong_question_fails_even_before_the_user_answers():
    from evals.buddy_benchmark.old_mill_decisions import check_patron_question

    nodes = [dict(id=i, name=name) for i, name in enumerate(["Weaver", "Mira", "Myra"])]
    result = dict(before=dict(nodes=nodes), turns=[dict(saved=dict(turn_id="opening"))])
    pending = dict(missing="source", origin_turn="opening", predicate="patron_of", fixed=dict(object_id=0),
                   alternatives=[dict(object_id=1), dict(object_id=2)])
    audit = dict(objectives={"opening": dict(pending=pending)})
    check_patron_question(result, audit, namesakes=False)
    pending["fixed"], pending["alternatives"][1] = pending["alternatives"][1], pending["fixed"]
    with pytest.raises(AssertionError):
        check_patron_question(result, audit, namesakes=False)


def test_rejected_candidates_stay_excluded_and_only_the_user_hint_advances_search():
    from hashlib import sha256
    from evals.buddy_benchmark.old_mill_decisions import check_question_change

    initial = dict(fixed="mill", predicate="leads", missing="source", origin_turn="q",
                   question_turn="q", binding_version=1, native_world_id="w", revision_id="rev",
                   rejected=[], searches=[], alternatives=[{"object_id": "first"}], no_match=False)
    rejected = dict(initial, rejected=["first"], alternatives=[], question_turn="r")
    check_question_change(initial, rejected, "reject", {"turn_id": "r"})
    saved = dict(turn_id="s", user_text="  OTHER  ")
    offered = dict(rejected, alternatives=[{"object_id": "next"}], question_turn="s",
                   searches=[sha256(b"other").hexdigest()])
    check_question_change(rejected, offered, "search", saved)
    for bad in (dict(rejected=[]), dict(alternatives=[{"object_id": "first"}]), dict(searches=["wrong"])):
        with pytest.raises(AssertionError):
            check_question_change(rejected, offered | bad, "search", saved)


def test_loaded_retry_only_excludes_the_witnessed_local_interruption():
    from evals.buddy_benchmark.old_mill_decisions import jev_dispatches

    def capture(key, *outcomes):
        events = [dict(kind="provider_call", provider="typesafe", provider_attempt_id=key, outcome=outcome)
                  for outcome in outcomes]
        return dict(trace=dict(attempts=[dict(observations=events)]))

    first = capture("local", "authorized", "response_received", "failed")
    first["saved"] = dict(status="interrupted", turn_id="original")
    retry = capture("real", "authorized", "response_received")
    result = dict(posts=[{}, {"id": "client"}, {"retry": "original"}],
                  turns=[capture("opening", "response_received"), first, retry])
    marker = dict(injected_503="local")
    state = dict(variant="loaded-retry", retry_witness={"client": [marker]})
    assert jev_dispatches(result, state) == {"opening", "real"}
    assert jev_dispatches(result, {}) == {"opening", "local", "real"}
    marker["injected_503"] = "real"
    with pytest.raises(AssertionError):
        jev_dispatches(result, state)
    marker["injected_503"] = "local"
    retry["trace"]["attempts"].append(deepcopy(first["trace"]["attempts"][0]))
    with pytest.raises(AssertionError):
        jev_dispatches(result, state)


def test_readback_requires_rendered_reply_and_exact_directed_evidence(capsys):
    from evals.buddy_benchmark.old_mill_access import check_relationship_answer

    edge = dict(source_id="a", target_id="b", id="relationship", predicate="reports_to")
    names = {"a": "first", "b": "second"}
    reply = "Graph records (fact): Dara reports to Jory."
    inverse = 'Graph records (fact): "Jory" → reports to → "Dara"'
    citations = ["second", "relationship", "first"]
    check_relationship_answer(reply, reply, citations, edge, names, "Dara", "Jory")
    assert "independent prose assessment" in capsys.readouterr().out
    direct = "Dara → reports to → Jory."
    check_relationship_answer(direct, direct, citations, edge, names, "Dara", "Jory")
    assert not capsys.readouterr().out
    for text, rendered, evidence in ((inverse, inverse, citations), (reply, inverse, citations),
                                     (reply, reply, ["second", "inverse", "first"]),
                                     (reply, reply, citations[:-1]), (reply, reply, citations + ["other"])):
        with pytest.raises(AssertionError):
            check_relationship_answer(text, rendered, evidence, edge, names, "Dara", "Jory")


@pytest.mark.parametrize("mutation", [
    "wrong_difference", "missing_result", "other_turn", "missing_inverse", "invented_inverse",
    "duplicate_effect", "wrong_receipt", "changed_reply", "unexpected_undo", "wrong_key",
])
def test_shared_result_oracle_rejects_inconsistent_evidence(mutation):
    from evals.buddy_benchmark.action_invariants import check_result

    from uuid import UUID, uuid5

    root, turn = str(UUID(int=1)), str(UUID(int=2))
    change = dict(before="earlier", after="later")
    inverse = dict(operation_id=str(uuid5(UUID(root), "undo:sample")), receipt="version")
    stored = dict(turn_id=turn, root=root, receipt=dict(change=dict(change, undo=inverse.copy())))
    replies = [dict(turn_id=turn, undo=inverse.copy()) for _ in range(2)]
    case = dict(capability="sample", turn_id=turn, receipt=dict(change=change.copy()), difference=change,
                stored=stored, inverse=dict(replies=replies), owner_reversals=["version"])
    check_result(**case)
    if mutation == "wrong_difference":
        case["receipt"]["change"]["after"] = "wrong"
    elif mutation == "missing_result":
        case["stored"] = None
    elif mutation == "other_turn":
        stored["turn_id"] = "different"
    elif mutation == "missing_inverse":
        del stored["receipt"]["change"]["undo"]
    elif mutation == "invented_inverse":
        case["owner_reversals"].clear()
    elif mutation == "duplicate_effect":
        case["owner_reversals"].append("version")
    elif mutation == "wrong_key":
        stored["root"] = turn
    elif mutation == "wrong_receipt":
        case["owner_reversals"] = ["another"]
    elif mutation == "changed_reply":
        replies[1]["undo"]["operation_id"] = "second"
    elif mutation == "unexpected_undo":
        case["inverse"] = None
    with pytest.raises(AssertionError):
        check_result(**case)



def test_shared_sequence_rejects_an_unrequested_approval():
    from evals.buddy_benchmark.action_invariants import check_sequence

    turns = [dict(saved=dict(turn_id=key)) for key in ("instruction", "approval")]
    with pytest.raises(AssertionError, match="approval count"):
        check_sequence(dict(turns=turns), {"instruction": {}, "approval": {}}, ["open"], [], True)
