"""No model requests. Exercise pinned plans, replay refusal and schema checks."""

import json
from contextlib import nullcontext
from types import SimpleNamespace
import pytest
from evals import twm_integrated as runner


def test_entry_only(monkeypatch):
    monkeypatch.setattr(
        runner, "inspect", lambda g, arm: ({"apps": arm, "src": "same"}, {})
    )
    gate = SimpleNamespace(digest=lambda path: "evidence")
    base, trial = [runner.plan_for(gate, k) for k in runner.ARMS]
    assert base["mode"] == "reproduction" and not base["changes"]
    assert trial["mode"] == "comparison" and set(trial["changes"]) == {"apps"}
    assert trial["inherit"] == ["src"]


@pytest.mark.parametrize("changed", ["app", "core", None])
def test_schema(monkeypatch, changed):
    monkeypatch.setattr(runner.fixture, "_database", lambda name, key: name)

    def connection(name):
        version = "stale" if name == changed else runner.SCHEMAS[name]
        return nullcontext(
            SimpleNamespace(
                execute=lambda sql: SimpleNamespace(
                    fetchall=lambda: [{"version_num": version}]
                )
            )
        )

    monkeypatch.setattr(runner, "readonly", connection)
    with pytest.raises(ValueError, match="schema") if changed else nullcontext():
        runner.check_schemas(dict(app="app", core="core"))


def test_prior_or_altered_plan_cannot_construct(tmp_path, monkeypatch):
    gate = SimpleNamespace(
        ROOT=tmp_path,
        load=lambda path: json.loads(path.read_text()),
        fingerprint=lambda *args: "pair",
    )
    monkeypatch.setattr(runner.a, "policy", lambda: gate)
    monkeypatch.setattr(runner, "inspect", lambda *args: ({}, {}))
    monkeypatch.setattr(runner, "plan_for", lambda *args: {"mode": "comparison"})
    path = tmp_path / "plan.json"
    path.write_text("{}")
    with pytest.raises(ValueError, match="Unreviewed"):
        runner.execute("candidate", path)
    path.write_text('{"mode":"comparison"}')
    history = tmp_path / "receipts" / "pair"
    history.mkdir(parents=True)
    for state in ["verified", "started", "failed", "completed"]:
        (history / "one.json").write_text(json.dumps({"status": state}))
        with pytest.raises(ValueError, match="Prior"):
            runner.execute("candidate", path)


def test_cross_arm_checkout_refused(monkeypatch):
    monkeypatch.setattr(runner.a, "git", lambda *args: runner.ARMS["control"])
    with pytest.raises(ValueError, match="exact clean"):
        runner.inspect(None, "candidate")


def test_construct_verifies_mounted_child(monkeypatch, tmp_path):
    pair = object.__new__(runner.LocalPair)
    pair.spec = {
        "app": {"database": "benchmark_run_seed"},
        "core": {"database": "benchmark_run_core"},
    }

    def mount(self):
        self.current = (None, None, tmp_path)
        (tmp_path / "clone.json").write_text('{"database":"benchmark_run_child"}')
        return {"app_clone": 1}

    monkeypatch.setattr(runner.c3.LocalPair, "construct", mount)
    for key, name in [(runner.APP_DSN, "child"), (runner.CORE_DSN, "core")]:
        monkeypatch.setenv(key, "postgresql://127.0.0.1/benchmark_run_" + name)
    monkeypatch.delenv("PGSERVICE", raising=False)
    monkeypatch.delenv("PGHOSTADDR", raising=False)
    monkeypatch.setattr(runner.fixture, "_endpoint", lambda *args: None)

    def database(dsn):
        name = "app" if dsn.endswith("_child") else "core"
        return nullcontext(
            SimpleNamespace(
                execute=lambda sql: SimpleNamespace(
                    fetchall=lambda: [{"version_num": runner.SCHEMAS[name]}]
                )
            )
        )

    monkeypatch.setattr(runner, "readonly", database)
    assert pair.construct() == {"app_clone": 1, "matched_schemas": 1}


@pytest.mark.parametrize(
    "change", ["parent", "merge", "file", "missing", "dirty", *runner.OVERLAY, None]
)
def test_only_reviewed_capture_on_product(monkeypatch, change):
    def git(*args):
        base = runner.ARMS["candidate"]
        if args[0] == "rev-parse":
            path = args[1].removeprefix("HEAD:")
            return "wrong" if change == path else runner.OVERLAY[path]
        paths = sorted(runner.OVERLAY)
        if change == "missing":
            paths.pop()
        if change == "file":
            paths.append("src/unexpected")
        return {
            "show": base + " " + base
            if change == "merge"
            else ("other" if change == "parent" else base),
            "diff": "\n".join(paths),
            "status": "modified" if change == "dirty" else "",
        }[args[0]]

    monkeypatch.setattr(runner.a, "git", git)

    def reached(gate):
        raise RuntimeError("verified product")

    monkeypatch.setattr(runner.a, "inspect", reached)
    with pytest.raises(
        ValueError if change else RuntimeError,
        match="exact clean" if change else "verified product",
    ):
        runner.inspect(None, "candidate")
