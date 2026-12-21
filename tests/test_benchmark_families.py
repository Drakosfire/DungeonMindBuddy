from collections import Counter

import pytest

from evals.families import inventory as catalog


def test_historical_coverage_and_scope():
    rows = catalog.historical()
    assert Counter(r["index"] for r in rows) == {"cases": 85, "controls": 68}
    assert sum(r["count"] for r in rows if r["index"] == "controls") == 874
    assert len({r["id"] for r in rows}) == 153
    assert all(r["source_revision"] != r["protocol_revision"] for r in rows)
    assert sum(bool(r["subset_of"]) for r in rows) == 3
    assert {r["family"] for r in rows} == catalog.report().keys()
    assert all("ids" not in r for r in rows)
    assert [r["count"] for r in rows if r["series"] == "mpnet"] == [31] * 6
    temporal = [r for r in rows if r["series"] == "temporal"]
    assert len(temporal) == 15 and all(r["state"] == "restricted" for r in temporal)
    assert {r["series"] for r in catalog.report("B09")["entries"]} == {"worker-loss"}


def test_index_drift_fails_before_reporting(tmp_path, monkeypatch):
    monkeypatch.setattr(catalog, "EVALS", tmp_path)
    (tmp_path / "pre-pi-cases.tsv").write_text("missing")
    with pytest.raises(ValueError, match="drift"):
        catalog.report()


@pytest.mark.parametrize("extra", ["B01|voice|adapt|style", "B06|graph|adapt|new"])
def test_new_or_duplicate_ownership_fails(tmp_path, monkeypatch, extra):
    routes = (catalog.ROOT / "routes.psv").read_text()
    (tmp_path / "routes.psv").write_text(routes + extra + "\n")
    monkeypatch.setattr(catalog, "ROOT", tmp_path)
    with pytest.raises(ValueError, match="owners|Unmapped"):
        catalog.historical()


def test_registration_identity_and_provenance():
    from evals.families import registrations as reg

    rows = reg.registrations()
    assert len(rows) == len({(r["name"], r["digest"]) for r in rows}) == 50
    assert set().union(*(r["refs"] for r in rows)) == set(reg.REFS)
    assert all(len(r["digest"]) == 64 for r in rows)
    assert {r["family"] for r in rows if r["name"] == "buddy-connect"} == {"B07"}
    records = reg.collect(
        lambda ref: {"other": {}, "buddy-demo": {"n": int(ref == reg.REFS[0])}}
    )
    assert sorted(map(len, records.values())) == [1, 4]
    assert {k for k, _ in records} == {"buddy-demo"}


def test_complete_family_scorecards():
    from evals.families.scorecard import cards

    reports = cards()
    assert len(reports) == 9
    assert sum(len(card["history"]) for card in reports.values()) == 153
    assert sum(len(card["registrations"]) for card in reports.values()) == 50
    suites = {row["id"]: row for card in reports.values() for row in card["suites"]}
    assert len(suites) == 42
    assert {key for key, row in suites.items() if "metrics" in row} == {
        "partner",
        "paired",
        "bridge",
        "recall",
        "attribution",
        "adventure-demo",
    }
    assert suites["paired"]["metrics"]["slice3_creative_unknown"] == dict(
        count=1, out_of=10
    )
    assert suites["recall"]["metrics"]["strict_reuse"] == dict(count=0, out_of=10)
    assert suites["partner"]["metrics"]["intact_pairs"] == dict(count=3, out_of=8)


def test_drift_and_missing_evidence(monkeypatch):
    from copy import deepcopy
    from evals.families import scorecard as sc

    for key, metric, bad in (
        ("recall", "passed", (30, 53)),
        ("bridge", "passed", (4, 3)),
        ("partner", "edit", (6, 28)),
    ):
        measures = deepcopy(sc.MEASURES)
        measures[key][1][metric] = bad
        with pytest.raises(ValueError):
            sc.validate(measures)
    monkeypatch.setitem(sc.PINS, sc.PAIRED, "bad")
    with pytest.raises(ValueError, match="changed evidence"):
        sc.cards()


def test_meat_mind_user_messages_only():
    from hashlib import sha256
    import json
    import re

    source = (catalog.EVALS / "meat-mind-brainstorm-gold.md").read_text()
    prompts = re.findall(r"^## [1-6] · [^\n]+\n\n((?:> [^\n]+\n)+)", source, re.M)
    assert len(prompts) == 6
    data = (catalog.EVALS / "families/meat-mind-v1.jsonl").read_bytes()
    assert (
        sha256(data).hexdigest()
        == "53bcb56b83bf1c06afcbbb5f3561472c1727f61faf2bbc1059da9b7795aab0ab"
    )
    assert [json.loads(line) for line in data.splitlines()] == [
        dict(role="user", content="\n".join(line[2:] for line in block.splitlines()))
        for block in prompts
    ]
