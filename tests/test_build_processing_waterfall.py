import pytest
from scripts.build_processing_waterfall import covered, summarize


def test_account_for_overlap_nested_work_and_gaps():
    assert covered([(10, 30), (5, 20), (12, 15), (32, 42)]) == 35
    with pytest.raises(ValueError):
        covered([(80, 40)])


def test_missing_evidence_and_lost_response_do_not_imply_completion():
    sample = dict(
        click=500,
        command=[("document-processing", 600, 620)],
        seen=[("Check request", 150), ("Queued", 320)],
        bytes=100,
        events=[],
        reopened=None,
    )
    assert summarize(sample)["accepted"] is None
    sample["confirmed"] = 315
    result = summarize(sample)
    assert result["accepted"] == 320
    assert result["first_finding"] is result["final"] is None

    for label in ("Processing failed", "Processing was interrupted"):
        sample["seen"] = [(label, 400)]
        assert summarize(sample)["accepted"] is None
