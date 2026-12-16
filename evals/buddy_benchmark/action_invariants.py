"""Offline checks on admitted actions. Only the owner oracle supplies expected values."""


from uuid import UUID, uuid5


def read_objectives(conn):
    return {
        turn: dict(previous=previous, continuation=decision, outcome=outcome, pending=pending)
        for turn, previous, decision, outcome, pending in conn.execute(
            """SELECT g.turn_id::text, g.answer_to::text, g.opening->'continuation', c.outcome, c.pending
               FROM agent.capability_claim g LEFT JOIN agent.objective_transition c USING (turn_id)"""
        )
    }


def dispatches(attempts, *, fields=()):
    """The opening and the transfer can both observe the same provider response."""
    unique = {}
    for attempt in attempts:
        for event in attempt["observations"]:
            if event["kind"] != "provider_call" or event["outcome"] in {"denied", "authorized"}:
                continue
            key = event["provider_attempt_id"]
            assert key and event["outcome"] == "response_received", "Unverified provider dispatch"
            prior = unique.setdefault(key, event)
            for field in ("model", "provider", *fields):
                assert prior.get(field) == event.get(field), "Contradictory provider evidence"
    return unique


def check_sequence(result, objectives, changes, events, protected):
    turns = [t for t in result["turns"] if t["saved"]["turn_id"] in objectives]
    assert len(turns) == len(changes) == len(objectives) and turns, "Unexpected action or approval count"
    assert all(e["turn"] in objectives for e in events)
    assert protected
    assert len({t["saved"]["turn_id"] for t in turns}) == len(objectives)
    return turns


def check_attempts(turn, capability, previous, objective, change):
    turn_id = turn["saved"]["turn_id"]
    attempts = sorted(turn["trace"]["attempts"], key=lambda a: a["attempt"])
    assert attempts and all(a["capture_status"] == "complete" and a["turn_id"] == turn_id for a in attempts)
    for retry in attempts[1:]:
        assert not retry.get("decision_actions") and not any(
            e["kind"] in {"provider_call", "prompt_reference"} for e in retry["observations"]
        ), "Inference during recovery"
    opening = [d for d in attempts[0].get("decision_actions") or []
               if d["action"] in {"scope_recorded", "opening_validated"}]
    if previous is None:
        assert len(opening) == 1 and opening[0]["choice"] == capability, "Expected one opening"
        assert not objective["previous"] and not objective["continuation"]
    else:
        assert not opening and objective["previous"] == previous["question_turn"], "Reopened or stale objective"
        reply = objective["continuation"]
        assert reply["question_turn"] == previous["question_turn"] and reply["turn_id"] == turn_id, "Stale answer"
        assert reply["change"] == change, "Unsupported invalidation"
    return attempts, opening


def check_tools(events, turn_id, reads):
    """The adapter supplies observation keys from the actual requests and revisions."""
    for event in events:
        assert event["turn"] == turn_id and event["tool"] == event["offered"]["name"]
        assert set(event["arguments"]) == set(event["offered"]["choices"])
        for name, choices in event["offered"]["choices"].items():
            value = event["arguments"][name]
            assert value == choices if name == "choices" else value in choices
    seen = set()
    for revision, query in reads:
        key = (revision, " ".join(query.casefold().split()))
        assert key not in seen, "Duplicate retrieval for unchanged gap"
        seen.add(key)


def check_effect(events, operations, expected, receipt, write_tool):
    calls = [e for e in events if e["tool"] == write_tool]
    if expected is None:
        assert not calls and not receipt, "Unexpected write"
        assert not any("fact" in e for e in events), "Prematurely settled a fact"
        return
    assert len(calls) == 1 and receipt, "Missing verified effect or duplicate dispatch"
    assert len(events) >= 2 and "fact" in events[-2], "Missing decision before write"
    op = calls[0]["operation"]
    assert operations.get(op) == "committed", "Missing journal commit"
    for event in events:
        if "fact" in event:
            assert event["fact"] == expected, "Unauthorized intermediate fact"
            assert event is events[-2] or event is events[-1], "Redecided a settled fact"
    assert calls[0].get("fact") == expected and calls[0] is events[-1], "Work after completion"


def check_menus(attempts, calls, observed, seen, previous):
    assert seen.isdisjoint(calls), "Reused dispatch across turns"
    seen.update(calls)
    menus = []
    for key_id, call in calls.items():
        if call["provider"] == "typesafe":
            offers = observed.get(key_id, [])
            assert len(offers) == 1, "Missing or repeated dispatch"
            menus.append(offers[0])
    openings = [m for m in menus if "requested_work" in m]
    assert len(openings) == int(previous is None), "Repeated or missing workflow menu"
    if previous is None:
        assert calls and "requested_work" in observed[next(iter(calls))][0], "Late workflow decision"
        assert any("requested_work" in observed[a["provider_attempt_id"]][0]
                   for a in attempts[0].get("decision_actions") or []
                   if a["action"] in {"scope_recorded", "opening_validated"}), "Wrong workflow provider"
    return menus


def check_result(turn_id, receipt, difference, stored, inverse, owner_reversals, *, capability):
    """Compare the reply to the saved record and independent observed inverse effects."""
    assert receipt and difference and receipt["change"] == difference, "Incorrect difference"
    assert stored and stored["turn_id"] == turn_id, "Missing durable result"
    original = dict(stored["receipt"])
    change = dict(original.pop("change"))
    undo = change.pop("undo", None)
    assert dict(original, change=change) == receipt, "Changed original receipt"
    if inverse is None:
        assert undo is None and not owner_reversals, "Unexpected inverse"
        return
    assert undo and undo["receipt"] and undo["operation_id"], "Unverified inverse"
    assert undo["operation_id"] == str(uuid5(UUID(stored["root"]), f"undo:{capability}")), "Wrong inverse identity"
    assert owner_reversals == [undo["receipt"]], "Missing or duplicate inverse effect"
    assert inverse["replies"] == [dict(turn_id=turn_id, undo=undo)] * 2, "Wrong or unstable inverse"
