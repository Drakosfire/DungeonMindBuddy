import pytest
from evals.think_with_me import writer_effort as effort


def writer():
    return dict(model="gpt-6-luna", tools=[], store=False, parallel_tool_calls=False,
                stream=True, service_tier="fast", reasoning={"effort": "low"},
                text={"format": {"name": "surface_native_evidence_selectors_v12"}},
                instructions="Original", input=[{"content": "Unchanged"}])


def test_effort_inverse_and_schedule():
    original = writer()
    changed = effort.change(original)
    assert changed == dict(writer(), reasoning={"effort": "medium"})
    assert effort.change(changed, reverse=True) == writer() == original
    assert len(set(effort.ORDER)) == len(effort.ORDER) == 16
    assert [key for _, key in effort.ORDER[:10]] == ["R04"] * 10
    with pytest.raises(ValueError):
        effort.change(changed)


@pytest.mark.parametrize("altered", [
    dict(tools=["read"]), dict(store=True), dict(service_tier="auto"),
    dict(stream=False), dict(parallel_tool_calls=True), dict(model="other"),
    dict(reasoning={"effort": "low", "extra": True}),
    dict(text={"format": {"name": "surface_native_evidence_selectors_v14"}}),
])
def test_wrong_envelope(altered):
    with pytest.raises(ValueError):
        effort.change(writer() | altered)


@pytest.mark.parametrize("credential", [None, "", "  "])
def test_no_credential_before_reservation(monkeypatch, tmp_path, credential):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    if credential is not None:
        monkeypatch.setenv("OPENAI_API_KEY", credential)
    monkeypatch.setattr(effort, "checked_gate", lambda: pytest.fail("gate entered"))
    with pytest.raises(ValueError, match="credential"):
        effort.main("dispatch", tmp_path)
    assert not list(tmp_path.iterdir())


def test_gate_drift_before_import(monkeypatch, tmp_path):
    monkeypatch.setenv("DUNGEON_RESEARCH_ROOT", str(tmp_path))
    path = tmp_path / "Research/preflight/gate.py"
    path.parent.mkdir(parents=True)
    path.write_text("raise AssertionError()")
    with pytest.raises(ValueError, match="Gate drift"):
        effort.checked_gate()
