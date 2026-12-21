"""B01 never uses a provider in this test module."""

import asyncio
from types import SimpleNamespace
import json
from hashlib import sha256

import pytest
from evals.creative_partner import baseline as b


def test_offline_generationengine_wire():
    assert asyncio.run(b.Writer().construct()) == dict(denied_wires=2, role_history=1)


def test_invalid_plan_blocks_before_construction(tmp_path, monkeypatch):
    monkeypatch.setattr(
        b.admission, "policy", lambda: SimpleNamespace(load=lambda _: {})
    )
    monkeypatch.setattr(b, "plan", lambda gate: ({}, dict(freeze={})))
    monkeypatch.setattr(
        b, "Writer", lambda: pytest.fail("constructed before plan check")
    )
    with pytest.raises(ValueError, match="Unexpected baseline"):
        b.execute("dispatch", tmp_path / "plan.json", tmp_path / "out")


def test_synthetic_capture_stops_failed_arc(tmp_path):
    seen = []

    async def answer(request, target, gate):
        seen.append(request)
        return dict(
            attempt=target.name,
            response="r" + target.name,
            answer=None if target.name == "A2" else "reply",
        )

    asyncio.run(b.run(SimpleNamespace(answer=answer), tmp_path, None))
    assert len(seen) == 24 and len(seen[17]) == 3 and len(seen[18]) == 1
    rows = json.loads((tmp_path / "captures.json").read_text())["baseline"]
    assert b.suite.replay(rows)["A6"]["status"] == "blocked"


def test_writer_accounting_and_dispatch_identity(tmp_path):
    request = b.packet([dict(role="user", content="Synthetic")])
    body = json.dumps(request)
    wire = dict(sha256=sha256(body.encode()).hexdigest(), size=len(body))
    data = {"wire-request.json": dict(body=body, provider_attempt_id="a", **wire)}
    for status in ("sending", "response_received"):
        path = tmp_path / f"dispatch-{status}.json"
        path.touch()
        data[path.name] = dict(
            outcome=status,
            request_sha256=wire["sha256"],
            provider_attempt_id="a",
            http_status=200,
        )
    usage = dict(input_tokens=1, output_tokens=2)
    text = json.dumps(dict(answer="Synthetic reply"))
    obs = dict(
        state="completed",
        provider="openai",
        provider_attempt_count=1,
        retry_count=0,
        requested_model=b.MODEL,
        resolved_model=b.MODEL,
        response_model=b.MODEL,
        provider_response_id="r",
        **usage,
    )
    data["result.json"] = dict(
        status="diagnostic_complete",
        observation=obs,
        raw_text=text,
        elapsed_seconds=1,
        billed_cost_usd=None,
    )
    data["sdk-response.json"] = dict(
        status="completed",
        model=b.MODEL,
        id="r",
        usage=usage,
        output=[dict(type="message", content=[dict(text=text)])],
    )

    def run():
        return b.audit(
            SimpleNamespace(load=lambda p: data[p.name]), tmp_path, request, wire
        )

    assert run()["answer"] == "Synthetic reply"
    for obj, field, bad in [
        (obs, "retry_count", 1),
        (usage, "input_tokens", 2),
        (data["dispatch-sending.json"], "provider_attempt_id", "other"),
        (data["sdk-response.json"], "id", "other"),
        (data["result.json"], "raw_text", "changed"),
    ]:
        before = obj[field]
        obj[field] = bad
        with pytest.raises(ValueError):
            run()
        obj[field] = before


@pytest.mark.parametrize("required", [None, {"unregistered_metric"}, {"denied_wires"}])
def test_check_requires_registered_construction(tmp_path, monkeypatch, required):
    plan = dict(freeze={})
    gate = SimpleNamespace(
        ROOT=tmp_path,
        load=lambda p: {b.FAMILY: {}} if p.name == "catalog.json" else plan,
        requirements=lambda *a: required,
    )
    monkeypatch.setattr(b.admission, "policy", lambda: gate)
    monkeypatch.setattr(b, "plan", lambda gate: ({}, plan))
    with pytest.raises(ValueError, match="construction contract"):
        b.execute("check", tmp_path / "plan.json")
