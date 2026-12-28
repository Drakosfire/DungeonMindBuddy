from __future__ import annotations

import fcntl
import json
import shutil
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator

from apps.live_control_server import session_store
from apps.live_control_server.config import SESSION_DIR_ENV
from apps.live_control_server.main import create_app
from apps.live_control_server.services.agent_world_graph_query_context import (
    AgentWorldGraphQueryContextRequest,
)
from apps.live_control_server.schema_validation import LiveRowValidationError, validate_before_append
from apps.live_control_server.services.citation_source_reader import (
    CitationSourceRequest,
    MAX_SOURCE_BYTES,
    read_citation_source,
)
from apps.live_control_server.session_store import events_since
from live_store import append_jsonl, load_json, write_json

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_DIR = ROOT / "schemas/live"
SEED_SESSION = ROOT / "evals/c2_live_prep/live/session_22"
COMMITTED_EVENT_LOG = SEED_SESSION / "event_log.jsonl"
COMMITTED_JOB_QUEUE = SEED_SESSION / "job_queue.jsonl"
COMMITTED_SURFACE_LAYOUT = SEED_SESSION / "surface_layout.json"


def _load_schema(name: str) -> dict:
    return json.loads((SCHEMA_DIR / name).read_text(encoding="utf-8"))


@pytest.fixture
def isolated_session(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    for name in ("live_packet.json", "surface_layout.json", "current_state.json"):
        shutil.copy2(SEED_SESSION / name, tmp_path / name)
    (tmp_path / "event_log.jsonl").write_text("", encoding="utf-8")
    (tmp_path / "job_queue.jsonl").write_text("", encoding="utf-8")
    monkeypatch.setenv(SESSION_DIR_ENV, str(tmp_path))
    return tmp_path


@pytest.fixture
def client(isolated_session: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("DMB_DEPLOYMENT_ENVIRONMENT", "local")
    monkeypatch.setenv("DMB_AUTH_MODE", "local_operator")
    return TestClient(create_app(), client=("127.0.0.1", 50000))


def test_query_weather_7_persists_event_and_job(
    client: TestClient,
    isolated_session: Path,
) -> None:
    before_events = COMMITTED_EVENT_LOG.read_bytes()
    before_jobs = COMMITTED_JOB_QUEUE.read_bytes()

    response = client.post(
        "/api/live/query",
        json={
            "campaign_id": "longmont-c2",
            "session": 22,
            "mode": "live",
            "text": "Weather 7. Caelynn Nature 19.",
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert "Hail dent" in body["answer"]
    assert body["classification"]["event_type"] == "roll_result"
    assert len(body["events_written"]) >= 1
    assert len(body["jobs_queued"]) >= 1

    events = (isolated_session / "event_log.jsonl").read_text(encoding="utf-8").strip().splitlines()
    jobs = (isolated_session / "job_queue.jsonl").read_text(encoding="utf-8").strip().splitlines()
    assert len(events) == 1
    assert len(jobs) == 1

    event_validator = Draft202012Validator(
        _load_schema("live_event.schema.json"),
        format_checker=Draft202012Validator.FORMAT_CHECKER,
    )
    job_validator = Draft202012Validator(
        _load_schema("live_job.schema.json"),
        format_checker=Draft202012Validator.FORMAT_CHECKER,
    )
    event_row = json.loads(events[0])
    job_row = json.loads(jobs[0])
    event_validator.validate(event_row)
    job_validator.validate(job_row)
    assert event_row["derived_fields"]["skill_check"]["total"] == 19
    assert job_row["job_type"] == "benchmark_candidate"

    assert COMMITTED_EVENT_LOG.read_bytes() == before_events
    assert COMMITTED_JOB_QUEUE.read_bytes() == before_jobs


def test_get_state_and_events_after_query(client: TestClient) -> None:
    client.post(
        "/api/live/query",
        json={
            "campaign_id": "longmont-c2",
            "session": 22,
            "mode": "live",
            "text": "Weather 16.",
        },
    )
    state = client.get("/api/live/state").json()
    assert state["derived"] is True
    assert state["recent_event_count"] >= 1

    events_body = client.get("/api/live/events").json()
    assert len(events_body["events"]) >= 1
    assert events_body["events"][-1]["event_type"] == "roll_result"


def test_context_question_does_not_resolve_roll(client: TestClient) -> None:
    response = client.post(
        "/api/live/query",
        json={
            "campaign_id": "longmont-c2",
            "session": 22,
            "mode": "live",
            "text": "What is Lysandra feeling at the gate?",
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["classification"]["latency_mode"] == "context_lookup"
    assert body["agent_thread_id"].startswith("agent-thread-")
    assert body["turn_id"].startswith("agent-turn-")
    assert body["retrieval_freshness"]["schema"] == "dmb_retrieval_freshness_decision_v1"
    assert body["retrieval_freshness"]["decision"] in {"fresh_retrieval", "insufficient_grounding"}
    assert "text_excerpt" not in json.dumps(body["retrieval_freshness"])
    assert "Hail dent" not in body["answer"]



def test_live_context_lookup_response_includes_source_line_evidence_snapshots(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from types import SimpleNamespace
    from apps.live_control_server.services import live_agent_loop

    citation_path = "corpus/eldyrwild-markdown/Longmont Campaign/Campaign 2/Session Recaps/Session 22 - Mireward Road and Lysandro.md"

    def fake_context_lookup_turn(**kwargs: object) -> SimpleNamespace:
        return SimpleNamespace(
            response={
                "schema": "dmb_live_query_response_v1",
                "query_id": "live-query-snapshot-test",
                "session": 22,
                "mode": "context_lookup",
                "status": "ok",
                "answer": "Grounded answer [e1].",
                "classification": {"latency_mode": "context_lookup", "event_type": "context_question"},
                "events_written": [],
                "jobs_queued": [],
                "next_suggestions": [],
                "diagnostics": [],
                "provenance": {},
                "citations": [{
                    "evidence_id": "e1",
                    "path": citation_path,
                    "line_start": 14,
                    "line_end": 14,
                    "source_role": "play_recap",
                    "authority": "canon_play",
                }],
                "context_packet": {
                    "admitted_evidence": [{"evidence_id": "e1", "text_excerpt": "source text must not persist"}],
                    "rejected_evidence": [],
                },
                "warnings": [],
                "mutations": [],
            },
            events_to_write=[],
            jobs_to_queue=[],
        )

    monkeypatch.setattr(live_agent_loop, "run_context_lookup_turn", fake_context_lookup_turn)
    response = client.post(
        "/api/live/query",
        json={
            "campaign_id": "longmont-c2",
            "session": 22,
            "mode": "live",
            "query_backend": "live",
            "text": "What is Lysandra feeling at the gate?",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["evidence_snapshots"]
    snapshot = body["evidence_snapshots"][0]
    assert snapshot["schema"] == "dmb_agent_evidence_snapshot_v1"
    assert snapshot["fingerprint_algorithm"] == "sha256:source-lines-v1"
    assert snapshot["path"] == citation_path
    assert "text_excerpt" not in json.dumps(body["evidence_snapshots"])
    assert "source text must not persist" not in json.dumps(body["evidence_snapshots"])

def test_invalid_campaign_returns_400(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from apps.live_control_server.routes import live as live_route

    def unknown_world(world_id: str) -> None:
        assert world_id == "wrong-campaign"
        raise live_route.WorldContainerRegistryError("World not found")

    monkeypatch.setattr(live_route, "get_world_container", unknown_world)
    response = client.post(
        "/api/live/query",
        json={
            "campaign_id": "wrong-campaign",
            "session": 22,
            "mode": "live",
            "text": "Weather 7.",
        },
    )
    assert response.status_code == 400


def test_get_state_recomputes_after_direct_event_append(
    client: TestClient,
    isolated_session: Path,
) -> None:
    stale_state = load_json(isolated_session / "current_state.json")
    stale_state["recent_event_count"] = 0
    write_json(isolated_session / "current_state.json", stale_state)

    direct_event = {
        "schema_version": "0.1.0",
        "id": "evt-test-direct-append",
        "created_at": "2026-05-25T12:00:00Z",
        "campaign_id": "longmont-c2",
        "session": 22,
        "session_clock": "test",
        "event_type": "state_note",
        "event_origin": "user_input",
        "latency_mode": "fast_live",
        "input_text": "direct append",
        "summary": "Direct JSONL append for state recompute test.",
        "derived_fields": {},
        "provenance": {
            "source_paths": [],
            "generated_by": "test_live_control_server",
            "notes": None,
        },
        "jobs_to_queue": [],
    }
    validate_before_append([direct_event], [])
    append_jsonl(isolated_session / "event_log.jsonl", direct_event)

    state = client.get("/api/live/state").json()
    assert state["recent_event_count"] >= 1


def test_get_events_unknown_since_returns_empty(client: TestClient) -> None:
    client.post(
        "/api/live/query",
        json={
            "campaign_id": "longmont-c2",
            "session": 22,
            "mode": "live",
            "text": "Weather 7.",
        },
    )
    body = client.get("/api/live/events", params={"since": "evt-does-not-exist"}).json()
    assert body["events"] == []


def test_events_since_unknown_cursor_returns_empty() -> None:
    events = [
        {"id": "evt-a"},
        {"id": "evt-b"},
    ]
    assert events_since(events, "evt-missing") == []


def test_validate_before_append_rejects_invalid_event() -> None:
    with pytest.raises(LiveRowValidationError):
        validate_before_append([{"id": "not-a-valid-event"}], [])


def test_get_jobs_after_canon_fact_input(client: TestClient) -> None:
    client.post(
        "/api/live/query",
        json={
            "campaign_id": "longmont-c2",
            "session": 22,
            "mode": "live",
            "text": "Lysandro is her father.",
        },
    )
    jobs_body = client.get("/api/live/jobs").json()
    job_types = {row["job_type"] for row in jobs_body["jobs"]}
    known_paths = [
        {"append_staging", "benchmark_candidate"},
        {"manual_review", "post_session_propagation"},
    ]
    assert any(expected <= job_types for expected in known_paths)


def test_get_surface_returns_catalog_layout_state(client: TestClient) -> None:
    body = client.get("/api/live/surface").json()
    assert "catalog" in body
    assert "layout" in body
    assert "state" in body
    catalog_ids = {row["module_id"] for row in body["catalog"]}
    assert "chat" in catalog_ids
    assert "record" in catalog_ids
    layout_ids = {row["module_id"] for row in body["layout"]["modules"] if row.get("enabled")}
    assert "chat" in layout_ids
    assert "record" in layout_ids
    assert body["state"]["derived"] is True


def test_surface_session_views_reuse_loaded_session(client, isolated_session, monkeypatch):
    from unittest.mock import Mock

    from apps.live_control_server.routes import live

    load_session = Mock(wraps=live.load_session)
    monkeypatch.setattr(live, "load_session", load_session)

    response = client.get("/api/live/surface", params={"include_session_views": "true"})
    assert response.status_code == 200
    snapshot = response.json()

    load_session.assert_called_once_with(isolated_session)
    assert snapshot["events"] == live.get_live_events(since=None)["events"]
    assert snapshot["jobs"] == live.get_live_jobs()["jobs"]
    expected_plan = live.get_live_plan_view(world_id=None, scope_mode=None)
    assert snapshot["plan_view"]["generated_at"]
    assert {**snapshot["plan_view"], "generated_at": expected_plan["generated_at"]} == expected_plan
    assert set(live.get_live_surface()) == {"catalog", "layout", "state"}


def test_put_surface_layout_persists_valid_layout(
    client: TestClient,
    isolated_session: Path,
) -> None:
    before_layout = COMMITTED_SURFACE_LAYOUT.read_bytes()
    layout = load_json(isolated_session / "surface_layout.json")
    layout["layout_version"] = layout.get("layout_version", 1) + 1

    response = client.put("/api/live/surface/layout", json=layout)
    assert response.status_code == 200
    saved = response.json()["layout"]
    assert saved["layout_version"] == layout["layout_version"]
    on_disk = load_json(isolated_session / "surface_layout.json")
    assert on_disk["layout_version"] == layout["layout_version"]
    assert COMMITTED_SURFACE_LAYOUT.read_bytes() == before_layout


def test_put_surface_layout_rejects_disabled_chat(client: TestClient) -> None:
    layout = client.get("/api/live/surface").json()["layout"]
    for row in layout["modules"]:
        if row["module_id"] == "chat":
            row["enabled"] = False
    response = client.put("/api/live/surface/layout", json=layout)
    assert response.status_code == 422


def test_put_surface_layout_rejects_unknown_module(client: TestClient) -> None:
    layout = client.get("/api/live/surface").json()["layout"]
    layout["modules"] = list(layout["modules"]) + [
        {
            "module_id": "bogus_module",
            "slot": "overlay",
            "order": 99,
            "enabled": True,
            "collapsed": True,
            "size": None,
            "config": {},
        }
    ]
    response = client.put("/api/live/surface/layout", json=layout)
    assert response.status_code == 422


def test_complete_job_marks_queued_job_complete(client: TestClient, isolated_session: Path) -> None:
    query = client.post(
        "/api/live/query",
        json={
            "campaign_id": "longmont-c2",
            "session": 22,
            "mode": "live",
            "text": "Weather 7.",
        },
    )
    assert query.status_code == 200
    job_id = query.json()["jobs_queued"][0]

    complete = client.post(f"/api/live/jobs/{job_id}/complete")
    assert complete.status_code == 200
    job = complete.json()["job"]
    assert job["status"] == "complete"
    assert job["id"] == job_id

    jobs_on_disk = (isolated_session / "job_queue.jsonl").read_text(encoding="utf-8").strip().splitlines()
    assert len(jobs_on_disk) == 1
    persisted = json.loads(jobs_on_disk[0])
    assert persisted["status"] == "complete"
    assert persisted["job_type"] == "benchmark_candidate"


def test_queue_mutations_hold_the_same_lock(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    queue = tmp_path / "job_queue.jsonl"
    packet = {"campaign_id": "test", "session": 1}
    append = session_store.append_jsonl
    rewrite = session_store._rewrite_jsonl

    def assert_locked(path: Path) -> None:
        with path.with_name(f".{path.name}.lock").open("a") as handle:
            with pytest.raises(BlockingIOError):
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)

    def checked_append(path: Path, row: dict[str, Any]) -> None:
        assert path == queue
        assert_locked(path)
        append(path, row)

    def checked_rewrite(path: Path, rows: list[dict[str, Any]]) -> None:
        assert_locked(path)
        rewrite(path, rows)

    monkeypatch.setattr(session_store, "append_jsonl", checked_append)
    monkeypatch.setattr(session_store, "_rewrite_jsonl", checked_rewrite)
    first = session_store.queue_packet_rebuild_job(tmp_path, packet)
    second = session_store.queue_packet_rebuild_job(tmp_path, packet)
    session_store.append_events_and_jobs(tmp_path, [], [{**second, "id": "third"}])
    session_store.complete_job(tmp_path, first["id"])

    rows = [json.loads(line) for line in queue.read_text().splitlines()]
    assert [(row["id"], row["status"]) for row in rows] == [
        (first["id"], "complete"),
        (second["id"], "queued"),
        ("third", "queued"),
    ]


def test_complete_job_returns_404_for_missing_id(client: TestClient) -> None:
    response = client.post("/api/live/jobs/job-does-not-exist/complete")
    assert response.status_code == 404


def test_resolve_roll_weather_16_without_append(
    client: TestClient,
    isolated_session: Path,
) -> None:
    logs = [isolated_session / name for name in ("event_log.jsonl", "job_queue.jsonl")]
    before = [path.read_bytes() for path in logs]

    response = client.post("/api/live/resolve-roll", json={"command": "Weather 16"})
    assert response.status_code == 200
    body = response.json()
    assert body["table_id"] == "T-WX"
    assert body["roll"] == 16
    assert "Fixed-distance front" in body["row_text"]

    assert [path.read_bytes() for path in logs] == before


def test_roll_preview_allows_unrelated_log_append(isolated_session, monkeypatch):
    from apps.live_control_server.routes import live

    resolve = live.resolve_roll_from_packet
    event_log = isolated_session / "event_log.jsonl"
    unrelated_event = b'{"id":"unrelated"}\n'

    def resolve_with_append(*args, **kwargs):
        result = resolve(*args, **kwargs)
        with event_log.open("ab") as handle:
            handle.write(unrelated_event)
        return result

    monkeypatch.setattr(live, "resolve_roll_from_packet", resolve_with_append)
    assert live.post_resolve_roll(live.ResolveRollRequest(command="Weather 16"))["roll"] == 16
    assert event_log.read_bytes() == unrelated_event
    assert (isolated_session / "job_queue.jsonl").read_bytes() == b""


def test_rebuild_packet_queues_packet_rebuild_job(
    client: TestClient,
    isolated_session: Path,
) -> None:
    before_jobs = COMMITTED_JOB_QUEUE.read_bytes()
    response = client.post("/api/live/rebuild-packet")
    assert response.status_code == 202
    body = response.json()
    assert body["status"] == "queued"
    assert body["job"]["job_type"] == "packet_rebuild"

    job_validator = Draft202012Validator(
        _load_schema("live_job.schema.json"),
        format_checker=Draft202012Validator.FORMAT_CHECKER,
    )
    jobs = (isolated_session / "job_queue.jsonl").read_text(encoding="utf-8").strip().splitlines()
    assert len(jobs) == 1
    job_validator.validate(json.loads(jobs[0]))
    assert COMMITTED_JOB_QUEUE.read_bytes() == before_jobs


def test_openapi_contains_required_live_paths(client: TestClient) -> None:
    spec = client.get("/openapi.json").json()
    paths = set(spec["paths"])
    required = {
        "/api/live/query",
        "/api/live/state",
        "/api/live/events",
        "/api/live/jobs",
        "/api/live/jobs/{job_id}/complete",
        "/api/live/resolve-roll",
        "/api/live/rebuild-packet",
        "/api/live/surface",
        "/api/live/surface/layout",
        "/api/live/plan-view",
        "/api/live/source-bundle",
        "/api/live/artifact",
        "/api/live/capabilities",
        "/api/live/commands",
        "/api/live/recap-ingest",
        "/api/live/citation-source",
        "/api/live/citation-freshness",
    }
    assert required <= paths


def test_citation_source_reads_current_source_without_events_or_jobs(
    client: TestClient,
    isolated_session: Path,
) -> None:
    response = client.post(
        "/api/live/citation-source",
        json={
            "path": "corpus/eldyrwild-markdown/Longmont Campaign/Campaign 2/Session Recaps/Session 22 - Mireward Road and Lysandro.md",
            "line_start": 14,
            "line_end": 14,
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["schema_version"] == "dmb_citation_source_v1"
    assert body["path"].startswith("corpus/")
    assert not Path(body["path"]).is_absolute()
    assert "# Session 22 Recap" in body["content"]
    assert body["highlight"]["match_source"] == "line_range"
    assert "The group turns their focus" in body["highlight"]["text_excerpt"]
    assert body["diagnostics"] == ["read-only source lookup", "no events or jobs written"]
    assert (isolated_session / "event_log.jsonl").read_text(encoding="utf-8") == ""
    assert (isolated_session / "job_queue.jsonl").read_text(encoding="utf-8") == ""


@pytest.mark.parametrize(
    "unsafe_path",
    [
        "/etc/passwd",
        "../README.md",
        "corpus/../README.md",
        "README.md",
    ],
)
def test_citation_source_rejects_unsafe_paths(client: TestClient, unsafe_path: str) -> None:
    response = client.post(
        "/api/live/citation-source",
        json={"path": unsafe_path},
    )

    assert response.status_code == 422


def test_citation_source_rejects_unsupported_file_type_under_allowed_root(client: TestClient) -> None:
    response = client.post(
        "/api/live/citation-source",
        json={"path": "evals/planner_slice/batch_eval.py"},
    )

    assert response.status_code == 422
    assert response.json()["detail"] == "citation source file type is not supported"


def test_citation_source_missing_valid_path_returns_404(client: TestClient) -> None:
    response = client.post(
        "/api/live/citation-source",
        json={"path": "Docs/does-not-exist.md"},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "citation source not found"


def test_citation_source_truncates_oversized_allowed_file(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    source = root / "Docs" / "oversized.txt"
    source.parent.mkdir(parents=True)
    source.write_text("a" * (MAX_SOURCE_BYTES + 1), encoding="utf-8")

    response = read_citation_source(
        root,
        CitationSourceRequest(path="Docs/oversized.txt"),
    )

    assert response.path == "Docs/oversized.txt"
    assert response.truncated is True
    assert len(response.content.encode("utf-8")) == MAX_SOURCE_BYTES
    assert f"source truncated to {MAX_SOURCE_BYTES} bytes" in response.diagnostics



def test_citation_freshness_line_range_current_changed_and_no_body(client: TestClient, isolated_session: Path) -> None:
    import hashlib

    path = "corpus/eldyrwild-markdown/Longmont Campaign/Campaign 2/Session Recaps/Session 22 - Mireward Road and Lysandro.md"
    source = Path(path).read_text(encoding="utf-8").splitlines()[13]
    expected = hashlib.sha256(source.encode("utf-8")).hexdigest()

    response = client.post(
        "/api/live/citation-freshness",
        json={
            "path": path,
            "line_start": 14,
            "line_end": 14,
            "expected_fingerprint": expected,
            "fingerprint_algorithm": "sha256:source-lines-v1",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["schema"] == "dmb_citation_freshness_v1"
    assert body["status"] == "current"
    assert body["current_fingerprint"] == expected
    assert "content" not in body
    assert "text_excerpt" not in json.dumps(body)
    assert "The group turns their focus" not in json.dumps(body)

    changed = client.post(
        "/api/live/citation-freshness",
        json={
            "path": path,
            "line_start": 14,
            "line_end": 14,
            "expected_fingerprint": "not-the-current-hash",
            "fingerprint_algorithm": "sha256:source-lines-v1",
        },
    )
    assert changed.status_code == 200
    assert changed.json()["status"] == "changed"
    assert (isolated_session / "event_log.jsonl").read_text(encoding="utf-8") == ""
    assert (isolated_session / "job_queue.jsonl").read_text(encoding="utf-8") == ""


def test_citation_freshness_missing_source_is_unavailable_without_absolute_path(client: TestClient) -> None:
    response = client.post("/api/live/citation-freshness", json={"path": "Docs/does-not-exist.md"})

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "unavailable"
    assert body["path"] == "Docs/does-not-exist.md"
    assert str(Path.cwd()) not in json.dumps(body)


@pytest.mark.parametrize("unsafe_path", ["/etc/passwd", "../README.md", "corpus/../README.md", "README.md"])
def test_citation_freshness_rejects_unsafe_paths(client: TestClient, unsafe_path: str) -> None:
    response = client.post("/api/live/citation-freshness", json={"path": unsafe_path})

    assert response.status_code == 422


def test_citation_freshness_rejects_unsupported_extension(client: TestClient) -> None:
    response = client.post("/api/live/citation-freshness", json={"path": "evals/planner_slice/batch_eval.py"})

    assert response.status_code == 422

def test_retrieval_freshness_builder_states_are_lightweight() -> None:
    from apps.live_control_server.services.live_agent_loop import build_retrieval_freshness_decision

    packet = {
        "admitted_evidence": [{"text_excerpt": "secret excerpt", "path": "corpus/example.md"}],
        "rejected_evidence": [{"evidence": {"text_excerpt": "rejected excerpt"}}],
    }
    fresh = build_retrieval_freshness_decision(
        context_packet=packet,
    )
    assert fresh["schema"] == "dmb_retrieval_freshness_decision_v1"
    assert fresh["decision"] == "fresh_retrieval"
    assert fresh["used_fresh_retrieval"] is True
    assert fresh["used_thread_context"] is False
    assert fresh["admitted_evidence_count"] == 1
    assert fresh["rejected_evidence_count"] == 1
    serialized = json.dumps(fresh)
    assert "secret excerpt" not in serialized
    assert "rejected excerpt" not in serialized
    assert "prompt" not in serialized

    insufficient = build_retrieval_freshness_decision(
        context_packet={"admitted_evidence": [], "rejected_evidence": []},
    )
    assert insufficient["decision"] == "insufficient_grounding"
    assert insufficient["warnings"]


def test_session_lookup_has_no_graph_runtime_or_session_reuse():
    from inspect import signature
    from apps.live_control_server.services.live_agent_loop import process_live_query

    assert set(signature(process_live_query).parameters) == {
        "text", "base", "root", "request_manifest_path", "agent_thread_id",
    }


# Retired Graph requests are refused at the HTTP boundary.

_GRAPH_NESTED = {
    "schema": "dmb_agent_world_graph_query_context_request_v1",
    "world_id": "eldyrwild",
    "campaign_id": "longmont-c2",
    "focus": {"kind": "session", "session_id": "session-21"},
    "admissibility": "gm",
    "revision_pin": None,
}




@pytest.mark.parametrize("extra,status", [
    ({"query_backend": "hermes"}, 410),
    ({"query_backend": "hermes", "conversation_history": "HOSTILE_TRACE"}, 410),
    ({"hermes_session_pointer": "retired"}, 422),
    ({"hermes_session_id": "retired"}, 422),
    ({"query_backend": "other"}, 422),
])
def test_retired_query_never_reaches_live_work(client, monkeypatch, extra, status):
    from apps.live_control_server.routes import live

    for name in ("get_world_container", "session_dir", "load_session_packet", "process_live_query"):
        monkeypatch.setattr(live, name, lambda *a, **kw: pytest.fail("reached live work"))
    response = client.post("/api/live/query", json={
        "campaign_id": "longmont-c2", "session": 22, "text": "Weather 7.", **extra,
    })
    assert response.status_code == status
    assert "HOSTILE_TRACE" not in response.text


@pytest.mark.parametrize("backend", ["live", "hermes"])
@pytest.mark.parametrize("scope", ["campaign", "world", "selected_object"])
def test_graph_attached_live_query_retires_without_downstream_work(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, backend: str, scope: str
) -> None:
    from apps.live_control_server.routes import live as live_route

    def unexpected(*args: object, **kwargs: object) -> None:
        pytest.fail("Retired query reached session, storage, or runtime work")

    for name in ("session_dir", "load_session_packet", "get_world_container", "process_live_query"):
        monkeypatch.setattr(live_route, name, unexpected)

    token = "synthetic-retired-query-operator"
    monkeypatch.setenv("DMB_AGENT_GRAPH_AUTH_MODE", "local_operator")
    monkeypatch.setenv("DMB_AGENT_GRAPH_AUTH_ENVIRONMENT", "local")
    monkeypatch.setenv("DMB_AGENT_GRAPH_LOCAL_OPERATOR_TOKEN", token)
    context = {**_GRAPH_NESTED, "revision_pin": "rev:client-repeated"}
    campaign_id = "longmont-c2"
    if scope != "campaign":
        campaign_id = "elderwyld"
        context.update(world_id=campaign_id, scope_mode="world", campaign_id="")
    if scope == "selected_object":
        context["selected_node_id"] = "entity:tripod"

    response = client.post(
        "/api/live/query",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "campaign_id": campaign_id,
            "session": 22,
            "query_backend": backend,
            "text": "Where is Tripod?",
            "world_graph_context": context,
        },
    )
    assert response.status_code == 410
    assert response.json()["code"] == "legacy_live_graph_query_retired"


def test_malformed_graph_attached_live_query_precedes_authorization(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from apps.live_control_server.routes import live as live_route

    def unexpected(*args: object, **kwargs: object) -> None:
        pytest.fail("Malformed query reached authorization")

    monkeypatch.setattr(live_route, "enforce_native_graph_gm", unexpected)
    response = client.post(
        "/api/live/query",
        json={
            "campaign_id": "longmont-c2",
            "session": 22,
            "text": "Where is Tripod?",
            "world_graph_context": {**_GRAPH_NESTED, "world_id": ""},
        },
    )
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "world_graph_context", "world_id"]


def test_live_backend_rejects_non_empty_history(
    client: TestClient,
    isolated_session: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import apps.live_control_server.routes.live as live_routes

    monkeypatch.setattr(
        live_routes,
        "process_live_query",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            AssertionError("process_live_query must not run")
        ),
    )
    response = client.post(
        "/api/live/query",
        json={
            "campaign_id": "longmont-c2",
            "session": 22,
            "mode": "live",
            "query_backend": "live",
            "text": "follow-up",
            "conversation_history": [
                {"role": "user", "content": "prior"},
                {"role": "assistant", "content": "answer"},
            ],
        },
    )
    assert response.status_code == 422
    assert response.json()["code"] == "conversation_history_not_supported"


def test_live_backend_allows_null_or_empty_history(
    client: TestClient,
    isolated_session: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import apps.live_control_server.routes.live as live_routes

    calls = {"n": 0}

    def _ok(*args: Any, **kwargs: Any) -> dict[str, Any]:
        calls["n"] += 1
        return {
            "schema": "dmb_live_query_response_v1",
            "answer": "live-ok",
            "status": "ok",
            "mode": "live",
            "classification": {
                "intent": "note",
                "latency_mode": "instant",
                "event_type": "note",
            },
            "events_written": [],
            "jobs_queued": [],
            "next_suggestions": [],
            "diagnostics": {},
            "provenance": {"backend": "live", "runtime": "in_process"},
            "citations": [],
            "context_packet": None,
            "agent_thread_id": "t",
            "turn_id": "u",
        }

    monkeypatch.setattr(live_routes, "process_live_query", _ok)
    for history in (None, []):
        payload: dict[str, Any] = {
            "campaign_id": "longmont-c2",
            "session": 22,
            "mode": "live",
            "query_backend": "live",
            "text": "note",
        }
        if history is not None:
            payload["conversation_history"] = history
        response = client.post("/api/live/query", json=payload)
        assert response.status_code == 200
    assert calls["n"] == 2


# --- CUTOVER R.3: live-agent query context on the direct read path ----------

def _guard_retired_graph_imports(monkeypatch) -> None:
    """Fail closed if product code imports deleted Buddy graph packages."""
    import builtins

    real_import = builtins.__import__
    forbidden = (
        "graph_memory.kernel",
        "graph_memory.world_supergraph",
        "graph_memory.union_supergraph",
        "apps.live_control_server.integrations.buddy_files",
        "apps.live_control_server.integrations.dungeonmind_kernel",
    )

    def _guarded_import(name, globals=None, locals=None, fromlist=(), level=0):
        full = name
        if any(full == p or full.startswith(p + ".") for p in forbidden):
            raise AssertionError(f"legacy graph package must stay absent: import {full}")
        if name == "graph_memory" and fromlist:
            for item in fromlist:
                candidate = f"graph_memory.{item}"
                if any(candidate == p or candidate.startswith(p + ".") for p in forbidden):
                    raise AssertionError(
                        f"legacy graph package must stay absent: import {candidate}"
                    )
        return real_import(name, globals, locals, fromlist, level)

    monkeypatch.setattr(builtins, "__import__", _guarded_import)



def test_live_agent_query_context_executes_via_direct_dungeonmind_read(
    tmp_path, monkeypatch
):
    """The live-agent graph preflight dispatches to DungeonMind in cutover mode.

    ``resolve_agent_world_graph_query_context`` projects through the projection
    service with the production root; in ``dungeonmind`` authority mode that
    executes natively in DungeonMind. An import guard proves retired Buddy graph
    packages stay unimportable on this path.
    """
    import apps.live_control_server.config as live_config
    from apps.live_control_server.integrations.dungeonmind import (
        world_graph_reads as direct,
    )
    from apps.live_control_server.services.agent_world_graph_query_context import (
        AgentWorldGraphQueryContextRequest,
        resolve_agent_world_graph_query_context,
    )
    from dungeonmind.contracts.graph import PublishRevisionCommand
    from dungeonmind.infrastructure.memory import InMemoryWorldGraphRepository
    from tests._cutover_direct_dungeonmind_read_helpers import (
        CAMPAIGN_ONE,
        NOW,
        WORLD_ID as DIRECT_WORLD_ID,
        _FakeBundle,
        _payload,
        _receipt,
        _seed_sources,
    )

    world_graph = InMemoryWorldGraphRepository()
    published = world_graph.publish_revision(
        PublishRevisionCommand(
            world_id=DIRECT_WORLD_ID,
            parent_revision_id=None,
            expected_parent_revision_id=None,
            operation_ids=["op:live-agent-r3"],
            graph_schema="dm_union_graph_v6",
            graph_payload=_payload(),
            created_at=NOW,
        )
    )
    bundle = _FakeBundle(
        world_graph,
        _seed_sources(),
        _receipt(DIRECT_WORLD_ID, published.revision_id),
    )
    services = direct.direct_services_from_bundle(bundle, DIRECT_WORLD_ID)

    monkeypatch.setenv(
        live_config.WORLD_GRAPH_AUTHORITY_ENV, live_config.WORLD_GRAPH_AUTHORITY_DUNGEONMIND
    )
    monkeypatch.setenv(
        "DUNGEONMIND_WORLD_GRAPH_AUTHORITY_DATABASE_URL", "postgresql://unused"
    )
    monkeypatch.setenv("DUNGEONMIND_WORLD_GRAPH_ROOT", str(tmp_path / "graph-root"))
    monkeypatch.setattr(
        direct, "direct_services_from_config", lambda world_id: services
    )
    _guard_retired_graph_imports(monkeypatch)

    envelope = resolve_agent_world_graph_query_context(
        AgentWorldGraphQueryContextRequest(
            **{
                "schema": "dmb_agent_world_graph_query_context_request_v1",
                "world_id": DIRECT_WORLD_ID,
                "campaign_id": CAMPAIGN_ONE,
                "focus": {"kind": "none"},
                "admissibility": "gm",
            }
        ),
        outer_text="Where is the tavern?",
        outer_campaign_id=CAMPAIGN_ONE,
    )
    assert envelope["status"] == "ready"
    assert envelope["revision_id"] == published.revision_id
    assert envelope["is_head"] is True


def test_live_query_http_rejects_malformed_surface_context(
    client: TestClient,
    isolated_session: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A6: shape-invalid SurfaceContext is request validation, not semantic degrade."""
    import apps.live_control_server.routes.live as live_routes

    monkeypatch.setattr(
        live_routes,
        "process_live_query",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            AssertionError("process_live_query must not run for malformed surface_context")
        ),
    )
    base = {
        "campaign_id": "longmont-c2",
        "session": 22,
        "mode": "live",
        "query_backend": "hermes",
        "text": "What does Lysandra know about the swarm?",
        "world_graph_context": _GRAPH_NESTED,
    }
    # Missing required schema on nested surface_context.
    response = client.post(
        "/api/live/query",
        json={
            **base,
            "surface_context": {
                "surface_id": "plan",
                "campaign_id": "longmont-c2",
                "document_id": None,
                "session_number": 22,
                "pointers": [],
            },
        },
    )
    assert response.status_code == 422

    # Internal field name must not validate as the versioned schema key.
    response = client.post(
        "/api/live/query",
        json={
            **base,
            "surface_context": {
                "schema_": "dmb_agent_surface_context_request_v1",
                "surface_id": "plan",
                "campaign_id": "longmont-c2",
                "document_id": None,
                "session_number": 22,
                "pointers": [],
            },
        },
    )
    assert response.status_code == 422

    # Required pointers omitted.
    response = client.post(
        "/api/live/query",
        json={
            **base,
            "surface_context": {
                "schema": "dmb_agent_surface_context_request_v1",
                "surface_id": "plan",
                "campaign_id": "longmont-c2",
                "document_id": None,
                "session_number": 22,
            },
        },
    )
    assert response.status_code == 422


def test_live_query_http_rejects_surface_context_on_live_backend(
    client: TestClient,
    isolated_session: Path,
) -> None:
    """Live session queries cannot use authoring context."""
    response = client.post(
        "/api/live/query",
        json={
            "campaign_id": "longmont-c2",
            "session": 22,
            "mode": "live",
            "query_backend": "live",
            "text": "What does Lysandra know about the swarm?",
            "surface_context": {
                "schema": "dmb_agent_surface_context_request_v1",
                "surface_id": "plan",
                "campaign_id": "longmont-c2",
                "document_id": None,
                "session_number": 22,
                "pointers": [],
            },
        },
    )
    assert response.status_code == 422
    body = response.json()
    assert body.get("code") == "surface_context_unsupported"


def test_event_and_job_routes_read_only_their_logs(tmp_path, monkeypatch):
    from apps.live_control_server.routes import live

    monkeypatch.setattr(live, "session_dir", lambda: tmp_path)
    assert live.get_live_events(since=None) == {"events": []}
    assert live.get_live_jobs() == {"jobs": []}

    (tmp_path / "event_log.jsonl").write_text('{"id":"one"}\n{"id":"two"}\n')
    (tmp_path / "job_queue.jsonl").write_text('{"id":"job"}\n')
    assert live.get_live_events(since=None) == {"events": [{"id": "one"}, {"id": "two"}]}
    assert live.get_live_events(since="one") == {"events": [{"id": "two"}]}
    assert live.get_live_events(since="unknown") == {"events": []}
    assert live.get_live_jobs() == {"jobs": [{"id": "job"}]}


def test_surface_refresh_reads_each_artifact_once(isolated_session, monkeypatch):
    from apps.live_control_server.routes import live

    reads = []

    def count(reader):
        def read(path):
            reads.append(path.name)
            return reader(path)
        return read

    monkeypatch.setattr(session_store, "load_json", count(session_store.load_json))
    monkeypatch.setattr(session_store, "iter_jsonl", count(session_store.iter_jsonl))
    result = live.get_live_surface()

    assert reads == ["live_packet.json", "surface_layout.json", "event_log.jsonl", "job_queue.jsonl"]
    assert result["state"] == load_json(isolated_session / "current_state.json")
    assert result["catalog"] == load_json(isolated_session / "live_packet.json")["surface_catalog"]
    assert result["layout"] == load_json(isolated_session / "surface_layout.json")


def test_live_state_derivation_leaves_snapshot_bytes_untouched(isolated_session):
    path = isolated_session / "current_state.json"
    before = path.read_bytes()
    derived = session_store.derive_current_state(*session_store.load_session(isolated_session))

    assert path.read_bytes() == before
    refreshed = session_store.refresh_current_state(isolated_session)
    assert refreshed == load_json(path)
    assert {k: v for k, v in derived.items() if k != "generated_at"} == {
        k: v for k, v in refreshed.items() if k != "generated_at"
    }
