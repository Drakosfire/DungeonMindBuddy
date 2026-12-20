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
