import asyncio
import json
import sqlite3
import sys
from hashlib import sha256
from types import SimpleNamespace

import pytest

from evals.rules_pilot_provider import PILOT_STAGES, RulesPilotProvider
from evals import rules_pilot_graph, rules_pilot_mechanics
from evals.rules_pilot_runner import RulesPilotRunner
from evals.rules_pilot_spend import (
    DEEPSEEK_FLASH, GLM_FLASH, PILOT_ROUTES, PilotSpend, PilotTariff, SpendLimitExceeded, route_identity,
)
from generationengine.providers.openrouter_text import OpenRouterTextProvider


@pytest.mark.parametrize("module, flags", [
    (rules_pilot_graph, []),
    (rules_pilot_mechanics, ["--stage", "mechanics"]),
])
def test_saved_packet_entrypoints_reject_unbounded_input(tmp_path, monkeypatch, module, flags):
    packets = tmp_path / "packets.json"
    ledger = tmp_path / "budget.sqlite"
    if module is rules_pilot_mechanics:
        hints = tmp_path / "out" / "initial"
        hints.mkdir(parents=True)
        (hints / "page-004.json").write_text(json.dumps({
            "status": "reviewable", "pilot_route": route_identity(DEEPSEEK_FLASH), "candidate_graph": {},
        }))
    packets.write_text('[{"pdf_page": 4, "source_text": "rule"}]')
    monkeypatch.setattr(sys, "argv", [
        str(module.__file__), "--packets", str(packets), "--output", str(tmp_path / "out"),
        "--arm", "control", "--ledger", str(ledger), "--cap", "100",
        "--input-tokens-ceiling", "1", "--input-rate", "2", "--output-rate", "2",
        *flags,
    ])
    with pytest.raises(ValueError, match="full context"):
        module.main()
    assert not ledger.exists()


def test_each_pass_reserves_before_dispatch_and_unknown_bill_keeps_reservation(
    tmp_path, monkeypatch,
):
    calls = []

    async def generate(self, call):
        calls.append(self.stage)
        return SimpleNamespace(response_model=call.model, cost_usd=None)

    monkeypatch.setattr(OpenRouterTextProvider, "__init__", lambda self, **kwargs: None)
    monkeypatch.setattr(OpenRouterTextProvider, "generate", generate)
    spend = PilotSpend(
        tmp_path / "budget.sqlite", cap=80,
        tariff=PilotTariff(DEEPSEEK_FLASH, 10, 1, 1),
    )
    call = SimpleNamespace(
        model=DEEPSEEK_FLASH, reasoning_effort="none",
        provider_route=SimpleNamespace(
            order=("deepinfra/fp8",), allow_fallbacks=False, require_parameters=True,
        ),
    )
    for stage in sorted(PILOT_STAGES):
        provider = RulesPilotProvider(spend=spend, arm="candidate", stage=stage, api_key="unused")
        asyncio.run(provider.generate(call))
    with pytest.raises(SpendLimitExceeded):
        asyncio.run(provider.generate(call))
    call.provider_route.allow_fallbacks = True
    with pytest.raises(ValueError, match="selected pinned route"):
        asyncio.run(provider.generate(call))
    assert calls == sorted(PILOT_STAGES)


@pytest.mark.parametrize(("model", "endpoint", "reasoning"), [
    (DEEPSEEK_FLASH, "deepinfra/fp8", "none"),
    (GLM_FLASH, "relace/fp4", "low"),
])
def test_runner_serializes_pinned_request_and_records_provider_usage(tmp_path, monkeypatch, model, endpoint, reasoning):
    requests = []
    refuse = False
    cost = 0.00000001

    async def create(**request):
        requests.append(request)
        fmt = request["response_format"]
        key = (
            fmt["json_schema"]["schema"]["required"][0]
            if fmt["type"] == "json_schema" else "rules"
        )
        return SimpleNamespace(
            id="receipt", model=model,
            choices=[SimpleNamespace(message=SimpleNamespace(
                content=json.dumps({key: []}), refusal="refused" if refuse else None,
            ))],
            usage=SimpleNamespace(
                prompt_tokens=8, completion_tokens=3, total_tokens=11, cost=cost,
                prompt_tokens_details=SimpleNamespace(cached_tokens=2),
            ),
        )

    async def close():
        pass

    def initialize(self, **kwargs):
        self._client = SimpleNamespace(
            chat=SimpleNamespace(completions=SimpleNamespace(create=create)), close=close,
        )

    monkeypatch.setattr(OpenRouterTextProvider, "__init__", initialize)
    receipt = tmp_path / "receipts.jsonl"
    spend = PilotSpend(
        tmp_path / "budget.sqlite", cap=100,
        tariff=PilotTariff(model, 10, 2, 1),
    )
    runner = RulesPilotRunner(
        spend=spend, arm="candidate", api_key="unused", receipt=receipt,
    )
    result = runner.extract("mechanics", instructions="Extract rules", user_content="Example")
    assert result["parsed"] == {"rules": []}
    assert result["usage"] == {"input_tokens": 8, "cached_tokens": 2, "output_tokens": 3}
    assert requests[0]["model"] == model
    assert "max_completion_tokens" not in requests[0]
    assert "max_tokens" not in requests[0]
    assert requests[0]["extra_body"]["reasoning"]["effort"] == reasoning
    assert requests[0]["extra_body"]["provider"] == {
        "order": [endpoint], "allow_fallbacks": False, "require_parameters": True,
        "max_price": {"prompt": 0.002, "completion": 0.001},
    }
    runner.extract("continuation", instructions="Extract continuation", user_content="Example")
    for stage in ("object", "edge"):
        runner.run_pass(
            stage + "_pass", model_id=model,
            instructions="Extract graph", user_content="Example",
        )
    records = [json.loads(line) for line in receipt.read_text().splitlines()]
    assert [record["pass"] for record in records] == ["mechanics", "continuation", "object", "edge"]
    assert len(requests) == 4
    record = records[0]
    assert record["uncached_input_tokens"] == 6
    assert record["pilot_route"] == route_identity(model)
    assert (record["arm"], record["pass"], record["response_model"], record["cost_usd"]) == (
        "candidate", "mechanics", model, 0.00000001,
    )

    packets = tmp_path / "packets.json"
    source = "A test rule.\n"
    packets.write_text(json.dumps([{
        "pdf_page": 4, "source_artifact_id": "test-page",
        "source_domain": "rules", "document_class": "rulebook_page",
        "source_text": source, "source_sha256": sha256(source.encode()).hexdigest(),
        "source_uri": "urn:test:page:4",
    }]))
    monkeypatch.setenv("OPENROUTER_API_KEY", "unused")
    monkeypatch.setattr(rules_pilot_graph, "_register_page_source", lambda *args: None)

    def production_boundary(request):
        for stage in ("object", "edge"):
            request.category_client.run_pass(
                stage + "_pass", model_id=request.model_id,
                instructions="Extract graph", user_content=request.source.source_text,
            )
        return SimpleNamespace(
            run=SimpleNamespace(run_id="test", status="reviewable"),
            candidate_graph={"nodes": []}, failure_kind=None, diagnostics=[],
        )

    monkeypatch.setattr(rules_pilot_graph, "run_production_extraction", production_boundary)
    output = tmp_path / "control"
    arguments = [
        "--packets", str(packets), "--arm", "control", "--ledger", str(tmp_path / "pilot.sqlite"),
        "--cap", "1000000000", "--input-tokens-ceiling", "1048576",
        "--input-rate", "100", "--output-rate", "600", "--model", model,
    ]
    monkeypatch.setattr(sys, "argv", ["graph", *arguments, "--output", str(output)])
    rules_pilot_graph.main()
    receipt_route = json.loads((output / "initial/page-004.json").read_text())["pilot_route"]
    assert receipt_route == route_identity(model)
    different = next(m for m in PILOT_ROUTES if m != model)
    monkeypatch.setattr(sys, "argv", ["graph", *arguments, "--output", str(output), "--model", different])
    with pytest.raises(SystemExit, match="2"):
        rules_pilot_graph.main()
    assert len(requests) == 6
    for stage in ("mechanics", "continuation"):
        destination = tmp_path / stage
        extra = []
        if stage == "continuation":
            report = tmp_path / "staging-report.json"
            report.write_text(json.dumps([{"page": 4, "input_bytes": len(source), "novel_lines": 1}]))
            extra = ["--continuation-report", str(report)]
        monkeypatch.setattr(sys, "argv", [
            "mechanics", *arguments, "--output", str(destination),
            "--graph-dir", str(output / "initial"), "--stage", stage, "--explicit-branches", *extra,
        ])
        rules_pilot_mechanics.main()
        artifact = destination / f"{stage}-page-004-explicit-branches.json"
        assert json.loads(artifact.read_text())["proposals"] == {"rules": []}
    assert len(requests) == 8
    refuse = True
    with pytest.raises(Exception, match="refused"):
        runner.extract("mechanics", instructions="Extract rules", user_content="Example")
    with sqlite3.connect(tmp_path / "budget.sqlite") as ledger:
        assert ledger.execute("SELECT billed FROM dispatch ORDER BY id DESC LIMIT 1").fetchone() == (10,)
    failure = json.loads(receipt.read_text().splitlines()[-1])
    assert failure["cost_usd"] == 0.00000001
    cost = 0.00000004
    with pytest.raises(SpendLimitExceeded, match="exceeded its reservation"):
        runner.extract("mechanics", instructions="Extract rules", user_content="Example")
    failure = json.loads(receipt.read_text().splitlines()[-1])
    assert failure["cost_usd"] == cost
    assert failure["response_model"] == model
    assert failure["uncached_input_tokens"] == 6
    assert failure["output_tokens"] == 3



@pytest.mark.parametrize(("first", "second"), [(DEEPSEEK_FLASH, GLM_FLASH), (GLM_FLASH, DEEPSEEK_FLASH)])
def test_failed_first_dispatch_keeps_output_route_owned(tmp_path, monkeypatch, first, second):
    receipts = tmp_path / "out"
    packets = tmp_path / "packets.json"
    source = "A test rule.\n"
    packets.write_text(json.dumps([{
        "pdf_page": 4, "source_artifact_id": "test-page",
        "source_domain": "rules", "document_class": "rulebook_page",
        "source_text": source, "source_sha256": sha256(source.encode()).hexdigest(),
        "source_uri": "urn:test:page:4",
    }]))
    called = []

    def fail(*args):
        called.append(True)
        raise RuntimeError("provider dispatch failed")

    monkeypatch.setattr(rules_pilot_graph, "pilot_runner", fail)
    args = ["graph", "--packets", str(packets), "--output", str(receipts),
            "--arm", "candidate", "--ledger", str(tmp_path / "first.db"), "--no-cap",
            "--input-tokens-ceiling", "1048576", "--input-rate", "100", "--output-rate", "600"]
    with monkeypatch.context() as initial:
        initial.setattr(sys, "argv", [*args, "--model", first])
        with pytest.raises(RuntimeError, match="dispatch failed"):
            rules_pilot_graph.main()
    assert not (receipts / "initial" / "page-004.json").exists()
    retry = [str(tmp_path / "second.db") if arg == str(tmp_path / "first.db") else arg for arg in args]
    monkeypatch.setattr(sys, "argv", [*retry, "--model", second])
    with pytest.raises(SystemExit, match="2"):
        rules_pilot_graph.main()
    assert called == [True]
    got = json.loads((receipts / ".rules-pilot-route.json").read_text())
    assert got == route_identity(first)



@pytest.mark.parametrize(("pages", "error"), [
    ([1, 2], "page 2 graph uses another extraction route"),
    ([1, 1], "Duplicate selected PDF page"),
])
def test_mechanics_rejects_invalid_batches_before_any_dispatch(tmp_path, monkeypatch, capsys, pages, error):
    layer = tmp_path / "initial"
    layer.mkdir()
    packets = tmp_path / "packets.json"
    packets.write_text(json.dumps([{"pdf_page": p, "source_text": f"Rule {i}."} for i, p in enumerate(pages)]))
    for p, model in ((1, GLM_FLASH), (2, DEEPSEEK_FLASH)):
        (layer / f"page-{p:03}.json").write_text(json.dumps({
            "status": "reviewable", "candidate_graph": {}, "pilot_route": route_identity(model),
        }))

    def unexpected(*args):
        pytest.fail("No page may dispatch from an invalid batch")

    monkeypatch.setattr(rules_pilot_mechanics, "pilot_runner", unexpected)
    monkeypatch.setattr(sys, "argv", [
        "mechanics", "--packets", str(packets), "--output", str(tmp_path / "out"),
        "--graph-dir", str(layer), "--arm", "candidate", "--ledger", str(tmp_path / "ledger.db"),
        "--no-cap", "--input-tokens-ceiling", "1048576", "--input-rate", "100",
        "--output-rate", "600", "--stage", "mechanics", "--model", GLM_FLASH,
    ])
    with pytest.raises(SystemExit, match="2"):
        rules_pilot_mechanics.main()
    assert error in capsys.readouterr().err
