"""Isolated gate wiring checks. Never read the evaluation corpus."""

import json
import pytest

from evals.character_interpretation import admission as app


@pytest.fixture
def checkout(tmp_path, monkeypatch):
    gate = app.policy()
    monkeypatch.setattr(gate, "ROOT", tmp_path)
    monkeypatch.setattr(app, "policy", lambda: gate)
    for name in [*app.PRIVATE, "reference/baseline.json"]:
        path = tmp_path / name
        path.parent.mkdir(exist_ok=True)
        path.write_text("{}")
    pins = app.frozen(gate, tmp_path)
    sha = gate.digest(tmp_path / "reference/baseline.json")
    record = dict(
        baseline=app.CONTROL,
        evidence_sha256=sha,
        freeze=pins,
        capabilities={"interpreter": app.CONTROL},
        known=[],
        construction={"interpreter": {app.CONTROL: ["fields", "sections"]}},
    )
    (tmp_path / "catalog.json").write_text(json.dumps({app.FAMILY: record}))
    plan = dict(
        baseline=app.CONTROL,
        evidence_sha256=sha,
        freeze=pins,
        mode="reproduction",
        question="boundary",
        prior_work="synthetic",
        decision="verify",
        success="all checks",
        inherit=["interpreter"],
        changes={},
        repeat_reason="isolated unit test",
    )
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(plan))
    return tmp_path, path


@pytest.mark.parametrize(
    "name",
    [
        "inputs/0.pdf",
        "inputs/1.json",
        "reference/gold.json",
        "review-a/reading.json",
        "reference/baseline.json",
    ],
)
def test_check_is_quiet_and_detects_drift(checkout, monkeypatch, name):
    root, plan = checkout
    monkeypatch.setattr(
        app.Reader, "probe", lambda self: pytest.fail("check-only constructed worker")
    )
    app.run(root, plan, check=True)
    assert not (root / "receipts").exists()
    (root / name).write_text("drift")
    with pytest.raises(ValueError, match="Frozen benchmark|evidence digest"):
        app.run(root, plan, check=False)
    assert not (root / "runs").exists()


def test_missing_construction_blocks_inputs(checkout, monkeypatch):
    root, plan = checkout
    monkeypatch.setattr(app.Reader, "probe", lambda self: {"fields": 1})
    with pytest.raises(ValueError, match="sections"):
        app.run(root, plan, check=False)
    assert not (root / "runs").exists()
    assert (
        json.loads(next(root.glob("receipts/*/*.json")).read_text())["status"]
        == "blocked"
    )


def test_real_bridge_on_disjoint_probe(checkout, monkeypatch):
    root, plan = checkout
    from types import SimpleNamespace

    def fake(folder, index):
        return SimpleNamespace(
            spans=[
                SimpleNamespace(
                    page=1,
                    locator=app.Widget(field="Actions", occurrence=0),
                    text="Synthetic",
                )
            ]
        )

    monkeypatch.setattr(app, "evidence", fake)
    app.run(root, plan, check=False)
    receipt = next(root.glob("receipts/*/*.json"))
    data = json.loads(receipt.read_text())
    assert data["status"] == "completed"
    assert data["measurements"] == {"fields": 1, "sections": 1}
    outputs = list(root.glob("runs/*/*.json"))
    assert len(outputs) == 6
    for file in outputs:
        assert json.loads(file.read_text())["proposal"]["sections"] == [
            {"title": "Actions", "text": "Synthetic"}
        ]
