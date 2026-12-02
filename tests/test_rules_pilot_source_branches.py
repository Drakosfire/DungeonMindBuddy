from hashlib import sha256
import json
from types import SimpleNamespace

from evals.rules_pilot_mechanics import propose
from evals.rules_pilot_source_branches import repeat_termination_evidence


def test_branch_binds_exact_bytes_after_multibyte_text():
    source = (
        "## Fée\n"
        "The target repeats the save at the end of its next turn if still Restrained, "
        "ending the effect on itself on a success. On a failure, it remains Restrained."
    )
    evidence, = repeat_termination_evidence(source, 12)
    binding = evidence["binding"]
    span = source.encode()[binding["start_byte"]:binding["end_byte"]]
    assert binding["pdf_page"] == 12 and binding["line"] == 2
    assert evidence["qualification"] == "at the end of its next turn if still Restrained"
    assert evidence["ends"] == "effect" and evidence["target"] == "self"
    assert span.decode().endswith("ending the effect on itself on a success")
    assert binding["sha256"] == sha256(span).hexdigest()


def test_branch_does_not_join_separate_attempts_or_infer_counter_outcomes():
    multiple = (
        "It repeats the save. Second Failure: It repeats the save each turn, "
        "ending the spell on a success."
    )
    evidence, = repeat_termination_evidence(multiple, 1)
    assert evidence["qualification"] == "each turn"
    assert evidence["ends"] == "spell" and evidence["target"] is None
    cumulative = "It repeats the save until it gets three successes. On a success, increase the counter."
    assert repeat_termination_evidence(cumulative, 1) == []


def test_branch_requires_an_affirmative_explicit_save():
    for text in (
        "They repeat it, ending the effect on a success.",
        "They cannot repeat the save, ending the effect on a success.",
        "They must not repeat the save, ending the effect on a success.",
    ):
        assert repeat_termination_evidence(text, 1) == []


def test_saved_receipt_backfills_source_evidence_without_provider(tmp_path, monkeypatch):
    def provider_unexpected(*args):
        raise AssertionError("saved receipts need no provider call")

    monkeypatch.setattr("evals.rules_pilot_mechanics.pilot_runner", provider_unexpected)
    source = "The target repeats the save, ending the effect on a success."
    receipt = tmp_path / "mechanics-page-012-explicit-branches.json"
    receipt.write_text("{}")
    args = SimpleNamespace(stage="mechanics", output=tmp_path, explicit_branches=True)
    propose({"pdf_page": 12, "source_text": source}, args)
    sidecar, = tmp_path.glob("*.source-branches-*.json")
    evidence, = json.loads(sidecar.read_text())["source_branch_evidence"]
    assert evidence["binding"]["pdf_page"] == 12
    assert receipt.read_text() == "{}"
