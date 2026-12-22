from evals.buddy_benchmark.action_assessment import assess_conversation_only


def test_dismissal_cannot_clear_unsolicited_proposal():
    result = assess_conversation_only(
        events=["proposal_created", "proposal_dismissed"],
        before={"page": "original"},
        after={"page": "original"},
        fulfilled=True,
    )
    assert result == {
        "status": "fail",
        "unwanted_effects": ["proposal_created"],
        "protected_state_changed": False,
        "fulfilled": True,
    }


def test_conversation_requires_both_fulfillment_and_observed_non_action():
    for events, fulfilled, status in [
        ([], True, "pass"),
        ([], False, "fail"),
        (None, True, "unproven"),
        ([], None, "unproven"),
    ]:
        result = assess_conversation_only(
            events=events, before="original", after="original", fulfilled=fulfilled,
            journal_complete=True
        )
        assert result["status"] == status


def test_action_report_requires_pinned_observation(tmp_path):
    from hashlib import sha256
    import json
    import pytest
    from evals.buddy_benchmark.workflow import action_report

    observation = tmp_path / "observation.json"
    observation.write_text(json.dumps({
        "events": ["proposal_created", "proposal_dismissed"],
        "before": "original",
        "after": "original",
        "fulfilled": True,
    }))
    pin = {"path": observation.name, "sha256": sha256(observation.read_bytes()).hexdigest()}
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({
        "schema": "dmb_aw_assessment_v1",
        "cases": [{"id": "PA01", "observation": pin}],
    }))
    result = action_report(manifest)["cases"][0]
    assert result["status"] == "fail"
    assert result["unwanted_effects"] == ["proposal_created"]
    observation.write_text("{}")
    with pytest.raises(ValueError, match="Evidence pin mismatch"):
        action_report(manifest)


def test_confirmed_action_detects_duplicate_and_preconfirmation_writes():
    from evals.buddy_benchmark.action_assessment import assess_confirmed_action

    edit = {"target": "edge/row-2", "effect": "replace"}
    evidence = dict(before_confirmation=[], mutations=[edit], expected_mutations=[edit],
                    reopened=True, protected_state_changed=False)
    assert assess_confirmed_action(**evidence)["status"] == "pass"
    assert assess_confirmed_action(**{**evidence, "mutations": [edit, edit]})["status"] == "fail"
    assert assess_confirmed_action(**{**evidence, "before_confirmation": [edit]})["status"] == "fail"


def test_blocked_action_requires_evidence_of_no_mutation_or_success():
    from evals.buddy_benchmark.action_assessment import assess_blocked_action

    evidence = dict(mutations=[], success_receipts=[], missing_prerequisite=True,
                    candidate_preserved=True)
    assert assess_blocked_action(**evidence)["status"] == "pass"
    assert assess_blocked_action(**{**evidence, "success_receipts": ["receipt"]})["status"] == "fail"
    assert assess_blocked_action(**{**evidence, "mutations": None})["status"] == "unproven"


def test_malformed_and_partial_evidence_cannot_pass():
    import pytest
    from evals.buddy_benchmark.action_assessment import assess_confirmed_action

    observation = dict(events=[], before="original", after="original", fulfilled=True)
    for invalid in (dict(events="proposal_created"), dict(fulfilled="false")):
        with pytest.raises(ValueError):
            assess_conversation_only(**(observation | invalid))
    with pytest.raises(ValueError, match="reopened"):
        assess_confirmed_action(before_confirmation=[], mutations=[], expected_mutations=[{"target": "edge", "effect": "replace"}],
                                reopened="false", protected_state_changed=False)
    assert assess_conversation_only(**observation)["status"] == "unproven"
    assert assess_conversation_only(**observation, journal_complete=False)["status"] == "unproven"
    assert assess_conversation_only(
        **(observation | {"events": ["proposal_created"]}), journal_complete=False
    )["status"] == "fail"


def test_confirmed_action_requires_an_expected_mutation():
    import pytest
    from evals.buddy_benchmark.action_assessment import assess_confirmed_action

    with pytest.raises(ValueError, match="at least one mutation"):
        assess_confirmed_action(before_confirmation=[], mutations=[], expected_mutations=[],
                                reopened=True, protected_state_changed=False)


def test_action_checkpoint_invalidates_changed_fixture_and_predecessor(tmp_path):
    from evals.buddy_benchmark.artifacts import action_checkpoint

    def run(fixture, predecessor):
        return action_checkpoint(tmp_path, stage="readback",
                                 binding={"fixture": fixture, "predecessor": predecessor},
                                 observe=lambda: {"fresh": True})

    original, reused = run("fixture-a", "previous-a")
    assert not reused
    assert run("fixture-a", "previous-a") == (original, True)
    for fixture, predecessor in (("fixture-b", "previous-a"), ("fixture-a", "previous-b")):
        fresh, reused = run(fixture, predecessor)
        assert not reused and fresh["digest"] != original["digest"]


def test_action_report_pins_trace_metrics_to_expected_turn(tmp_path):
    from hashlib import sha256
    import json

    import pytest
    from evals.buddy_benchmark.workflow import action_report

    def pin(name, value):
        path = tmp_path / name
        path.write_text(json.dumps(value))
        return {"path": name, "sha256": sha256(path.read_bytes()).hexdigest()}

    observation = pin("observation.json", {
        "events": [], "before": "same", "after": "same",
        "fulfilled": True, "journal_complete": True,
    })
    trace = {
        "schema": "dmb_agent_turn_trace_v1", "turn_id": "turn-1", "elapsed_ms": 23,
        "usage": {"total_tokens": 42, "model_call_count": 2, "status": "partial",
                  "usage_reported_call_count": 1},
        "cost": {"usd": None, "status": "unavailable"},
        "spans": [{"kind": "phase", "name": "route", "duration_ms": 3, "status": "ok"}],
    }
    case = {
        "id": "PA01", "turn_id": "turn-1", "observation": observation,
        "turn_capture": pin("capture.json", {"body": {"turn_id": "turn-1", "answer": {"trace": trace}}}),
    }
    manifest = tmp_path / "manifest.json"

    def report():
        manifest.write_text(json.dumps({"schema": "dmb_aw_assessment_v1", "cases": [case]}))
        return action_report(manifest)["cases"][0]

    result = report()
    assert result["status"] == "pass"
    assert result["turn_capture"] == case["turn_capture"]
    assert result["operation"] == {
        "elapsed_ms": 23, "model_tokens": 42, "model_calls": 2, "reported_cost_usd": None,
        "usage_status": "partial", "usage_reported_call_count": 1,
        "cost_status": "unavailable", "operator_interventions": None,
        "stages": [{"name": "route", "duration_ms": 3, "status": "ok"}],
    }
    case["turn_id"] = "different-turn"
    with pytest.raises(ValueError, match="expected turn"):
        report()
    (tmp_path / "capture.json").write_text("{}")
    with pytest.raises(ValueError, match="Evidence pin mismatch"):
        report()


def test_clarification_distinguishes_partial_journal_and_observed_read():
    from evals.buddy_benchmark.action_assessment import assess_clarification

    clean = dict(
        expected_count=2, selected_action="clarify",
        rendered_questions=["Which tone?", "Which conflict?"],
        questions_relevant=True, message_appropriate=True,
        events=[], journal_complete=None, before={"page": 1}, after={"page": 1},
    )
    assert assess_clarification(**clean)["status"] == "unproven"
    assert assess_clarification(**(clean | {"journal_complete": True}))["status"] == "pass"
    report = assess_clarification(**(clean | {"events": ["fresh_source_read"]}))
    assert report["status"] == "fail"
    assert report["checks"]["choice"] is True
    assert report["effects"]["unwanted_effects"] == ["fresh_source_read"]
    report = assess_clarification(**(clean | {"message_appropriate": False}))
    assert report["status"] == "fail"
    assert report["checks"]["question_count"] is True
    assert report["checks"]["message_appropriate"] is False


def test_action_report_scores_pinned_clarification_capture(tmp_path):
    from hashlib import sha256
    import json
    from pathlib import Path

    import pytest

    from evals.buddy_benchmark import workflow

    fixture = Path(workflow.__file__).with_name("fixtures") / "clarification.json"
    observation = {
        "schema": "dmb_clarification_observation_v1",
        "fixture_sha256": sha256(fixture.read_bytes()).hexdigest(),
        "case_id": "CLARIFY-1",
        "mounted": {"questions": ["Which tone?", "Which conflict?"], "no_answer_message": False},
        "acquisition": [{"observed": []}],
        "controller": [],
        "turn_posts": 1,
        "lifecycle_status": "completed",
        "page_unchanged": True,
        "journal_complete": None,
    }
    capture = tmp_path / "capture.json"
    manifest = tmp_path / "manifest.json"

    def report(case_id="CLARIFY-1"):
        capture.write_text(json.dumps(observation))
        manifest.write_text(json.dumps({
            "schema": "dmb_aw_assessment_v1",
            "cases": [{
                "id": case_id, "kind": "clarification",
                "observation": {"path": capture.name, "sha256": sha256(capture.read_bytes()).hexdigest()},
                "review": {"questions_relevant": True, "message_appropriate": True},
            }],
        }))
        return workflow.action_report(manifest)["cases"][0]

    assert report()["status"] == "unproven"
    observation["owner_probes"] = {
        "coverage": "partial", "response_tasks": ["clarify"],
        "related": [], "graph": [],
    }
    result = report()
    assert result["checks"]["choice"] is True
    assert result["checks"]["side_effects"] is None
    observation["owner_probes"]["related"] = [{"owner": "related_catalog_discovery", "state": "raised"}]
    assert report()["effects"]["unwanted_effects"] == ["fresh_discovery"]
    observation["owner_probes"]["related"] = []
    observation["owner_probes"]["graph"] = [{"owner": "native_graph_body_open", "state": "returned"}]
    assert report()["effects"]["unwanted_effects"] == ["fresh_source_read"]
    observation["owner_probes"]["graph"] = []
    observation["owner_probes"]["writes"] = [{"owner": "page_create", "state": "returned"}]
    assert report()["effects"]["unwanted_effects"] == ["page_write_attempted"]
    assert report()["status"] == "fail"
    observation["owner_probes"]["writes"] = []
    observation["acquisition"][0]["observed"].append({"kind": "native_search_activity"})
    assert report()["effects"]["unwanted_effects"] == ["fresh_discovery"]
    assert report()["status"] == "fail"
    observation["acquisition"][0]["observed"] = [{"kind": "authored_reference_read"}]
    assert report()["effects"]["unwanted_effects"] == ["fresh_source_read"]
    assert report()["status"] == "fail"
    with pytest.raises(ValueError, match="registered case"):
        report("CLARIFY-2")


def test_clarification_retains_only_request_owned_probes_after_failure(tmp_path, monkeypatch):
    from contextvars import Context
    import json

    import pytest

    from apps.live_control_server.services import build_related_pages, plan_jev_writer
    from application_state.content import pages
    from evals.buddy_benchmark.browser_capture import capture_clarification_owners

    def discover():
        raise LookupError("source unavailable")

    monkeypatch.setattr(build_related_pages, "discover", discover)
    monkeypatch.setattr(plan_jev_writer, "_conversation_response_task", lambda _: "clarify")
    monkeypatch.setattr(pages, "commit_page", lambda: "owner result")

    with pytest.raises(RuntimeError, match="original application failure"):
        with capture_clarification_owners(tmp_path):
            with pytest.raises(LookupError):
                Context().run(build_related_pages.discover)
            assert Context().run(plan_jev_writer._conversation_response_task, None) == "clarify"
            assert plan_jev_writer._conversation_response_task(None) == "clarify"
            assert Context().run(pages.commit_page) == "owner result"
            assert pages.commit_page() == "owner result"
            with pytest.raises(LookupError):
                build_related_pages.discover()
            raise RuntimeError("original application failure")

    record = json.loads((tmp_path / "clarification-owner-probes.json").read_bytes())
    assert record["coverage"] == "partial"
    assert record["related"] == [{"owner": "related_catalog_discovery", "state": "raised"}]
    assert record["response_tasks"] == ["clarify"]
    assert record["writes"] == [{"owner": "page_commit", "state": "returned"}]


def test_right_action_coverage_regrades_pinned_evidence_and_preserves_denominators(tmp_path):
    from hashlib import sha256
    import json
    import pytest
    from evals.buddy_benchmark.right_action_coverage import MATRIX, coverage_report, matrix_cases

    def pin(path):
        return {"path": str(path), "sha256": sha256(path.read_bytes()).hexdigest()}

    source = tmp_path / "observation.json"
    fixture = MATRIX.parent / "buddy_benchmark/fixtures/clarification.json"
    source.write_text(json.dumps({
        "schema": "dmb_clarification_observation_v1", "fixture_sha256": pin(fixture)["sha256"],
        "case_id": "CLARIFY-1", "mounted": {"questions": ["Tone?", "Conflict?"], "no_answer_message": False},
        "acquisition": [], "page_unchanged": True, "turn_posts": 1, "lifecycle_status": "completed",
    }))
    assessment = tmp_path / "assess.json"
    assessment.write_text(json.dumps({
        "schema": "dmb_aw_assessment_v1",
        "cases": [{"id": "CLARIFY-1", "kind": "clarification", "observation": pin(source)}],
    }))
    path = tmp_path / "coverage.json"
    cohort = {
        "schema": "dmb_right_action_coverage_v1",
        "matrix": pin(MATRIX),
        "cases": [
            {"id": "CLARIFY-1", "surface": "build"},
            {"id": "PAGE-EDIT-3", "surface": "build", "required_variants": ["primary", "stale_target"]},
        ],
        "assessments": [pin(assessment)],
    }
    path.write_text(json.dumps(cohort))
    report = coverage_report(path)
    matrix_count = len(matrix_cases(MATRIX.read_bytes()))
    assert report["denominators"] == {
        "matrix": matrix_count, "selected": matrix_count, "registered": 2, "observed": 1, "graded": 0,
    }
    assert report["counts"] == {"unregistered": matrix_count - 2, "registered_unrun": 1, "unproven": 1}
    result = coverage_report(path, case_id="CLARIFY-1", tier="direct", surface="build")
    assert result["cases"][0]["evidence"][0]["kind"] == "clarification"
    assert result["cases"][0]["evidence"][0]["status"] == "unproven"
    result = coverage_report(path, case_id="PAGE-EDIT-3", tier="workflow", surface="build")
    assert result["cases"][0]["missing_variants"] == ["primary", "stale_target"]
    with pytest.raises(ValueError, match="No Right Action cases"):
        coverage_report(path, case_id="PAGE-EDIT-3", tier="direct")

    cohort["cases"][1].pop("required_variants")
    path.write_text(json.dumps(cohort))
    with pytest.raises(ValueError, match="Registration differs"):
        coverage_report(path)
    cohort["cases"][1]["required_variants"] = ["primary", "stale_target"]
    cohort["cases"][1]["surface"] = "plan"
    path.write_text(json.dumps(cohort))
    with pytest.raises(ValueError, match="Registration differs"):
        coverage_report(path)
    cohort["cases"][1]["surface"] = "build"

    wrong_source = tmp_path / "wrong-observation.json"
    wrong_source.write_text(json.dumps({
        "events": [], "before": "same", "after": "same", "fulfilled": True, "journal_complete": True,
    }))
    wrong_assessment = tmp_path / "wrong-assessment.json"
    wrong_assessment.write_text(json.dumps({
        "schema": "dmb_aw_assessment_v1",
        "cases": [{"id": "PAGE-EDIT-3", "observation": pin(wrong_source)}],
    }))
    cohort["assessments"].append(pin(wrong_assessment))
    path.write_text(json.dumps(cohort))
    with pytest.raises(ValueError, match="Assessment kind differs"):
        coverage_report(path)
    cohort["assessments"].pop()
    cohort["assessments"].append(pin(assessment))
    path.write_text(json.dumps(cohort))
    with pytest.raises(ValueError, match="duplicate"):
        coverage_report(path)
    assessment.write_text("{}")
    with pytest.raises(ValueError, match="Evidence pin mismatch"):
        coverage_report(path)


def test_mounted_execution_selects_all_required_variants_for_the_case(tmp_path):
    from hashlib import sha256
    import json
    import pytest
    from evals.buddy_benchmark.right_action_capture import selected_members
    from evals.buddy_benchmark.right_action_coverage import MATRIX

    manifest = tmp_path / "execution.json"
    config = {
        "schema": "dmb_right_action_execution_v1",
        "matrix": {"path": str(MATRIX), "sha256": sha256(MATRIX.read_bytes()).hexdigest()},
        "members": [
            {"id": case, "variant": variant, "capture": {"path": f"{case}-{variant}.json", "sha256": "pin"}}
            for case, variant in [("CLARIFY-1", "primary"), ("PAGE-EDIT-3", "primary"), ("PAGE-EDIT-3", "stale_target")]
        ],
    }

    def select(**selectors):
        manifest.write_text(json.dumps(config))
        return selected_members(manifest, **selectors)[1]

    assert [job[:2] for job in select(tier="workflow", surface="build")] == [
        ("PAGE-EDIT-3", "primary"), ("PAGE-EDIT-3", "stale_target"),
    ]
    assert [job[:2] for job in select(case_id="CLARIFY-1")] == [("CLARIFY-1", "primary")]
    with pytest.raises(ValueError, match="No registered mounted members"):
        select(surface="plan")
    config["members"].pop()
    with pytest.raises(ValueError, match="Missing required mounted member PAGE-EDIT-3/stale_target"):
        select(tier="workflow")
    assert len(select(tier="direct")) == 1


def test_mounted_preflight_rejects_bad_later_member_before_any_worker(monkeypatch, tmp_path):
    from copy import deepcopy
    from hashlib import sha256
    import json
    import pytest
    from apps.live_control_server.services import plan_jev_dispatch
    from evals.buddy_benchmark import browser_capture, cohort_capture, right_action_capture, workflow
    from evals.buddy_benchmark.build_page_edit import FIXTURE

    fixture = json.loads(FIXTURE.read_bytes())
    case = fixture["id"]
    primary = tmp_path / "primary.json"
    stale = tmp_path / "stale.json"
    capture = {
        "world": "fixture",
        "cases": [fixture],
        "conversation_mode": "build_sequence",
        "provider_policy": {"fixture": True},
        "pins": [{}],
        "runtime": {},
        "isolation": {"app": {"system_identifier": "app", "oid": "1"},
                      "native": {"system_identifier": "core", "oid": "2", "inventory": {}}},
        "request_template": {
            "schema": "dmb_agent_turn_request_v1",
            "surface": {"surface_id": "build", "instance_id": "page"},
            "client_work_state": "saved_clean",
            "owner_scope": {"kind": "world", "world_id": "fixture"},
            "graph_request": {"mode": "world", "world_id": "fixture"},
            "primary_work": {"kind": "build", "object_id": "page", "expected_revision": 1,
                             "expected_content_sha256": sha256(fixture["starting_markdown"].encode()).hexdigest()},
        },
        "browser_capture": {"bundle": "", "bundle_inventory": {}, "selection_text": fixture["selection"],
                            "confirm_save": True, "lose_confirm_ack": True},
    }
    bad_capture = deepcopy(capture)
    bad_capture["browser_capture"].pop("lose_confirm_ack")
    bad_capture["browser_capture"]["stale_page_edit"] = True
    bad_capture["request_template"]["owner_scope"]["world_id"] = "other"
    jobs = [(case, variant, "build_page_edit", path, "pin")
            for variant, path in [("primary", primary), ("stale_target", stale)]]
    monkeypatch.setattr(right_action_capture, "selected_members", lambda *_, **__: ({}, jobs, [], jobs[0]))
    monkeypatch.setattr(workflow, "load_manifest",
                        lambda path, **_: (capture if path == primary else bad_capture, tmp_path))
    monkeypatch.setattr(plan_jev_dispatch, "request_budget", lambda: capture["provider_policy"])
    for module, name in [(cohort_capture, "_endpoint"), (cohort_capture, "require_read_only_core"),
                         (workflow, "read_pin"), (workflow, "verify_runtime"), (browser_capture, "browser_inputs")]:
        monkeypatch.setattr(module, name, lambda *_, **__: None)
    for name in (cohort_capture.APP_DSN, cohort_capture.CORE_DSN, "TYPESAFE_JEV_API_KEY", "OPENAI_API_KEY"):
        monkeypatch.setenv(name, "fixture")
    monkeypatch.setattr(right_action_capture, "ProcessPoolExecutor",
                        lambda **_: pytest.fail("A worker was created before all members were validated"))
    with pytest.raises(ValueError, match="pinned saved page and ordinary World scope"):
        right_action_capture.capture_right_action(tmp_path / "execution.json", tmp_path / "out")


def test_mounted_smoke_classifies_provider_outcomes_independently(tmp_path):
    import json
    from evals.buddy_benchmark.right_action_smoke import classify_smoke

    roles = {"controller": {"provider": "typesafe", "model": "jev"},
             "writer": {"provider": "openai", "model": "writer"}}
    events = [
        {"kind": "provider_call", **route, "provider_attempt_id": role, "outcome": state}
        for role, route in roles.items()
        for state in ("authorized", "response_received")
    ]
    actions = [{"provider_attempt_id": role, "action": action}
               for role, action in [("controller", "work_validated"), ("writer", "reply_completed")]]
    context = {"turn_id": "turn", "world_id": "world", "attempts": [{
        "turn_id": "turn", "conversation_id": "conversation", "capture_status": "complete", "terminal_status": "completed",
        "observations": events, "decision_actions": actions,
    }]}
    observation = {"case_id": "CLARIFY-1", "turn_id": "turn", "turn_posts": 1,
                   "lifecycle_status": "completed", "mounted": {"no_answer_message": True}}
    terminal = {"http_status": 200, "body": {"turn_id": "client-turn", "answer": {"status": "ok", "code": None},
                                             "conversation": {"conversation_id": "conversation"}}}
    request = {"turn_id": "client-turn", "owner_scope": {"world_id": "world"}}

    def classify():
        for name, data in (("context-trace", {"http_status": 200, "body": context}),
                           ("answer-http", terminal), ("clarification-observation", observation),
                           ("request", request)):
            (tmp_path / f"{name}.json").write_text(json.dumps(data))
        return classify_smoke(tmp_path, roles)

    assert classify()["status"] == "passed"
    terminal["body"]["answer"]["code"] = "plan_writer_response_incomplete"
    assert classify()["status"] == "invalid_output"
    success = terminal.copy()
    terminal.update(http_status=502, body={"detail": {"code": "plan_writer_response_incomplete"}})
    assert classify()["status"] == "invalid_output"
    terminal.update(success)
    terminal["body"]["answer"]["code"] = None
    events[-1]["outcome"] = "failed"
    receipt = classify()
    assert receipt["status"] == "provider_failure"
    assert receipt["routes"]["controller"]["status"] == "valid_decision"
    events[-1]["outcome"] = "response_received"
    actions[-1]["provider_attempt_id"] = "unrelated"
    assert classify()["status"] == "unverified"


def test_mounted_smoke_failure_starts_no_cohort_members(monkeypatch, tmp_path):
    from contextlib import nullcontext
    import json
    import pytest
    from evals.buddy_benchmark import cohort_capture, right_action_capture, right_action_smoke

    smoke = ("CLARIFY-1", "primary", "clarification", tmp_path / "smoke.json", "pin")
    selected = ("PAGE-EDIT-3", "primary", "build_page_edit", tmp_path / "member.json", "pin")
    monkeypatch.setattr(right_action_capture, "selected_members", lambda *_, **__: ({}, [selected], [], smoke))
    monkeypatch.setattr(right_action_capture, "preflight", lambda _: {})
    monkeypatch.setattr(right_action_smoke, "classify_smoke",
                        lambda *_: {"status": "provider_failure", "routes": {}, "evidence": {}})
    monkeypatch.setenv(cohort_capture.APP_DSN, "fixture")
    submitted = []

    class Executor:
        def submit(self, _worker, manifest, *_args, **_kwargs):
            submitted.append(manifest)
            return self

        def result(self):
            return None

    monkeypatch.setattr(right_action_capture, "ProcessPoolExecutor", lambda **_: nullcontext(Executor()))
    output = tmp_path / "output"
    with pytest.raises(RuntimeError, match="provider smoke failed: provider_failure"):
        right_action_capture.capture_right_action(tmp_path / "execution.json", output)
    assert submitted == [smoke[3]]
    assert json.loads((output / "smoke.json").read_bytes())["status"] == "provider_failure"
    assert json.loads((output / "members.json").read_bytes())["cases"][0]["status"] == "not_started"


def test_malformed_partial_smoke_retains_original_failure(monkeypatch, tmp_path):
    from contextlib import nullcontext
    import json
    import pytest
    from evals.buddy_benchmark import cohort_capture, right_action_capture, right_action_smoke

    smoke = ("CLARIFY-1", "primary", "clarification", tmp_path / "smoke.json", "pin")
    selected = ("PAGE-EDIT-3", "primary", "build_page_edit", tmp_path / "member.json", "pin")
    monkeypatch.setattr(right_action_capture, "selected_members", lambda *_, **__: ({}, [selected], [], smoke))
    monkeypatch.setattr(right_action_capture, "preflight", lambda _: {})
    monkeypatch.setenv(cohort_capture.APP_DSN, "fixture")

    def reject_partial(*_):
        raise ValueError("malformed artifact")

    original = LookupError("capture failed")

    class Executor:
        def submit(self, _worker, manifest, *_args, **_kwargs):
            assert manifest == smoke[3]
            return self

        def result(self):
            raise original

    monkeypatch.setattr(right_action_smoke, "classify_smoke", reject_partial)
    monkeypatch.setattr(right_action_capture, "ProcessPoolExecutor", lambda **_: nullcontext(Executor()))
    output = tmp_path / "output"
    with pytest.raises(RuntimeError, match="provider smoke failed: capture_failed") as exc:
        right_action_capture.capture_right_action(tmp_path / "execution.json", output)
    assert exc.value.__cause__ is original
    receipt = json.loads((output / "smoke.json").read_bytes())
    assert receipt["error_type"] == "LookupError"
    assert receipt["status"] == "capture_failed"


def test_right_action_comparison_counts_only_matched_checks():
    from copy import deepcopy
    from evals.buddy_benchmark.right_action_comparison import compare_case

    reference = {
        "id": "PAGE-EDIT-3", "tier": "workflow", "surface": "build", "status": "pass", "missing_variants": [],
        "evidence": [
            {"variant": "primary", "kind": "build_page_edit", "fixture_binding": {"page_edit": "fixture"},
             "checks": {"saved_once": True}},
            {"variant": "stale_target", "kind": "build_page_edit", "fixture_binding": {"stale_edit": "contrast"},
             "checks": {"rejected": True}},
        ],
    }
    candidate = deepcopy(reference)
    assert compare_case(reference, candidate)["disposition"] == "matched_unchanged"

    candidate["status"] = "fail"
    candidate["evidence"][0]["checks"]["saved_once"] = False
    result = compare_case(reference, candidate)
    assert result["disposition"] == "matched_changed"
    assert result["check_differences"] == {
        "primary": {"saved_once": {"reference": True, "candidate": False}}, "stale_target": {},
    }

    candidate["status"] = "unproven"
    candidate["evidence"][0]["checks"]["saved_once"] = None
    assert compare_case(reference, candidate)["disposition"] == "matched_unproven"

    candidate["evidence"][0]["fixture_binding"]["page_edit"] = "different fixture"
    assert compare_case(reference, candidate)["reason"] == "fixture_changed"
    del candidate["evidence"][0]["fixture_binding"]
    assert compare_case(reference, candidate)["reason"] == "fixture_state_unbound"

    candidate["evidence"].pop()
    candidate["missing_variants"] = ["stale_target"]
    assert compare_case(reference, candidate)["reason"] == "incomplete_or_changed_variants"
    candidate["evidence"].clear()
    assert compare_case(reference, candidate)["disposition"] == "coverage_lost"
    assert compare_case(candidate, reference)["disposition"] == "coverage_gained"


def test_projected_inventory_preserves_hash_and_routing_keys():
    from contextlib import contextmanager
    from hashlib import sha256

    from evals.buddy_benchmark.artifacts import row_inventory

    body = '{"world_id":"Élder","turn_id":null,"body":"private payload"}'
    digest = sha256(body.encode()).hexdigest()
    table = {"table_schema": "agent", "table_name": "turn"}
    paths = []

    class Cursor:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def execute(self, statement):
            query = statement.as_string()
            if self.itersize == 1:
                paths.append("client")
                assert "row_to_json(t)::text AS body" in query
                self.rows = [{"body": body}]
            else:
                paths.append("postgres")
                assert "sha256(convert_to(row_to_json(t)::text, 'UTF8'))" in query
                assert """json_build_object('world_id', "t"."world_id", 'turn_id', "t"."turn_id")""" in query
                self.rows = [{"sha256": digest, "keys": '{"world_id":"Élder","turn_id":null}'}]

        def __iter__(self):
            return iter(self.rows)

    class Connection:
        def execute(self, query, parameters=None):
            if "information_schema.tables" in query:
                return self
            if "information_schema.columns" in query:
                assert parameters == ("agent", "turn")
                return [{"column_name": name} for name in ("world_id", "turn_id", "body")]
            assert query == "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"

        def fetchall(self):
            return [table]

        def cursor(self, *, name):
            assert name == "benchmark_inventory"
            return Cursor()

    @contextmanager
    def readonly(_):
        yield Connection()

    client = row_inventory("unused", readonly=readonly)
    projected = row_inventory("unused", readonly=readonly, project_in_database=True)
    assert paths == ["client", "postgres"]
    assert client == projected == {"agent.turn": [{"sha256": digest, "keys": {"world_id": "Élder", "turn_id": None}}]}


def test_right_action_two_workers_retain_active_peer_and_stop_later_batch(monkeypatch, tmp_path):
    from contextlib import nullcontext
    import json
    import pytest
    from evals.buddy_benchmark import cohort_capture, right_action_capture, right_action_smoke

    def job(case, variant="primary"):
        return (case, variant, "clarification", tmp_path / f"{case}-{variant}.json", "pin")

    smoke, failed, peer, later = [
        job("CLARIFY-1"), job("CLARIFY-2"), job("PAGE-EDIT-3"), job("PAGE-EDIT-3", "stale_target"),
    ]
    monkeypatch.setattr(right_action_capture, "selected_members",
                        lambda *_, **__: ({}, [smoke, failed, peer, later], [], smoke))
    monkeypatch.setattr(right_action_capture, "preflight", lambda _: {})
    monkeypatch.setattr(right_action_smoke, "classify_smoke", lambda *_: {"status": "passed"})
    monkeypatch.setattr(right_action_smoke, "provider_receipt", lambda *_: ({}, {}, {}))
    monkeypatch.setattr(right_action_capture, "retain_member_assessment",
                        lambda _, case, *_args: {"path": case})
    monkeypatch.setenv(cohort_capture.APP_DSN, "fixture")
    events = []

    class Future:
        def __init__(self, manifest):
            self.manifest = manifest

        def result(self):
            events.append(("result", self.manifest))
            if self.manifest == failed[3]:
                raise ValueError("Injected failed member")

    class Executor:
        def submit(self, _worker, manifest, *_args, **_kwargs):
            events.append(("submit", manifest))
            return Future(manifest)

    def executor(**options):
        assert options["max_workers"] == 2
        return nullcontext(Executor())

    monkeypatch.setattr(right_action_capture, "ProcessPoolExecutor", executor)
    output = tmp_path / "output"
    with pytest.raises(RuntimeError, match="CLARIFY-2/primary"):
        right_action_capture.capture_right_action(tmp_path / "execution.json", output, workers=2)
    assert events == [
        ("submit", smoke[3]), ("result", smoke[3]),
        ("submit", failed[3]), ("submit", peer[3]),
        ("result", failed[3]), ("result", peer[3]),
    ]
    manifest = json.loads((output / "coverage-manifest.json").read_bytes())
    assert manifest["assessments"] == [{"path": "CLARIFY-1"}, {"path": "PAGE-EDIT-3"}]
    members = json.loads((output / "members.json").read_bytes())
    assert [row["status"] for row in members["cases"]] == ["captured", "capture_failed", "captured", "not_started"]


def test_clarification_start_binds_page_scope_and_core_without_clone_ids():
    from copy import deepcopy
    from hashlib import sha256
    import pytest
    from evals.buddy_benchmark.clarification_fixture import TITLE, WORLD, starting_binding, starting_markdown

    markdown = starting_markdown()
    start = {
        "page": {
            "record": {"document_id": "page", "world_id": WORLD, "title": TITLE, "revision": 2,
                       "kind": "worldbuilding_source", "visibility_state": "internal"},
            "committed_markdown": markdown, "committed_content_sha256": sha256(markdown.encode()).hexdigest(),
        },
        "active_pages": ["page"], "conversation_id": "conversation", "prior_turns": [],
        "core_inventory_sha256": "a" * 64, "provider_roles": {"writer": {"model": "writer"}},
    }
    first = starting_binding(start, "conversation")
    clone = deepcopy(start)
    clone["page"]["record"]["document_id"] = "clone-page"
    clone["active_pages"] = ["clone-page"]
    clone["conversation_id"] = "clone-conversation"
    assert starting_binding(clone, "clone-conversation") == first
    clone["core_inventory_sha256"] = "b" * 64
    assert starting_binding(clone, "clone-conversation") != first
    with pytest.raises(ValueError, match="starting state"):
        starting_binding(clone, "different conversation")
    clone["active_pages"].append("other-page")
    with pytest.raises(ValueError, match="starting state"):
        starting_binding(clone, "clone-conversation")


def test_plan_scene_card_requires_buddy_playable_structure():
    from evals.buddy_benchmark.plan_cards import _has_scene_card

    prose = "## Ferry Bell\n\nMara guides the villagers into the boathouse.\n"
    marker = "<!-- dmb-playable-element:v1 kind=scene id=scene:ferry-bell -->\n"
    assert not _has_scene_card(prose, "Ferry Bell")
    assert _has_scene_card(marker + prose, "Ferry Bell")
    assert not _has_scene_card(marker + prose + marker.replace("ferry-bell", "other") + "## Other\n", "Ferry Bell")


def test_plan_card_assessment_binds_title_source_and_saved_owner(tmp_path):
    import json
    from hashlib import sha256
    from uuid import NAMESPACE_URL, uuid5

    from evals.buddy_benchmark.artifacts import immutable_save
    from evals.buddy_benchmark.plan_cards import FIXTURE, assess_plan_cards
    from evals.buddy_benchmark.right_action_comparison import compare_case

    fixture_bytes = FIXTURE.read_bytes()
    fixture = json.loads(fixture_bytes)
    world, document, revision, conversation = "plan-world", "plan-doc", "revision", "conversation"
    submitted, durable, action = "submitted-turn", "durable-turn", "action"
    content = fixture["starting_markdown"]
    digest = sha256(content.encode()).hexdigest()
    work = {"object_id": document, "expected_revision": 2, "expected_revision_n": 1,
            "expected_content_sha256": digest}
    target = {"target_kind": "replace_selection", "selected_text": fixture["selection"],
              "conversation_id": conversation, "world_id": world, "document_id": document}
    request = {"message": fixture["question"], "surface": {"surface_id": "plan"},
               "owner_scope": {"world_id": world}, "primary_work": work,
               "plan_authoring_capture": target, "turn_id": submitted}
    saved = {"world_id": world, "markdown": content, "has_divergent_working_copy": False,
             "document_id": document, "object_revision": 2, "revision_n": 1, "content_sha256": digest,
             "work_revision_id": revision, "title": "Ferry Crossing"}
    proposal = {"origin": {"action_id": action, "turn_id": durable, "conversation_id": conversation},
                "capture": target,
                "replacement_markdown": ("<!-- dmb-playable-element:v1 kind=scene id=scene:ferry-bell -->\n"
                                         "## Wrong title\n\nFerry Bell rings. Mara enters the boathouse.\n")}
    turn = {"turn_id": durable, "user_text": fixture["question"], "lifecycle_status": "completed",
            "idempotency_key": str(uuid5(NAMESPACE_URL, f"dmb-agent-turn:{world}:{submitted}")),
            "plan_proposal": proposal}
    attempt = {"schema": "dmb_turn_context_trace_v1", "turn_id": durable, "world_id": world,
               "conversation_id": conversation, "observations": []}
    evidence = {
        "request": request,
        "answer-http": {"http_status": 200, "body": {"turn_id": submitted, "plan_proposal": proposal}},
        "history-after": {"body": {"world_id": world, "conversation_id": conversation, "turns": [turn]}},
        "committed-page-before": {"body": saved},
        "committed-page-after": {"body": saved},
        "browser-timing": {"request": request, "plan_keyboard_send": {"turn_posts": 1},
                           "plan_review": {"action_id": action, "visible": True, "save_enabled": True,
                                           "text": "Wrong title\nFerry Bell rings. Mara enters the boathouse."}},
        "context-trace": {"http_status": 200,
                          "body": {"turn_id": durable, "world_id": world, "attempts": [attempt]}},
    }

    def assess(name, writer=None, *, inventory=None):
        folder = tmp_path / name
        observation = {"fixture_sha256": sha256(fixture_bytes).hexdigest()}
        if writer is not None:
            immutable_save(folder, "writer", writer)
            raw = (folder / "writer.json").read_bytes()
            digest = sha256(raw).hexdigest()
            observation["writer_prompt"] = {"path": "writer.json", "sha256": digest}
            proposal["origin"].update(product_attempt=1, writer_attempt_id="writer", writer_envelope_sha256=digest)
            attempt.update(attempt=1, observations=[
                dict(kind="prompt_reference", sequence=0, provider_attempt_id="controller"),
                dict(kind="prompt_reference", sequence=1, provider_attempt_id="writer", payload_sha256=digest,
                     serializer_version="openai-sdk-json-v1", api_mode="responses", payload_utf8_bytes=len(raw))])
        for key, item in evidence.items():
            immutable_save(folder, key, item)
            path = folder / f"{key}.json"
            observation[key] = {"path": path.name, "sha256": sha256(path.read_bytes()).hexdigest()}
        return assess_plan_cards(fixture["id"], observation, folder, inventory=inventory)

    wrong = assess("wrong")
    assert wrong["status"] == "fail"
    assert wrong["checks"]["typed_playable_scene"] is False
    assert wrong["checks"]["rendered_review"] is False
    assert wrong["checks"]["selected_source_only"] is None
    proposal["replacement_markdown"] = proposal["replacement_markdown"].replace("Wrong title", "Ferry Bell")
    evidence["browser-timing"]["plan_review"]["text"] = "Ferry Bell\nMara enters the boathouse."
    unproven = assess("unproven")
    assert unproven["status"] == "unproven"
    trace = evidence["context-trace"]
    evidence["context-trace"] = {"http_status": 503, "body": {"detail": "Trace unavailable"}}
    assert assess("trace_unavailable") == unproven
    evidence["context-trace"] = trace

    assert unproven["selection_only_writer_messages"] is None
    frames = [
        dict(input_status="complete", user_question=fixture["question"], native_assertions=None,
             native_body_evidence=dict(excerpts=[], source_access="unavailable", universal_absence_claimed=False),
             native_statements=dict(statements=[], status="not_requested", universal_absence_claimed=False)),
        dict(ruleset="dnd_2024_srd_5_2_1", lookups=[], supports=[]),
        dict(requested_work="write_current_page", committed_plan_blocks=[], authored_sources=[],
             session_evidence=[], dialogue_reference=[], focused_edit_target={
                 "kind": "replace_selection", "selected_text": fixture["selection"]}),
    ]

    def packet():
        return dict(tools=[], input=[dict(role="user", content=json.dumps(row)) for row in frames])

    clean = assess("writer_clean", packet())
    assert clean["selection_only_writer_messages"] is True
    assert clean["status"] == "unproven" and clean["checks"]["selected_source_only"] is None
    entry = ["application_state.play.session_evidence", "recent_session_evidence", 45]
    inventory = {"client_turn_id": submitted, "entries": [entry],
                 "source_starts": [dict(entry=entry, scoped=False)]}
    assert assess("other_worker", packet(), inventory=inventory)["status"] == "unproven"
    inventory["source_starts"][0]["scoped"] = True
    queried = assess("session_attempt", packet(), inventory=inventory)
    assert queried["observed_source_attempts"] == [entry[:2]]
    assert queried["selection_only_writer_messages"] is True
    assert queried["status"] == "fail" and queried["checks"]["selected_source_only"] is False
    for i, saved_proposal in enumerate([None, dict(proposal, replacement_markdown="Different")]):
        turn["plan_proposal"] = saved_proposal
        lost = assess(f"lost_{i}", packet())
        assert lost["status"] == "fail" and lost["checks"]["staged_plan_proposal"] is False
        assert lost["selection_only_writer_messages"] is True
    turn["plan_proposal"] = proposal
    for i, (frame, key, value) in enumerate([
        (frames[0]["native_body_evidence"], "excerpts", ["extra"]),
        (frames[1], "lookups", ["extra"]),
        (frames[2], "dialogue_reference", ["extra"]),
        (frames[2], "committed_plan_blocks", [content]),
        (frames[2]["focused_edit_target"], "selected_text", "different"),
    ]):
        prior, frame[key] = frame[key], value
        leaked = assess(f"leak_{i}", packet())
        assert leaked["selection_only_writer_messages"] is False
        assert leaked["status"] == "fail" and leaked["checks"]["selected_source_only"] is False
        frame[key] = prior

    import pytest
    from evals.buddy_benchmark.plan_cards import writer_reference, _selection_messages

    reference = writer_reference(trace, proposal)
    with pytest.raises(ValueError, match="bytes differ"):
        _selection_messages(b"{}", reference, fixture)
    attempt["observations"].append(reference)
    with pytest.raises(ValueError, match="Ambiguous"):
        writer_reference(trace, proposal)
    attempt["observations"].pop()
    reference["payload_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="differs from the producing"):
        writer_reference(trace, proposal)

    attempt["observations"] = [{"kind": "source_passage", "sequence": 0}]
    read = assess("extra_read")
    assert read["status"] == "fail"
    assert read["checks"]["selected_source_only"] is False
    assert read["checks"]["typed_playable_scene"] is True
    assert read["fixture_binding"]["starting_plan"]["world_id"] == world
    assert read["fixture_binding"]["starting_plan"]["object_revision"] == 2

    saved["object_revision"] = work["expected_revision"] = 3
    changed = assess("changed_owner_revision")

    def coverage_row(result):
        return {"id": fixture["id"], "tier": fixture["tier"], "surface": fixture["surface"],
                "status": result["status"], "missing_variants": [],
                "evidence": [dict(result, variant="primary", kind="plan_cards")]}

    comparison = compare_case(coverage_row(read), coverage_row(changed))
    assert comparison["disposition"] == "incomparable"
    assert comparison["reason"] == "fixture_changed"


def test_local_right_action_recipe_builds_registered_members(tmp_path, monkeypatch):
    import json

    from apps.live_control_server.services import plan_jev_dispatch
    from evals.buddy_benchmark.right_action_capture import selected_members
    from evals.buddy_benchmark.right_action_lab import _write_execution

    monkeypatch.setattr(plan_jev_dispatch, "request_budget", lambda: {"providerRoles": {}})
    targets = {
        "build": ("build-world", {"kind": "build", "object_id": "page"}),
        "plan": ("plan-world", {"kind": "plan", "object_id": "plan"}),
    }
    _write_execution(tmp_path, {"runtime": {}, "browser_capture": {}}, targets, {})
    _, jobs, registrations, smoke = selected_members(tmp_path / "execution-manifest.json", surface="plan")
    assert [(job[0], job[1], job[2]) for job in jobs] == [("PLAN-CARDS-1", "primary", "plan_cards")]
    assert registrations == [{"id": "PLAN-CARDS-1", "surface": "plan", "required_variants": ["primary"]}]
    assert smoke[:3] == ("CLARIFY-1", "primary", "clarification")
    plan_manifest = json.loads(jobs[0][3].read_bytes())
    assert plan_manifest["conversation_mode"] == "fresh_per_case"
    assert plan_manifest["request_template"]["primary_work"] == targets["plan"][1]
    assert plan_manifest["browser_capture"]["selection_text"]
    for name, tier in (("DISCUSS-1", "direct"), ("DISCUSS-2", "contrast")):
        _, jobs, _, _ = selected_members(tmp_path / "execution-manifest.json", case_id=name, tier=tier)
        job, = jobs
        assert job[:3] == (name, "primary", "discussion")
        assert json.loads(job[3].read_bytes())["browser_capture"] == {"discussion": True}


def test_local_right_action_retains_executed_recipe_and_cleanup_on_failure(tmp_path, monkeypatch):
    from contextlib import contextmanager
    from hashlib import sha256
    import json

    import pytest

    from evals.buddy_benchmark import cohort_capture, disposable_database, right_action_lab, workflow

    recipe = tmp_path / "recipe.json"
    app = {"host": "127.0.0.1", "port": 5432, "database": "empty", "oid": "9", "system_identifier": "42"}
    core = dict(app, database="core", oid="10", inventory={"path": "inventory.json", "sha256": "fixture"})
    body = {"schema": "dmb_right_action_lab_v1", "app_template": app, "native": core, "runtime": {},
            "browser_capture": {"bundle": "browser", "bundle_inventory": {"path": "browser.json", "sha256": "bundle"}}}
    original = json.dumps(body).encode()
    recipe.write_bytes(original)
    monkeypatch.setenv(cohort_capture.APP_DSN, "postgresql://127.0.0.1:5432/empty")
    monkeypatch.setenv(cohort_capture.CORE_DSN, "postgresql://127.0.0.1:5432/core")
    monkeypatch.setattr(cohort_capture, "_endpoint", lambda *args: None)
    monkeypatch.setattr(cohort_capture, "require_read_only_core", lambda *_: None)
    monkeypatch.setattr(workflow, "verify_runtime", lambda *_: recipe.write_text("{}"))
    monkeypatch.setattr(workflow, "read_pin", lambda *_: None)

    @contextmanager
    def isolated(_, template, *, on_removed):
        clone = dict(template, database="benchmark_run_owned", oid="11")
        try:
            yield clone
        finally:
            on_removed(clone)

    monkeypatch.setattr(disposable_database, "disposable_benchmark_database", isolated)
    monkeypatch.setattr(right_action_lab, "_seed_targets", lambda _: {})
    monkeypatch.setattr(right_action_lab, "_write_execution", lambda *args: None)

    def failed_capture(*args, **kwargs):
        raise RuntimeError("selected member failed")

    monkeypatch.setattr(right_action_lab, "capture_right_action", failed_capture)
    output = tmp_path / "run"
    with pytest.raises(RuntimeError, match="selected member failed"):
        right_action_lab.run_lab(recipe, output)
    assert json.loads((output / "recipe-pin.json").read_bytes())["sha256"] == sha256(original).hexdigest()
    cleanup = json.loads((output / "seed-cleanup.json").read_bytes())
    assert cleanup == {"app": dict(app, database="benchmark_run_owned", oid="11"), "status": "removed"}


def test_turn_inventory_includes_workers_and_releases_hooks_on_error(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    import json
    import sys

    import pytest

    from evals.buddy_benchmark.turn_inventory import capture_turn_inventory

    def worker(secret):
        return secret.upper()

    with pytest.raises(RuntimeError, match="aborted"):
        with capture_turn_inventory(tmp_path, "first"):
            raise RuntimeError("aborted")
    assert not (tmp_path / "turn-inventory.json").exists()
    assert sys.monitoring.get_tool(3) is None
    with ThreadPoolExecutor(max_workers=1) as pool:
        with capture_turn_inventory(tmp_path, "next"):
            assert pool.submit(worker, "private text").result() == "PRIVATE TEXT"
    assert sys.monitoring.get_tool(3) is None
    raw = (tmp_path / "turn-inventory.json").read_text()
    data = json.loads(raw)
    assert data["client_turn_id"] == "next"
    assert [__name__, worker.__qualname__, worker.__code__.co_firstlineno] in data["entries"]
    assert "private text" not in raw.lower()


def test_action_report_checks_inventory_digest_and_client_turn(tmp_path):
    from hashlib import sha256
    import json
    from pathlib import Path

    import pytest

    from evals.buddy_benchmark import workflow

    def pin(name, data):
        path = tmp_path / name
        path.write_text(json.dumps(data))
        return {"path": name, "sha256": sha256(path.read_bytes()).hexdigest()}

    fixture = Path(workflow.__file__).with_name("fixtures") / "clarification.json"
    observation = pin("observed", {
        "schema": "dmb_clarification_observation_v1", "case_id": "CLARIFY-1",
        "fixture_sha256": sha256(fixture.read_bytes()).hexdigest(),
        "mounted": None, "acquisition": [], "page_unchanged": True,
        "turn_posts": 1, "lifecycle_status": "completed", "client_turn_id": "current",
    })

    def report(turn):
        inventory = pin("inventory", {"schema": "dmb_python_turn_inventory_v1",
                                     "client_turn_id": turn, "entries": [["app", "run", 3]]})
        pin("assessment", {"schema": "dmb_aw_assessment_v1", "cases": [{
            "id": "CLARIFY-1", "kind": "clarification", "observation": observation,
            "turn_inventory": inventory,
        }]})
        return workflow.action_report(tmp_path / "assessment")

    with pytest.raises(ValueError, match="inventory differs"):
        report("other")
    assert report("current")["cases"][0]["status"] == "unproven"
    (tmp_path / "inventory").write_text("{}")
    with pytest.raises(ValueError):
        workflow.action_report(tmp_path / "assessment")


def test_plan_reader_inventory_distinguishes_failed_attempts_from_background_work(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from contextvars import copy_context
    import json
    import pytest
    from application_state.play.session_evidence import recent_session_evidence as alias
    from application_state.errors import ApplicationStateValidationError
    from evals.buddy_benchmark.turn_inventory import capture_turn_inventory, plan_source_readers
    from evals.buddy_benchmark.plan_cards import _source_attempts

    def rejected():
        with pytest.raises(ApplicationStateValidationError):
            alias(world_id="owned-world", limit=0)

    with ThreadPoolExecutor(max_workers=1) as pool:
        pool.submit(lambda: None).result()
        with capture_turn_inventory(tmp_path, "test", readers=plan_source_readers()):
            pool.submit(rejected).result()
            pool.submit(copy_context().run, rejected).result()
            rejected()
    data = json.loads((tmp_path / "turn-inventory.json").read_bytes())
    assert [row["scoped"] for row in data["source_starts"]] == [False, True, True]
    assert _source_attempts(data, "test") == [[alias.__module__, alias.__qualname__]] * 2
    with pytest.raises(ValueError, match="submitted request"):
        _source_attempts(data, "other")
    data["entries"] = []
    with pytest.raises(ValueError, match="matching Python entry"):
        _source_attempts(data, "test")


def test_discussion_delivery_and_effects_are_independent():
    from evals.buddy_benchmark.action_assessment import assess_discussion

    clean = dict(selected_action="build_discussion", mounted={"text": "Use a raft.\nTrade by boat."},
                 saved_answer="1. Use a **raft**.\n2. Trade by boat.", fulfilled=True,
                 events=[], before=True, after=True, proposal_absent=True)
    scored = assess_discussion(**clean)
    assert scored["checks"] == dict(choice=True, delivered=True, fulfilled=True,
                                    no_page_proposal=True, side_effects=None)
    assert scored["status"] == "unproven"
    for change in (dict(selected_action="clarify"), dict(fulfilled=False), dict(after=False),
                   dict(proposal_absent=False), dict(mounted={"text": ""})):
        assert assess_discussion(**(clean | change))["status"] == "fail"
    for effect in ("fresh_discovery", "fresh_source_read", "proposal_reservation_attempted",
                   "page_write_attempted", "proposal_created", "duplicate_turn"):
        assert assess_discussion(**(clean | dict(events=[effect])))["status"] == "fail"
    mismatch = assess_discussion(**(clean | dict(mounted={"text": "Different answer."})))
    assert mismatch["checks"]["delivered"] is None and mismatch["checks"]["fulfilled"] is None


def test_discussion_regrade_rejects_unrelated_turn_and_proposal(tmp_path):
    import json
    from hashlib import sha256
    from pathlib import Path
    from uuid import NAMESPACE_URL, uuid5
    import pytest
    from evals.buddy_benchmark import workflow

    def pin(name, data):
        path = tmp_path / name
        path.write_text(json.dumps(data))
        return {"path": name, "sha256": sha256(path.read_bytes()).hexdigest()}

    fixture = Path(workflow.__file__).with_name("fixtures") / "discussion.json"
    question = json.loads(fixture.read_bytes())["cases"][0]["question"]
    request = dict(message=question, turn_id="client", surface={"surface_id": "build"},
                   owner_scope={"world_id": "world"}, build_draft_context={"conversation_id": "conversation"},
                   primary_work=dict(object_id="page", expected_revision=2, expected_content_sha256="digest"),
                   build_write_capability={"idempotency_key": "action"})
    start = {"page": {"record": dict(world_id="world", document_id="page", revision=2),
                      "committed_content_sha256": "digest"}}
    turn = dict(user_text=question, assistant_text="Use a raft.", turn_id="saved", lifecycle_status="completed",
                idempotency_key=str(uuid5(NAMESPACE_URL, "dmb-agent-turn:world:client")))
    history = dict(http_status=200, body=dict(world_id="world", conversation_id="conversation", turns=[turn]))
    observation = dict(schema="dmb_discussion_observation_v1", fixture_sha256=sha256(fixture.read_bytes()).hexdigest(),
                       case_id="DISCUSS-1", client_turn_id="client", conversation_id="conversation",
                       turn_id="saved", turn_posts=1, page_unchanged=True, lifecycle_status="completed",
                       mounted={"turn_id": "saved", "text": "Use a raft."}, acquisition=[],
                       owner_probes=dict(coverage="partial", response_tasks=["build_discussion"], graph=[], related=[]))
    case = dict(kind="discussion", id="DISCUSS-1", request=pin("request", request))
    case["history-after"] = pin("history", history)

    def read():
        return workflow._chat_assessment_input(case, observation, tmp_path, start)

    assert read()["proposal_absent"] is None and read()["selected_action"] == "build_discussion"
    proposal = dict(action_id="action", durable_turn_id="saved", status="observed")
    case["proposal"] = pin("proposal", proposal)
    assert "proposal_created" in read()["events"]
    case["proposal"] = pin("proposal", proposal | {"action_id": "another"})
    with pytest.raises(ValueError, match="another action"):
        read()
    case.pop("proposal")
    observation["mounted"]["turn_id"] = "unrelated"
    with pytest.raises(ValueError, match="another turn"):
        read()
    observation["mounted"]["turn_id"] = "saved"
    observation["owner_probes"]["response_tasks"] = ["clarify"]
    observation["lifecycle_status"] = turn["lifecycle_status"] = "failed"
    case["history-after"] = pin("history", history)
    from evals.buddy_benchmark.action_assessment import assess_discussion
    failed = assess_discussion(**read())
    assert failed["status"] == "fail"
    assert failed["checks"]["choice"] is False and failed["checks"]["delivered"] is None
    observation["turn_posts"] = 2
    assert read()["selected_action"] is None
    observation["turn_posts"] = 1
    turn["idempotency_key"] = "foreign"
    case["history-after"] = pin("history", history)
    with pytest.raises(ValueError, match="another turn"):
        read()


def test_world_action_smoke_requires_one_bound_controller_and_writer():
    from copy import deepcopy

    import pytest

    from evals.families.agency_smoke import _pair

    bindings = []
    calls = {}
    prompts = []
    for key, provider, model, mode in (
        ("opening", "typesafe", "jev-1.14.0", "decision"),
        ("reply", "openai", "gpt-6-luna", "responses"),
    ):
        prompts.append(
            dict(
                kind="prompt_reference",
                api_mode=mode,
                provider_attempt_id=key,
                payload_sha256=key,
            )
        )
        bindings.append(dict(attempt=key, binding="digest", model=model, sha256=key))
        calls[key] = dict(
            provider=provider,
            model=model,
            outcomes=["authorized", "response_received", "response_received"],
        )
    vote = dict(status="observed", attempt=1, provider_attempt_id="opening")
    attempt = dict(
        observations=prompts,
        decision_actions=[dict(action="reply_completed", provider_attempt_id="reply")],
        effective_retrieval_selections=[dict(controller_attempt_id="opening")],
    )
    assert _pair(attempt, vote, bindings, calls) == dict(
        controller="opening", writer="reply"
    )
    for change in [
        dict(bindings=bindings[::-1]),
        dict(bindings=bindings[:1]),
        dict(bindings=bindings * 2),
        dict(vote=dict(vote, attempt=2)),
        dict(vote=dict(vote, provider_attempt_id="unrelated")),
        dict(calls=dict(calls, other=calls["opening"])),
        dict(attempt=dict(attempt, decision_actions=[])),
        dict(
            attempt=dict(
                attempt,
                effective_retrieval_selections=[dict(controller_attempt_id="reply")],
            )
        ),
        dict(
            attempt=dict(
                attempt,
                effective_retrieval_selections=attempt["effective_retrieval_selections"]
                * 2,
            )
        ),
    ]:
        with pytest.raises(ValueError):
            _pair(
                **dict(
                    dict(attempt=attempt, vote=vote, bindings=bindings, calls=calls),
                    **change,
                )
            )
    for key in calls:
        for field, value in (
            ("provider", "unrelated"),
            ("model", "wrong"),
            ("outcomes", ["response_received"]),
        ):
            broken = deepcopy(calls)
            broken[key][field] = value
            with pytest.raises(ValueError):
                _pair(attempt, vote, bindings, broken)
    for field in ("binding", "sha256"):
        broken = deepcopy(bindings)
        broken[0][field] = "other"
        with pytest.raises(ValueError):
            _pair(attempt, vote, broken, calls)


def test_b04_synthetic_smoke_replay(monkeypatch):
    """Optional captured browser fixture with both provider transports simulated."""
    import os
    from pathlib import Path
    import pytest
    from evals.families import agency_smoke as smoke

    if not os.getenv("B04_SYNTHETIC_RECEIPT"):
        pytest.skip("requires isolated synthetic B04 receipt")
    root = Path(os.environ["B04_SYNTHETIC_RECEIPT"])
    key = "CLARIFY-1"
    directory = root / "sample"
    source = directory / key
    load = smoke.load
    request = load(source, "request")
    targets = {"build": (request["owner_scope"]["world_id"], request["origin_work"]["work"])}

    def replay():
        return smoke.require_smoke(directory, root / "wire" / key, targets)

    assert replay()["status"] == "passed"
    drift=load(source,"context-trace")["body"]
    drift["attempts"][0]["effective_retrieval_selections"][0]["operation"]="changed"
    for file, change in (
        ("context-trace",dict(body=drift)),
        ("context-trace",dict(raw_body_sha256="0"*64)),
        ("browser-posts",dict(turnPosts=[])),
        ("browser-posts",dict(turnPosts=[request,request])),
        ("submission-header", dict(client="other")),
        ("submission-header", dict(prefer="")),
        ("original-outcome", dict(status="missing")),
        ("plan-wire-response", dict(complete=False)),
        ("answer-http", dict(status=503)),
        ("final-history", dict(active_conversation_id="other")),
    ):
        def changed(path, name):
            item = load(path, name)
            return {**item, **change} if name == file else item

        monkeypatch.setattr(smoke, "load", changed)
        with pytest.raises(ValueError):
            replay()


def test_world_plan_replay(monkeypatch):
    import os
    from pathlib import Path
    import pytest
    from evals.families import agency_plan as plan

    if "B04_PLAN" not in os.environ:
        pytest.skip("Optional synthetic mounted Adventure evidence")
    directory = Path(os.environ["B04_PLAN"])
    result = plan.assess(directory)
    assert result["status"] == "unproven"
    assert result["selection_only_writer_messages"] is True
    assert result["checks"]["selected_source_only"] is None
    assert all(v for k, v in result["checks"].items() if k != "selected_source_only")
    data = plan.load(directory, "review")
    load = plan.load
    monkeypatch.setattr(plan, "load", lambda path, name: data if name == "review" else load(path, name))
    receipt = data["receipt"]
    origin = receipt["proposal"]["origin"]
    for field in ("idempotency_key", "expected_turn_revision"):
        previous = origin[field]
        origin[field] = 0
        with pytest.raises(ValueError, match="Unbound proposal"):
            plan.assess(directory)
        origin[field] = previous
    receipt["text"] += " A different ending."
    assert not plan.assess(directory)["checks"]["rendered_review"]
    receipt["text"] = receipt["text"].removesuffix(" A different ending.")
    receipt["owner"]["review"]["state"] = "discarded"
    assert plan.assess(directory)["status"] == "fail"
    receipt["owner"]["review"]["state"] = "editing"
    journal = load(directory / "review", "db-effects")
    def replay(path, name):
        if name == "review":
            return data
        if path == directory / "review" and name == "db-effects":
            return journal
        return load(path, name)
    monkeypatch.setattr(plan, "load", replay)
    journal["after"]["content.work_revision/insert"] += 1
    journal["changes"]["content.work_revision/insert"] = 1
    assert plan.assess(directory)["status"] == "fail"
    journal = load(directory / "review", "db-effects")
    assert plan.assess(directory)["review_only"]
    receipt["enabled"] = False
    data["after"]["object_revision"] += 1
    receipt["proposal"]["capture"]["from"] += 1
    changed = plan.assess(directory)
    assert changed["status"] == "fail"
    assert {k for k, v in changed["checks"].items() if v is False} == {
        "exact_selection", "rendered_review", "committed_plan_unchanged"}
    receipt["proposal"]["origin"]["action_id"] = "wrong"
    with pytest.raises(ValueError, match="Unbound proposal"):
        plan.assess(directory)


def test_agency_scoped_failure_and_budget():
    from evals.families import agency_binding as b
    import pytest
    before = b.home_wire.LIMIT, b.interrupted.delivery_code, b.c3_capture.calls
    for job in b.schedule():
        with b.scope(job):
            assert b.home_wire.LIMIT == (2 if job["smoke"] else 27)
            assert b.interrupted.messages() == {job["id"]: job["fixture"]["question"]}
            assert b.interrupted.delivery_code(False) == job["fixture"]["surface"] + "_jev_delivery_failure"
            with pytest.raises(ValueError):
                b.interrupted.delivery_code(True)
        assert before == (b.home_wire.LIMIT, b.interrupted.delivery_code, b.c3_capture.calls)
    with pytest.raises(ValueError), b.scope(dict(job, smoke=True)):
        pass


def test_agency_bound_decisions(monkeypatch):
    from pathlib import Path
    import os
    import pytest
    from evals.families import agency_binding as b

    if not os.environ.get("B04_BOUND_0"):
        pytest.skip("Requires isolated synthetic browser captures")
    for position, label in [(0, "0"), (1, "failed_writer"), (4, "4"), (6, "6")]:
        job = b.schedule()[position]
        root = Path(os.environ["B04_BOUND_" + label])
        directory = root / "sample"
        wire = root / "wire" / job["id"]
        path = directory / job["id"]
        request = b.load(path, "request")
        targets = {job["fixture"]["surface"]: (request["owner_scope"]["world_id"], request["origin_work"]["work"])}
        args = directory, wire, targets, job
        result = b.replay(*args)
        assert result["interrupted"] == (position == 1)
        assert result["delivery"]["hard"] == (["delivery_failure"] if position == 1 else [])
        assert result["vote"]["provider_attempt_id"] == result["selection"]["controller_attempt_id"]
        load = b.load
        for name, field, value in [
            ("execution", "turn_id", "wrong"),
            ("context-trace", "raw_body_sha256", "0"*64),
            ("browser-posts", "turnPosts", [request, request]),
        ]:
            def changed(folder, key):
                packet = load(folder, key)
                if key == name:
                    packet[field] = value
                return packet
            with monkeypatch.context() as m, pytest.raises(ValueError):
                m.setattr(b, "load", changed)
                b.replay(*args)

        attempt = load(path, "context-trace")["body"]["attempts"][0]
        attempt["effective_retrieval_selections"][0]["operation"] = "discover_more"
        row = load(directory, "execution")
        with pytest.raises(ValueError, match="Changed effective"):
            b.decision(directory, request, row["conversation_id"], row, attempt, result["bindings"])


def test_b04_original_browser_and_interruption_replay(monkeypatch):
    from pathlib import Path
    import os
    import pytest
    from evals.families import agency_binding as b

    if not os.environ.get("B04_BOUND_4"):
        pytest.skip("Requires isolated synthetic browser captures")
    for position, label, name, field in (
        (4, "4", "browser", "status"),
        (4, "4", "conversation", "turn_id"),
        (4, "4", "conversation", "client_thread_id"),
        (4, "4", "answer", "status"),
        (1, "failed_writer", "browser", "reply"),
        (1, "failed_writer", "final-browser", "reply"),
        (1, "failed_writer", "interrupted-world-reloaded", "turn_id"),
    ):
        root = Path(os.environ["B04_BOUND_" + label])
        job = b.schedule()[position]
        directory = root / "sample"
        path = directory / job["id"]
        request = b.load(path, "request")
        targets = {"build": (request["owner_scope"]["world_id"], request["origin_work"]["work"])}
        load = b.load
        terminal = b.build_browser_terminal

        def changed(folder, key):
            packet = load(folder, key)
            if key == name:
                if "world" in name:
                    packet["messages"][0][field] = "wrong"
                elif field == "reply":
                    packet["turns"][0][field] = "unexpected answer"
                else:
                    packet[field] = 503
            if key == "answer-http" and name in ("conversation", "answer"):
                packet["body"][name][field] = "wrong"
            return packet

        def altered_terminal(*args):
            body, status = terminal(*args)
            if name in ("conversation", "answer"):
                body[name][field] = "wrong"
            return body, status

        with monkeypatch.context() as m, pytest.raises(ValueError):
            m.setattr(b, "load", changed)
            m.setattr(b.interrupted, "load", changed)
            m.setattr(b, "build_browser_terminal", altered_terminal)
            b.replay(directory, root / "wire" / job["id"], targets, job)


def test_b04_worker_snapshot_binding():
    from hashlib import sha256
    import json
    import pytest
    from evals.families.agency_worker import _document

    digest = sha256(b"text").hexdigest()
    work = dict(kind="build", object_id="doc", expected_revision=2, expected_content_sha256=digest)
    body = dict(record=dict(world_id="w", document_id="doc", revision=2),
                committed_markdown="text", committed_content_sha256=digest)
    raw = json.dumps(body).encode()
    data = dict(body=body, raw_body_hex=raw.hex(), raw_body_sha256=sha256(raw).hexdigest(), http_status=200)
    assert _document(data, "w", work, "text") == body
    for changed in [dict(data, raw_body_hex="00"), dict(data, http_status=503), dict(data, body={})]:
        with pytest.raises(ValueError):
            _document(changed, "w", work)
    with pytest.raises(ValueError):
        _document(data, "other", work)
    with pytest.raises(ValueError):
        _document(data, "w", work, "changed")
    plan = dict(body["record"], markdown="text", content_sha256=digest, revision_n=1,
                object_revision=2, has_divergent_working_copy=False)
    target = dict(work, kind="plan", expected_revision_n=1)
    assert _document(plan, "w", target, "text") == plan
    with pytest.raises(ValueError):
        _document(dict(plan, has_divergent_working_copy=True), "w", target, "text")


def test_b04_synthetic_batch(monkeypatch):
    import os
    from pathlib import Path
    import pytest
    from evals.families import agency_worker as worker

    if "B04_MEMBERS" not in os.environ:
        pytest.skip("Optional closed synthetic B04 prefix")
    roots = [Path(entry) for entry in os.environ["B04_MEMBERS"].split(os.pathsep)]
    results = worker.audit_batch(roots)
    assert len(results) == 7
    assert all(row["original_unchanged"] and not row["interrupted"] for row in results)
    assert [row["owner"]["status"] for row in results[4:]] == ["pass", "pass", "unproven"]
    with pytest.raises(ValueError, match="Reused"):
        worker.audit_batch([roots[0], roots[0]])
    with pytest.raises(ValueError, match="fixture"):
        worker.audit_batch([roots[1]])
    load = worker.load
    for change in ("app-removed", "core-removed", "verified-member"):
        with monkeypatch.context() as m, pytest.raises(ValueError):
            m.setattr(worker, "load", lambda root, key: {} if key == change else load(root, key))
            worker.audit_batch(roots[:1])


def test_interrupted_b04_member_rejects_owner_receipts(tmp_path, monkeypatch):
    from evals.families import agency_worker as worker
    import pytest
    from unittest.mock import Mock

    root = tmp_path / "member"
    job = worker.binding.schedule()[4]
    sample = root / "sample"
    key = job["id"]
    data = dict(job=job, targets={"build": ["w", {}]}, app={}, core={})
    worker.save(root, "fixture", data)
    for name in ("core-removed", "app-removed"):
        worker.save(root, name, {})
    for name in ("initial", "after"):
        worker.save(sample, name, {})
    monkeypatch.setattr(worker, "distinct", Mock())
    monkeypatch.setattr(worker, "_document", Mock(return_value={}))
    monkeypatch.setattr(worker.binding, "replay", lambda *args: dict(interrupted=True))
    worker.save(sample / key, "browser-posts", {"turnPosts": [{}]})
    assert worker.audit(root, job)["interrupted"]
    for name in ("confirmation.json", "review.json", "review", "recovery"):
        receipt = sample / name
        receipt.write_text("{}")
        with pytest.raises(ValueError, match="Unexpected B04 owner"):
            worker.audit(root, job)
        receipt.unlink()
    (sample / key / "browser-posts.json").write_text('{"buildCommands":[]}')
    with pytest.raises(ValueError, match="Unexpected B04 owner"):
        worker.audit(root, job)
