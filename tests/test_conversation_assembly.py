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


def test_direct_manifest_mismatch():
    with pytest.raises(ValueError, match="report products"):
        paired.products(
            dict(
                control=dict(revision=paired.SLICE_FOUR[0]),
                candidate=extra.PRIOR,
                evidence=paired.FULL_REPORT,
            )
        )


def test_prepare_only(tmp_path, monkeypatch):
    monkeypatch.setenv("DMB_SLICE_FIVE_PYTHON", "/fixture/control-python")
    runs = []
    lab = tmp_path / "lab"

    def prep(*args, **kwargs):
        lab.mkdir()
        return {"control": "base"}

    def build(folder, arm):
        if arm == "supplemental":
            return
        (folder / arm).mkdir()
        (folder / arm / "release.json").write_text("{}")
        (folder / arm / "build.json").write_text(
            '{"browser_capture":{"bundle":"' + arm + '"}}'
        )

    monkeypatch.setattr(assembly, "prepare", prep)
    monkeypatch.setattr(assembly, "build", build)
    monkeypatch.setattr(assembly, "environment", lambda _: {})
    monkeypatch.setattr(
        assembly.subprocess, "run", lambda args, **kw: runs.append(args)
    )
    assert assembly.plans(
        tmp_path,
        lab,
        baseline=extra.PRIOR["revision"],
        candidate=extra.PRODUCT["revision"],
        harness="test",
    ) == {"control": "base"}
    assert len(runs) == 3
    assert [r[4] for r in runs if r[0] == "/fixture/control-python"] == ["control"]
    assert sorted(r[4] for r in runs if "--prepare" in r) == ["candidate", "control"]
    (single,) = [r for r in runs if "--series" in r]
    assert single[3:6] == ["prepare", "--series", "static"]
    assert single[-2:] == ["--bundle", "candidate"]


def test_cache_verifies_all_bytes(tmp_path, monkeypatch):
    import hashlib
    from evals import twm_slice_build as ui
    from evals.buddy_benchmark.artifacts import immutable_save

    gate = SimpleNamespace(digest=lambda p: hashlib.sha256(p.read_bytes()).hexdigest())
    prior = tmp_path / "conversation-full-prior"
    prior.mkdir(mode=0o700)
    old = prior / "lab/control"
    target = tmp_path / "conversation-full-current/lab/control"
    target.mkdir(parents=True)
    source = old / "buddy-conversation-test"
    source.mkdir(parents=True)
    index = source / "index.html"
    index.write_text("original")
    immutable_save(old, "bundle", ui.inventory(source, gate.digest))
    monkeypatch.setenv("DMB_LOCAL_UI_DIGEST", gate.digest(old / "bundle.json"))
    index.write_text("changed")
    assert ui.cached_bundle(target, gate) is None
    index.write_text("original")
    result = ui.cached_bundle(target, gate)
    assert result.parent == target and (result / "index.html").read_text() == "original"
    (source / "unknown").write_text("extra")
    assert ui.cached_bundle(target, gate) is None


def test_report_rejects_other_family(tmp_path, monkeypatch):
    from evals.conversation_first import full_report as r
    from evals.buddy_benchmark.artifacts import immutable_save

    monkeypatch.setattr(r.admission, "policy", lambda: None)
    immutable_save(tmp_path, "pair", dict(evidence=paired.FULL_REPORT))
    immutable_save(
        tmp_path / "control/run",
        "verified",
        dict(frozen=dict(evidence=paired.FULL_REPORT)),
    )
    with pytest.raises(ValueError, match="Wrong paired"):
        r.receipt(tmp_path, "control")


def test_seven_pin_isolation():
    spec = dict(evidence=paired.SEVEN_REPORT)
    for i, arm in enumerate(paired.ARMS):
        spec[arm] = dict(revision=paired.SLICE_SEVEN[i], bundle=paired.SEVEN_UI[i],
                         scheduler=paired.SEVEN_WORKERS[i], registered_reads=True,
                         single_loop=True, max_reviews=2)
        assert paired.options(spec[arm])["native_calls"] is True
    paired.check_release_options(spec)
    assert paired.engine_binding("control", paired.SEVEN_REPORT) == paired.engine_binding("candidate")
    for key in ("revision", "scheduler", "bundle"):
        swapped = dict(spec, candidate=dict(spec["candidate"], **{key:spec["control"][key]}))
        with pytest.raises(ValueError):
            paired.check_release_options(swapped)
    with pytest.raises(ValueError):
        paired.check_release_options(dict(spec, evidence=paired.SIX_REPORT))
