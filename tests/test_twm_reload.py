"""Exercise both C3 display paths without sending a model request."""

import json
from types import SimpleNamespace
import pytest
from evals.think_with_me import c3_capture as capture, reload_evidence as delivery
from evals.buddy_benchmark.artifacts import immutable_save


def fixture(directory, arm, monkeypatch, before="Notice", after="Prose"):
    case = directory / "B01"
    prompt = delivery.messages()["B01"]
    binding = dict(turn_id="saved", conversation_id="thread", world_id="world")
    row = dict(
        **binding,
        sequence=1,
        user_text=prompt,
        assistant_text="Prose",
        lifecycle_status="completed",
    )
    history = dict(world_id="world", active_conversation_id="thread", turns=[row])
    request = dict(
        turn_id="client",
        client_thread_id="t",
        owner_scope={"world_id": "world"},
        surface={"surface_id": "plan"},
        message=prompt,
    )
    accounting = dict(
        provider="typesafe",
        requested_model="jev-1.14.0",
        response_model="jev-1.14.0",
        runtime_api_request_id="generationengine:key",
        usage=dict(status="reported", input_tokens=5, output_tokens=3),
        status="ok",
    )
    answer = dict(
        turn_id="client",
        client_thread_id="t",
        answer=dict(
            text="Prose",
            trace=dict(
                schema="dmb_agent_turn_trace_v1",
                turn_id="client",
                status="ok",
                model_calls=[accounting],
            ),
        ),
        surface=dict(request["surface"], status="resolved"),
        conversation=dict(conversation_id="thread"),
        owner_scope=dict(owner_id="world"),
    )

    def event(seq, kind="provider_call", **attrs):
        return dict(
            provider="typesafe",
            model="jev-1.14.0",
            provider_attempt_id="key",
            kind=kind,
            sequence=seq,
            **attrs,
        )

    trace = dict(
        **binding,
        attempts=[
            dict(
                **binding,
                attempt=1,
                capture_status="complete",
                terminal_status="completed",
                observations=[
                    event(0, "prompt_reference"),
                    event(1, outcome="authorized"),
                    event(2, outcome="response_received"),
                    event(
                        4,
                        outcome="response_received",
                        duration_ms=10,
                        input_tokens=5,
                        output_tokens=3,
                    ),
                ],
            )
        ],
    )
    clean = dict(complete=True, events=[])
    tables = {"agent.turn": [], "agent.turn_client_identity": []}
    start = {
        k + "/" + op: 0
        for k in tables
        for op in ["update", "insert", "delete", "truncate"]
    }
    changes = {k + "/insert": 1 for k in tables}
    end = start | changes

    def display(text):
        return dict(
            id="saved",
            message=prompt,
            reply=text,
            text=f"You\n{prompt}\nBuddy\n{text}\nTrace",
        )

    saved = row.copy()
    saved["status"] = saved.pop("lifecycle_status")
    for name, data in {
        "history-after": history,
        "request": request,
        "answer-http": dict(status=200, body=answer),
        "browser": dict(visibleTurn="saved", turns=[display(before)]),
        "attempt-rows": [
            dict(
                **binding,
                sequence=1,
                attempt=1,
                status="completed",
                client_turn_id="client",
                predecessor_id=None,
                successor_id=None,
            )
        ],
        "provider-calls": capture.calls(trace, "world", "thread", "saved"),
        "context-trace": {"body": trace},
        "app-before": tables,
        "app-after": tables,
        "browser-effects": clean,
        "db-effects": dict(before=start, after=end, changes=changes),
        "world-capture": dict(saved=saved, before={"text": before}),
    }.items():
        immutable_save(case, name, data)
    immutable_save(directory, "final-history", history)
    immutable_save(
        directory / "final-reload",
        "db-effects",
        dict(before=end, after=end, changes={}),
    )

    class Client:
        def get(self, *args, **kwargs):
            return SimpleNamespace(
                raise_for_status=lambda: SimpleNamespace(json=lambda: history)
            )

    def exchange(process, cmd):
        if "drain" in cmd:
            return {"effects": clean}
        if "snapshot" in cmd:
            return {"displays": [{"text": after}]}
        packet = cmd["verify"]
        assert delivery.load(directory, "final-effects") == clean
        return {"measurement": {"reloadMismatch": (before, after) != ("Prose", "Prose")}}

    monkeypatch.setattr(capture, "exchange", exchange)
    browser = dict(priorEffects=clean, turns=[display(after)])
    session = (SimpleNamespace(arm=arm), Client(), "route", None)
    capture.verify_reload(session, [case], browser, directory, "final-effects")
    return [("B01", prompt)]


@pytest.mark.parametrize("arm", ["control", "candidate"])
def test_verified_reload_is_preserved_as_hard_failure(tmp_path, monkeypatch, arm):
    group = fixture(tmp_path, arm, monkeypatch)
    delivery.finish_group(tmp_path, group, arm)
    event = delivery.load(tmp_path / "B01", "reload-evidence")
    assert (
        event["before"] != event["after"]
        and event["saved"]["assistant_text"] == "Prose"
    )
    assert delivery.load(tmp_path, "delivery")[0]["hard"] == ["reload_mismatch"]


@pytest.mark.parametrize(
    "path,field,bad",
    [
        ("final-history", "active_conversation_id", "other"),
        ("final-history", "turns", []),
        ("B01/provider-calls", "key", {}),
        ("B01/db-effects", "changes", {}),
        ("B01/browser-effects", "complete", False),
        ("final-effects", "complete", False),
        ("final-reload/db-effects", "changes", {"table": 1}),
    ],
)
def test_incomplete_group_stops(tmp_path, monkeypatch, path, field, bad):
    group = fixture(tmp_path, "control", monkeypatch)
    target = tmp_path / (path + ".json")
    obj = json.loads(target.read_bytes())
    obj[field] = bad
    target.write_text(json.dumps(obj))
    with pytest.raises(ValueError):
        delivery.finish_group(tmp_path, group, "control")
    assert not (tmp_path / "delivery.json").exists()


@pytest.mark.parametrize("same", [True, False])
def test_stable_control_checks_saved_prose_and_ignores_buttons(
    tmp_path, monkeypatch, same
):
    fixture(tmp_path, "control", monkeypatch)
    case = tmp_path / "B01"
    prior = delivery.load(case, "browser")
    prior["turns"][0]["reply"] = "Prose" if same else "Notice"
    (case / "browser.json").write_text(json.dumps(prior))
    prior["turns"][0]["text"] += " Debug"
    if same:
        assert not delivery.control_display(case, prior)
    else:
        assert delivery.control_display(case, prior)


def test_delivery_veto_cannot_be_averaged_away(tmp_path, monkeypatch):
    from evals.think_with_me import admission, scorecard
    from tests.test_think_with_me_score import fixture as all_turns, adopt

    data = all_turns()
    monkeypatch.setattr(
        scorecard, "audit_browser", lambda *_: {"unassisted_visible": True}
    )
    monkeypatch.setattr(scorecard, "audit_saved_pages", lambda *_: None)
    for i, group in enumerate(admission.schedule()):
        root = tmp_path / f"group-{i:02}"
        rows = []
        for k, _ in group:
            event = dict(turn_id=k, hard=["reload_mismatch"] if k == "B01" else [])
            immutable_save(root / k, "reload-evidence", event)
            rows.append(
                dict(
                    case=k,
                    turn_id=k,
                    hard=event["hard"],
                    evidence=delivery.binding(event),
                )
            )
        immutable_save(root, "delivery", rows)
    result = delivery.delivery_report(tmp_path, data, adopt(data))
    assert result["original"]["arc_pass"] and result["original"]["pairs_passed"] == 5
    assert result["delivery_hard"] == {"B01": ["reload_mismatch"]}
    assert not result["development_pass"]


@pytest.mark.parametrize("block", ["~~~text\nMove\n~~~", "    Move"])
def test_code_block_cannot_disappear(tmp_path, monkeypatch, block):
    fixture(tmp_path, "control", monkeypatch)
    case = tmp_path / "B01"
    text = "Prose\n\n" + block
    for name, update in [
        ("history-after", lambda x: x["turns"][0].update(assistant_text=text)),
        ("answer-http", lambda x: x["body"]["answer"].update(text=text)),
    ]:
        row = delivery.load(case, name)
        update(row)
        (case / (name + ".json")).write_text(json.dumps(row))
    shown = delivery.load(case, "browser")
    shown["turns"][0]["reply"] = "Prose Move"
    assert delivery.control_display(case, shown)
    shown["turns"][0]["reply"] = "Prose"
    assert delivery.control_display(case, shown)


@pytest.mark.parametrize("arm", ["control", "candidate"])
@pytest.mark.parametrize("before,after", [
    ("Prose", "Prose"), ("Notice", "Prose"), ("Prose", "Notice"),
    ("Notice", "Notice"), ("Notice", "Other"),
])
def test_group_closes_with_separate_delivery_verdict(tmp_path, monkeypatch, arm, before, after):
    group = fixture(tmp_path, arm, monkeypatch, before, after)
    delivery.finish_group(tmp_path, group, arm)
    expected = [] if before == after == "Prose" else ["reload_mismatch"]
    assert delivery.load(tmp_path, "delivery")[0]["hard"] == expected


def test_failed_snapshot_preserves_terminal_drain(tmp_path, monkeypatch):
    effects = {"complete": False, "events": [{"kind": "review"}]}
    failure = ValueError({"error": "missing prose", "effects": effects})

    def failed(*args):
        raise failure

    monkeypatch.setattr(capture, "capture_world_reload", failed)
    monkeypatch.setattr(capture, "exchange", lambda *_: pytest.fail("second drain"))
    session = (SimpleNamespace(arm="candidate"), None, None, None)
    with pytest.raises(ValueError) as raised:
        capture.verify_reload(session, [], {}, tmp_path, "final-effects")
    assert raised.value is failure
    assert delivery.load(tmp_path, "final-effects") == effects


def test_completed_reload_rechecks_both_reviews(tmp_path, monkeypatch):
    from tests.test_twm_c3 import review_series

    group = fixture(tmp_path, "candidate", monkeypatch, before="Prose")
    d = tmp_path / "B01"
    trace = delivery.load(d, "context-trace")
    answer = delivery.load(d, "answer-http")
    records = answer["body"]["answer"]["trace"]["model_calls"]
    for seq in (100, 110):
        review = review_series(seq)
        trace["body"]["attempts"][0]["observations"].extend(review)
        records.append(dict(
            provider="openai", requested_model="gpt-6-luna", response_model="gpt-6-luna",
            runtime_api_request_id="generationengine:" + review[0]["provider_attempt_id"],
            usage=dict(status="reported", input_tokens=43, output_tokens=5), status="ok",
        ))
    calls = capture.calls(
        trace["body"], "world", "thread", "saved", accounting=lambda: records, max_reviews=2
    )
    for name, data in [("context-trace", trace), ("answer-http", answer), ("provider-calls", calls)]:
        (d / (name + ".json")).write_text(json.dumps(data))
    with pytest.raises(ValueError, match="budget"):
        delivery.finish_group(tmp_path, group, "candidate")
    delivery.finish_group(tmp_path, group, "candidate", max_reviews=2)
    assert delivery.load(tmp_path, "delivery")[0]["hard"] == []
