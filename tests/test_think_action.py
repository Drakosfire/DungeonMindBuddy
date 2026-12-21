from copy import deepcopy
from types import SimpleNamespace
import pytest
from evals.twm_action import compare, RESULTS, simulated, retained


@pytest.mark.parametrize("fault", ["screen", "menu", "state", "extra", "result"])
def test_additive_only(fault):
    old = dict(
        screen="graph", request=dict(state={}, questions=[dict(name="requested_work")])
    )
    candidate = deepcopy(old)
    candidate["request"]["questions"].append(
        dict(name="requested_result", options=list(RESULTS))
    )
    compare(old, old, candidate)
    q = candidate["request"]["questions"]
    if fault == "screen":
        candidate["screen"] = "other"
    if fault == "menu":
        q[0]["name"] = "other"
    if fault == "state":
        candidate["request"]["state"]["page"] = "other"
    if fault == "extra":
        q.append({})
    if fault == "result":
        q[1]["options"].reverse()
    with pytest.raises(ValueError):
        compare(old, old, candidate)


@pytest.mark.parametrize("prob", [0.45, 0.5, 1.0])
def test_control(prob):
    vote = simulated(SimpleNamespace(options=RESULTS), "use_action", prob)
    assert sum(vote["probabilities"].values()) == pytest.approx(1.0)
    assert max(vote["probabilities"].values()) == prob


@pytest.mark.parametrize("fault", ["order", "pin", "retry", "vote", "status"])
def test_historical_binding(tmp_path, fault):
    prior = dict(order=[[0, 1]], wires=["pin"])
    choice = dict(wire="pin", raw_vote={})
    data = {
        "selection.json": choice,
        "events.json": ["sending", "response_received"],
        "http.json": {"status": 200},
        "request.json": {
            "questions": {"requested_work": {"criteria": {"discuss": "discussion"}}}
        },
    }
    gate = SimpleNamespace(load=lambda path: data[path.name], digest=lambda p: "pin")
    d = tmp_path / "00-1-1"
    d.mkdir()
    import json

    vote = dict(
        type="choice", choice="discuss", probabilities=dict(discuss=1.0), confidence=1.0
    )
    (d / "response.raw").write_text(
        json.dumps(
            dict(
                model="jev-1.14.0",
                answers=dict(requested_work=vote),
                usage=dict(input_tokens=1, output_tokens=1),
            )
        )
    )
    choice["raw_vote"] = vote
    retained(gate, prior, tmp_path, 0, 0)
    if fault == "order":
        prior["order"][0] = [0, 0]
    if fault == "pin":
        choice["wire"] = "other"
    if fault == "retry":
        data["events.json"].append("sending")
    if fault == "status":
        data["http.json"]["status"] = 500
    if fault == "vote":
        choice["raw_vote"] = {}
    with pytest.raises(ValueError):
        retained(gate, prior, tmp_path, 0, 0)
