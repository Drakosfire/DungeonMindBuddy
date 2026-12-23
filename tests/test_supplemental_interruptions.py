"""No dispatch. Verify null positions without changing the frozen schedule."""

import pytest

from evals.conversation_first import journey_review as review
from evals.think_with_me import journey_replay, supplemental_worlds


def test_null_review_is_only_a_terminal_prefix():
    pi = {"reviews": [{"response": '{"move":"finish"}'}, {}]}
    assert journey_replay.review_moves(pi, failed=True) == ["finish", None]
    with pytest.raises(KeyError):
        journey_replay.review_moves(pi)
    pi["reviews"].reverse()
    with pytest.raises(KeyError):
        journey_replay.review_moves(pi, failed=True)


def test_only_later_answer_is_read(tmp_path, monkeypatch):
    steps = list(supplemental_worlds.schedule("node")[0].values())[1]
    rows = [dict(key=s["key"], title=s["group"], prompt=s["message"],
                 answer=None if n == 0 else "reply", hard=["delivery_failure"] if n == 0 else [])
            for n, s in enumerate(steps[:2])]

    def consult(root, name, task, packet, schema, replay):
        assert list(packet) == ["1"]
        assert packet["1"]["dialogue"] == [[rows[0]["prompt"], None], [rows[1]["prompt"], "reply"]]
        return {"1": {"names": []}}, name

    monkeypatch.setattr(review, "consult", consult)
    grades, _, times = review.recall_read(tmp_path, rows)
    assert list(grades) == ["1"] and len(times) == 2
    rows[0]["hard"] = []
    with pytest.raises(ValueError, match="null answer"):
        review.recall_read(tmp_path, rows)


def test_interrupted_schedule_has_no_reader_credit(tmp_path, monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("No answer to grade")

    monkeypatch.setattr(review, "consult", unexpected)
    groups, _ = supplemental_worlds.schedule("node")
    rows, evidence = [], {}
    for group, steps in groups.items():
        for seq, s in enumerate(steps, 1):
            key, question = s["key"], s["message"]
            rows.append(dict(key=key, title=group, id=s["id"], prompt=question,
                             answer=None, hard=["delivery_failure"], assisted=False,
                             effectok=True, reads=[]))
            saved = dict(status="interrupted", conversation_id=group, turn_id=key,
                         user_text=question, assistant_text=None, sequence=seq,
                         client_turn_id=key, world_id="world")
            req = dict(turn_id=key, message=question, owner_scope=dict(world_id="world"))
            evidence[key] = dict(interrupted=True, origin=s["page"], reloadedBefore=s["reload"],
                                 review=dict(readAudit=True, stayedOnPage=True),
                                 capture=dict(request=req, saved=saved))

    assert len(rows) == 59
    checks = review.browser(evidence)
    assert all(not x["delivery"] and not x["verified"] for x in checks.values())
    grades, _, times = review.recall_read(tmp_path, rows[:52])
    assert not grades and not times
    report = review.recall_result(rows[:52], evidence, checks, grades)
    assert len(report["rows"]) == 52
    assert all(x["status"] == "fail" and x["reason"] == "delivery_failure" for x in report["rows"])
    readers, times = review.creative(tmp_path, rows[52:])
    assert not any(readers) and not times
    attribution, bridge = review.creative_result(rows[52:], evidence, checks, readers)
    assert len(attribution) == 4 and all(x["verdict"] == "fail" for x in attribution.values())
    assert len(bridge) == 3 and all(not x["pass_both"] for x in bridge.values())


def test_terminal_failed_writer_needs_correlated_usage():
    from evals.think_with_me import c3_capture

    provider = dict(provider="openai", model="gpt-6-luna", provider_attempt_id="writer")
    prompt = dict(provider, kind="prompt_reference", api_mode="responses", sequence=0)
    auth = dict(provider, kind="provider_call", outcome="authorized", sequence=1)
    failed = dict(auth, outcome="failed", sequence=2, input_tokens=18, output_tokens=3, duration_ms=10)
    attempt = dict(world_id="w", conversation_id="thread", turn_id="t", attempt=1,
                   capture_status="complete", terminal_status="interrupted")

    def check(events, supplemental=True):
        trace = dict(world_id="w", turn_id="t", attempts=[dict(attempt, observations=events)])
        return c3_capture.calls(trace, "w", "thread", "t", interrupted=True, supplemental=supplemental)

    events = [prompt, auth, failed]
    assert check(events)["writer"]["output_tokens"] == 3
    with pytest.raises(ValueError):
        check(events, False)
    for change in (dict(output_tokens=None), dict(duration_ms=-1), dict(provider_attempt_id="other")):
        with pytest.raises(ValueError):
            check([prompt, auth, dict(failed, **change)])
    with pytest.raises(ValueError):
        check([dict(prompt, api_mode="decision"), auth, failed])


def test_unrelated_interrupted_ledger(tmp_path):
    from evals.buddy_benchmark.artifacts import immutable_save as save

    save(tmp_path, "pi-verified", dict(opening_provider_attempt_id="a"))
    save(tmp_path, "context-trace", dict(body=dict(attempts=[{}])))
    save(tmp_path, "pi-capture", {})
    events = [dict(kind="native_retrieval_selected_v1", controller_attempt_id="b")]
    with pytest.raises(ValueError, match="opening ledger"):
        journey_replay.audit_loop(tmp_path, events, failed=True)


def test_observe_failed_send_from_files(tmp_path, monkeypatch):
    """The delivery check precedes observe. Isolate the join to the Pi proof."""
    from types import SimpleNamespace
    from evals.buddy_benchmark.artifacts import immutable_save as save
    from evals.think_with_me import journey_failure as f, supplemental_run as run

    d = tmp_path / "R02"
    step = dict(id=d.name, key="arc/R02", message="Who?", page="Home",
                group="arc", variant="standard")
    record = dict(world="world")
    vote = dict(status="observed", provider_attempt_id="opening", requested_work="discuss")
    selection = dict(kind="native_retrieval_selected_v1", event_id="event",
                     controller_attempt_id="opening", operation="finish_retrieval")
    turn = dict(turn_id="turn", user_text="Who?", assistant_text=None, lifecycle_status="interrupted")
    req = dict(message="Who?", turn_id="client")
    identity = dict(lifecycle_status="interrupted", opening_provider_attempt_id="opening",
                    scheduler=run.OPTIONS["expected_scheduler"], review_provider_attempt_ids=[],
                    writer_provider_attempt_ids=[], invocation_count=1, terminal_reason="interrupted",
                    steps=[], events=["failed"], projected=False, work="discuss")
    opening = dict(arm="candidate", turn_id="turn", loop=f.world_projection.loop_evidence(
        identity, "interrupted"), evidence_reviews=[], interrupted=True, vote=vote, requests=[])
    location = dict(name="Home")
    clean = dict(complete=True, events=[])
    save(tmp_path, "fixture", dict(record=record, steps=[step]))
    save(tmp_path, "final-effects", clean)
    save(tmp_path / "reopen", "db-effects", dict(before={}, after={}, changes={}))
    for name, value in {
        "delivery-failure": dict(status=503, turn_id="turn"),
        "history-before": {}, "history-after": dict(turns=[turn]), "request": req,
        "reload-evidence": dict(saved=turn, hard=["delivery_failure"]),
        "context-trace": dict(body=dict(attempts=[dict(observations=[])])),
        "attempt-rows": [dict(world_id="world", conversation_id="thread", client_turn_id="client",
                              turn_id="turn", status="interrupted", sequence=1)],
        "opening-evidence": opening, "pi-verified": identity, "pi-capture": {},
        "browser": dict(location=location, submission=req, assisted=False, reopened=False,
                        reopenedForReply=False),
        "session-ledger": dict(events=[selection]), "draft-exchanges": [],
        "browser-effects": clean, "arrival": dict(location=location, reload=False),
        "provider-calls": {"opening": {"input_tokens": 137}},
    }.items():
        save(d, name, value)
    monkeypatch.setattr(f.journey.Journey, "validate", lambda *args: None)
    monkeypatch.setattr(f.pi_pair, "replay", lambda *args, **kwargs: identity)
    monkeypatch.setattr(f.veto_projection, "attach", lambda *args, **kwargs: vote)
    monkeypatch.setattr(f.world_projection, "partial", lambda *args, **kwargs:
                        dict(interrupted=True, vote=vote, requests=[]))
    monkeypatch.setattr(journey_replay, "SurfaceNativeExecutionV1",
                        SimpleNamespace(model_validate=lambda ledger: None))
    monkeypatch.setattr(journey_replay, "remaining_writes", lambda path: {})
    evidence, row = journey_replay.observe(d, record, step, {})
    assert row["calls"] == [{"input_tokens": 137}]
    assert row["answer"] is row["visible"] is row["cost"] is row["usage"] is None
    assert evidence["interrupted"] and row["hard"] == ["delivery_failure"]
    save(d, "world-capture", {})
    with pytest.raises(ValueError, match="Contradictory"):
        journey_replay.observe(d, record, step, {})
