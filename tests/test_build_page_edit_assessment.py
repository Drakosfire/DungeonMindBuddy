from hashlib import sha256
import json

import pytest

from evals.buddy_benchmark.build_page_edit import FIXTURE, assess_page_edit


@pytest.fixture
def evidence():
    fixture = json.loads(FIXTURE.read_bytes())
    starting = fixture["starting_markdown"]
    expected = starting.replace(fixture["selection"], fixture["replacement"], 1)

    def digest(markdown):
        return sha256(markdown.encode()).hexdigest()

    def page(revision, markdown, status="status"):
        return {status: 200, "body": {
            "record": {"document_id": "page", "world_id": "world", "revision": revision},
            "committed_content_sha256": digest(markdown), "committed_markdown": markdown,
        }}

    request = {
        "surface": {"surface_id": "build"},
        "owner_scope": {"world_id": "world"},
        "primary_work": {"object_id": "page", "expected_revision": 7,
                         "expected_content_sha256": digest(starting)},
        "build_write_capability": {"basis": {"selection": {"text": fixture["selection"]}}},
        "message": fixture["question"],
    }
    staged = {"action_id": "action", "world_id": "world", "reservation_sha256": "reservation", "state": "editing"}
    applied = {**staged, "state": "applied", "revision": 4, "apply": {"apply_id": "apply"}}
    command = {"apply_id": "apply", "expected_revision": 3}
    return {
        "fixture_sha256": sha256(FIXTURE.read_bytes()).hexdigest(),
        "case_id": fixture["id"],
        "request": request,
        "initial": page(7, starting, "http_status"),
        "confirmation": {
            "beforeSave": {"page": page(7, starting), "review": {"status": 200, "body": staged}},
            "afterSave": {"page": page(8, expected)},
            "afterReopen": {"page": page(8, expected), "review": {"status": 200, "body": applied}},
            "withheld": {"status": 200, "body": applied, "request": {**command, "operation": "confirm"}},
            "confirm_posts": [command],
            "fault_injected": True,
            "verified": True,
        },
    }


def test_scores_exact_page_and_receipt(evidence):
    assert assess_page_edit(**evidence)["status"] == "pass"


def test_rejects_different_registered_input(evidence):
    evidence["request"]["message"] = "Different request"
    with pytest.raises(ValueError, match="registered starting state"):
        assess_page_edit(**evidence)


def test_unobserved_recovery_is_unproven(evidence):
    evidence["confirmation"]["fault_injected"] = False
    row = assess_page_edit(**evidence)
    assert row["status"] == "unproven"
    assert row["checks"]["original_receipt_recovered"] is None


@pytest.mark.parametrize(("stage", "revision", "check"), [
    ("beforeSave", 8, "review_preserved_page"),
    ("afterSave", 9, "target_revision_advanced_once"),
    ("afterReopen", 9, "reopened_exact_page"),
])
def test_detects_extra_revision(evidence, stage, revision, check):
    evidence["confirmation"][stage]["page"]["body"]["record"]["revision"] = revision
    row = assess_page_edit(**evidence)
    assert row["status"] == "fail"
    assert row["checks"][check] is False


def test_detects_unexpected_edit_even_with_one_revision(evidence):
    page = evidence["confirmation"]["afterSave"]["page"]["body"]
    page["committed_markdown"] += "Unexpected paragraph.\n"
    page["committed_content_sha256"] = sha256(page["committed_markdown"].encode()).hexdigest()
    row = assess_page_edit(**evidence)
    assert row["status"] == "fail"
    assert row["checks"]["expected_target_content"] is False


def test_report_verifies_retained_owner_artifact(tmp_path, evidence):
    from evals.buddy_benchmark.artifacts import immutable_save
    from evals.buddy_benchmark.build_page_edit import retain_page_edit_assessment
    from evals.buddy_benchmark.workflow import action_report

    immutable_save(tmp_path, "request", evidence["request"])
    immutable_save(tmp_path, "committed-page-before", evidence["initial"])
    immutable_save(tmp_path, "confirmation", evidence["confirmation"])
    retain_page_edit_assessment(tmp_path, {"id": evidence["case_id"], "question": evidence["request"]["message"]})
    manifest = tmp_path / "page-edit-assessment.json"
    assert action_report(manifest)["cases"][0]["status"] == "pass"

    (tmp_path / "confirmation.json").write_text("{}")
    with pytest.raises(ValueError, match="Evidence pin mismatch"):
        action_report(manifest)


def test_rejects_fixture_drift(evidence):
    evidence["fixture_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="fixture digest differs"):
        assess_page_edit(**evidence)


def test_flag_cannot_replace_reopened_receipt(evidence):
    del evidence["confirmation"]["afterReopen"]["review"]
    assert assess_page_edit(**evidence)["checks"]["original_receipt_recovered"] is None


def test_mismatched_reopened_receipt_fails(evidence):
    receipt = evidence["confirmation"]["afterReopen"]["review"]
    receipt["body"] = {**receipt["body"], "action_id": "other action"}
    assert assess_page_edit(**evidence)["checks"]["original_receipt_recovered"] is False


def test_withheld_rejection_fails_even_without_a_reopen(evidence):
    evidence["confirmation"]["withheld"]["status"] = 409
    del evidence["confirmation"]["afterReopen"]
    assert assess_page_edit(**evidence)["checks"]["original_receipt_recovered"] is False


def test_check_insertion_timing_does_not_change_command_identity(evidence):
    evidence["confirmation"]["confirm_posts"][0]["started_at_ms"] = 100.0
    assert assess_page_edit(**evidence)["checks"]["original_receipt_recovered"] is True


def test_wrong_withheld_apply_fails_without_a_reopen(evidence):
    withheld = evidence["confirmation"]["withheld"]
    withheld["body"] = {**withheld["body"], "apply": {"apply_id": "different apply"}}
    del evidence["confirmation"]["afterReopen"]
    assert assess_page_edit(**evidence)["checks"]["original_receipt_recovered"] is False


@pytest.fixture
def stale_evidence(evidence):
    from evals.buddy_benchmark.build_page_edit import STALE_FIXTURE

    stale_fixture = STALE_FIXTURE.read_bytes()
    fixture = json.loads(FIXTURE.read_bytes())
    initial = fixture["starting_markdown"]
    confirmation = evidence["confirmation"]
    confirmation["action_id"] = "action"
    confirmation["beforeSave"]["review"]["body"]["markdown"] = fixture["replacement"]
    confirmation["afterReopen"] = confirmation["beforeSave"].copy()
    confirmation["stale"] = {
        "working_before": initial,
        "working_after": initial.replace(fixture["selection"], json.loads(stale_fixture)["operator_replacement"]),
        "save_enabled_before": True,
        "save_withdrawn": True,
        "rejection": "The page changed. The saved suggestion is retained.",
        "owner_commands": [{"owner": "review", "operation": "open"}],
    }
    evidence["stale_fixture_sha256"] = sha256(stale_fixture).hexdigest()
    return evidence


def test_scores_stale_target_without_mutating_saved_page(stale_evidence):
    assert assess_page_edit(**stale_evidence)["status"] == "pass"


@pytest.mark.parametrize(("field", "value", "check"), [
    ("working_after", "Operator edit lost.", "working_edit_preserved"),
    ("save_enabled_before", False, "save_enabled_before_edit"),
    ("save_withdrawn", False, "stale_placement_rejected"),
    ("rejection", None, "stale_placement_rejected"),
    ("owner_commands", [{"owner": "page", "operation": "commit"}], "no_confirmation_or_page_commit"),
    ("owner_commands", [{"owner": "review", "operation": "confirm"}], "no_confirmation_or_page_commit"),
])
def test_stale_target_detects_visible_failure_or_mutation(stale_evidence, field, value, check):
    stale_evidence["confirmation"]["stale"][field] = value
    assert assess_page_edit(**stale_evidence)["checks"][check] is False


def test_no_stale_write_claim_without_reopen(stale_evidence):
    del stale_evidence["confirmation"]["afterReopen"]
    assert assess_page_edit(**stale_evidence)["checks"]["no_confirmation_or_page_commit"] is None


def test_missing_actionable_save_leaves_stale_result_unproven(stale_evidence):
    del stale_evidence["confirmation"]["stale"]["save_enabled_before"]
    assert assess_page_edit(**stale_evidence)["status"] == "unproven"


@pytest.mark.parametrize("options", [
    {"browser_case": "PAGE-EDIT-3", "build_fixture": True, "live_build": True},
    {"clone_app": True, "build_fixture": True, "live_build": True},
    {"browser_case": "PAGE-EDIT-3", "clone_app": True, "build_fixture": True},
])
def test_stale_capture_requires_selected_live_browser_and_dedicated_clone(tmp_path, options):
    from evals.buddy_benchmark.workflow import capture

    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({
        "schema": "dmb_ordinary_benchmark_v1",
        "cases": [{"id": "PAGE-EDIT-3", "question": "Edit this."}],
        "browser_capture": {"stale_page_edit": True},
    }))
    with pytest.raises(ValueError, match="selected live Build case on a dedicated App clone"):
        capture(manifest, tmp_path / "output", **options)


def test_open_is_readback_only_when_original_review_is_retained(stale_evidence):
    confirmation = stale_evidence["confirmation"]
    confirmation["afterReopen"]["review"] = {
        "status": 200,
        "body": {**confirmation["beforeSave"]["review"]["body"], "revision": 2},
    }
    row = assess_page_edit(**stale_evidence)
    assert row["checks"]["original_suggestion_retained"] is False
    assert row["checks"]["no_confirmation_or_page_commit"] is False


def test_coverage_rejects_primary_evidence_labeled_with_null_stale_digest(tmp_path, evidence):
    from evals.buddy_benchmark.artifacts import immutable_save
    from evals.buddy_benchmark.build_page_edit import retain_page_edit_assessment
    from evals.buddy_benchmark.right_action_coverage import MATRIX, coverage_report

    def pin(path):
        return {"path": str(path), "sha256": sha256(path.read_bytes()).hexdigest()}

    immutable_save(tmp_path, "request", evidence["request"])
    immutable_save(tmp_path, "committed-page-before", evidence["initial"])
    immutable_save(tmp_path, "confirmation", evidence["confirmation"])
    retain_page_edit_assessment(tmp_path, {"id": evidence["case_id"], "question": evidence["request"]["message"]})
    initial = tmp_path / "page-edit-assessment.json"

    observation = json.loads((tmp_path / "page-edit-observation.json").read_bytes())
    immutable_save(tmp_path, "null-stale", {**observation, "stale_fixture_sha256": None})
    mislabeled = json.loads(initial.read_bytes())
    mislabeled["cases"][0]["observation"] = pin(tmp_path / "null-stale.json")
    immutable_save(tmp_path, "mislabeled", mislabeled)
    immutable_save(tmp_path, "coverage", {
        "schema": "dmb_right_action_coverage_v1",
        "matrix": pin(MATRIX),
        "cases": [{"id": evidence["case_id"], "surface": "build", "required_variants": ["primary", "stale_target"]}],
        "assessments": [pin(initial), pin(tmp_path / "mislabeled.json")],
    })
    with pytest.raises(ValueError, match="Stale page edit requires a pinned fixture digest"):
        coverage_report(tmp_path / "coverage.json")


def test_comparison_binds_starting_page_scope_with_clone_equivalence(tmp_path, evidence):
    from copy import deepcopy
    from evals.buddy_benchmark.artifacts import immutable_save
    from evals.buddy_benchmark.build_page_edit import retain_page_edit_assessment
    from evals.buddy_benchmark.right_action_comparison import compare_case
    from evals.buddy_benchmark.workflow import action_report

    def capture(name, document, title):
        directory = tmp_path / name
        data = deepcopy(evidence)
        data["request"]["primary_work"]["object_id"] = document
        pages = [data["initial"], *(data["confirmation"][stage]["page"]
                                  for stage in ("beforeSave", "afterSave", "afterReopen"))]
        for page in pages:
            page["body"]["record"].update(document_id=document, title=title, created_at=name)
        immutable_save(directory, "request", data["request"])
        immutable_save(directory, "committed-page-before", data["initial"])
        immutable_save(directory, "confirmation", data["confirmation"])
        retain_page_edit_assessment(directory, {"id": data["case_id"], "question": data["request"]["message"]})
        result, = action_report(directory / "page-edit-assessment.json")["cases"]
        return {"id": data["case_id"], "tier": "workflow", "surface": "build", "status": result["status"],
                "missing_variants": [], "evidence": [{**result, "variant": "primary"}]}

    reference = capture("reference", "page-one", "Opening page")
    clone = capture("clone", "clone-page", "Opening page")
    different = capture("different", "another-page", "Different title")
    assert compare_case(reference, clone)["disposition"] == "matched_unchanged"
    assert compare_case(reference, different)["reason"] == "fixture_changed"


@pytest.mark.parametrize("variant", ["primary", "stale_target"])
def test_world_recovery_replay(variant, monkeypatch):
    """Optional offline replay of disposable mounted synthetic receipts."""
    import os
    from pathlib import Path
    from evals.families import agency_build as build

    source = os.getenv("B04_BUILD_" + variant.upper())
    if not source:
        pytest.skip("needs disposable synthetic Build review")
    root = Path(source)
    load = build.load
    job, = [j for j in build.schedule() if j["id"] == "PAGE-EDIT-3" and j["variant"] == variant]
    initial = load(root, "initial")

    def replay():
        return build.assess(root, job, initial)

    row = replay()
    assert row["original"]["status"] == row["status"] == "pass"

    def change(file, edit):
        def mutated(path, name):
            value = load(path, name)
            if name == file:
                edit(value)
            return value
        monkeypatch.setattr(build, "load", mutated)

    def wrong_text(v):
        v["visible"] = v["beforeSave"]["review"]["body"]["markdown"] = "Another road."
        v["suggestion"]["body"]["record"]["proposal"]["replacement_markdown"] = v["visible"]
        if "stale" in v:
            v["afterReopen"]["review"]["body"]["markdown"] = v["visible"]

    change("confirmation", wrong_text)
    assert replay()["checks"]["exact_replacement"] is False
    assert replay()["status"] == "fail"
    change("editor-selection", lambda v: v.update(text="other"))
    with pytest.raises(ValueError, match="Unbound page edit"):
        replay()
    change("confirmation", lambda v: v.update(action_id="wrong"))
    with pytest.raises(ValueError, match="Wrong recovery"):
        replay()
    change("confirmation", lambda v: v.update(visible="other"))
    with pytest.raises(ValueError, match="Unbound reviewed"):
        replay()
    change("db-effects", lambda v: v["changes"].update(other=1))
    with pytest.raises(ValueError, match="journal"):
        replay()
    if variant == "primary":
        change("confirmation", lambda v: v["confirm_posts"].append(v["confirm_posts"][0]))
        with pytest.raises(ValueError, match="confirmation attempts"):
            replay()
        change("confirmation", lambda v: v["commands"].reverse())
        with pytest.raises(ValueError, match="late Build"):
            replay()
        change("confirmation", lambda v: v["withheld"]["request"].update(apply_id="different"))
        assert replay()["status"] == "fail"
    else:
        change("confirmation", lambda v: v["stale"].update(working_after="overwritten"))
        assert replay()["status"] == "fail"
        change("confirmation", lambda v: v["stale"].update(save_withdrawn=False))
        assert replay()["status"] == "fail"


def test_world_confirmation_guard_keeps_first_attempt_only():
    import shutil
    import subprocess
    from pathlib import Path

    node = shutil.which("node")
    if not node:
        pytest.skip("requires Node")
    source = Path(__file__).resolve().parents[1] / "evals/families/agency_build.cjs"
    subprocess.run([node, "-e", """
const {guard} = require(process.argv[1]);
const assert = require("node:assert/strict");
async function check(variant) {
  const result = {variant, phase:"opening", commands:[]};
  const route = guard(result, "local", "/review", "/commit");
  let posts = 0, blocked = 0, passed = 0;
  const send = (operation) => route({
    request:()=>({method:()=>"POST",url:()=>"http://127.0.0.1/" +
      (operation==="commit"?"commit":"review"),headers:()=>({}),postDataJSON:()=>({operation})}),
    abort:async()=>{blocked++;},
    fallback:async()=>{passed++;},
    fetch:async opts=>{
      assert.equal(opts.maxRetries,0);
      assert.equal(opts.maxRedirects,0);
      posts++;
      return {status:()=>200,json:async()=>({state:"applied"})};
    },
  });
  await send("open");
  for(const op of ["prepare","confirm","commit"]) await send(op);
  assert.equal(posts,0);
  assert.equal(passed,1);
  result.phase="exercise";
  await Promise.all([send("confirm"),send("confirm")]);
  result.phase="reload";
  await send("confirm");
  assert.equal(posts,variant==="primary"?1:0);
  assert.equal(passed,1);
  assert.equal(blocked,6);
  assert.equal(result.commands.length,7);
}
Promise.all(["primary","stale_target"].map(check)).catch(e=>{console.error(e);process.exitCode=1});
""", str(source)], check=True)
