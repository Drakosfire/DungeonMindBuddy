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
    "evidence",
    [
        "direct",
        "unavailable",
        "finish",
        "clarify",
        "read_source",
        "invalid",
        "second",
        "third_read",
        "timeout",
        "propose",
        "correct",
    ],
)
def test_worker(evidence, application_state_dsn, monkeypatch, tmp_path, request):
    monkeypatch.setenv("DMB_ARTIFACT_DATA_ROOT", str(tmp_path / "artifacts"))
    (tmp_path / "artifacts").mkdir(mode=0o700)
    path = tmp_path / "Send"
    digest = sha256(pi._BUNDLE.read_bytes()).hexdigest()

    options = dict(
        expected_scheduler=digest,
        projection=True,
        registered_reads=True,
        single_loop=True,
        native_calls=True,
        max_reviews=2,
    )
    placement = evidence in ("propose", "correct")
    review = evidence not in ("direct", "unavailable") and not placement
    second = evidence in ("second", "third_read", "timeout")
    interrupted = evidence in ("invalid", "timeout")
    offered = {}
    if placement:
        from application_state.content.service import create_world_plan, commit_plan

        obj = create_world_plan(title="Harbor", world_id="managed")
        key = str(obj.work_object_id)
        obj, rev = commit_plan(
            key,
            "The pier is quiet.",
            expected_revision=obj.object_revision,
            expected_world_id="managed",
        )
        offered = dict(
            saved_origin=dict(
                work=dict(
                    kind="plan",
                    object_id=key,
                    expected_revision=obj.object_revision,
                    expected_revision_n=rev.revision_n,
                    expected_content_sha256=rev.content_sha256,
                )
            ),
            placement=evidence,
            writer_segments=[
                dict(
                    kind="proposal",
                    label="invented_idea",
                    text="A drowned bell rings in the harbor.",
                )
            ],
        )
    if review:
        from tests.page_fixtures import create_page_fixture, save_page

        for title, text in [
            *([("Highway", "Unused road.")] if evidence == "third_read" else []),
            *([("Meadow", "Unused evidence.")] if second else []),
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
            assistant_text=row.assistant_text,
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
            max_reviews=2,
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
                "plan" if review or placement else "workspace",
                "world_page" if review else "placement" if placement else evidence,
                request,
                retry_probe=check,
                review_move=evidence if review else None,
                message_override=(
                    "What did Névé hide?"
                    if review
                    else "Rewrite the selection."
                    if evidence == "propose"
                    else "Make that a warning instead."
                    if placement
                    else None
                ),
                **offered,
            )
    finally:
        pi._shutdown()
    summary = pc.verify(path, *args, **options)
    assert summary["events"][:2] == ["domain", "world"]
    assert summary["domain_provider_attempt_id"] != summary["opening_provider_attempt_id"]
    assert summary["domain"] == ("change" if placement else "imagine")
    assert len(summary["domain_probabilities"]) == 7
    assert summary["domain_probabilities"][summary["domain"]] == 1
    if evidence == "direct":
        from copy import deepcopy
        data = json.loads((path / "pi-capture.json").read_bytes())
        from evals.think_with_me.domain_capture import check_ledger
        import psycopg
        with psycopg.connect(application_state_dsn) as conn:
            (execution,) = conn.execute(
                "SELECT agent.reconstruct_plan_execution(turn_id, revision, attempt, graph_context_execution) "
                "FROM agent.turn WHERE turn_id=%s", (args[1]["turn_id"],)
            ).fetchone()
        events = execution["events"]
        check_ledger(summary, events)
        with pytest.raises(ValueError):
            check_ledger(summary, [e for e in events if e.get("domain_step") != "domain_v1"])
        changed = deepcopy(events)
        next(e for e in changed if e.get("domain_step") == "domain_v1")["envelope_sha256"] = "0" * 64
        with pytest.raises(ValueError):
            check_ledger(summary, changed)
        for label in ("digest", "identity", "link", "votes", "missing_action", "worker_menu"):
            altered = deepcopy(data)
            if label == "missing_action":
                altered["openings"].clear()
                altered["events"] = altered["events"][:1]
            elif label == "worker_menu":
                altered["events"][0]["menu"].append("write_document")
            elif label == "link":
                owner = altered["openings"][0]
                owner["link"] = json.dumps(dict(json.loads(owner["link"]), selected="run"))
            elif label == "votes":
                altered["domains"] *= 2
            elif label == "identity":
                altered["domains"][0]["provider"] = altered["openings"][0]["provider"]
            else:
                altered["domains"][0]["digest"] = "0" * 64
            copy = path.parent / label
            copy.mkdir()
            (copy / "pi-capture.json").write_text(json.dumps(altered))
            with pytest.raises(ValueError):
                pc.verify(copy, *args, **options)
    if not interrupted:
        capture = path / "pi-capture.json"
        record = json.loads(capture.read_bytes())
        assert record["writers"][0].pop("pi_direct") is True
        changed = path.parent / "changed"
        changed.mkdir()
        (changed / capture.name).write_text(json.dumps(record))
        with pytest.raises(ValueError, match="direct envelope"):
            pc.verify(changed, *args, **options)
    assert summary["invocation_count"] == 1
    assert summary["terminal_reason"] == ("interrupted" if interrupted else "written")
    assert len(summary["review_provider_attempt_ids"]) == int(review) + int(second)
    from evals.think_with_me.world_projection import loop_evidence

    loop_evidence(summary, "interrupted" if interrupted else "completed")
    from evals.think_with_me.world_projection import review_evidence

    observed = args[-1]["attempts"][0]["observations"]
    assert len(
        review_evidence(
            observed,
            summary,
            registered_reads=True,
            interrupted=interrupted,
            max_reviews=2,
        )
    ) == int(review) + int(second)
    with pytest.raises(ValueError, match="registered arm"):
        pc.verify(path, *args, **dict(options, registered_reads=False))
    if placement or review:
        from evals.buddy_benchmark.artifacts import immutable_save

        for name, data in zip(("request", "turn", "trace"), args):
            immutable_save(path, name, data)
    if review:
        assert summary["events"].count("review") == 1 + int(second)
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
    events = summary["events"][1:]
    assert events[-3:] == ["context", "write", "complete"]
    if placement:
        assert ("place" in events) == (evidence == "propose")
        assert summary["work"] == (
            "propose_adventure_edit" if evidence == "propose" else "discuss"
        )
    elif evidence == "direct":
        assert events == ["world", "context", "write", "complete"]
    else:
        assert events[:3] == ["world", "read", "choose"]
    assert summary["projected"]
    assert len(summary["writer_provider_attempt_ids"]) == 1
