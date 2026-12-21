"""Isolated App and real local Pi. Only synthetic inference transports."""

import asyncio
import json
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


@pytest.mark.parametrize(
    "evidence", ["direct", "unavailable", "finish", "clarify", "read_source", "invalid"]
)
def test_worker(evidence, application_state_dsn, monkeypatch, tmp_path, request):
    monkeypatch.setenv("DMB_ARTIFACT_DATA_ROOT", str(tmp_path / "artifacts"))
    (tmp_path / "artifacts").mkdir(mode=0o700)
    path = tmp_path / "Send"
    digest = sha256(pi._BUNDLE.read_bytes()).hexdigest()

    options = dict(expected_scheduler=digest, projection=True, registered_reads=True)
    review = evidence not in ("direct", "unavailable")
    interrupted = evidence == "invalid"
    if review:
        from tests.page_fixtures import create_page_fixture, save_page

        for title, text in [
            (
                "Canals",
                "Névé hid the [silver bell](/build?documentId=22222222-2222-4222-8222-222222222222).",
            ),
            ("Forest", "The unhelpful first read."),
        ]:
            page = create_page_fixture(
                tmp_path,
                world_id="managed",
                campaign_id="managed",
                title=title,
                kind="worldbuilding_source",
                source_domain="worldbuilding",
                document_class="lore",
                authority_state="draft",
                visibility_state="internal",
            )
            save_page(tmp_path, page.document_id, text)

    def check(service, world, capture_pointer, request, post, **kw):
        raw = dict(
            request.model_dump(mode="json", by_alias=True),
            conversation_baseline=capture_pointer(),
            continuation=None,
        )
        with pc.observe(path, raw, **options):
            result = asyncio.run(post(stream=True))
        assert result.status_code == 200
        (row,) = service.list_turns(
            world, capture_pointer()["expected_active_conversation_id"]
        )
        attempts = service.list_context_trace_attempts(
            world_id=world, turn_id=row.turn_id
        )
        assert attempts[0].terminal_status == (
            "interrupted" if interrupted else "completed"
        )
        assert bool(row.assistant_text) != interrupted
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
        from evals.think_with_me import c3_capture as c3

        frames = [
            json.loads(line[5:])
            for line in result.text.splitlines()
            if line.startswith("data:")
        ]

        def accounting():
            return c3._accounting(
                frames[-1]["response"]["answer"]["trace"], raw["turn_id"]
            )

        inventory = c3.calls(
            trace,
            world,
            str(attempts[0].conversation_id),
            turn["turn_id"],
            interrupted=interrupted,
            accounting=None if interrupted else accounting,
        )
        assert inventory
        return raw, turn, trace

    monkeypatch.setattr(pi, "_IDLE", pi.LifoQueue(maxsize=2))
    try:
        with pc.bind_workers(expected_scheduler=digest):
            pi.prestart_worker()
            args = _world_discussion(
                application_state_dsn,
                monkeypatch,
                tmp_path,
                "plan" if review else "workspace",
                "world_page" if review else evidence,
                request,
                retry_probe=check,
                review_move=evidence if review else None,
                message_override="What did Névé hide?" if review else None,
            )
    finally:
        pi._shutdown()
    summary = pc.verify(path, *args, **options)
    assert len(summary["review_provider_attempt_ids"]) == int(review)
    from evals.think_with_me.world_projection import review_evidence

    observed = args[-1]["attempts"][0]["observations"]
    assert len(
        review_evidence(
            observed, summary, registered_reads=True, interrupted=interrupted
        )
    ) == int(review)
    with pytest.raises(ValueError, match="registered arm"):
        pc.verify(path, *args, **dict(options, registered_reads=False))
    if review:
        from evals.buddy_benchmark.artifacts import immutable_save

        for name, data in zip(("request", "turn", "trace"), args):
            immutable_save(path, name, data)
        assert summary["events"].count("review") == 1
        auth = next(e for e in observed if e.get("review_basis"))
        previous = [
            e for e in observed[: observed.index(auth)] if e["kind"] == "provider_call"
        ][-1]
        with monkeypatch.context() as out_of_order:
            out_of_order.setitem(previous, "sequence", auth["sequence"] + 1)
            with pytest.raises(ValueError, match="review timing"):
                pc.verify(path, *args, **options)
        auth["review_request_sha256"] = "1" * 64
        with pytest.raises(ValueError):
            pc.verify(path, *args, **options)
    if interrupted:
        assert not summary["writer_provider_attempt_ids"]
        return
    events = summary["events"]
    assert events[-3:] == ["context", "write", "complete"]
    if evidence == "direct":
        assert events == ["world", "context", "write", "complete"]
    else:
        assert events[:3] == ["world", "read", "choose"]
    assert summary["projected"]
    assert len(summary["writer_provider_attempt_ids"]) == 1
