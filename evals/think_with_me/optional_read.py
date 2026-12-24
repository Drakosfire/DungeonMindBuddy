"""Independent verification for the registered optional first lookup."""

import json
from hashlib import sha256

SCHEDULER = "ad4d1d0975585296bce67c276c60966ad1eb58c0650c6154e192418510a94db5"


def require(ok):
    if not ok:
        raise ValueError("Unbound optional research")


def offered(answers):
    scope = answers["source_scope"]
    probabilities = scope["probabilities"]
    choice = scope["selected"]
    require(
        scope["kind"] == "choice"
        and set(probabilities) <= {"include", "exclude"}
        and choice in probabilities
        and all(type(v) in (float, int) and 0 <= v <= 1 for v in probabilities.values())
        and probabilities[choice] == max(probabilities.values())
    )
    return (
        answers["requested_work"]["selected"] == "discuss"
        and choice == "include"
        and abs(sum(probabilities.values()) - 1) <= 0.00001
        and probabilities.get("include", 0) > 0.5
        and probabilities.get("exclude", 0) < 0.5
    )


def action_rows(rows):
    return rows[1:] if rows and rows[0]["event"] == "domain" else rows


def first_call(rows):
    rows = action_rows(rows)
    if len(rows) > 3 and rows[2]["event"] == "write" and rows[3]["event"] == "read":
        return json.loads(rows[3]["wire"])["result"]
    return None


def verify(record, observations, opening, writers, interrupted):
    from application_state.agent_conversation.first_read import FirstRead, tools

    rows = action_rows(record["events"])
    initial = record["openings"][0]["provider"]
    votes = [
        json.loads(m["text"])["answers"]
        for event in observations
        if event["kind"] == "context_snapshot" and event.get("stage") == "after"
        for m in event["materials"]
        if m["item_id"] == "unvalidated-native-retrieval-result:" + initial
    ]
    menu = opening["questions"]
    enabled = "revision_reply" not in menu and not opening["state"].get(
        "attached_references"
    )
    require(("source_scope" in menu) == enabled)
    if interrupted and (len(rows) < 2 or rows[1]["event"] in ("failed", "cancelled")):
        require(not writers and len(rows) <= 2 and len(votes) <= 1)
        return dict(
            scope=votes[0].get("source_scope") if votes else None,
            offered=None,
            first_read=None,
        )
    (vote,) = votes
    require(("source_scope" in vote) == enabled)
    if enabled:
        require(set(menu["source_scope"]["criteria"]) == {"include", "exclude"})
    offer = enabled and offered(vote)
    require(rows[1]["result"].get("research", False) is offer)
    call = first_call(rows)
    for i, body in enumerate(writers):
        require(body["tools"] == (tools() if offer and i == 0 else []))
    require(len(writers) <= 1 + int(call is not None))
    proof = dict(scope=vote.get("source_scope"), offered=offer, first_read=None)
    if call is not None:
        require(offer and writers and len(record.get("reviews", [])) <= 1)
        provider = record["writers"][0]["provider"]
        read = FirstRead(provider_attempt_id=provider, **call)
        proof["first_read"] = dict(provider_attempt_id=provider, **call)
        if record.get("ballots"):
            require(
                json.loads(rows[4]["result"]["observation"])["missing_detail"]
                == read.detail
            )
        else:
            require(interrupted)
    return proof


def ledger(proof, execution, selected):
    require(selected.get("optional_research", False) is proof["offered"])
    events = execution["events"]
    starts = [i for i, e in enumerate(events) if e.get("first_read")]
    call = proof["first_read"]
    if call is None:
        require(not starts)
        return
    (index,) = starts
    require(
        index > 0
        and events[index]["kind"] == "native_play_source_started_v1"
        and events[index]["first_read"] == call
    )
    prior = events[index - 1]
    wire = {k: call[k] for k in ("name", "call_id", "arguments")}
    digest = sha256(
        json.dumps(wire, ensure_ascii=False, separators=(",", ":")).encode()
    ).hexdigest()
    require(
        prior["kind"] == "provider_outcome"
        and prior["outcome"] == "response_received"
        and prior["provider_attempt_id"] == call["provider_attempt_id"]
        and prior["response_sha256"] == digest
    )


def history(call, frame):
    def compact(value):
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"))

    state = json.loads(frame)
    objective = {key: state.pop(key) for key in ("question", "dialogue_reference")}
    require(set(state) == {"remaining", "saved_pages", "completed_sessions"})
    return [
        dict(role="user", content=compact(objective)),
        dict(type="function_call", **call),
        dict(
            type="function_call_output", call_id=call["call_id"], output=compact(state)
        ),
    ]
