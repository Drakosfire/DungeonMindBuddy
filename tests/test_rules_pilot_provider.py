import asyncio
import json
import sqlite3
import sys
from hashlib import sha256
from types import SimpleNamespace

import pytest

from evals.rules_pilot_provider import PILOT_ROUTE, PILOT_STAGES, RulesPilotProvider
from evals import rules_pilot_graph, rules_pilot_mechanics
from evals.rules_pilot_runner import RulesPilotRunner
from evals.rules_pilot_spend import DEEPSEEK_FLASH, PilotSpend, PilotTariff, SpendLimitExceeded
from generationengine.providers.openrouter_text import OpenRouterTextProvider


@pytest.mark.parametrize("module, flags", [
    (rules_pilot_graph, []),
    (rules_pilot_mechanics, ["--stage", "mechanics"]),
])
def test_saved_packet_entrypoints_reject_unbounded_input(tmp_path, monkeypatch, module, flags):
    packets = tmp_path / "packets.json"
    packets.write_text('[{"pdf_page": 4}]')
    ledger = tmp_path / "budget.sqlite"
    monkeypatch.setattr(sys, "argv", [
        str(module.__file__), "--packets", str(packets), "--output", str(tmp_path / "out"),
        "--arm", "control", "--ledger", str(ledger), "--cap", "100",
        "--input-tokens-ceiling", "1", "--input-rate", "2", "--output-rate", "2",
        "--max-output-tokens", "16", *flags,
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
        tmp_path / "budget.sqlite", cap=44,
        tariff=PilotTariff(DEEPSEEK_FLASH, 10, 1, 1),
    )
    call = SimpleNamespace(
        model=DEEPSEEK_FLASH, max_output_tokens=1,
        provider_route=SimpleNamespace(
            order=(PILOT_ROUTE,), allow_fallbacks=False, require_parameters=True,
        ),
    )
    for stage in sorted(PILOT_STAGES):
        provider = RulesPilotProvider(spend=spend, arm="candidate", stage=stage, api_key="unused")
        asyncio.run(provider.generate(call))
    with pytest.raises(SpendLimitExceeded):
        asyncio.run(provider.generate(call))
    call.provider_route.allow_fallbacks = True
    with pytest.raises(ValueError, match="pinned DeepSeek route"):
        asyncio.run(provider.generate(call))
    assert calls == sorted(PILOT_STAGES)


def test_runner_serializes_pinned_request_and_records_provider_usage(tmp_path, monkeypatch):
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
            id="receipt", model=DEEPSEEK_FLASH,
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
        tariff=PilotTariff(DEEPSEEK_FLASH, 10, 2, 1),
    )
    runner = RulesPilotRunner(
        spend=spend, arm="candidate", api_key="unused", max_output_tokens=8, receipt=receipt,
    )
    result = runner.extract("mechanics", instructions="Extract rules", user_content="Example")
    assert result["parsed"] == {"rules": []}
    assert result["usage"] == {"input_tokens": 8, "cached_tokens": 2, "output_tokens": 3}
    assert requests[0]["model"] == DEEPSEEK_FLASH
    assert requests[0]["max_completion_tokens"] == 8
    assert requests[0]["extra_body"]["provider"] == {
        "order": [PILOT_ROUTE], "allow_fallbacks": False, "require_parameters": True,
        "max_price": {"prompt": 0.002, "completion": 0.001},
    }
    runner.extract("continuation", instructions="Extract continuation", user_content="Example")
    for stage in ("object", "edge"):
        runner.run_pass(
            stage + "_pass", model_id=DEEPSEEK_FLASH,
            instructions="Extract graph", user_content="Example",
        )
    records = [json.loads(line) for line in receipt.read_text().splitlines()]
    assert [record["pass"] for record in records] == ["mechanics", "continuation", "object", "edge"]
    assert len(requests) == 4
    record = records[0]
    assert record["uncached_input_tokens"] == 6
    assert (record["arm"], record["pass"], record["response_model"], record["cost_usd"]) == (
        "candidate", "mechanics", DEEPSEEK_FLASH, 0.00000001,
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
        "--cap", "110000000", "--input-tokens-ceiling", "1048576",
        "--input-rate", "100", "--output-rate", "600", "--max-output-tokens", "16",
    ]
    monkeypatch.setattr(sys, "argv", ["graph", *arguments, "--output", str(output)])
    rules_pilot_graph.main()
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
    assert failure["response_model"] == DEEPSEEK_FLASH
    assert failure["uncached_input_tokens"] == 6
    assert failure["output_tokens"] == 3
