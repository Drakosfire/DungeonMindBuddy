"""Offline OM03 Connect checks. Never supply expectations or host keys to a model."""

import json
import os
from hashlib import sha256
from contextlib import contextmanager
from unittest.mock import patch


@contextmanager
def observe_connect():
    """Observe actual Pi calls and their results in the isolated, single-client fixture."""
    from apps.live_control_server.services import pi_connect_evidence
    from apps.live_control_server.services.pi_graph_connect import GraphConnect
    from apps.live_control_server.services.plan_jev_dispatch import _ObservedJevTransport

    events, offers, votes = [], {}, {}
    directed = pi_connect_evidence.directed
    decide = GraphConnect.decide
    invoke = GraphConnect.invoke
    dispatch = _ObservedJevTransport.handle_async_request

    async def observe_dispatch(transport, request):
        attempt = str(transport.admitted_attempt.get())
        # Record the menu, never the provider request, credentials or prompt.
        questions = json.loads(request.content)["questions"]
        offers.setdefault(attempt, []).append({name: list(q.get("criteria", {})) for name, q in questions.items()})
        return await dispatch(transport, request)

    async def observe_decision(action, request):
        decision = await decide(action, request)
        votes.setdefault(str(action.command.turn_id), []).append(dict(
            selected=decision["action"], descriptions=request.questions[0].option_descriptions))
        return decision

    def observe_directed(command, envelope, refs, decision):
        # Single-client fixture. Capture candidate identities before binding.
        events[-1]["proposal"] = dict(
            labels=refs.labels, groups={k: [p.object_id for p in group] for k, group in refs.groups.items()},
            decision=decision,
        )
        return directed(command, envelope, refs, decision)

    async def capture(action, call):
        event = dict(turn=str(action.command.turn_id), operation=str(action.identity.operation_id),
                     offered=action.offer, tool=call.name, arguments=call.arguments)
        events.append(event)
        if action.query and call.name == "search_graph":
            event.update(query=action.query, revision=action.envelope["graph"]["revision_id"])
        if call.name == "graph_connect":
            fact = action.binding
            event["fact"] = [fact.source.object_id, fact.predicate, fact.target.object_id]
            return await invoke(action, call)
        result = await invoke(action, call)
        if action.binding:
            fact = action.binding
            event["fact"] = [fact.source.object_id, fact.predicate, fact.target.object_id]
        if action.question:
            event["question"] = action.question.pending.model_dump(mode="json")
        return result

    with (patch.object(GraphConnect, "invoke", capture),
          patch.object(GraphConnect, "decide", observe_decision),
          patch.object(pi_connect_evidence, "directed", observe_directed),
          patch.object(_ObservedJevTransport, "handle_async_request", observe_dispatch)):
        yield dict(events=events, offers=offers, votes=votes)


def read_objectives(conn):
    return {
        turn: dict(previous=previous, continuation=decision, outcome=outcome, pending=pending)
        for turn, previous, decision, outcome, pending in conn.execute(
            """SELECT g.turn_id::text, g.answer_to::text, g.opening->'continuation', c.outcome, c.pending
               FROM agent.capability_claim g LEFT JOIN agent.objective_transition c USING (turn_id)"""
        )
    }


def dispatches(attempts):
    """The opening and the transfer can both observe the same provider response."""
    unique = {}
    for attempt in attempts:
        for event in attempt["observations"]:
            if event["kind"] != "provider_call" or event["outcome"] in {"denied", "authorized"}:
                continue
            key = event["provider_attempt_id"]
            assert key and event["outcome"] == "response_received", "Unverified provider dispatch"
            prior = unique.setdefault(key, event)
            for field in ("model", "provider", "connect_choice", "connect_resolution"):
                assert prior.get(field) == event.get(field), "Contradictory provider evidence"
    return unique


def check_answer(question, continuation, expected, turn_id):
    """Derive the only legal tuple from the persisted question and independent case intent."""
    assert continuation["turn_id"] == turn_id and continuation["question_turn"] == question["question_turn"], "Stale answer"
    change = continuation["change"]
    assert change == expected, "Unsupported invalidation"
    person = continuation.get("participant")
    replacement = continuation.get("replacement")
    assert bool(replacement) == (change == "role"), "Unauthorized predicate change"
    if change in {"cancel", "reject", "unresolved", "search"}:
        assert person is None, "Unexpected identity"
        return None
    assert change in {"select", "reverse", "role"}
    assert person in {item["object_id"] for item in question["alternatives"]}, "Identity outside offer"
    fixed = question["fixed"]["object_id"]
    source, target = (person, fixed) if question["missing"] == "source" else (fixed, person)
    if change == "reverse":
        source, target = target, source
    return [source, replacement or question["predicate"], target]


def check_effect(turn, events, operations, expected):
    receipt = turn["saved"].get("graph_write_receipt")
    calls = [e for e in events if e["tool"] == "graph_connect"]
    if expected is None:
        assert not calls and not receipt, "Unexpected write"
        assert not any("fact" in e for e in events), "Prematurely settled a fact"
        return
    assert len(calls) == 1 and receipt, "Missing verified effect or duplicate dispatch"
    assert len(events) >= 2 and "fact" in events[-2], "Missing decision before write"
    op = calls[0]["operation"]
    assert operations.get(op) == "committed", "Missing journal commit"
    assert receipt["node_id"] == expected[0]
    edges = [e for e in turn["after"]["edges"] if e["id"] == receipt["assertion_id"]]
    assert len(edges) == 1 and [edges[0][k] for k in ("source_id", "predicate", "target_id")] == expected
    for event in events:
        if "fact" in event:
            assert event["fact"] == expected, "Unauthorized intermediate fact"
            assert event is events[-2] or event is events[-1], "Redecided a settled fact"
    assert calls[0].get("fact") == expected and calls[0] is events[-1], "Work after completion"


def check_question_change(previous, pending, change, saved):
    for field in ("fixed", "predicate", "missing", "origin_turn", "binding_version", "native_world_id"):
        assert pending[field] == previous[field], "Changed a settled field"
    updated = dict(previous, question_turn=saved["turn_id"])
    if change == "reject":
        rejected = previous["rejected"] + [p["object_id"] for p in previous["alternatives"]]
        updated.update(alternatives=[], no_match=False, rejected=rejected)
    elif change == "search":
        assert previous["rejected"] and not previous["alternatives"]
        choices = pending["alternatives"]
        assert not set(previous["rejected"]).intersection(p["object_id"] for p in choices)
        revision = pending["revision_id"]
        keys = previous["searches"] if previous["revision_id"] == revision else []
        hint = sha256(" ".join(saved["user_text"].casefold().split()).encode()).hexdigest()
        if hint in keys:
            assert not choices
        else:
            keys = [*keys, hint]
        updated.update(alternatives=choices, revision_id=revision, no_match=not choices, searches=keys)
    else:
        assert change == "unresolved"
    assert updated == pending, "Unrequested change to choices or history"


def check_fact_vote(vote, steps, pending, expected):
    proposal, = [e["proposal"] for e in steps if "proposal" in e]
    decision = proposal["decision"]
    labels, groups = proposal["labels"], proposal["groups"]
    source, target = decision["source"], decision["target"]
    predicate = decision["predicate"]
    label = f"{labels[source]} → {predicate.replace('_', ' ')} → {labels[target]}"
    assert vote["descriptions"][vote["selected"]] == label, "Ignored selected whole fact"
    if pending:
        missing, fixed = (source, target) if pending["missing"] == "source" else (target, source)
        assert groups[fixed] == [pending["fixed"]["object_id"]] and predicate == pending["predicate"]
        assert set(groups[missing]) == {p["object_id"] for p in pending["alternatives"]}
    else:
        assert groups[source] == [expected[0]] and groups[target] == [expected[2]] and predicate == expected[1]


def check_turn(turn, events, objective, operations, *, previous, change, expected, explicit=False):
    """Score one transferred Connect turn. The caller supplies the case's authorized change."""
    saved = turn["saved"]
    turn_id = saved["turn_id"]
    attempts = sorted(turn["trace"]["attempts"], key=lambda a: a["attempt"])
    assert attempts and all(a["capture_status"] == "complete" and a["turn_id"] == turn_id for a in attempts)
    for retry in attempts[1:]:
        assert not retry.get("decision_actions") and not any(
            e["kind"] in {"provider_call", "prompt_reference"} for e in retry["observations"]
        ), "Inference during recovery"
    opening = [d for d in attempts[0].get("decision_actions") or []
               if d["action"] in {"scope_recorded", "opening_validated"}]
    calls = dispatches(attempts)
    tools = [event["tool"] for event in events]
    if change == "cancel":
        assert not tools
    else:
        assert tools and tools[0] == "inspect_graph" and tools[-1] in {"ask_user", "graph_connect"}
        assert all(name == "search_graph" for name in tools[1:-1]), "Repeated inspection"
    searches = tools.count("search_graph")
    if previous is None:
        assert change == "open", "Expected a different continuation"
        assert len(opening) == 1 and opening[0]["choice"] == "graph_connect", "Expected one opening"
        assert opening[0]["provider_attempt_id"] in calls
        assert not objective["previous"] and not objective["continuation"]
        resolved = [c["connect_resolution"] for c in calls.values() if c.get("connect_resolution")]
        assert searches == resolved.count("search") <= 1, "Unmatched search decision"
        assert resolved[:searches] == ["search"] * searches
        assert len([name for name in resolved if name != "search"]) <= 1, "Repeated directed interpretation"
        assert all(call.get("connect_resolution") or call["provider"] == "typesafe"
                   for call in calls.values()), "Unexpected writer during Connect"
    else:
        assert searches <= (2 if change == "search" else 0), "Unauthorized search"
        assert not opening and objective["previous"] == previous["question_turn"], "Reopened or stale objective"
        decision = objective["continuation"]
        assert check_answer(previous, decision, change, turn_id) == expected, "Wrong settled tuple"
        choices = [c["connect_choice"] for c in calls.values() if c.get("connect_choice")]
        assert len(choices) == int(not explicit), "Repeated or missing continuation decision"
        assert len(calls) == len(choices) + int(change == "role"), "Redundant semantic decision"
        if change == "role":
            assert any(c.get("connect_resolution") == "role" for c in calls.values())
        if choices:
            choice, = choices
            assert choice["question_turn"] == previous["question_turn"]
            assert choice["effective"] == choice["selected"] and choice["effective"] in choice["offered"]
            assert choice["effective"].partition("_")[0] == change
            if change in {"select", "reverse"}:
                index = int(choice["effective"].partition("_")[2])
                assert previous["alternatives"][index]["object_id"] == decision["participant"]
    reads = set()
    for event in events:
        assert event["turn"] == turn_id and event["tool"] == event["offered"]["name"]
        assert set(event["arguments"]) == set(event["offered"]["choices"])
        for name, choices in event["offered"]["choices"].items():
            value = event["arguments"][name]
            assert value == choices if name == "choices" else value in choices
        if event["tool"] == "search_graph":
            query = " ".join(event["query"].casefold().split())
            if change == "search":
                assert query == " ".join(saved["user_text"].casefold().split())
            key = (event["revision"], query)
            assert key not in reads, "Duplicate retrieval for unchanged gap"
            reads.add(key)
    pending = objective["pending"]
    if pending:
        assert expected is None and change != "cancel"
        assert pending["question_turn"] == turn_id and objective["outcome"] == "question"
        assert events and events[-1]["tool"] == "ask_user"
        assert all(e.get("question", pending) == pending for e in events) and events[-1]["question"] == pending
        if previous:
            check_question_change(previous, pending, change, saved)
    elif previous:
        assert (expected is None) == (change == "cancel")
        assert objective["outcome"] == ("committed" if expected else "cancelled")
    else:
        assert expected is not None, "Neither an operation nor a question"
    check_effect(turn, events, operations, expected)
    return len(calls)


def jev_dispatches(result, state):
    """Exclude only the local 503 witnessed by the loaded Retry fixture."""
    traced = {
        obs["provider_attempt_id"]
        for turn in result["turns"]
        for attempt in turn["trace"]["attempts"]
        for obs in attempt["observations"]
        if obs["kind"] == "provider_call" and obs.get("provider") == "typesafe"
        and obs["outcome"] == "response_received"
    }
    if state.get("variant") == "loaded-retry":
        first, retry = result["posts"][1:3]
        interrupted = result["turns"][1]
        saved = interrupted["saved"]
        assert saved["status"] in {"failed", "interrupted"} and retry["retry"] == saved["turn_id"]
        assert not saved.get("graph_write_receipt")
        witness, = state["retry_witness"][first["id"]]
        injected = witness["injected_503"]
        events = [o for t in result["turns"] for a in t["trace"]["attempts"]
                  for o in a["observations"] if o["kind"] == "provider_call"
                  and o["provider_attempt_id"] == injected]
        local = [o for a in interrupted["trace"]["attempts"] for o in a["observations"]
                 if o["kind"] == "provider_call"]
        assert events == local and all(o["provider"] == "typesafe" for o in events), "Wrong interruption"
        assert [o["outcome"] for o in events] == ["authorized", "response_received", "failed"]
        traced.remove(injected)
    return traced


def check_run(result, state, audit, changes):
    """Run after the independent OM03 effect oracle. Changes are evaluator-only, in turn order."""
    objectives = audit["objectives"]
    events = audit["events"]
    turns = [t for t in result["turns"] if t["saved"]["turn_id"] in objectives]
    assert len(turns) == len(changes) == len(objectives) and turns, "Missing Connect evidence"
    assert all(e["turn"] in objectives for e in events)
    assert state["protected"]
    assert len({t["saved"]["turn_id"] for t in turns}) == len(objectives)
    assert set(audit["votes"]).issubset(objectives)
    assert set(audit["journal"]) == set(state["operations"])
    assert len(audit["journal"]) == sum(bool(t["saved"].get("graph_write_receipt")) for t in turns)
    traced = jev_dispatches(result, state)
    assert set(audit["offers"]) == traced, "Unaccounted Jev dispatch"
    previous = None
    seen = set()
    explicit = {"click": "select", "repeat": "unresolved", "hint": "search", "dismiss": "reject", "stop": "cancel"}
    for turn, change in zip(turns, changes, strict=True):
        key = turn["saved"]["turn_id"]
        objective = objectives[key]
        steps = [e for e in events if e["turn"] == key]
        attempts = turn["trace"]["attempts"]
        calls = dispatches(attempts)
        assert seen.isdisjoint(calls), "Reused dispatch across turns"
        seen.update(calls)
        menus = []
        for key_id, call in calls.items():
            if call["provider"] == "typesafe":
                offers = audit["offers"].get(key_id, [])
                assert len(offers) == 1, "Missing or repeated dispatch"
                menus.append(offers[0])
        openings = [m for m in menus if "requested_work" in m]
        assert len(openings) == int(previous is None), "Repeated or missing workflow menu"
        if previous is None:
            assert calls and "requested_work" in audit["offers"][next(iter(calls))][0], "Late workflow decision"
            assert any("requested_work" in audit["offers"][a["provider_attempt_id"]][0]
                       for a in attempts[0].get("decision_actions") or []
                       if a["action"] in {"scope_recorded", "opening_validated"}), "Wrong workflow provider"
            assert len(menus) <= 2, "Repeated whole-fact vote"
        for menu in menus:
            if "requested_work" in menu:
                assert set(menu) in ({"requested_work"}, {"requested_work", "source_use"},
                                     {"requested_work", "source_need"}), "Unexpected opening election"
                assert "graph_connect" in menu["requested_work"]
            else:
                assert set(menu) == {"action"}, "Independent field election"
                if previous is None:
                    assert all(k.startswith("fact_") or k in {"unknown", "interpret"} for k in menu["action"])
        if previous is not None:
            for call in calls.values():
                if call.get("connect_choice"):
                    assert menus == [{"action": call["connect_choice"]["offered"]}], "Changed continuation offer"
        # GraphConnect.decide supplies whole facts. The pre-transfer GraphAction
        # records continuation votes on connect_choice, checked in check_turn.
        votes = audit["votes"].get(key, [])
        assert len(votes) == (len(menus) - 1 if previous is None else 0), "Missing effective decision"
        if votes:
            selected = votes[0]["selected"]
            assert selected in menus[-1]["action"]
            assert selected != "unknown", "Executed despite an unresolved fact"
            sequence = list(calls.values())
            index, = [i for i, call in enumerate(sequence)
                      if call["provider"] == "typesafe" and "action" in audit["offers"][call["provider_attempt_id"]][0]]
            assert all(c.get("connect_resolution") == "search" for c in sequence[1:index])
            if selected.startswith("fact_"):
                assert index == len(sequence) - 1, "Reinterpreted settled fact"
            else:
                assert sequence[index + 1:] and sequence[index + 1].get("connect_resolution"), "Missing interpretation"
        if previous is None and (not votes or votes[0]["selected"] == "interpret"):
            final = list(calls.values())[-1].get("connect_resolution")
            assert final in {"connect", "identify", "resolve", "named_role"}, "Missing grounded interpretation"
        expected = None
        if turn["saved"].get("graph_write_receipt"):
            # The original fixture has already checked this edge against its independent gold.
            edge, = [edge for edge in result["after"]["edges"]
                     if edge["id"] == turn["saved"]["graph_write_receipt"]["assertion_id"]]
            fields = ("source_id", "predicate", "target_id")
            expected = [edge[k] for k in fields]
            op, = audit["journal"]
            assert [audit["journal"][op][k] for k in fields] == expected, "Journal does not match readback"
            assert steps and all(e["operation"] == op for e in steps)
        if votes and votes[0]["selected"].startswith("fact_"):
            check_fact_vote(votes[0], steps, objective["pending"], expected)
        check_turn(turn, steps, objective, state["operations"], previous=previous, change=explicit.get(change, change),
                   expected=expected, explicit=change in explicit)
        previous = objective["pending"]
    return len(seen)


def exercise(out, bundle, surface, variant, changes):
    """Same mounted fixture and effect checks. Persist a separate private decision record."""
    import psycopg
    from . import old_mill_access

    with observe_connect() as audit:
        try:
            old_mill_access.exercise(out, bundle, surface, variant)
        finally:
            with psycopg.connect(os.environ[old_mill_access.APP_DSN]) as conn:
                audit["objectives"] = read_objectives(conn)
                audit["journal"] = dict(conn.execute(
                    """SELECT operation_id::text, request_json::jsonb
                       FROM application_state.native_graph_explorer_operations
                       WHERE request_json::jsonb->>'kind' = 'connect'"""
                ))
            if variant in old_mill_access.PRIOR_FACTS:
                state = json.loads((out / "state.json").read_text())
                assert len(state["seeded"]) == len(old_mill_access.PRIOR_FACTS[variant])
                audit["seeded"] = {key: audit["journal"].pop(key) for key in state["seeded"]}
            (out / "decisions.json").write_text(json.dumps(audit))
    result = json.loads((out / "result.json").read_text())
    state = json.loads((out / "state.json").read_text())
    if variant in old_mill_access.PATRON_IDENTITIES or variant in old_mill_access.NAMESAKES - old_mill_access.MIXED:
        check_patron_question(result, audit, namesakes=variant in old_mill_access.NAMESAKES)
    print("Verified Connect dispatches", check_run(result, state, audit, changes))


def check_patron_question(result, audit, *, namesakes):
    """Score the first identity gap before crediting any subsequent correction."""
    first = result["turns"][0]["saved"]
    pending = audit["objectives"][first["turn_id"]]["pending"]
    ids = {n["name"]: n["id"] for n in result["before"]["nodes"]}
    assert pending and pending["origin_turn"] == first["turn_id"]
    assert pending["missing"] == "source" and pending["fixed"]["object_id"] == ids["Weaver"]
    assert pending["predicate"] == "patron_of"
    names = ("Mira Vale", "Mira Quill") if namesakes else ("Mira", "Myra")
    assert len(pending["alternatives"]) == len(names)
    assert {p["object_id"] for p in pending["alternatives"]} == {ids[n] for n in names}


# These expectations describe only Connect turns. Incidental chat and the fresh
# readback are checked by the existing fixture and never receive this mapping.
CASES = {
    **dict.fromkeys(("command", "dense-patron", "network-incoming", "network-outgoing", "role", "long-role", "reverse", "reports", "passive", "natural", "patron",
                     "guard", "ownership", "context", "loaded-retry", "frozen-ack", "frozen-retry",
                     "ambiguous", "shepherd"), ("open",)),
    **dict.fromkeys(("resolve", "resolve-other", "resolve-natural", "contrast", "contrast-short",
                     "contrast-reverse", "repeat-fixed", "caretaker", "patron-spelling", "patron-contrast",
                     "patron-namesakes", "patron-setting", "patron-heading", "patron-mixed",
                     "patron-mixed-first", "shepherd-text"), ("open", "select")),
    **dict.fromkeys(("patron-correct", "patron-possessive", "correct-role", "correct-inverse", "correct-collision"), ("open", "role")),
    **dict.fromkeys(("patron-reverse", "redirect"), ("open", "reverse")),
    **dict.fromkeys(("patron-unresolved", "undecided"), ("open", "unresolved")),
    **dict.fromkeys(("shepherd-ferry", "shepherd-flock", "shepherd-cross"), ("open", "click")),
    **dict.fromkeys(("shepherd-hint", "shepherd-exact"), ("open", "dismiss", "hint", "hint", "click")),
    "patron-repeat": ("open", "repeat"),
    "cancel": ("open", "cancel"),
    "shepherd-cancel": ("open", "stop"),
}
