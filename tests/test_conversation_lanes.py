from contextlib import contextmanager
import pytest
from evals.conversation_first import lanes as lane


def test_only_model_settings(tmp_path):
    path = tmp_path / "config"
    path.write_text("DATABASE_URL=unsafe\nOPENAI_API_KEY=a\n")
    with pytest.raises(ValueError):
        lane.settings(path)
    with path.open("a") as f:
        f.write("TYPESAFE_JEV_API_KEY=b\n")
    assert lane.settings(path) == dict(OPENAI_API_KEY="a", TYPESAFE_JEV_API_KEY="b")


@pytest.mark.parametrize("paired", [False, True])
def test_once(monkeypatch, tmp_path, paired):
    started = []

    class Process:
        def poll(self):
            return 0

        def wait(self, timeout):
            return 0

    def spawn(stack, root, arm, config, ch=None):
        assert bool(ch) == paired
        started.append(arm)
        return Process()

    monkeypatch.setattr(lane, "spawn", spawn)
    lane.dispatch(tmp_path, paired, {})
    assert started == (["control", "candidate"] if paired else ["supplemental"])
    with pytest.raises(FileExistsError):
        lane.dispatch(tmp_path, paired, {})
    assert len(started) == 1 + paired


def test_abort(monkeypatch, tmp_path):
    @contextmanager
    def templates(*a, **kw):
        yield {}

    monkeypatch.setattr(lane, "templates", templates)
    monkeypatch.setattr(lane, "settings", lambda path: pytest.fail("settings read before release"))
    (tmp_path / "abort").touch()
    with pytest.raises(RuntimeError, match="Unreleased"):
        lane.lane(tmp_path, "pair", None, None)
    assert not (tmp_path / "pair.closed").exists()


@pytest.mark.parametrize("early", [True, False])
def test_abort_beats_release(monkeypatch, tmp_path, early):
    @contextmanager
    def templates(*a, **kw):
        yield {}

    marker = tmp_path / "abort"
    monkeypatch.setattr(lane, "templates", templates)
    monkeypatch.setattr(lane, "settings", lambda path: pytest.fail("settings read before release"))
    monkeypatch.setattr(lane, "recipes", lambda *args: marker.touch())
    monkeypatch.setattr(lane, "dispatch", lambda *args: pytest.fail("cancelled"))
    (tmp_path / "pair.release").touch()
    if early:
        marker.touch()
    with pytest.raises(RuntimeError, match="Unreleased"):
        lane.lane(tmp_path, "pair", None, None)
