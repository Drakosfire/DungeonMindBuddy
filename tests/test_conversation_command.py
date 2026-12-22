import pytest
from evals.conversation_first import command as c, full_report as report
from evals.conversation_first.readers import save


def test_cannot_verify_changed_report(tmp_path, monkeypatch):
    data = dict(intervals=[])
    monkeypatch.setattr(report, "report", lambda root: data)
    monkeypatch.setattr(report, "summary", lambda data: "expected")
    digest = report.seal(tmp_path, data)
    save(
        tmp_path / "timing.json",
        dict(
            start=100,
            end=110,
            report=digest,
            elapsed=c.measurement.breakdown(100, 110, []),
        ),
    )
    assert c.verify(tmp_path)["elapsed"]["under_minute"]
    (tmp_path / "report.md").write_text("changed")
    with pytest.raises(ValueError):
        c.verify(tmp_path)


def test_original_client(tmp_path):
    save(tmp_path / "request.json", dict(turn_id="first"))
    save(tmp_path / "reloaded-world.json", dict(saved=dict(client_turn_id="resend")))
    with pytest.raises(ValueError):
        report.position(tmp_path)


def test_failure_stops_journey(tmp_path):
    class Child:
        calls = 0

        def poll(self):
            self.calls += 1
            return None if self.calls == 1 else 1

    with pytest.raises(RuntimeError, match="Pair stopped"):
        c.collect(tmp_path, {"pair": Child()})
    assert not (tmp_path / "journey.release").exists()
