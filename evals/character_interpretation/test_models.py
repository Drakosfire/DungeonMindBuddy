import json
from types import SimpleNamespace as NS

import httpx
import pytest

from evals.character_interpretation import admission as app, models


@pytest.fixture
def study(checkout, monkeypatch):
    root, plan = checkout
    gate = app.policy()
    record = gate.load(root / "catalog.json")
    for arm in models.MODELS:
        record[app.FAMILY]["construction"]["interpreter"][arm] = ["grounded", "route"]
    (root / "catalog.json").write_text(json.dumps(record))
    calls = []
    answers = []

    def send(**kwargs):
        calls.append(kwargs)
        text = json.loads(kwargs["input"])[0]["text"]
        refs = [dict(field=0, quote=text)]
        claim = dict(key="score", state="known", value=7, unit=None, refs=refs)
        proposal = dict(
            entries=[
                dict(
                    id="a",
                    label="Beacon",
                    roles=["statistic"],
                    refs=refs,
                    facts=[claim],
                )
            ],
            links=[],
            issues=[],
        )
        response = NS(
            model=kwargs["model"],
            status="completed",
            output_text=json.dumps(proposal),
            usage=NS(
                input_tokens=100,
                input_tokens_details=NS(cached_tokens=40),
                output_tokens=30,
            ),
        )
        if answers:
            answer = answers.pop(0)
            if isinstance(answer, Exception):
                raise answer
            vars(response).update(answer)
        return response

    def build(**kwargs):
        assert kwargs == dict(
            api_key="synthetic",
            timeout=180,
            max_retries=0,
            base_url="https://api.openai.com/v1",
        )
        return NS(responses=NS(create=send))

    monkeypatch.setenv("OPENAI_API_KEY", "synthetic")
    monkeypatch.setattr(models.openai, "OpenAI", build)

    def run(arm, check=False):
        comparison = dict(
            gate.load(plan),
            mode="comparison",
            inherit=[],
            changes=dict(interpreter=dict(to=arm, why="synthetic comparison")),
        )
        plan.write_text(json.dumps(comparison))
        app.run(root, plan, arm=arm, check=check)

    return root, run, calls, answers


@pytest.mark.parametrize("arm", models.MODELS)
def test_scoped_requests(study, arm):
    root, run, calls, _ = study
    run(arm, True)
    assert not calls and not (root / "probes").exists()
    run(arm)
    assert len(calls) == 7
    for call in calls:
        assert call["model"] == arm and call["store"] is False
        assert set(call) == {
            "instructions",
            "model",
            "text",
            "store",
            "input",
            "max_output_tokens",
        }
        for row in json.loads(call["input"]):
            assert set(row) == {"field", "page", "label", "headings", "text"}
        assert all(
            s not in call["input"]
            for s in ("fixture", "sha256", "gold", "reading.json")
        )
    probe = json.loads(next(root.glob("probes/*.json")).read_text())
    assert probe["usage"] == dict(uncached=60, cached=40, output=30)
    assert probe["returned"] == probe["requested"] == arm
    out = next((root / "runs").iterdir())
    assert (out / "probe.txt").read_text() == next(root.glob("probes/*.json")).name
    assert len(list(out.glob("*.json"))) == 6


def test_provider_failure_denominators(study):
    root, run, calls, answers = study
    answers.extend(
        [
            {},
            dict(output_text=""),
            dict(status="incomplete"),
            dict(output_text="{}"),
            models.openai.APITimeoutError(
                request=httpx.Request("POST", "https://example.invalid")
            ),
        ]
    )
    run(models.MODELS[0])
    out = next((root / "runs").iterdir())
    assert [
        json.loads((out / f"{i}.json").read_text())["status"] for i in range(6)
    ] == ["refused", "failed", "invalid", "timeout", "ok", "ok"]
    assert len(calls) == 7


def test_wrong_route_aborts(study):
    root, run, calls, answers = study
    answers.extend([{}, dict(model="unexpected")])
    with pytest.raises(ValueError, match="Unexpected provider"):
        run(models.MODELS[0])
    assert len(calls) == 2
    assert (
        json.loads(next(root.glob("receipts/*/*.json")).read_text())["status"]
        == "failed"
    )


def test_bad_probe_retains_usage_but_blocks(study):
    root, run, calls, answers = study
    answers.append(dict(output_text="{}"))
    with pytest.raises(ValueError, match="Inactive"):
        run(models.MODELS[0])
    assert len(calls) == 1
    assert not (root / "runs").exists()
    assert (
        json.loads(next(root.glob("probes/*.json")).read_text())["usage"]["output"]
        == 30
    )


def test_endpoint_drift_fails_before_construction(study, monkeypatch):
    root, run, calls, _ = study
    monkeypatch.setitem(models.CONFIG, "url", "https://example.invalid")
    with pytest.raises(ValueError, match="Frozen benchmark"):
        run(models.MODELS[0])
    assert not calls and not (root / "probes").exists()


def test_partial_usage_retained(study):
    root, run, calls, answers = study
    answers.extend(
        [
            {},
            dict(usage=NS(input_tokens=80, input_tokens_details=None, output_tokens=9)),
        ]
    )
    run(models.MODELS[0])
    result = json.loads(next(root.glob("runs/*/0.json")).read_text())
    assert result["usage"] == dict(input=80, cached=None, uncached=None, output=9)
    assert result["status"] == "ok" and len(calls) == 7
