import copy
import hashlib
import json

import pytest

from evals.think_with_me import optional_read as check


def vote(probability=0.75, work="discuss"):
    return dict(
        requested_work=dict(selected=work),
        source_scope=dict(
            kind="choice",
            selected="include",
            probabilities=dict(include=probability, exclude=1 - probability),
        ),
    )


def test_first_offer():
    assert check.offered(vote())
    assert not check.offered(vote(0.5))
    assert not check.offered(vote(work="read_source"))
    with pytest.raises(ValueError):
        check.offered(vote(1.01))


def evidence():
    wire = dict(name="read_source", call_id="call_a", arguments='{"detail":"Névé?"}')
    first = dict(provider_attempt_id="writer", **wire)
    digest = hashlib.sha256(
        json.dumps(wire, ensure_ascii=False, separators=(",", ":")).encode()
    ).hexdigest()
    events = [
        dict(
            kind="provider_outcome",
            outcome="response_received",
            provider_attempt_id="writer",
            response_sha256=digest,
        ),
        dict(kind="native_play_source_started_v1", first_read=copy.deepcopy(first)),
    ]
    return (
        dict(offered=True, first_read=first),
        dict(events=events),
        dict(optional_research=True),
    )


@pytest.mark.parametrize("key", ["call_id", "provider_attempt_id", "name", "arguments"])
def test_wrong_source(key):
    proof, execution, selected = evidence()
    check.ledger(proof, execution, selected)
    execution["events"][1]["first_read"][key] = "other"
    with pytest.raises(ValueError):
        check.ledger(proof, execution, selected)


def test_receipt_and_exclusion():
    proof, execution, selected = evidence()
    with pytest.raises(ValueError):
        check.ledger(proof, execution, {})
    execution["events"][0]["response_sha256"] = "0" * 64
    with pytest.raises(ValueError):
        check.ledger(proof, execution, selected)


def test_first_review():
    proof, _, _ = evidence()
    call = proof["first_read"].copy()
    del call["provider_attempt_id"]
    state = dict(
        question="What?",
        dialogue_reference=[],
        remaining=[],
        saved_pages=[],
        completed_sessions={"records": []},
    )
    user, tool, output = check.history(call, json.dumps(state))
    assert json.loads(user["content"]) == dict(question="What?", dialogue_reference=[])
    assert tool == dict(type="function_call", **call)
    assert output["call_id"] == tool["call_id"]
    assert set(json.loads(output["output"])) == {
        "remaining",
        "saved_pages",
        "completed_sessions",
    }
    del state["remaining"]
    with pytest.raises(ValueError):
        check.history(call, json.dumps(state))


def test_mass_and_sparse_vote():
    raw = vote()
    raw["source_scope"]["probabilities"] = dict(include=0.6, exclude=0.3999)
    assert not check.offered(raw)
    raw["source_scope"]["probabilities"] = dict(include=1)
    assert check.offered(raw)


@pytest.mark.parametrize("end", [[], [{"event": "failed", "result": "failed"}]])
def test_vote_before_interruption(end):
    record = dict(events=[{"event": "world"}, *end], openings=[{"provider": "id"}])
    obs = [
        dict(
            kind="context_snapshot",
            stage="after",
            materials=[
                dict(
                    item_id="unvalidated-native-retrieval-result:id",
                    text=json.dumps(dict(answers=vote())),
                )
            ],
        )
    ]
    proof = check.verify(
        record, obs, dict(questions={"source_scope": {}}, state={}), [], True
    )
    assert proof["scope"] == vote()["source_scope"]
    assert proof["offered"] is None
