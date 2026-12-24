import json
from hashlib import sha256
from uuid import uuid4

import pytest

from evals.trace_collection import render


def test_collection_reuses_shell_and_checks_private_evidence(tmp_path):
    trace = {
        "schema": "dmb_turn_context_trace_v1",
        "turn_id": "turn",
        "exchange": {"user_text": "</script><b>GM</b>"},
        "observations": [],
    }
    source = tmp_path / "copy.json"
    source.write_text(
        json.dumps({"schema": "buddy_trace_export_v1", "trace": trace, "calls": []})
    )
    send = tmp_path / "send"
    send.mkdir()
    evidence = tmp_path / "artifacts/out/agent_request_evidence"
    evidence.mkdir(parents=True)
    key = str(uuid4())
    prompt = evidence / (key + ".json")
    prompt.write_text('{"prompt":"hello"}')
    trace["observations"].append(
        {
            "kind": "prompt_reference",
            "provider_attempt_id": "call",
            "evidence_id": key,
            "payload_sha256": sha256(prompt.read_bytes()).hexdigest(),
        }
    )
    (send / "context-trace.json").write_text(
        json.dumps({"body": {"attempts": [trace]}})
    )
    manifest = tmp_path / "cases.json"
    manifest.write_text(
        json.dumps(
            {
                "builds": ["one", "two"],
                "cases": [{"title": "Demo", "paths": ["copy.json", "send"]}],
            }
        )
    )
    html = render(manifest)
    assert "</script><b>" not in html
    data = json.loads(html.split('id="embedded">')[1].split("</script>")[0])
    assert data["cases"][0]["traces"][1]["prompts"]["call"] == prompt.read_text()
    copied = json.loads(source.read_bytes())
    copied["trace"] = trace
    copied["prompts"] = {"call": "different"}
    source.write_text(json.dumps(copied))
    with pytest.raises(ValueError, match="Changed prompt"):
        render(manifest)
    copied["prompts"] = {}
    copied["gaps"] = ["Missing request"]
    source.write_text(json.dumps(copied))
    render(manifest)
    trace["attempt"] = 1
    (send / "context-trace.json").write_text(
        json.dumps({"body": {"attempts": [trace]}})
    )
    (send / "pi-verified.json").write_text('{"turn":"turn","attempt":2}')
    with pytest.raises(ValueError, match="Wrong attempt"):
        render(manifest)
    prompt.write_text("changed")
    with pytest.raises(ValueError, match="Changed prompt"):
        render(manifest)
    prompt.write_text('{"prompt":"hello"}')
    (send / "pi-verified.json").write_text('{"turn":"other"}')
    with pytest.raises(ValueError, match="Wrong turn"):
        render(manifest)
    manifest.write_text(
        json.dumps(
            {
                "builds": ["one", "two"],
                "cases": [{"title": "Demo", "paths": ["copy.json"]}],
            }
        )
    )
    with pytest.raises(ValueError, match="one path"):
        render(manifest)


def test_copy_trace_survives_lab_cleanup(tmp_path):
    import httpx
    from evals.trace_collection import export, retain_exports

    route = "/api/live/agent/worlds/lab/conversation"
    attempts = [
        dict(schema="dmb_turn_context_trace_v1", world_id="lab", turn_id="turn",
             trace_id=str(uuid4()), attempt=i, terminal_status=status,
             observations=[], exchange=dict(user_text="Who?", assistant_text="reply"))
        for i, status in enumerate(("interrupted", "completed"), 1)
    ]
    body = dict(world_id="lab", turn_id="turn", attempts=attempts)
    records = {}
    for trace in attempts:
        projected = json.loads(json.dumps(trace))
        if trace["attempt"] == 1:
            projected["exchange"]["assistant_text"] = None
        records[trace["trace_id"]] = dict(
            schema="buddy_trace_export_v1", trace=projected,
            calls=[dict(request="exact input", response="exact output")],
            gaps=["partial"] if trace["attempt"] == 1 else [],
        )

    def respond(request):
        key = request.url.path.split("/")[-2]
        assert request.url.path == f"{route}/turns/turn/context-trace/{key}/export"
        return httpx.Response(200, json=records[key])

    with httpx.Client(transport=httpx.MockTransport(respond), base_url="http://test") as client:
        def capture():
            retain_exports(client, tmp_path, route, "turn", httpx.Response(200, json=body))
        capture()
        capture()
        for key, record in records.items():
            path = tmp_path / f"trace-export-{key}.json"
            assert path.stat().st_mode & 0o077 == 0
            assert export(path) == record
        record["calls"][0]["response"] = "changed"
        with pytest.raises(ValueError, match="collision"):
            capture()
        record["trace"]["world_id"] = "different"
        with pytest.raises(ValueError, match="Mismatched"):
            capture()
    (tmp_path / "context-trace.json").write_text(json.dumps({"body": {"attempts": attempts[1:]}}))
    assert export(tmp_path)["calls"][0]["response"] == "exact output"


def test_failed_export_does_not_replace_delivery_error(tmp_path):
    import httpx
    from evals.trace_collection import retain_exports

    failure = RuntimeError("original delivery failure")
    attempt = dict(world_id="lab", turn_id="turn", trace_id=str(uuid4()))
    body = dict(world_id="lab", turn_id="turn", attempts=[attempt])
    response = httpx.Response(200, json=body)
    with httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(404)),
                      base_url="http://test") as client:
        args = (client, tmp_path, "/worlds/lab/conversation", "turn", response)
        retain_exports(*args, failure=failure)
        assert "HTTPStatusError" in failure.__notes__[0]
        with pytest.raises(httpx.HTTPStatusError):
            retain_exports(*args)
        assert not list(tmp_path.iterdir())
