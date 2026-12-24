"""Create a private, offline Buddy explorer from retained evaluation records."""

import os
import argparse
import hashlib
import json
from pathlib import Path
from uuid import UUID

SHELL = (
    Path(__file__).resolve().parents[1]
    / "apps/live-control-ui/src/planSurface/components/TraceExplorer.html"
)


def read(path):
    return json.loads(path.read_bytes())


def retain_exports(client, directory, route, turn_id, response, *, failure=None):
    """Never replace an original delivery failure with an export error."""
    try:
        _save_attempts(client, directory, route, turn_id, response)
    except Exception as exc:
        if failure is None:
            raise
        failure.add_note(f"Trace export unavailable for {turn_id}: {type(exc).__name__}")


def _save_attempts(client, directory, route, turn_id, response):
    """Save Copy trace while the authenticated mount and provider artifacts exist."""
    from evals.buddy_benchmark.artifacts import immutable_save

    if not response.is_success:
        response.raise_for_status()
    body = response.json()
    world = route.rstrip("/").split("/")[-2]
    if body["world_id"] != world or body["turn_id"] != str(turn_id):
        raise ValueError("Wrong trace owner or turn")
    attempts = body["attempts"]
    if not attempts:
        raise ValueError("No trace attempts to export")
    saved = []
    for trace in attempts:
        key = str(UUID(trace["trace_id"]))
        name = f"trace-export-{key}"
        if trace["world_id"] != world or trace["turn_id"] != str(turn_id) or name in saved:
            raise ValueError("Unbound or duplicate trace attempt")
        url = f"{route}/turns/{turn_id}/context-trace/{key}/export"
        result = client.get(url, follow_redirects=False)
        result.raise_for_status()
        record = result.json()
        _match(record, trace)
        immutable_save(directory, name, record)
        if export(directory / (name + ".json")) != record:
            raise ValueError("Trace did not round trip")
        saved.append(name)


def _match(record, trace):
    # Copy trace suppresses any partial assistant text on interrupted attempts.
    expected = trace
    if trace["terminal_status"] != "completed" and trace.get("exchange"):
        expected = dict(trace, exchange=dict(trace["exchange"], assistant_text=None))
    if (record.get("schema") != "buddy_trace_export_v1" or record.get("trace") != expected
            or not isinstance(record.get("calls"), list) or not isinstance(record.get("gaps"), list)):
        raise ValueError("Mismatched Buddy trace export")


def export(path):
    if path.is_file():
        record = read(path)
        if record.get("schema") != "buddy_trace_export_v1":
            raise ValueError(f"Expected a Buddy JSON export at {path}")
        for event in record["trace"]["observations"]:
            if event["kind"] != "prompt_reference":
                continue
            prompt = record.get("prompts", {}).get(event["provider_attempt_id"])
            if (
                prompt is not None
                and hashlib.sha256(prompt.encode()).hexdigest()
                != event["payload_sha256"]
            ):
                raise ValueError(f"Changed prompt at {path}")
        return record
    (trace,) = read(path / "context-trace.json")["body"]["attempts"]
    if trace.get("trace_id"):
        saved = path / f"trace-export-{UUID(trace['trace_id'])}.json"
        if saved.exists():
            record = export(saved)
            _match(record, trace)
            return _with_summary(path, trace, record)
    prompts = {}
    for event in trace["observations"]:
        if event["kind"] != "prompt_reference":
            continue
        evidence = str(UUID(event["evidence_id"])) + ".json"
        raw = (
            path.parent / "artifacts/out/agent_request_evidence" / evidence
        ).read_bytes()
        if hashlib.sha256(raw).hexdigest() != event["payload_sha256"]:
            raise ValueError(f"Changed prompt at {path}")
        prompts[event["provider_attempt_id"]] = raw.decode()
    record = {
        "schema": "buddy_trace_export_v1",
        "trace": trace,
        "calls": [],
        "prompts": prompts,
        "gaps": [
            "Benchmark capture · Raw transport responses unavailable. See recorded interpretations."
        ],
    }
    return _with_summary(path, trace, record)


def _with_summary(path, trace, record):
    proof = path / "pi-verified.json"
    if proof.exists():
        summary = read(proof)
        if not trace.get("turn_id") or summary["turn"] != trace["turn_id"]:
            raise ValueError(f"Wrong turn at {path}")
        for key, source in (
            ("attempt", "attempt"),
            ("conversation", "conversation_id"),
            ("world", "world_id"),
        ):
            if trace.get(source) is None or trace[source] != summary.get(key):
                raise ValueError(f"Wrong {key} at {path}")
        record["benchmark"] = summary
    return record


def render(manifest):
    spec = read(manifest)
    builds = spec["builds"]
    rows = []
    if (
        not isinstance(builds, list)
        or not builds
        or not all(isinstance(b, str) and b for b in builds)
    ):
        raise ValueError("Expected build names")
    for case in spec["cases"]:
        paths = case["paths"]
        if not isinstance(paths, list) or len(paths) != len(builds):
            raise ValueError("Expected one path per build")
        traces = [export(manifest.parent / path) for path in paths]
        questions = [t["trace"]["exchange"]["user_text"] for t in traces]
        if not isinstance(questions[0], str) or len(set(questions)) != 1:
            raise ValueError("Mismatched questions")
        rows.append({"title": str(case["title"]), "traces": traces})
    if not rows:
        raise ValueError("Empty collection")
    data = {"schema": "buddy_trace_collection_v1", "builds": builds, "cases": rows}
    payload = json.dumps(data, separators=(",", ":")).replace("<", r"\u003c")
    shell = SHELL.read_text()
    slot = 'id="embedded">null</script>'
    if shell.count(slot) != 1 or "buddy_trace_collection_v1" not in shell:
        raise ValueError("Expected a collection-aware Trace Explorer")
    return shell.replace(slot, 'id="embedded">' + payload + "</script>")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    html = render(args.manifest)
    os.umask(0o077)
    with args.output.open("x", encoding="utf-8") as stream:
        stream.write(html)
