from dataclasses import replace
import pytest
from graph_memory.extraction.corpus_reader import editorial
from graph_memory.extraction.corpus_reader.admission import Admission
from graph_memory.extraction.corpus_reader.reader import Source, Passage, Result
from tests.test_corpus_claims import _recap
from tests.test_corpus_topology import BoundClaim, compile_doc, payload


def test_review_replaces_only_wording_for_pinned_admission():
    page = Source(
        "world", "voyage", "doc", "rev", "hash", 2, True, "He instructed her."
    )
    finding = _recap(actor="Wolf", target="Thalia", text="He ordered an attack on her.")
    result = Result(
        page,
        {"2.3": Passage(page, 0, 18, page.markdown)},
        Admission((finding,), ()),
        (),
    )
    r = dict(
        original=finding.record,
        proof=editorial.proof(result, finding),
        changes={"text": "He told her to attack the group."},
        reason="recipient",
        review="review-1",
    )

    def apply(receipt, source=result):
        return editorial.apply_reviews(source, {finding.local_id: receipt})

    corrected = apply(r)
    assert corrected == apply(r)
    assert result.admission.findings[0].record["text"] == "He ordered an attack on her."
    (item,) = corrected.admission.findings
    assert item.record == {**finding.record, **r["changes"]}
    obj = compile_doc(BoundClaim(item, {"2.3": "ref"})).operations[0]
    (summary,) = [f for f in obj.facts if f.predicate == "dnd5e:summary"]
    assert payload(summary.metadata)["editorial"]["review_digest"] == editorial.digest(
        r
    )
    assert payload(summary.metadata)["record"] == item.record
    assert "ordered an attack on her" not in str(obj)
    for fields in (
        {"standing": "observed"},
        {"now": ["2.1"]},
        {"target": "party"},
        {"text": " "},
        {"predicate": "?"},
    ):
        with pytest.raises(ValueError):
            apply(dict(r, changes=fields))
    with pytest.raises(ValueError, match="Stale"):
        apply(dict(r, original={}))
    with pytest.raises(ValueError, match="Stale"):
        apply(
            r,
            replace(
                result,
                passages={
                    "2.3": replace(
                        result.passages["2.3"], source=replace(page, revision="later")
                    )
                },
            ),
        )
    with pytest.raises(ValueError, match="Unknown"):
        editorial.apply_reviews(result, {"other": r})
