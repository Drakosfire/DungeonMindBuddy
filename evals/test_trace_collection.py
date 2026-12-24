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
