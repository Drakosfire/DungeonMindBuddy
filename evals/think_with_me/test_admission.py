"""Exercise the real gate with synthetic construction in private temporary storage."""

import json
from types import SimpleNamespace

import pytest

from evals.think_with_me import admission as app


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    gate = app.policy()
    record = gate.load(gate.ROOT / "catalog.json")[app.FAMILY]
    (tmp_path / "catalog.json").write_text(json.dumps({app.FAMILY: record}))
    monkeypatch.setattr(gate, "ROOT", tmp_path)
    monkeypatch.setattr(app, "policy", lambda: gate)
    plan = tmp_path / "plan.json"
    plan.write_text(json.dumps(app.initial_plan(gate)))
    measurements = dict.fromkeys(gate.requirements(record, record["capabilities"]), 1)
    del measurements["ordered_schedule"]
    worker = SimpleNamespace(
        construct=lambda: measurements,
        run=lambda *_: pytest.fail("unexpected dispatch"),
    )
    return gate, plan, worker, measurements


def test_verified_schedule(isolated):
    gate, plan, worker, _ = isolated
    app.check(plan)
    assert not (gate.ROOT / "receipts").exists()

    def run(receipt, turns):
        assert gate.load(receipt)["status"] == "verified"
        assert [len(group) for group in turns] == [1] * 10 + [10]
        assert [case for group in turns for case, _ in group] == [
            f"{key}{n:02}" for key in "BA" for n in range(1, 11)
        ]
        return receipt

    worker.run = run
    receipt = app.execute(plan, worker)
    assert gate.load(receipt)["status"] == "completed"


def test_inactive_worker_stops_before_dispatch(isolated):
    gate, plan, worker, metrics = isolated
    metrics["both_passages_reopened"] = 0
    with pytest.raises(ValueError, match="both_passages_reopened"):
        app.execute(plan, worker)
    assert gate.load(next(gate.ROOT.glob("receipts/*/*.json")))["status"] == "blocked"


def test_plan_replaced_during_construction(isolated):
    gate, plan, worker, metrics = isolated

    def changed():
        plan.write_text(plan.read_text() + " ")
        return metrics

    worker.construct = changed
    with pytest.raises(ValueError, match="inputs changed"):
        app.execute(plan, worker)
    assert gate.load(next(gate.ROOT.glob("receipts/*/*.json")))["status"] == "blocked"


def test_drift_rejected_before_construction(isolated):
    gate, plan, worker, _ = isolated
    data = gate.load(plan)
    data["freeze"]["roles"]["writer"]["model"] = "other"
    plan.write_text(json.dumps(data))
    worker.construct = lambda: pytest.fail("constructed before validation")
    with pytest.raises(ValueError, match="Frozen"):
        app.execute(plan, worker)
    assert not (gate.ROOT / "receipts").exists()


def test_capture_failure_keeps_receipt(isolated):
    gate, plan, worker, _ = isolated

    def broken(*args):
        raise RuntimeError("interrupted")

    worker.run = broken
    with pytest.raises(RuntimeError, match="interrupted"):
        app.execute(plan, worker)
    assert gate.load(next(gate.ROOT.glob("receipts/*/*.json")))["status"] == "failed"


def test_initial_reason_cannot_justify_another_run(isolated):
    gate, plan, worker, _ = isolated
    worker.run = lambda receipt, turns: receipt
    first = app.execute(plan, worker)
    with pytest.raises(ValueError, match="new repeat_reason"):
        app.check(plan)
    with pytest.raises(ValueError, match="new repeat_reason"):
        app.execute(plan, worker)
    updated = gate.load(plan)
    updated["repeat_reason"] = (
        "Verify the reported intermittent timeout under the same inputs."
    )
    plan.write_text(json.dumps(updated))
    second = app.execute(plan, worker)
    assert second != first
    assert gate.load(first)["status"] == gate.load(second)["status"] == "completed"
