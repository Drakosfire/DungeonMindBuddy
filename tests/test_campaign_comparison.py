from dataclasses import replace

from evals.think_with_me.campaign_comparison import CASES
from evals.think_with_me.recap_transfer import CASES as PRIOR


def test_scope_changes_only_campaign():
    assert [case.key for case in CASES] == [f"D{i:02}" for i in range(1, 13)]
    assert {case.message for case in CASES}.isdisjoint(case.message for case in PRIOR)
    first, second = CASES[1:3]
    a, b = first.documents
    assert a.campaign != b.campaign and a.session == b.session
    assert replace(first, key=second.key, documents=(a, replace(b, campaign=a.campaign))) == second


def test_reverse_chronology_and_missing_evidence():
    assert [doc.session for doc in CASES[5].documents] == [19, 18]
    assert CASES[3].documents[0].session is None
    assert CASES[4].documents[-1].text.startswith("# ")
    comparison, explicit, played, unknown = CASES[-4:]
    assert comparison.scene_note == explicit.scene_note
    assert len({case.scene_note for case in CASES[-4:]}) == 3
    assert all(case.roster == comparison.roster and case.original_plan == comparison.original_plan
               for case in (explicit, played, unknown))
    assert "Sap Moth" in comparison.original_plan and "Sap Moth" not in comparison.roster
