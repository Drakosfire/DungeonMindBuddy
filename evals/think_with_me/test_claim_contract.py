import json
import pytest
from evals.think_with_me import claim_contract as adapter


def writer():
    claim = dict(properties=dict(kind=dict(const="session_record_claim"),
                                 text=dict(type="string", minLength=1),
                                 selection_id=dict(enum=["x"]), supporting_quote=dict(type="string")),
                 required=list(adapter.BEFORE))
    schema = dict(properties=dict(answer_segments=dict(items=dict(anyOf=[claim]))))
    return dict(model="gpt-6-luna", tools=[], store=False, parallel_tool_calls=False,
                stream=True, service_tier="fast", reasoning={"effort": "low"},
                text={"format": {"name": "surface_native_evidence_selectors_v12", "schema": schema}},
                instructions="unchanged", input=[{"content": "Unchanged"}])


def test_structure_inverse_and_schedule():
    original = writer()
    changed = adapter.change(original)
    assert changed["instructions"] == original["instructions"]
    claim = changed["text"]["format"]["schema"]["properties"]["answer_segments"]["items"]["anyOf"][0]
    assert tuple(claim["properties"]) == tuple(claim["required"]) == adapter.AFTER
    assert claim["properties"]["text"]["description"] == adapter.GUIDANCE
    assert adapter.change(changed, reverse=True) == writer() == original
    assert len(set(adapter.ORDER)) == len(adapter.ORDER) == 16
    assert [key for _, key in adapter.ORDER[:10]] == ["R04"] * 10
    with pytest.raises(ValueError):
        adapter.change(changed)


@pytest.mark.parametrize("altered", [
    dict(reasoning={"effort": "medium"}),
    dict(tools=["read"]), dict(store=True), dict(service_tier="auto"),
    dict(stream=False), dict(parallel_tool_calls=True), dict(model="other"),
    dict(reasoning={"effort": "low", "extra": True}),
    dict(text={"format": {"name": "surface_native_evidence_selectors_v14"}}),
])
def test_wrong_envelope(altered):
    with pytest.raises(ValueError):
        adapter.change(writer() | altered)


@pytest.mark.parametrize("credential", [None, "", "  "])
def test_no_credential_before_reservation(monkeypatch, tmp_path, credential):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    if credential is not None:
        monkeypatch.setenv("OPENAI_API_KEY", credential)
    monkeypatch.setattr(adapter, "checked_gate", lambda: pytest.fail("gate entered"))
    with pytest.raises(ValueError, match="credential"):
        adapter.main("dispatch", tmp_path)
    assert not list(tmp_path.iterdir())


def test_gate_drift_before_import(monkeypatch, tmp_path):
    monkeypatch.setenv("DUNGEON_RESEARCH_ROOT", str(tmp_path))
    path = tmp_path / "Research/preflight/gate.py"
    path.parent.mkdir(parents=True)
    path.write_text("raise AssertionError()")
    with pytest.raises(ValueError, match="Gate drift"):
        adapter.checked_gate()

@pytest.mark.parametrize("fault", ["missing", "duplicate", "required", "description"])
def test_schema_drift(fault):
    body = writer()
    variants = body["text"]["format"]["schema"]["properties"]["answer_segments"]["items"]["anyOf"]
    if fault == "missing":
        variants.clear()
    elif fault == "duplicate":
        variants *= 2
    elif fault == "required":
        variants[0]["required"].reverse()
    else:
        variants[0]["properties"]["text"]["description"] = "unexpected"
    with pytest.raises(ValueError):
        adapter.change(body)


def test_check_actual_serialization():
    body = adapter.change(writer())
    adapter.check_wire(json.dumps(body).encode())
    claim = body["text"]["format"]["schema"]["properties"]["answer_segments"]["items"]["anyOf"][0]
    claim["properties"] = {k: claim["properties"][k] for k in adapter.BEFORE}
    with pytest.raises(ValueError, match="wire"):
        adapter.check_wire(json.dumps(body).encode())
