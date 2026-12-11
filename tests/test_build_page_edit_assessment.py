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
    return {
        "case_id": fixture["id"],
        "request": request,
        "initial": page(7, starting, "http_status"),
        "confirmation": {
            "beforeSave": {"page": page(7, starting)},
            "afterSave": {"page": page(8, expected)},
            "afterReopen": {"page": page(8, expected)},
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
