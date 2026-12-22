from types import SimpleNamespace

import pytest

from evals.conversation_first import assembly
from evals import twm_slices as paired
from evals.think_with_me import supplemental_run as extra


def test_environment(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "secret")
    monkeypatch.setenv("DUNGEONBUDDY_APPLICATION_STATE_DATABASE_URL", "hosted")
    monkeypatch.setattr(assembly.shutil, "which", lambda _: str(tmp_path))
    e = assembly.environment(tmp_path)
    assert "secret" not in e.values() and "hosted" not in e.values()
    assert e["DMB_AUTH_MODE"] == "local_operator"


@pytest.mark.parametrize("arm", ["control", "candidate", "supplemental"])
def test_offline_only(tmp_path, arm):
    with pytest.raises(ValueError, match="offline"):
        assembly.invoke(tmp_path, arm, "run")


def test_automation_distinct():
    gate = SimpleNamespace(digest=lambda p: p.name)
    actual = dict(
        apps="new", src="new", history="cold-continuous-controls-memory-bridge"
    )
    record, plan = extra.registration(
        gate, actual, dict(series="automation", schedule=extra.ORIGINAL)
    )
    assert extra.FAMILIES["automation"] != extra.FAMILIES["supplemental"]
    assert record["evidence_sha256"] == extra.AUTOMATION.name
    assert "automation" in plan["repeat_reason"]
    pair = {"control": extra.PRIOR, "candidate": extra.PRODUCT}
    freeze = dict(products=pair, evidence=paired.FULL_REPORT)
    assert paired.family(pair, freeze) not in (paired.family(pair), paired.UNREACHED)
    assert "99" in paired.plan(gate, actual, freeze)["success"]


def test_unregistered_product(tmp_path):
    with pytest.raises(ValueError, match="contract"):
        assembly.plans(
            tmp_path, tmp_path / "lab", baseline="1", candidate="2", harness="3"
        )
    assert not (tmp_path / "lab").exists()
