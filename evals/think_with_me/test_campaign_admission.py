"""No provider or browser needed for the campaign overlay checks."""

from types import SimpleNamespace

import pytest

from evals.think_with_me import journey_replay, observed, supplemental_run as run


def test_schedule_and_baseline():
    groups, fixtures = run.worlds.schedule("node")
    assert len(groups) == 25 and sum(map(len, groups.values())) == 59
    assert run.digest([list(groups.items()), fixtures]) == run.ORIGINAL
    assert run.PRIOR["scheduler"] == run.PRODUCT["scheduler"] == observed.SCHEDULER
    gate = SimpleNamespace(digest=lambda p: run.sha256(p.read_bytes()).hexdigest())
    actual = {k: run.PRODUCT[k] for k in ("apps", "src")}
    actual.update(history="cold-continuous-controls-memory-bridge")
    frozen = dict(series="static", schedule=run.ORIGINAL)
    record, plan = run.registration(gate, actual, frozen)
    assert plan["baseline"] == record["baseline"] == "7c83d6d8efe614aca2eea7a8b02395de98e2e0e7"
    assert set(plan["changes"]) == {"apps", "src"}
    for key in ("apps", "src"):
        with pytest.raises(ValueError, match="Unexpected campaign product"):
            run.registration(gate, actual | {key: run.PRIOR[key]}, frozen)
    for diff in [dict(series="automation"), dict(schedule="changed")]:
        with pytest.raises(ValueError, match="Unregistered"):
            run.registration(gate, actual, frozen | diff)


@pytest.mark.parametrize("stop", ["replay", "audit", None])
def test_completion_requires_both_proofs(monkeypatch, tmp_path, stop):
    calls = []

    def step(name):
        calls.append(name)
        if name == stop:
            raise ValueError("missing evidence")

    worker = SimpleNamespace(args=SimpleNamespace(output=tmp_path), execute=lambda _: step("execute"))
    stack = SimpleNamespace(close=lambda: step("closed"))
    monkeypatch.setattr(journey_replay, "replay", lambda path: step("replay"))

    def audit(path, count, *, record_need):
        assert record_need is True
        assert path == tmp_path and count == 59
        step("audit")

    monkeypatch.setattr(observed, "audit", audit)
    if stop:
        with pytest.raises(ValueError, match="missing evidence"):
            run.finish(worker, None, stack)
    else:
        run.finish(worker, None, stack)
    assert calls == ["execute", "closed", "replay"] + ([] if stop == "replay" else ["audit"])


def test_installed_profile():
    for host in (SimpleNamespace(), SimpleNamespace(observations=SimpleNamespace(profile="drift"))):
        with pytest.raises(ValueError, match="installed World profile"):
            run.require_profile(host)
    run.require_profile(SimpleNamespace(observations=SimpleNamespace(profile=observed.RECORD_PROFILE)))


def test_missing_observer_stops_before_next_group(monkeypatch, tmp_path):
    steps = [dict(id="a", message="a"), dict(id="b", message="b")]
    calls = []
    stack = SimpleNamespace(close=lambda: calls.append("close"))
    worker = run.Run(None, SimpleNamespace(output=tmp_path), ({}, {}, {"one": steps, "two": steps}, {}), None)
    worker.first = stack, None, tmp_path, None, None, steps
    worker.open = lambda i: pytest.fail("opened next group")
    monkeypatch.setattr(run, "observe_group", lambda *args: calls.append("observed"))
    monkeypatch.setattr(run.worlds, "verify", lambda *args: calls.append("verified"))
    with pytest.raises(ValueError, match="Missing original Send"):
        worker.run_groups()
    assert calls == ["observed", "verified", "close"]


@pytest.mark.parametrize("origin", [None, "build", "plan", "play"])
def test_registered_profile_and_menu(origin):
    from uuid import uuid4
    import json
    from apps.live_control_server.services.world_experiment import Profile
    from application_state.agent_conversation import jev_retrieval_contract as c
    from evals.think_with_me.opening_transfer import _wire

    assert Profile.model_validate(observed.RECORD_MANIFEST).digest() == observed.RECORD_PROFILE
    assert Profile(version="world_experiment_v1").digest() == observed.PROFILE
    with pytest.raises(ValueError, match="installed World profile"):
        run.require_profile(SimpleNamespace(observations=SimpleNamespace(profile=observed.PROFILE)))
    edit = origin if origin in ("plan", "build") else None
    args = dict(request_id=uuid4(), parent_attempt_id=uuid4(), scope_sha256="0"*64,
                question="What about the earlier idea?", candidates=(), dialogue=[],
                source_authority_status="available", source_revision="offline", graph_revision=None,
                allowed_operations=("discover_more", "finish_retrieval"), world_opening_version="v4",
                source_scope="optional_v1", saved_origin=origin, draft_origin=edit,
                suggestion_origin=edit, result_format="proposal_v1" if edit else None,
                capabilities=("prepare_combat",) if edit == "plan" else ())
    req = dict(message=args["question"], surface=dict(surface_id=origin or "workspace"),
               origin_work={"saved": True} if origin else None)

    def wire(profile):
        parent = c.NativeRetrievalDecisionInputV2(**args, presentation=profile)
        return json.loads(_wire(c.prepare_decision(parent)))

    before, after = wire(None), wire(observed.RECORD_MANIFEST["opening"])
    with pytest.raises(ValueError, match="evidence question"):
        observed.verify_record_menu(req, before["questions"])
    observed.verify_record_menu(req, after["questions"])
    if edit:
        assert "requested_result" in after["questions"]
    for row in (before, after):
        row["questions"].pop("source_scope")
        for key in ("read_saved_work", "read_saved_work_and_source"):
            row["questions"]["requested_work"]["criteria"].pop(key, None)
    assert before == after
    bad = wire(observed.RECORD_MANIFEST["opening"])["questions"]
    bad["requested_work"]["criteria"]["read_saved_work"] = "wrong"
    with pytest.raises(ValueError, match="document scope"):
        observed.verify_record_menu(req, bad)


def test_writer_time_requires_actual_group_or_tie():
    import json
    from application_state.agent_conversation.response_prompt import session_time_component

    def body(rows, instructions):
        work = dict(completed_sessions=dict(records=rows))
        return dict(input=[dict(content=json.dumps(work))], instructions=instructions)

    newer = dict(session_group=1, ended_at="2026-03-01T00:00:00Z")
    older = dict(session_group=2, ended_at="2026-03-01T01:00:00+02:00")
    current = [older, newer, newer]
    tied = [newer, dict(older, ended_at="2026-03-01T01:00:00+01:00")]
    anchor = session_time_component(current).text
    tie = session_time_component(tied).text
    assert observed.verify_session_time(body(current, anchor)) == "anchor"
    assert observed.verify_session_time(body(tied, tie)) == "tie"
    assert observed.verify_session_time(body([newer], "")) == "none"
    for rows, text in ((current, tie), (current, anchor.replace("group 1", "group 2")),
                       (current, ""), (current, anchor + tie), (tied, anchor), ([], tie),
                       (current + [dict(older, session_group=1)], anchor)):
        with pytest.raises(ValueError, match="chronology"):
            observed.verify_session_time(body(rows, text))
