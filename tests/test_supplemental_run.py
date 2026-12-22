from copy import deepcopy
from hashlib import sha256
import json
from types import SimpleNamespace

import pytest

from evals.think_with_me import supplemental_run as run
from evals.think_with_me.citations import _excerpts


@pytest.mark.parametrize(
    "key", ["host", "port", "system_identifier", "oid", "database"]
)
def test_disjoint_on_one_cluster(key):
    a = dict(host="127.0.0.1", port=5678, system_identifier="t", oid="4", database="a")
    b = dict(a, oid="5", database="b")
    run.distinct(a, b)
    b[key] = a[key] if key in ("oid", "database") else "foreign"
    with pytest.raises(ValueError):
        run.distinct(a, b)


def test_replay_refusal(tmp_path):
    gate = SimpleNamespace(load=lambda p: json.loads(p.read_text()))
    for state in ("blocked", "verified", "started", "failed", "completed", "unknown"):
        (tmp_path / "a.json").write_text(json.dumps(dict(status=state)))
        if state == "blocked":
            run.unused(tmp_path, gate)
        else:
            with pytest.raises(ValueError):
                run.unused(tmp_path, gate)


def test_order_and_tree(tmp_path):
    steps = {"first": ["a"], "next": ["b"]}
    assert run.digest(list(steps.items())) != run.digest(list(reversed(steps.items())))
    with pytest.raises(ValueError):
        run.inventory(tmp_path)
    p = tmp_path / "index.html"
    p.write_text("ui")
    old = run.inventory(tmp_path)
    p.write_text("changed")
    assert old != run.inventory(tmp_path)


def test_own_source_text_must_match_both_pins():
    sha = sha256(b"Travel.").hexdigest()
    page = dict(
        title="Travel",
        document_id="d",
        world_id="w",
        registry_revision=1,
        content_sha256=sha,
    )
    pin = dict(document_id="d", revision=1, sha256=sha)
    record = dict(world="w", sources={"Travel": pin}, source_text={"Travel": "Travel."})
    claim = dict(
        page=page, passages=[dict(start_byte=0, end_byte=7, content_sha256=sha)]
    )
    assert _excerpts(record, claim) == ["Travel."]
    for key in ("source_text", "sources"):
        bad = deepcopy(record)
        bad[key]["Travel"] = "Other" if key == "source_text" else dict(pin, revision=2)
        with pytest.raises(ValueError):
            _excerpts(bad, claim)


def test_verified_receipt_required():
    gate = SimpleNamespace(load=lambda _: dict(status="started"))
    r = run.Run(gate, None, ({}, {}, {}, {}), None)
    with pytest.raises(ValueError):
        r.execute(None)


@pytest.mark.parametrize(
    "field,value",
    [
        ("members", ["page", "extra"]),
        ("unavailable_source_count", 1),
        ("published_recaps", ["recap"]),
        ("published_recaps_incomplete", True),
    ],
)
def test_no_extra_context(field, value):
    capture = SimpleNamespace(
        members=["page"],
        unavailable_source_count=0,
        published_recaps=[],
        published_recaps_incomplete=False,
    )
    assert run.only_source(capture) == "page"
    setattr(capture, field, value)
    with pytest.raises(ValueError):
        run.only_source(capture)


def test_preserve_observed_ledger_on_late_error(monkeypatch, tmp_path):
    def stop(*args):
        raise ValueError("late interruption")

    monkeypatch.setattr(run.turns, "record_group", stop)
    seen = []

    def keep(folder, record, group):
        seen.extend(group)
        if group[0][0] == "b":
            raise RuntimeError

    monkeypatch.setattr(run, "ledger", keep)
    group = [("a", "one"), ("b", "two"), ("c", "three")]
    for name in ("a", "b"):
        (tmp_path / name).mkdir()
        (tmp_path / name / "history-after.json").touch()
    with pytest.raises(ValueError, match="late interruption") as err:
        run.observe_group(None, group, tmp_path, {}, [])
    assert seen == group[:2]
    assert "Ledger unavailable for b" in err.value.__notes__[0]


def test_final_scheduler_error_prevents_gate_completion():
    def mismatch():
        raise ValueError("final scheduler mismatch")

    with run.ExitStack() as stack:
        stack.callback(mismatch)
        with pytest.raises(ValueError, match="final scheduler mismatch"):
            run.finish(SimpleNamespace(execute=lambda path: None), None, stack)


def test_separate_proof_and_frozen_supplement():
    import shutil

    groups, fixtures = run.worlds.schedule(shutil.which("node"))
    assert run.digest([list(groups.items()), fixtures]) == run.ORIGINAL
    assert sum(map(len, groups.values())) == 59
    demos, _ = run.worlds.demonstration()
    assert not groups.keys() & demos.keys()
    supported, absent, creative = [row for (row,) in demos.values()]
    assert supported["message"] == absent["message"] != creative["message"]
    assert all(row["page"] == "Adventure Prep" for row in (supported, absent, creative))
    assert "Lysandro" in run.worlds.DEMO[supported["variant"]][1]
    assert "Lysandro" not in run.worlds.DEMO[absent["variant"]][1]


def test_single_loop_supplement_has_one_schedule_and_a_frozen_prior():
    gate = SimpleNamespace(digest=lambda p: sha256(p.read_bytes()).hexdigest())
    values = dict(
        apps=run.PRODUCT["apps"],
        src=run.PRODUCT["src"],
        controller="jev",
        writer="luna",
        retrieval="local",
        surface="ordinary-world-navigation",
        history="cold-continuous-controls-memory-bridge",
    )
    frozen = dict(series="static", schedule=run.ORIGINAL)
    record, plan = run.registration(gate, values, frozen)
    assert record["baseline"] == "9b47f646517c4a0d7d51e23a19e0df1e04693ff2"
    assert record["capabilities"] == dict(
        values, apps=run.PRIOR["apps"], src=run.PRIOR["src"]
    )
    assert set(plan["changes"]) == {"apps", "src"}
    for k, v in values.items():
        assert v in record["construction"][k]
        assert (k in plan["inherit"]) == (v == record["capabilities"][k])
    assert plan["mode"] == "ablation"
    assert run.OPTIONS == dict(
        native_calls=True,
        expected_scheduler=run.PRODUCT["scheduler"],
        projection=True,
        registered_reads=True,
        single_loop=True,
        max_reviews=2,
    )
    assert list(run.FAMILIES) == ["static", "supplemental", "automation"]
    for change in [dict(series="proof"), dict(schedule="0" * 64)]:
        with pytest.raises(ValueError):
            run.registration(gate, values, dict(frozen, **change))


def test_native_review_reporting():
    from evals.think_with_me.journey_replay import review_moves

    read = dict(name="read_source", call_id="call_first", arguments='{"detail":"Where?"}')
    finish = dict(move="finish", detail="")
    raw = [dict(response=json.dumps(r)) for r in (read, finish)]
    assert review_moves(dict(native_calls=True, reviews=raw)) == ["read_source", "finish"]
    legacy = dict(reviews=[dict(response=json.dumps(dict(move="read_source", detail="Where?")))])
    assert review_moves(legacy) == ["read_source"]
    with pytest.raises(ValueError, match="unbound native read"):
        review_moves(dict(legacy, native_calls=True))
