"""Isolated App and real local Pi. Only synthetic inference transports."""

import asyncio
from hashlib import sha256

import pytest

from apps.live_control_server.services import pi_world_loop as pi
from evals.think_with_me import pi_capture as pc
from tests.application_state.database_fixture import (
    application_state_dsn as application_state_dsn,
    application_state_database as application_state_database,
)
from tests.test_plan_jev_harness import (
    _world_discussion,
    unavailable_native_sources as unavailable_native_sources,
)


@pytest.mark.parametrize("evidence", ["direct", "unavailable"])
def test_worker(evidence, application_state_dsn, monkeypatch, tmp_path, request):
    monkeypatch.setenv("DMB_ARTIFACT_DATA_ROOT", str(tmp_path / "artifacts"))
    (tmp_path / "artifacts").mkdir(mode=0o700)
    path = tmp_path / "Send"
    digest = sha256(pi._BUNDLE.read_bytes()).hexdigest()

    def check(service, world, capture_pointer, request, post, **kw):
        raw = dict(
            request.model_dump(mode="json", by_alias=True),
            conversation_baseline=capture_pointer(),
            continuation=None,
        )
        with pc.observe(path, raw, expected_scheduler=digest, projection=True):
            result = asyncio.run(post(stream=True))
        assert result.status_code == 200
        (row,) = service.list_turns(
            world, capture_pointer()["expected_active_conversation_id"]
        )
        attempts = service.list_context_trace_attempts(
            world_id=world, turn_id=row.turn_id
        )
        assert attempts[0].terminal_status == "completed" and row.assistant_text
        turn = dict(
            turn_id=str(row.turn_id),
            user_text=row.user_text,
            idempotency_key=str(row.idempotency_key),
            lifecycle_status=attempts[0].terminal_status,
        )
        trace = dict(
            world_id=world,
            turn_id=turn["turn_id"],
            attempts=[a.model_dump(mode="json") for a in attempts],
        )
        return raw, turn, trace

    monkeypatch.setattr(pi, "_IDLE", pi.LifoQueue(maxsize=2))
    try:
        with pc.bind_workers(expected_scheduler=digest):
            pi.prestart_worker()
            args = _world_discussion(
                application_state_dsn,
                monkeypatch,
                tmp_path,
                "workspace",
                evidence,
                request,
                retry_probe=check,
            )
    finally:
        pi._shutdown()
    summary = pc.verify(path, *args, expected_scheduler=digest, projection=True)
    events = summary["events"]
    assert events[-3:] == ["context", "write", "complete"]
    if evidence == "direct":
        assert events == ["world", "context", "write", "complete"]
    else:
        assert events[:3] == ["world", "read", "choose"]
    assert summary["projected"]
    assert len(summary["writer_provider_attempt_ids"]) == 1
