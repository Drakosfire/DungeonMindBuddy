"""No provider or browser needed for the campaign overlay checks."""

from types import SimpleNamespace

import pytest

from evals.think_with_me import journey_replay, observed, supplemental_run as run


def test_schedule_and_baseline():
    groups, fixtures = run.worlds.schedule("node")
    assert len(groups) == 25 and sum(map(len, groups.values())) == 59
    assert run.digest([list(groups.items()), fixtures]) == run.ORIGINAL
    assert run.PRIOR["scheduler"] == run.PRODUCT["scheduler"] == observed.SCHEDULER
    gate = SimpleNamespace(digest=lambda p: run.sha256(p.read_bytes()).hexdigest())
    actual = {k: run.PRODUCT[k] for k in ("apps", "src")}
    actual.update(history="cold-continuous-controls-memory-bridge")
    frozen = dict(series="static", schedule=run.ORIGINAL)
    record, plan = run.registration(gate, actual, frozen)
    assert plan["baseline"] == record["baseline"] == "62ff7304e1f3c699e0bc4ea6ac50cb8358ae8f26"
    assert set(plan["changes"]) == {"apps", "src"}
    for key in ("apps", "src"):
        with pytest.raises(ValueError, match="Unexpected campaign product"):
            run.registration(gate, actual | {key: run.PRIOR[key]}, frozen)
    for diff in [dict(series="automation"), dict(schedule="changed")]:
        with pytest.raises(ValueError, match="Unregistered"):
            run.registration(gate, actual, frozen | diff)


@pytest.mark.parametrize("stop", ["replay", "audit", None])
def test_completion_requires_both_proofs(monkeypatch, tmp_path, stop):
    calls = []

    def step(name):
        calls.append(name)
        if name == stop:
            raise ValueError("missing evidence")

    worker = SimpleNamespace(args=SimpleNamespace(output=tmp_path), execute=lambda _: step("execute"))
    stack = SimpleNamespace(close=lambda: step("closed"))
    monkeypatch.setattr(journey_replay, "replay", lambda path: step("replay"))

    def audit(path, count):
        assert path == tmp_path and count == 59
        step("audit")

    monkeypatch.setattr(observed, "audit", audit)
    if stop:
        with pytest.raises(ValueError, match="missing evidence"):
            run.finish(worker, None, stack)
    else:
        run.finish(worker, None, stack)
    assert calls == ["execute", "closed", "replay"] + ([] if stop == "replay" else ["audit"])


def test_installed_profile():
    for host in (SimpleNamespace(), SimpleNamespace(observations=SimpleNamespace(profile="drift"))):
        with pytest.raises(ValueError, match="installed World profile"):
            run.require_profile(host)
    run.require_profile(SimpleNamespace(observations=SimpleNamespace(profile=observed.PROFILE)))


def test_missing_observer_stops_before_next_group(monkeypatch, tmp_path):
    steps = [dict(id="a", message="a"), dict(id="b", message="b")]
    calls = []
    stack = SimpleNamespace(close=lambda: calls.append("close"))
    worker = run.Run(None, SimpleNamespace(output=tmp_path), ({}, {}, {"one": steps, "two": steps}, {}), None)
    worker.first = stack, None, tmp_path, None, None, steps
    worker.open = lambda i: pytest.fail("opened next group")
    monkeypatch.setattr(run, "observe_group", lambda *args: calls.append("observed"))
    monkeypatch.setattr(run.worlds, "verify", lambda *args: calls.append("verified"))
    with pytest.raises(ValueError, match="Missing original Send"):
        worker.run_groups()
    assert calls == ["observed", "verified", "close"]
