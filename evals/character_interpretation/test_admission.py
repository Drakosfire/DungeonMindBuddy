"""Isolated gate wiring checks. Never read the evaluation corpus."""

import json
import pytest

from evals.character_interpretation import admission as app


@pytest.fixture
def checkout(tmp_path, monkeypatch):
    gate = app.policy()
    monkeypatch.setattr(gate, "ROOT", tmp_path)
    monkeypatch.setattr(app, "policy", lambda: gate)
    for name in app.PRIVATE:
        path = tmp_path / name
        path.parent.mkdir(exist_ok=True)
        path.write_text("{}")
    from tests.test_character_evidence import sheet, widget, NameObject

    pdf, _ = sheet([widget("Actions", "Synthetic", FT=NameObject("/Tx"))])
    visual, _ = sheet([])
    for i in range(6):
        (tmp_path / f"inputs/{i}.pdf").write_bytes(visual if i % 2 else pdf)
        (tmp_path / f"inputs/{i}.json").write_text(
            json.dumps(
                [
                    dict(
                        page=1,
                        key="Actions",
                        text="Visual" if i % 2 else "Synthetic",
                        rectangle=[0.0, 0.0, 1.0, 1.0],
                    )
                ]
            )
        )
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
    app.run(root, plan, check=False)
    receipt = next(root.glob("receipts/*/*.json"))
    data = json.loads(receipt.read_text())
    assert data["status"] == "completed"
    assert data["measurements"] == {"fields": 1, "sections": 1}
    outputs = list(root.glob("runs/*/*.json"))
    assert len(outputs) == 6
    for file in outputs:
        sections = json.loads(file.read_text())["proposal"]["sections"]
        assert sections == (
            [] if int(file.stem) % 2 else [{"title": "Actions", "text": "Synthetic"}]
        )


def test_bad_transcription(checkout):
    root, _ = checkout
    (root / "inputs/0.json").write_text((root / "inputs/1.json").read_text())
    with pytest.raises(ValueError, match="Transcription mismatch"):
        app.evidence(root, 0)


def test_midrun_reference_drift(checkout, monkeypatch):
    root, plan = checkout

    def mutate(self):
        (root / "reference/baseline.json").write_text("drift")
        return {"fields": 1, "sections": 1}

    monkeypatch.setattr(app.Reader, "probe", mutate)
    with pytest.raises(ValueError, match="changed after admission"):
        app.run(root, plan, check=False)
    assert (
        json.loads(next(root.glob("receipts/*/*.json")).read_text())["status"]
        == "failed"
    )


def test_structure_requires_comparison_and_measured_worker(checkout):
    root, plan = checkout
    gate = app.policy()
    catalog = gate.load(root / "catalog.json")
    arm = app.Structure.name
    catalog[app.FAMILY]["construction"]["interpreter"][arm] = [
        "memberships",
        "usage",
        "cited",
    ]
    (root / "catalog.json").write_text(json.dumps(catalog))
    with pytest.raises(ValueError, match="Inheritance"):
        app.run(root, plan, arm=arm, check=False)
    comparison = dict(
        gate.load(plan),
        mode="comparison",
        inherit=[],
        changes=dict(interpreter=dict(to=arm, why="test alternative")),
    )
    plan.write_text(json.dumps(comparison))
    with pytest.raises(ValueError, match="Inheritance"):
        app.run(root, plan, arm=app.CONTROL, check=False)
    app.run(root, plan, arm=arm, check=True)
    assert not (root / "receipts").exists()
    app.run(root, plan, arm=arm, check=False)
    receipt = gate.load(next(root.glob("receipts/*/*.json")))
    assert receipt["status"] == "completed"
    assert receipt["actual"] == {"interpreter": arm}
    assert receipt["measurements"] == dict(memberships=1, usage=1, cited=1)
    from src.contracts.character_interpretation import CharacterReading

    for i in range(6):
        raw = gate.load(next(root.glob(f"runs/*/{i}.json")))["proposal"]
        record = CharacterReading.model_validate_json(json.dumps(raw))
        assert record.interpretation.interpreter.version == arm
        assert record.evidence.spans[0].text == ("Visual" if i % 2 else "Synthetic")


def test_probe_measures_serialized_output(monkeypatch):
    original = app.Structure.__call__

    def corrupted(self, record):
        proposal = original(self, record)
        proposal["interpretation"]["entries"][1]["refs"] = [["probe", 0, 1]]
        return proposal

    monkeypatch.setattr(app.Structure, "__call__", corrupted)
    with pytest.raises(ValueError, match="Membership citation"):
        app.Structure().probe()


@pytest.mark.parametrize("key", ["link", "version", "digest", "text"])
def test_probe_rejects_wrong_citations_and_provenance(monkeypatch, key):
    original = app.Structure.__call__

    def corrupt(self, record):
        value = original(self, record)
        reading = value["interpretation"]
        if key == "link":
            reading["links"][0]["refs"] = [["probe", 0, 1]]
        elif key == "version":
            reading["interpreter"]["version"] = "other"
        elif key == "digest":
            reading["inputDigest"] = "0" * 64
        else:
            value["evidence"]["spans"][0]["text"] += "!"
        return value

    monkeypatch.setattr(app.Structure, "__call__", corrupt)
    with pytest.raises(ValueError, match="Worker identity|Membership citation"):
        app.Structure().probe()
